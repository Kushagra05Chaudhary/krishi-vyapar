# Krishi Vyapar — Production Migration `0002` Execution Runbook

> **Read-Only Preparation Boundary:** This runbook was prepared strictly by inspecting local repository files and prior verified read-only Production baseline reports. **No** connection to Supabase Production or Preview was opened, **no** SQL was executed, **no** migrations were applied, **no** environment variables were modified, **no** application code or SQL migration files were altered, and **no** Git commit, push, or Vercel deployment occurred.

---

## 1. Purpose and Scope

- **Purpose:** Provide a deterministic, single-purpose operator runbook to apply **[0002_revoked_sessions.sql](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/supabase/migrations/0002_revoked_sessions.sql)** to the hosted Production Supabase PostgreSQL database **before** deploying updated Django application code that queries `app.revoked_sessions`.
- **Scope:**
  - Applies **only** `0002_revoked_sessions.sql` (creating `app.revoked_sessions`, `revoked_sessions_expires_idx`, enabling RLS, and revoking `anon`/`authenticated` table privileges) and records `'0002_revoked_sessions.sql'` in `app.schema_migrations`.
  - Covers pre-execution verification, recommended SQL Editor transactional execution, read-only post-execution verification, failure handling, safe deployment sequencing, and rollback constraints.
  - Out of scope: executing the migration or deploying to Vercel (requires explicit authorization at Section 12).

---

## 2. Established Production State

### Previously Verified Production Facts (From Read-Only Baseline Verification & Sign-Off)
Per [production-verification-signoff.md](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/docs/production-verification-signoff.md):
- **Migration State:** **State A** — `app.schema_migrations` exists in Production and already records `0001_init.sql` (and now `0002_revoked_sessions.sql`).
- **`0002_revoked_sessions.sql` Status:** **Applied and verified (owner-reported SQL Editor evidence; not independently queried by Antigravity)** — executed on `2026-12-09` with `app.schema_migrations.applied_at = 2026-12-09 13:44:11.28245+00` and **`P1: PASS`**, **`P2: PASS`**, **`P3: PASS`**. See [production-verification-signoff.md](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/docs/production-verification-signoff.md) for the detailed evidence record. `0001_init.sql` **must never be rerun or manually recorded again**.
- **Baseline Schema Checks:** `V1`–`V7` and `V9` passed (`38` tables, `325` columns, `38` PKs, `10` UNIQUEs, `69` FKs, `66` manually reviewed `CHECK` expressions, `2` trigger functions, `3` triggers, `48` constraint-backed + `29` secondary indexes, `11` sequences, RLS enabled with `0` policies on all `38` tables and `app.schema_migrations`, and `pg_default_acl` clean).
- **V8 Security Hold Acceptance:** Project owner accepted PostgreSQL's default `PUBLIC EXECUTE` ACL on `app.forbid_mutation()` and `app.forbid_snapshot_change()`; zero other privilege leaks or missing client roles were reported.
- **Backup / PITR Status:** **`OWNER-ACCEPTED BACKUP WAIVER — NOT VERIFIED`**. No Production backup has been verified as present, and no restore or PITR test has been verified.

### Repository-Derived Facts (Verified Locally)
- **Local Verification Suite:** `31` focused auth/remediation tests passed, `67/67` full `pytest -v` tests passed (`0` failures, `0` skipped), `ruff check .` passed, `python manage.py check` passed, and `git diff --check` exited `0`.
- **Migration Ordering:** [supabase/migrations/](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/supabase/migrations) contains only `0001_init.sql` and `0002_revoked_sessions.sql` in lexicographical order.
- **Fail-Closed Dependency:** Updated authentication verification (`services/auth.py`) queries `app.revoked_sessions`; if application code deploys before `app.revoked_sessions` exists, session verification fails closed and requests can receive HTTP 503.

---

## 3. Exact Migration Summary (`supabase/migrations/0002_revoked_sessions.sql`)

Inspected [0002_revoked_sessions.sql](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/supabase/migrations/0002_revoked_sessions.sql) (24 lines):

