# Krishi Vyapar — Production Migration Safety Assessment

> **Read-Only Assessment Boundary:** This assessment was produced strictly by inspecting repository source code, SQL migrations, and deployment configuration. **No** connection to hosted Supabase PostgreSQL was opened, **no** SQL or migrations were executed, **no** existing files were modified, and **no** secrets or credentials are printed.

---

## 1. Executive Summary

- **Key Conclusion:** Running `python manage.py db_migrate` directly against an existing hosted Supabase database that **lacks** an `app.schema_migrations` row for `0001_init.sql` **will fail and abort safely inside a single transaction**—because `db_migrate.py` has **no `--fake` / baseline-adoption mode** and `0001_init.sql` uses non-idempotent `CREATE TABLE` / `CREATE INDEX` / `CREATE FUNCTION` / `CREATE TRIGGER` DDL.
- **Safest Approach:** Inspect the live Supabase database read-only first to classify it into **State A, B, C, or D** (Section 4). Verify 100% baseline schema parity before recording `0001_init.sql` (if untracked), apply strictly additive `0002_revoked_sessions.sql` + `app.schema_migrations` RLS **before** pushing/promoting application code to `master`/Production, and verify with read-only SQL checks before cutover.

---

## 2. Migration Runner Analysis (`apps/core/management/commands/db_migrate.py`)

Inspected `apps/core/management/commands/db_migrate.py` (57 lines) and `services/db.py` (104 lines):

1. **How `app.schema_migrations` Is Created & Hardened (`db_migrate.py:23-42`):**
   - Opens a single `with db.transaction():` context (`services/db.py:61-70`).
   - Executes:
     - `CREATE SCHEMA IF NOT EXISTS app`
     - `CREATE TABLE IF NOT EXISTS app.schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())`
     - `ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY`
     - Guarded `DO $$` block executing `REVOKE ALL ON TABLE app.schema_migrations FROM anon` and `authenticated` when those roles exist.
2. **How Pending Migrations Are Determined (`db_migrate.py:43-50`):**
   - Queries `applied = {r["version"] for r in db.fetch_all("SELECT version FROM app.schema_migrations")}`.
   - Scans `sorted((Path(settings.BASE_DIR) / "supabase" / "migrations").glob("*.sql"))` -> currently `["0001_init.sql", "0002_revoked_sessions.sql"]`.
   - Any `.sql` filename not present in `applied` is read completely (`path.read_text(encoding="utf-8")`), executed via `db.execute(...)`, and recorded via `INSERT INTO app.schema_migrations (version) VALUES (%s)`.
3. **What Happens When `app.schema_migrations` Does Not Exist:**
   - `db_migrate.py` creates `app.schema_migrations` (empty), enables RLS, revokes client roles, reads an empty `applied` set, and **attempts to execute `0001_init.sql` from line 1**.
   - On a database that already holds the baseline schema (`app.users`, etc.), `0001_init.sql` immediately fails at line 12 (`CREATE TABLE app.users (` -> `DuplicateTable`), aborting the transaction and **rolling back both the creation of `app.schema_migrations` and `0002_revoked_sessions.sql`**.
4. **What Happens When `app.schema_migrations` Exists Without a `0001_init.sql` Record:**
   - Identical failure mode: `0001_init.sql` is absent from `applied`, so `db_migrate.py` attempts to rerun `0001_init.sql` against existing objects, fails on the first duplicate relation/function/trigger/index, and rolls back the entire transaction cleanly.
5. **Existing Mechanism to Mark `0001_init.sql` Applied Without Execution:**
   - **None.** `db_migrate.py` accepts only `--dev-auth` (refused unless `AUTH_PROVIDER == "local"`). There is no `--fake`, `--baseline`, or `--mark-applied` option.
6. **Transactionality & Connection Behavior (`services/db.py`):**
   - `services/db.py:36` opens `psycopg.connect(..., autocommit=True, prepare_threshold=None)`, and `with db.transaction():` wraps `conn.transaction()`.
   - All `CREATE TABLE IF NOT EXISTS app.schema_migrations`, RLS/revokes, pending `.sql` files, and `INSERT INTO app.schema_migrations` statements execute inside **that single PostgreSQL transaction**: if any statement fails, PostgreSQL rolls back the entire unapplied batch (preventing a half-applied migration or stale version row).
   - Operational risk: `db_migrate.py` reads `DATABASE_URL` directly with no interactive prompt or host confirmation check.

---

## 3. Initial Schema Baseline Analysis (`supabase/migrations/0001_init.sql`)