- **Table:** `CREATE TABLE IF NOT EXISTS app.revoked_sessions`
  - `session_id text PRIMARY KEY CHECK (char_length(session_id) BETWEEN 1 AND 128)`
  - `expires_at timestamptz NOT NULL`
  - `revoked_at timestamptz NOT NULL DEFAULT now()`
- **Index:** `CREATE INDEX IF NOT EXISTS revoked_sessions_expires_idx ON app.revoked_sessions (expires_at);`
- **Row Level Security:** `ALTER TABLE app.revoked_sessions ENABLE ROW LEVEL SECURITY;` (zero RLS policies created -> default deny for client roles).
- **Client Privilege Revocation:** Guarded `DO $$ ... END $$;` block executing `REVOKE ALL ON TABLE app.revoked_sessions FROM anon` and `authenticated` when those roles exist in `pg_roles`.
- **Cleanliness & Safety Confirmed:**
  - `SET search_path TO app, public;` has been removed (all objects are schema-qualified).
  - Stores only `session_id`, `expires_at`, and `revoked_at` (no raw JWTs, passwords, or refresh tokens).
  - Zero destructive DDL (`DROP`/`ALTER` on existing tables), zero DML on existing application tables, zero client grants, and zero nested `BEGIN`/`COMMIT` statements.

---

## 4. Deployment Configuration Findings

### Repository-Derived Facts
Inspected [vercel.json](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/vercel.json), [.vercelignore](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/.vercelignore), [docs/vercel-deployment.md](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/docs/vercel-deployment.md), and the repository root:

1. **Vercel Build & Routing (`vercel.json`):** Routes all paths `/(.*)` to `api/index.py` using `@vercel/python`. Neither `vercel.json` nor any build script invokes `python manage.py db_migrate`.
2. **Static Exclusions (`.vercelignore`):** Excludes `.env`, `.env.*` (except `.env.example`), `.venv/`, `.pgdata/`, `staticfiles/`, `VERCEL.TXT`, caches, coverage, and `backup_*.json`.
3. **No `package.json` / No `.github/workflows/`:** Neither `package.json` nor `.github/` exists in the repository; there is no GitHub Actions workflow or CI/CD pipeline that runs migrations automatically on push.
4. **Git Remote & Local Branch:** Local branch is `master`; remote `origin` points to `https://github.com/Kushagra05Chaudhary/krishi-vyapar.git`.
5. **Preview / Feature Branch Safety (Repository Assumption):** Deploying a feature branch on Vercel normally creates an isolated **Preview** deployment without replacing Production, provided Preview environment variables do not point to Production or Preview auto-deploy does not modify Production data.

### Manual Vercel Dashboard Checks Still Required (Cannot Be Verified From Repository Files)
Before pushing any commits to GitHub or promoting code, an operator **must manually inspect** these Vercel Dashboard settings:
- **Project Settings -> Git -> Production Branch:** Confirm which branch triggers Production deployments (e.g., `master`) and whether **auto-deploy on push** to that branch is enabled.
- **Project Settings -> Git -> Ignored Build Step / Preview Branches:** Confirm whether feature-branch pushes trigger Preview deployments cleanly without touching Production.
- **Project Settings -> Build & Development Settings:** Confirm no custom Build Command override runs unexpected scripts.
- **Project Settings -> Environment Variables:** Confirm Production vs. Preview isolation (especially `DATABASE_URL`, `APP_BASE_URL`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JWT_SECRET`). *Never paste or print secret values.*

---

## 5. Pre-Execution Checklist

Complete every item **before** executing Section 7:

1. **Confirm Production Project Identity:** In Supabase Dashboard, verify the exact Production project name/reference ID (do not rely on browser tab memory).
2. **Confirm Production SQL Editor Context:** Open the SQL Editor inside that verified Production project.
3. **Confirm Backup Waiver Immediately Before Execution:** Confirm the project owner still accepts **`OWNER-ACCEPTED BACKUP WAIVER — NOT VERIFIED`** (acknowledging no backup/PITR recovery has been verified for current Production contents).
4. **Confirm Catalog & Migration History Preflight (Read-Only):**
   Run **Preflight 4a** first, and **only if** it returns `READY_FOR_4B`, run **Preflight 4b**. If **either** query reports `STOP_*` (for example, `app.revoked_sessions` or `app.revoked_sessions_expires_idx` already exists unexpectedly), **STOP immediately and inspect the object**—do not proceed to Section 7 or allow `IF NOT EXISTS` to silently skip a pre-existing object and record `0002_revoked_sessions.sql` as applied.

   **Preflight 4a — Catalog Object & Name-Collision Check (Safe Even If Objects Are Missing):**
   ```sql
   SELECT
     CASE
       WHEN to_regnamespace('app') IS NOT NULL
        AND to_regclass('app.schema_migrations') IS NOT NULL
        AND to_regclass('app.revoked_sessions') IS NULL
        AND to_regclass('app.revoked_sessions_expires_idx') IS NULL
        AND NOT EXISTS (
          SELECT 1
          FROM pg_class c
          JOIN pg_namespace n ON n.oid = c.relnamespace
          WHERE n.nspname = 'app'
            AND c.relname IN ('revoked_sessions', 'revoked_sessions_expires_idx')
        )
       THEN 'READY_FOR_4B'
       ELSE 'STOP_UNEXPECTED_STATE'
     END AS preflight_catalog_status,
     (to_regnamespace('app') IS NOT NULL) AS app_schema_exists,
     (to_regclass('app.schema_migrations') IS NOT NULL) AS schema_migrations_exists,
     (to_regclass('app.revoked_sessions') IS NOT NULL) AS revoked_sessions_already_exists,
     (to_regclass('app.revoked_sessions_expires_idx') IS NOT NULL) AS index_name_already_occupied;
   ```

   **Preflight 4b — Migration History Check (Run Only After 4a Returns `READY_FOR_4B`):**
   ```sql
   SELECT
     CASE
       WHEN count(*) FILTER (WHERE version = '0001_init.sql') = 1
        AND count(*) FILTER (WHERE version = '0002_revoked_sessions.sql') = 0
        AND count(*) = 1
       THEN 'READY_TO_APPLY_0002'
       ELSE 'STOP_UNEXPECTED_MIGRATION_HISTORY'
     END AS preflight_history_status,
     count(*) FILTER (WHERE version = '0001_init.sql') AS count_0001,
     count(*) FILTER (WHERE version = '0002_revoked_sessions.sql') AS count_0002,
     coalesce(array_agg(version || '@' || applied_at::text ORDER BY applied_at, version), '{}') AS recorded_versions
   FROM app.schema_migrations;
   ```
5. **Confirm Exact SQL Match:** Verify the execution block in Section 7 matches [0002_revoked_sessions.sql](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/supabase/migrations/0002_revoked_sessions.sql) verbatim (wrapped in `BEGIN;` ... `COMMIT;`).
6. **Confirm Code Deployment Hold:** Confirm no push to the Vercel Production branch (e.g., `master`) and no manual Vercel Production deploy can occur until Section 8 post-execution checks all pass.

*(Security rule: never paste passwords, `DATABASE_URL`, JWT secrets, or `SUPABASE_SERVICE_ROLE_KEY` into chat or logs.)*

---

## 6. Recommended Execution Method

| Criterion | Method A — Supabase SQL Editor (Explicit `BEGIN; ... COMMIT;`) | Method B — `python manage.py db_migrate` |
|---|---|---|
| **Scope Control** | Executes **only** the reviewed `0002_revoked_sessions.sql` statements and inserts **only** `'0002_revoked_sessions.sql'`. | Scans all `*.sql` files in `supabase/migrations/` and applies any unapplied file (`db_migrate.py` has no `--single` or interactive host prompt). |
| **Credential Exposure** | Runs directly inside authenticated Supabase Dashboard; requires **no** Production `DATABASE_URL` on a local workstation. | Requires configuring Production `DATABASE_URL` in the local shell environment. |
| **Target Mis-execution Risk** | Project is visually confirmed in Supabase Dashboard before clicking Run. | Reads `DATABASE_URL` silently with zero host/environment confirmation prompt. |
| **Transactionality & Hardening** | Single `BEGIN; ... COMMIT;` transaction; idempotently enforces `app.schema_migrations` RLS & revokes. | Single `with db.transaction():` transaction; idempotently enforces `app.schema_migrations` RLS & revokes. |

### Recommendation
**Use Method A (Supabase SQL Editor inside an explicit `BEGIN; ... COMMIT;` transaction).**
- **Why:** Production is already in State A (`0001_init.sql` recorded), so the only goal is to apply `0002_revoked_sessions.sql` safely and record `'0002_revoked_sessions.sql'`. Method A avoids placing Production `DATABASE_URL` credentials in a local shell, eliminates wrong-env `DATABASE_URL` risk, and guarantees only `0002_revoked_sessions.sql` executes.

---

## 7. Exact Execution SQL (Method A — Wrapper Only; Do Not Edit Local Migration File)

> **Note:** `BEGIN;` and `COMMIT;` are part of the operator SQL Editor execution wrapper below and are **not** added to `supabase/migrations/0002_revoked_sessions.sql`. Execute this entire block as a single run **only after** Section 5 confirms `0001_init.sql` is present and `0002_revoked_sessions.sql` is absent:

```sql
BEGIN;

-- Exact contents of supabase/migrations/0002_revoked_sessions.sql
CREATE TABLE IF NOT EXISTS app.revoked_sessions (
    session_id text PRIMARY KEY CHECK (char_length(session_id) BETWEEN 1 AND 128),
    expires_at timestamptz NOT NULL,
    revoked_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS revoked_sessions_expires_idx
    ON app.revoked_sessions (expires_at);

ALTER TABLE app.revoked_sessions ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    EXECUTE 'REVOKE ALL ON TABLE app.revoked_sessions FROM anon';
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    EXECUTE 'REVOKE ALL ON TABLE app.revoked_sessions FROM authenticated';
  END IF;
END $$;

-- Preserve app.schema_migrations RLS & client-role revocations (matches db_migrate.py hardening)
ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY;

DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    EXECUTE 'REVOKE ALL ON TABLE app.schema_migrations FROM anon';
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    EXECUTE 'REVOKE ALL ON TABLE app.schema_migrations FROM authenticated';
  END IF;
END $$;

-- Record 0002_revoked_sessions.sql (fails loudly and rolls back if already present)
INSERT INTO app.schema_migrations (version)
VALUES ('0002_revoked_sessions.sql');

COMMIT;
```

---

## 8. Post-Execution Read-Only Verification SQL

Execute all three read-only queries immediately after `COMMIT;` succeeds. **All queries must return `PASS`** before any application deployment is permitted.

### Query P1 — `app.revoked_sessions` Table, Columns, Constraints, Index & RLS Posture (Checks 1–6)

```sql
WITH tbl AS (
  SELECT c.oid, c.relkind, c.relispartition, c.relpersistence, c.relrowsecurity
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'app' AND c.relname = 'revoked_sessions'
),
cols AS (
  SELECT
    a.attname,
    pg_catalog.format_type(a.atttypid, a.atttypmod) AS typ,
    a.attnotnull,
    a.atthasdef,
    pg_get_expr(ad.adbin, ad.adrelid) AS def_expr
  FROM pg_attribute a
  JOIN tbl t ON t.oid = a.attrelid
  LEFT JOIN pg_attrdef ad ON ad.adrelid = a.attrelid AND ad.adnum = a.attnum
  WHERE a.attnum > 0 AND NOT a.attisdropped
),
cons AS (
  SELECT
    con.contype::text AS contype,
    con.convalidated,
    con.condeferrable,
    con.condeferred,
    con.conislocal,
    pg_get_constraintdef(con.oid, true) AS condef,
    regexp_replace(
      replace(
        replace(
          replace(
            regexp_replace(pg_get_constraintdef(con.oid, true), '^CHECK\s+', ''),
            '::integer', ''
          ),
          '(', ''
        ),
        ')', ''
      ),
      '\s+', '', 'g'
    ) AS norm_condef
  FROM pg_constraint con
  JOIN tbl t ON t.oid = con.conrelid
),
idx AS (
  SELECT
    ic.relname AS index_name,
    am.amname,
    ix.indisvalid,
    ix.indisready,
    ix.indislive,
    pg_get_indexdef(ix.indexrelid) AS idxdef
  FROM pg_index ix
  JOIN tbl t ON t.oid = ix.indrelid
  JOIN pg_class ic ON ic.oid = ix.indexrelid
  JOIN pg_am am ON am.oid = ic.relam
  WHERE ic.relname = 'revoked_sessions_expires_idx'
),
pols AS (
  SELECT count(*) AS cnt
  FROM pg_policy p
  JOIN tbl t ON t.oid = p.polrelid
)
SELECT
  CASE
    WHEN (SELECT count(*) = 1 FROM tbl WHERE relkind = 'r' AND NOT relispartition AND relpersistence = 'p' AND relrowsecurity IS TRUE)
     AND (SELECT count(*) = 3 FROM cols)
     AND EXISTS (SELECT 1 FROM cols WHERE attname = 'session_id' AND typ = 'text' AND attnotnull AND NOT atthasdef)
     AND EXISTS (SELECT 1 FROM cols WHERE attname = 'expires_at' AND typ = 'timestamp with time zone' AND attnotnull AND NOT atthasdef)
     AND EXISTS (SELECT 1 FROM cols WHERE attname = 'revoked_at' AND typ = 'timestamp with time zone' AND attnotnull AND atthasdef AND def_expr = 'now()')
     AND (SELECT count(*) = 2 FROM cons)
     AND (SELECT count(*) = 1 FROM cons WHERE contype = 'p' AND convalidated AND NOT condeferrable AND NOT condeferred AND conislocal AND condef = 'PRIMARY KEY (session_id)')
     AND (SELECT count(*) = 1 FROM cons WHERE contype = 'c' AND convalidated AND NOT condeferrable AND NOT condeferred AND conislocal AND norm_condef = 'char_lengthsession_id>=1ANDchar_lengthsession_id<=128')
     AND EXISTS (SELECT 1 FROM idx WHERE amname = 'btree' AND indisvalid AND indisready AND indislive AND idxdef LIKE '%(expires_at)%')
     AND (SELECT cnt = 0 FROM pols)
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (SELECT relrowsecurity FROM tbl LIMIT 1) AS rls_enabled,
  (SELECT cnt FROM pols) AS policy_count,
  (SELECT count(*) FROM cols) AS column_count,
  (SELECT count(*) FROM cons) AS constraint_count,
  (SELECT string_agg(condef, '; ' ORDER BY condef) FROM cons WHERE contype = 'c') AS check_constraint_definition,
  (SELECT idxdef FROM idx LIMIT 1) AS index_definition;
```

### Query P2 — Effective Privileges & Direct ACL Inspection for `anon`, `authenticated`, and `PUBLIC` (Check 7)

Evaluates **both** effective privileges (`has_table_privilege` for `anon` and `authenticated`, including `PUBLIC` and inherited roles) **and** direct `aclexplode` entries (`PUBLIC` `grantee = 0`, `anon`, `authenticated`, and `pg_has_role` memberships) on `app.revoked_sessions` and `app.schema_migrations`.

```sql
WITH expected_client_roles(role_name) AS (
  VALUES ('anon'), ('authenticated')
),
existing_client_roles AS (
  SELECT e.role_name, r.oid AS role_oid
  FROM expected_client_roles e
  JOIN pg_roles r ON r.rolname = e.role_name
),
missing_client_roles AS (
  SELECT e.role_name
  FROM expected_client_roles e
  LEFT JOIN pg_roles r ON r.rolname = e.role_name
  WHERE r.oid IS NULL
),
target_tables AS (
  SELECT c.oid, c.relname, c.relowner, c.relacl
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'app' AND c.relname IN ('revoked_sessions', 'schema_migrations')
),
effective_leaks AS (
  SELECT cr.role_name || ':' || t.relname || ':' || p.priv AS leak
  FROM existing_client_roles cr
  CROSS JOIN target_tables t
  CROSS JOIN (VALUES ('SELECT'), ('INSERT'), ('UPDATE'), ('DELETE'), ('TRUNCATE'), ('REFERENCES'), ('TRIGGER')) AS p(priv)
  WHERE has_table_privilege(cr.role_oid, t.oid, p.priv)
),
acl_leaks AS (
  SELECT
    t.relname || ':' ||
    CASE WHEN acl.grantee = 0 THEN 'PUBLIC' ELSE coalesce(pg_get_userbyid(acl.grantee), acl.grantee::text) END
    || ':' || acl.privilege_type AS leak
  FROM target_tables t
  CROSS JOIN LATERAL aclexplode(coalesce(t.relacl, acldefault('r', t.relowner))) AS acl
  WHERE acl.grantee = 0
     OR acl.grantee IN (SELECT role_oid FROM existing_client_roles)
     OR EXISTS (
       SELECT 1 FROM existing_client_roles cr
       WHERE acl.grantee <> 0
         AND pg_has_role(cr.role_oid, acl.grantee, 'MEMBER')
     )
)
SELECT
  CASE
    WHEN (SELECT count(*) FROM missing_client_roles) = 0
     AND (SELECT count(*) FROM target_tables) = 2
     AND (SELECT count(*) FROM effective_leaks) = 0
     AND (SELECT count(*) FROM acl_leaks) = 0
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (SELECT coalesce(array_agg(role_name ORDER BY role_name), '{}') FROM missing_client_roles) AS missing_client_roles,
  (SELECT coalesce(array_agg(leak ORDER BY leak), '{}') FROM effective_leaks) AS effective_privilege_leaks,
  (SELECT coalesce(array_agg(leak ORDER BY leak), '{}') FROM acl_leaks) AS direct_or_public_acl_leaks;
```

### Query P3 — `app.schema_migrations` RLS, Policies & Exact Version History (Checks 8–10)

```sql
WITH mig_tbl AS (
  SELECT c.oid, c.relrowsecurity
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'app' AND c.relname = 'schema_migrations'
),
mig_pols AS (
  SELECT count(*) AS cnt
  FROM pg_policy p
  JOIN mig_tbl m ON m.oid = p.polrelid
),
versions AS (
  SELECT version, applied_at
  FROM app.schema_migrations
)
SELECT
  CASE
    WHEN (SELECT count(*) = 1 FROM mig_tbl WHERE relrowsecurity IS TRUE)
     AND (SELECT cnt = 0 FROM mig_pols)
     AND (SELECT count(*) = 2 FROM versions)
     AND (SELECT array_agg(version ORDER BY version) = ARRAY['0001_init.sql', '0002_revoked_sessions.sql'] FROM versions)
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (SELECT relrowsecurity FROM mig_tbl LIMIT 1) AS schema_migrations_rls_enabled,
  (SELECT cnt FROM mig_pols) AS schema_migrations_policy_count,
  (SELECT array_agg(version || '@' || applied_at::text ORDER BY version) FROM versions) AS recorded_versions;
```

---

## 9. Failure Handling

If any statement inside Section 7 fails:
1. **Confirm Rollback:** Because Section 7 runs inside `BEGIN; ... COMMIT;`, a SQL error aborts the transaction; run `ROLLBACK;` if the SQL Editor session remains in an aborted transaction state.
2. **Inspect the Exact Error:** Record the PostgreSQL error code and message without running blind retries.
3. **Hard Prohibitions on Recovery:**
   - **Do NOT rerun `0001_init.sql`.**
   - **Do NOT manually insert `'0002_revoked_sessions.sql'` into `app.schema_migrations`.**
   - **Do NOT drop `app.revoked_sessions` or `app.schema_migrations` as an improvised rollback.**
4. **Stop & Remediate:** Halt application deployment, inspect the actual catalog state with Queries P1–P3, and prepare a targeted forward repair script before proceeding.
5. **Gate:** Application deployment may proceed **only after** Queries P1, P2, and P3 all return `status = 'PASS'`.

---

## 10. Safe Deployment Sequence (After Migration Verification Passes)

1. **Verify Vercel Dashboard Git Settings (Manual Check):**
   - Confirm Production branch (e.g., `master`), auto-deploy trigger behavior, Preview deployment configuration, and environment variables in Vercel Dashboard.
2. **Stage & Commit Locally Only When Authorized:**
   - Review `git status` and `git diff`; do **not** push directly to the Production branch before Preview validation if Preview testing is used.
3. **Preview Branch Verification (Recommended):**
   - Push changes to a non-Production feature branch first to trigger a Vercel **Preview** deployment (confirming Preview env vars do not destabilize Production).
   - Smoke-test on Preview: `/`, `/api/v1/health/`, static `/static/js/app.js`, login, logout, and revoked-JWT rejection.
4. **Production Deployment (`master`):**
   - Because `0002_revoked_sessions.sql` is **already applied and verified** (`P1`–`P3 = PASS`), pushing/merging to `master` (or promoting in Vercel) will not expose new auth code to a missing `app.revoked_sessions` table.
5. **Post-Deployment Production Smoke Tests:**
   - `GET /` and `GET /api/v1/health/` return HTTP `200` (not `500`/`503`).
   - `GET /static/js/app.js` serves current `data-confirm` and `#ftm-reset-password-form` code.
   - Login -> authenticated request -> logout -> reuse of the logged-out JWT is rejected (`401` / revoked session) while valid non-revoked sessions succeed.
   - Monitor Vercel function logs and Supabase logs for any `500`/`503` or `AuthUnavailable` spikes.

---

## 11. Rollback Limitations

- **Backup Waiver Active:** Under **`OWNER-ACCEPTED BACKUP WAIVER — NOT VERIFIED`**, no verified snapshot or PITR restore point exists if an unrecoverable failure occurs prior to the planned database replacement.
- **Additive Schema Should Remain on Code Rollback:** If the newly deployed Vercel application has a regression after cutover, roll back **application code** via **Vercel Dashboard -> Deployments -> Promote previous verified deployment**.
- **Never Drop `app.revoked_sessions` During Rollback:** `0002_revoked_sessions.sql` is strictly additive (`app.revoked_sessions` is unused by older application builds and has RLS enabled with zero client access). Leaving `app.revoked_sessions` and its `'0002_revoked_sessions.sql'` record in place makes application rollback instantaneous and safe.

---

## 12. Migration Status & Authorization Checkpoint

- **Production Migration `0002_revoked_sessions.sql` Status:** **Applied and verified (owner-reported SQL Editor evidence; not independently queried by Antigravity)**.
  - **Owner-Reported Execution Date:** `2026-12-09` (Method A SQL Editor wrapper, `Success, no rows returned`).
  - **Recorded `applied_at` in `app.schema_migrations`:** `2026-12-09 13:44:11.28245+00`.
  - **Post-Migration Verification:** **`P1: PASS`**, **`P2: PASS`**, **`P3: PASS`**.
  - **Detailed Evidence Record:** [production-verification-signoff.md](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/docs/production-verification-signoff.md).
- **Preserved Safety Boundaries:**
  - Backup/PITR remains **`OWNER-ACCEPTED BACKUP WAIVER — NOT VERIFIED`**.
  - `0001_init.sql` must never be rerun or manually recorded again.
  - Do not drop `app.revoked_sessions` on application rollback.
- **Not Performed by Antigravity (Awaiting Explicit Authorization for Production Cutover):**
  - Antigravity has **not** connected to Production Supabase, executed SQL, run migrations, changed environment variables, committed, pushed `master`, merged branches, or deployed to Production.