`0001_init.sql` (535 lines) is **not idempotent**: every `CREATE TABLE` (38), `CREATE INDEX` (29), `CREATE FUNCTION` (2), and `CREATE TRIGGER` (3) lacks `IF NOT EXISTS` / `OR REPLACE`, and is designed strictly for an empty `app` schema.

### Complete Baseline Objects Required to Prove `0001_init.sql` Was Applied

Do **not** infer baseline completeness merely from checking a few core tables (`users`, `listings`, `orders`). A partial or outdated schema could lack secondary tables, triggers, functions, RLS, or client revocations. Full baseline parity requires verifying **all** of the following:

1. **Schema:** `app` exists.
2. **All 38 Domain Tables in `app` (`0001_init.sql:12-510`):**
   `users`, `login_attempts`, `farmer_profiles`, `buyer_profiles`, `transporter_profiles`, `farms`, `farmer_groups`, `group_authorisations`, `facilitator_actions`, `verification_cases`, `crops`, `varieties`, `units`, `quality_grades`, `markets`, `listings`, `listing_versions`, `listing_reports`, `price_sources`, `market_prices`, `price_import_logs`, `offers`, `offer_versions`, `orders`, `order_events`, `weighments`, `transport_jobs`, `payment_records`, `notifications`, `push_subscriptions`, `notification_failures`, `support_tickets`, `ticket_replies`, `disputes`, `dispute_notes`, `data_requests`, `consents`, `audit_events`.
3. **Key Recent/Security Columns & Constraints (spot-checking structural parity):**
   - `app.users`: `uid`, `email`, `username`, `role`, `account_status`, `verification_status`, `preferred_language`, `closed_at`
   - `app.orders`: `terms_snapshot`, `payment_status`, `idempotency_key`, `pickup_scheduled_for`
   - `app.push_subscriptions`: `endpoint`, `revoked_at`, `last_error`
   - `app.data_requests`: `kind`, `status`, `handled_by`
   - `app.audit_events`: `actor_uid`, `action`, `entity_type`, `entity_id`, `on_behalf_of`, `details`
4. **2 Trigger Functions (`0001_init.sql:327-341`):**
   - `app.forbid_snapshot_change()`
   - `app.forbid_mutation()`
5. **3 Triggers (`0001_init.sql:335, 354, 513`):**
   - `orders_immutable_terms` on `app.orders` (`BEFORE UPDATE`)
   - `order_events_append_only` on `app.order_events` (`BEFORE UPDATE OR DELETE`)
   - `audit_events_append_only` on `app.audit_events` (`BEFORE UPDATE OR DELETE`)
6. **29 Explicit Secondary Indexes (`0001_init.sql:29-512`):**
   `users_role_idx`, `login_attempts_key_idx`, `farmer_profiles_district_idx`, `farms_farmer_idx`, `group_auth_farmer_idx`, `verification_subject_idx`, `listings_farmer_idx`, `listings_crop_idx`, `listings_district_idx`, `listings_status_idx`, `market_prices_search_idx`, `offers_listing_idx`, `offers_buyer_idx`, `offers_farmer_idx`, `orders_farmer_idx`, `orders_buyer_idx`, `order_events_order_idx`, `weighments_order_idx`, `transport_jobs_transporter_idx`, `transport_jobs_order_idx`, `payment_records_order_idx`, `notifications_uid_idx`, `push_subscriptions_uid_idx`, `support_tickets_uid_idx`, `support_tickets_status_idx`, `disputes_status_idx`, `consents_uid_idx`, `audit_events_created_idx`, `audit_events_entity_idx`.
7. **RLS & Client-Role Denial (`0001_init.sql:517-535`):**
   - `relrowsecurity = true` on **all 38** tables in `app`.
   - Zero rows in `pg_policies` for schema `app` (default deny for Supabase Data API).
   - Zero privileges granted to `anon` or `authenticated` on schema `app` or any table in `app`.

### Read-Only Baseline Inspection Queries (Run First in Supabase SQL Editor)

```sql
-- 1. Check whether app.schema_migrations exists and what versions are recorded
SELECT to_regclass('app.schema_migrations') AS schema_migrations_table;
-- Only run the next line if the result above is non-null:
-- SELECT version, applied_at FROM app.schema_migrations ORDER BY applied_at;

-- 2. Verify all 38 baseline tables + RLS status in schema app
SELECT c.relname AS table_name, c.relrowsecurity AS rls_enabled
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'app' AND c.relkind = 'r'
ORDER BY c.relname;

-- 3. Verify trigger functions in schema app
SELECT p.proname AS function_name
FROM pg_proc p
JOIN pg_namespace n ON n.oid = p.pronamespace
WHERE n.nspname = 'app'
ORDER BY p.proname;

-- 4. Verify triggers on orders, order_events, audit_events
SELECT event_object_table AS table_name, trigger_name, event_manipulation, action_timing
FROM information_schema.triggers
WHERE event_object_schema = 'app'
ORDER BY event_object_table, trigger_name;

-- 5. Verify secondary indexes in schema app
SELECT tablename, indexname
FROM pg_indexes
WHERE schemaname = 'app'
ORDER BY tablename, indexname;

-- 6. Confirm zero client policies and zero anon/authenticated grants on schema app
SELECT tablename, policyname, roles FROM pg_policies WHERE schemaname = 'app';
SELECT table_name, grantee, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'app' AND grantee IN ('anon', 'authenticated')
ORDER BY table_name, grantee;

-- 7. Check schema-level USAGE privileges for anon / authenticated
SELECT nspname,
       has_schema_privilege('anon', nspname, 'USAGE') AS anon_usage,
       has_schema_privilege('authenticated', nspname, 'USAGE') AS auth_usage
FROM pg_namespace
WHERE nspname = 'app';
```

---

## 4. Decision Tree for Production States (A–D)

```
Read-only baseline queries (Section 3)
  │
  ├─ Does app.schema_migrations exist AND contain '0001_init.sql'?
  │    ├─ YES ─▶ Is 0001 baseline complete (38 tables, 2 fns, 3 triggers, 29 idx, RLS, no client grants)?
  │    │           ├─ YES ─▶ STATE A: Safe to run `manage.py db_migrate` (or SQL 0002 + RLS) directly.
  │    │           └─ NO  ─▶ STATE D: STOP! Do not mark or rerun 0001; investigate schema drift.
  │    └─ NO
  │         ├─ Does complete 0001 baseline exist (ALL 38 tables + columns/triggers/fns/indexes/RLS/revokes)?
  │         │    ├─ YES (table exists without 0001 row) ─▶ STATE B: Verify 100% baseline parity -> adopt 0001 + apply 0002.
  │         │    ├─ YES (schema_migrations missing)    ─▶ STATE C: Verify 100% baseline parity -> create hardened schema_migrations + adopt 0001 + apply 0002.
  │         │    └─ NO / Unknown                     ─▶ STATE D: STOP! Never blindly run 0001 or insert 0001 row.
```

### State A — `app.schema_migrations` Exists and Records `'0001_init.sql'`
- **Interpretation:** Production was previously initialized via `manage.py db_migrate` (or tracked manually).
- **Appropriate Next Step:**
  1. Confirm automated daily backup / PITR snapshot in Supabase Dashboard.
  2. Confirm baseline tables/RLS/grants pass the read-only check and check if `'0002_revoked_sessions.sql'` is not yet recorded.
  3. Run `.\.venv\Scripts\python manage.py db_migrate` against Production `DATABASE_URL` (which idempotently enables RLS + revokes `anon`/`authenticated` on `app.schema_migrations`, skips `0001_init.sql`, executes `0002_revoked_sessions.sql` transactionally, and inserts `'0002_revoked_sessions.sql'`) **OR** execute `supabase/migrations/0002_revoked_sessions.sql` + `schema_migrations` RLS hardening + version insert inside a single `BEGIN; ... COMMIT;` transaction in Supabase SQL Editor.
  4. Run post-migration verification queries (Section 5).

### State B — `app.schema_migrations` Exists, but Has No `'0001_init.sql'` Record
- **Risk if `db_migrate` Runs Directly:** `db_migrate.py` will attempt to execute `0001_init.sql` and fail/roll back on existing tables.
- **Appropriate Next Step:**
  1. Confirm Supabase backup / PITR snapshot.
  2. Execute **all 7 read-only verification queries** from Section 3 and confirm **100% parity** with `0001_init.sql` (all 38 tables, key columns/constraints, 2 functions, 3 triggers, 29 secondary indexes, RLS enabled on all 38 tables, 0 policies, 0 `anon`/`authenticated` grants).
  3. **Only if 100% parity is verified:** Inspect why `'0001_init.sql'` was missing (e.g., manual table creation without version insert). Inside a single Supabase SQL Editor transaction (`BEGIN; ... COMMIT;`):
     - Ensure `app.schema_migrations` has RLS enabled and `anon`/`authenticated` grants revoked.
     - Record `'0001_init.sql'` in `app.schema_migrations` (`ON CONFLICT (version) DO NOTHING`) strictly because 100% baseline verification passed.
     - Execute `supabase/migrations/0002_revoked_sessions.sql` verbatim and record `'0002_revoked_sessions.sql'`.
  4. Re-run `manage.py db_migrate` (now a clean no-op verifying both `'0001_init.sql'` and `'0002_revoked_sessions.sql'` are present) or run Section 5 verification queries.

### State C — `app.schema_migrations` Does Not Exist, but Complete Baseline Schema Exists
- **Interpretation:** Production baseline `0001_init.sql` was most likely executed directly in Supabase SQL Editor during initial setup without running `manage.py db_migrate`.
- **Risk if `db_migrate` Runs Directly:** `db_migrate.py` creates `app.schema_migrations`, sees zero rows, attempts to run `0001_init.sql`, hits `DuplicateTable`, and rolls back everything (leaving neither `app.schema_migrations` nor `0002_revoked_sessions.sql`).
- **Appropriate Next Step:**
  1. Confirm Supabase backup / PITR snapshot.
  2. Execute **all 7 read-only baseline verification queries** (Section 3) and verify **100% of `0001_init.sql` objects, indexes, triggers, functions, RLS, and `anon`/`authenticated` revocations exist**. Do **not** skip trigger, function, RLS, or grant checks.
  3. **Only after 100% baseline parity is confirmed:** In a single `BEGIN; ... COMMIT;` transaction in Supabase SQL Editor (after verifying `app` schema and baseline completeness):
     - Create `app.schema_migrations`, enable RLS (`ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY`), and revoke `ALL` from `anon` and `authenticated`.
     - Insert `'0001_init.sql'` into `app.schema_migrations` (`ON CONFLICT (version) DO NOTHING`).
     - Execute `supabase/migrations/0002_revoked_sessions.sql` verbatim and insert `'0002_revoked_sessions.sql'`.
  4. Verify with Section 5 queries (plus optionally dry-verify `manage.py db_migrate` reports nothing pending).

### State D — Baseline Schema Is Incomplete or State Cannot Be Established
- **Examples:** Only some of the 38 tables exist; columns from `0001_init.sql` are missing; `forbid_snapshot_change` / `forbid_mutation` triggers are missing; RLS is disabled on `app.*` tables; `anon`/`authenticated` still hold grants; or read-only inspection fails/is ambiguous.
- **Appropriate Next Step:**
  1. **STOP. Do NOT run `manage.py db_migrate`, do NOT execute `0001_init.sql` blindly, and do NOT insert `'0001_init.sql'` into `app.schema_migrations`.**
  2. Take a full logical/physical database backup first.
  3. Compare the live `information_schema` / `pg_catalog` output line-by-line against `supabase/migrations/0001_init.sql`:
     - If the database is genuinely **empty** (`0` objects in schema `app`), `manage.py db_migrate` can bootstrap `0001_init.sql` + `0002_revoked_sessions.sql` cleanly in one transaction, followed by `python manage.py seed_reference_data`.
     - If the schema is **partially applied or drifted**, inspect live row counts before writing a targeted, backup-verified forward SQL repair migration (e.g., adding missing constraints/triggers/RLS without touching existing user data), verify 100% parity with `0001_init.sql`, and only then adopt `0001_init.sql` and apply `0002_revoked_sessions.sql`.

---

## 5. Exact Safe Migration & Post-Migration Verification Sequence

1. **Pre-Flight Backup:** Verify healthy Supabase automated backup / PITR recovery point in Supabase Dashboard -> Database -> Backups.
2. **Read-Only State Classification:** Run the Section 3 read-only SQL queries in Supabase SQL Editor to classify the database unambiguously as State A, B, C, or D.
3. **Apply `0002_revoked_sessions.sql` Using the State-Appropriate Path (Before Code Deploy):**
   - Execute State A (`db_migrate` or single transaction `0002`) OR verified State B/C single-transaction baseline adoption + `0002_revoked_sessions.sql`. Stop if State D.
   - Confirm `0002_revoked_sessions.sql` applies:
     - `app.revoked_sessions (session_id text PRIMARY KEY CHECK (char_length(session_id) BETWEEN 1 AND 128), expires_at timestamptz NOT NULL, revoked_at timestamptz NOT NULL DEFAULT now())`
     - `revoked_sessions_expires_idx` on `app.revoked_sessions (expires_at)`
     - `ENABLE ROW LEVEL SECURITY` on both `app.revoked_sessions` and `app.schema_migrations`
     - `REVOKE ALL` from `anon` and `authenticated` on both tables
4. **Mandatory Post-Migration Read-Only Verification:**
   ```sql
   -- 1. Both tables exist and have RLS enabled
   SELECT c.relname, c.relrowsecurity
   FROM pg_class c
   JOIN pg_namespace n ON n.oid = c.relnamespace
   WHERE n.nspname = 'app' AND c.relname IN ('revoked_sessions', 'schema_migrations')
   ORDER BY c.relname;

   -- 2. Expected index on revoked_sessions
   SELECT indexname FROM pg_indexes
   WHERE schemaname = 'app' AND tablename = 'revoked_sessions';

   -- 3. Zero client policies on revoked_sessions & schema_migrations
   SELECT tablename, policyname, roles FROM pg_policies
   WHERE schemaname = 'app' AND tablename IN ('revoked_sessions', 'schema_migrations');

   -- 4. Zero anon/authenticated privileges on schema app tables
   SELECT table_name, grantee, privilege_type
   FROM information_schema.role_table_grants
   WHERE table_schema = 'app' AND grantee IN ('anon', 'authenticated');

   -- 5. Migration versions recorded
   SELECT version, applied_at FROM app.schema_migrations ORDER BY applied_at;
   ```
   Confirm `relrowsecurity = true` for **all 40** `app` tables (38 from `0001`, `revoked_sessions`, `schema_migrations`), `0` client policies, `0` client grants, and both `'0001_init.sql'` and `'0002_revoked_sessions.sql'` recorded in `app.schema_migrations`.

---

## 6. Git and Vercel Deployment Ordering

### 6.1 Risk of Pushing `master` Before Migration `0002`

- `vercel.json` routes all traffic `/(.*)` to `api/index.py`, which loads `config.settings.production` -> `AUTH_PROVIDER="supabase"` -> `SupabaseAuthProvider`.
- Every authenticated web request (`apps/accounts/middleware.py:49`) and API Bearer request (`apps/api/authentication.py:21`) calls `SupabaseAuthProvider.verify()`, which executes `is_session_revoked(sid)` -> `SELECT 1 FROM app.revoked_sessions WHERE session_id = %s AND expires_at > now()` (`services/auth.py:113-128`).
- `is_session_revoked()` deliberately **fails closed** on missing table / `psycopg.Error` by raising `DatabaseUnavailable`.
- Therefore, if Vercel automatically deploys Production from `master`, **pushing `master` before applying `0002_revoked_sessions.sql` will immediately break all authenticated web and API traffic with HTTP `503`** until the migration is applied or the deployment is rolled back!
- Conversely, applying `0002_revoked_sessions.sql` **first** is completely safe for currently running Production code, because older code never queries `app.revoked_sessions` and ignores the new table.

### 6.2 Safe End-to-End Ordering

1. **Local Pre-Release Review (No Push Yet):**
   - Review `git status` and `git diff` locally; confirm all intended modified (`52`) and new (`32+`) files—including `supabase/migrations/0002_revoked_sessions.sql`—are staged intentionally with zero `.env`/secrets included.
2. **Hosted Supabase Migration First (Before Pushing `master`):**
   - Verify backup/PITR, run Section 3 read-only checks, apply `0002_revoked_sessions.sql` + `app.schema_migrations` RLS per Section 4, and verify via Section 5 queries.
3. **Configure Vercel & Supabase Auth Settings:**
   - Ensure Supabase Auth Redirect URLs includes `https://krishi-vyapar.vercel.app/auth/reset-password/`.
   - Ensure Vercel Production env vars satisfy `config/settings/production.py` (`DJANGO_SECRET_KEY >= 32`, `AUTH_PROVIDER=supabase`, exact `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS` with no trailing slash, `APP_BASE_URL=https://krishi-vyapar.vercel.app`, `DATABASE_URL`, `SUPABASE_*`).
4. **Push to Feature/Preview Branch First (Recommended If Auto-Deploy on `master` Is Active):**
   - Commit locally and push to a non-Production branch (e.g., `release/prod-hardening`) to trigger a **Vercel Preview Deployment** without touching live Production yet.
   - Set Preview-scoped `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `APP_BASE_URL` (plus Preview Redirect URL in Supabase Auth if testing email recovery on Preview) and run the full Preview smoke-test checklist (`docs/final-release-inventory.md` Section 7).
5. **Merge / Push `master` & Promote to Production:**
   - Once Preview smoke tests pass, fast-forward/push `master` (or promote in Vercel), run non-destructive Production smoke checks (including `/api/v1/health/`, `/static/js/app.js`, logout JWT revocation -> `401`, `/auth/recover/` -> `/auth/reset-password/` with dedicated test account, `/staff/system/` health check confirming `rls_disabled_tables: []`), and monitor Vercel Function & Supabase Postgres logs.

*(Alternative if using Vercel CLI or if auto-deploy on `master` is paused in Dashboard: commit and push `master` only AFTER Step 2 migration and Step 3 env vars are verified, deploy Preview first, then promote to Production.)*

### 6.3 Vercel Dashboard Settings That Cannot Be Verified Locally

Because Vercel project settings live outside the repository, an operator must inspect the Vercel Dashboard directly to verify:
1. **Git -> Production Branch & Auto-Deploy Behavior:** Confirm whether pushes to `master` auto-deploy straight to Production.
2. **Vercel Env Var Scoping (`Production` vs `Preview` vs `Development`):** Confirm values, trailing-slash absence on origins, and exact Production/Preview hostnames.
3. **Domains Configuration:** Confirm `krishi-vyapar.vercel.app` (and any custom domains) exactly matches `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`.
4. **Python Version Setting:** Repo has `requires-python = ">=3.10"` in `pyproject.toml`, with no `.python-version` / `runtime.txt`; confirm Vercel Project Settings -> Python Version (e.g., `3.12` / `3.10`).
5. **Deployment Protection (Vercel Authentication):** Check whether Preview URLs enforce Vercel login walls that block API smoke tests unless bypass headers or browser auth are used.
6. **Ignored Build Step / Root Directory / Build & Install Overrides:** Confirm Root Directory is repo root and no unexpected overrides bypass `vercel.json` / `requirements.txt`.
7. **Plan Eligibility:** Confirm non-commercial Hobby vs Pro compliance per `docs/vercel-deployment.md`.

---

## 7. Rollback Considerations

- **Application Rollback (Instant Cutover):** Use **Vercel Dashboard -> Deployments -> Promote to Production** on the previous verified Production deployment.
- **Database Policy During Application Rollback:**
  - **Keep `app.revoked_sessions` and `app.schema_migrations` in place.** `0002_revoked_sessions.sql` is strictly additive; older Production code ignores `app.revoked_sessions` without error.
  - **Never drop `app.revoked_sessions`** while new code might still serve requests on any edge/warm lambda (doing so breaks authentication via fail-closed `DatabaseUnavailable` 503).
  - Never truncate or delete rows from `app.audit_events`, `app.users`, `app.orders`, or `app.schema_migrations`.
- **If `0002` Succeeds and Vercel Build/Deploy Fails:** Live Production remains unaffected; fix build/env error and retry Preview -> Production.
- **If Deployment Succeeds and Auth Fails (503 / 401):**
  - Check Vercel logs first: `session revocation lookup failed` means `0002` was missed (apply `0002` immediately or roll back Vercel deploy); `signing keys unavailable` indicates Supabase JWKS network/URL issue; `401` across valid logins indicates `SUPABASE_JWT_SECRET` (HS256) vs JWKS (ES256/RS256) or `SUPABASE_JWT_AUDIENCE` mismatch. Promote previous Vercel deploy immediately if mitigation takes >1–2 minutes.

---

## 8. Outstanding Unknowns

1. **Actual Hosted Supabase Schema State (State A vs B vs C vs D):** Unknown until Section 3 read-only queries are executed against live Supabase PostgreSQL.
2. **Actual Hosted Supabase Auth Configuration:** Target project's active JWT signing algorithm (`HS256` vs asymmetric `ES256`/`RS256`), SMTP rate-limit/provider status, minimum password policy, and current Redirect URLs allowlist are unverified against live Supabase Cloud.
3. **Actual Vercel Dashboard Settings:** Production Branch auto-deploy toggle, current configured env vars, Python version dropdown, and Preview Deployment Protection settings are outside the local repo.
4. **Live Hosted `db_migrate` Execution Under Supabase Pooler vs Direct URI:** DDL operations over PgBouncer transaction pooler (port `6543`) vs direct Postgres connection (port `5432`) can behave differently in Supabase; if running `manage.py db_migrate` manually from an isolated operator shell, using the direct connection string (`5432`) or executing in Supabase SQL Editor avoids pooler session-level quirks.
