# Krishi Vyapar — Production Baseline Verification Sign-Off Addendum

> **Documentation-Only Boundary & Attestation:** This addendum records the reported Production verification outputs against [production-baseline-verification-plan.md](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/docs/production-baseline-verification-plan.md) and the project owner's explicit operational sign-off decisions. **No Production changes were performed** while preparing this document: no connection to Supabase was opened, no SQL was executed, no migrations were applied, no environment variables were modified, no application code or migration files were altered, and no Git commit, push, or Vercel deployment occurred.

---

## 1. Recorded Production Verification Results (`0001_init.sql` Baseline)

The following results were reported from executing the read-only verification procedure in [production-baseline-verification-plan.md](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/docs/production-baseline-verification-plan.md):

| Check | Scope | Reported Result | Summary of Verified Evidence |
|---|---|---|---|
| **V0a / V0b** | Migration history & state classification | **State A** | `app.schema_migrations` exists and already contains `0001_init.sql` (`0002_revoked_sessions.sql` not yet applied). |
| **V1** | Schema `app`, 38 baseline tables & relation types | **PASS** | All `38` expected ordinary tables present; zero unexpected tables, partitioned relations, views, materialized views, foreign tables, or unlogged tables. |
| **V2** | Exhaustive column parity (`pg_attribute` / `pg_attrdef`) | **PASS** | All `325` columns matched on name, data type, nullability, default presence, normalized default expression, and non-generated/non-identity status (`0` mismatches). |
| **V3a** | PK (`38`), UNIQUE (`10`), FK (`69`) constraints | **PASS** | `38` PKs, `10` UNIQUE constraints, and `69` FKs verified with target schema `app`, `convalidated = true`, non-deferrable, local scope, `NO ACTION`, and `MATCH SIMPLE`. |
| **V3b** | All 66 `CHECK` constraints + Stage-2 manual Appendix A review | **PASS** | Automated pre-screen passed and all `66` raw `CHECK` constraint definitions were manually compared against Appendix A with zero semantic mismatches. |
| **V4** | Trigger functions (`2`) & triggers (`3`) | **PASS** | `app.forbid_snapshot_change()` and `app.forbid_mutation()` plus `orders_immutable_terms`, `order_events_append_only`, and `audit_events_append_only` verified intact and origin-enabled (`O`). |
| **V5** | Constraint-backed (`48`) & secondary (`29`) indexes | **PASS** | `48` constraint-backed B-tree indexes and `29` secondary B-tree indexes verified valid, ready, live, and matching definitions/predicates *(static scope only; see Section 5)*. |
| **V6** | Sequences (`11` `bigserial`) | **PASS** | All `11` `bigint` sequences verified on metadata and `OWNED BY` linkage *(runtime `last_value` unverified; see Section 5)*. |
| **V7** | Row Level Security & policy audit (`app` + `schema_migrations`) | **PASS** | RLS enabled on all `38` baseline tables with `0` policies; `app.schema_migrations` also RLS-protected with `0` policies. |
| **V8** | Client (`anon`, `authenticated`) & `PUBLIC` privilege audit | **MANUAL_SECURITY_HOLD (Accepted)** | Project owner accepted default PostgreSQL `PUBLIC EXECUTE` on `forbid_mutation()` and `forbid_snapshot_change()`; no missing client roles and no other privilege leaks reported (see Section 2). |
| **V9** | Expanded `pg_default_acl` future-object leak check | **PASS** | Zero missing client roles (`anon`, `authenticated`), zero offending `PUBLIC` or inherited entries, and zero `SET ROLE`-only entries. |

Under the three-stage verification model in [production-baseline-verification-plan.md](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/docs/production-baseline-verification-plan.md#L1633-L1652):
- **Stage 1 (Automated Checks):** Completed with zero `'FAIL'` results (`V8` surfaced `MANUAL_SECURITY_HOLD` strictly for vanilla `PUBLIC EXECUTE` on the two trigger functions).
- **Stage 2 (Manual Checks):** Completed for all `66` `CHECK` definitions (V3b vs. Appendix A) and `V8` security hold acceptance; **Backup/PITR verification was explicitly waived by the project owner** (Section 3).

---

## 2. V8 Acceptance Rationale (`forbid_mutation()` & `forbid_snapshot_change()`)

- **Why V8 Raised `MANUAL_SECURITY_HOLD`:**
  - [0001_init.sql](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/supabase/migrations/0001_init.sql#L525-L535) revokes `USAGE` and `CREATE` on schema `app` and all table privileges from `anon` and `authenticated`, but does not issue `REVOKE EXECUTE ON FUNCTION ... FROM PUBLIC`.
  - In PostgreSQL, newly created functions receive a default `EXECUTE` ACL grant to `PUBLIC` (`grantee = 0`), which causes `has_function_privilege('anon'/'authenticated', fn, 'EXECUTE')` to evaluate to `true` via `PUBLIC`.
- **Owner Acceptance Basis:**
  1. V8 reported **zero** missing client roles, **zero** `USAGE`/`CREATE` privileges on schema `app` (`schema_privilege_leaks = {}`), **zero** table or sequence leaks, and **zero** direct, inherited-role, `SET ROLE`, or unexpected non-owner grants (`hard_fn_privilege_leaks = {}`, `effective_fn_ambiguity = {}`) on either function.
  2. Only the two expected trigger functions (`app.forbid_mutation()` and `app.forbid_snapshot_change()`) carry `RETURNS trigger`, which PostgreSQL prohibits calling directly as ordinary SQL/RPC functions outside a trigger context, and client roles lack schema `USAGE` on `app`.
  3. The project owner explicitly accepted this default PostgreSQL `PUBLIC EXECUTE` condition as matching the intended `0001_init.sql` baseline without requiring an immediate ACL change before proceeding toward `0002_revoked_sessions.sql`.
  - *(Optional future hardening: if strict zero-`PUBLIC` function ACLs are later desired, an operator can schedule `REVOKE ALL ON FUNCTION app.forbid_snapshot_change(), app.forbid_mutation() FROM PUBLIC;` in a separate audited change.)*

---

## 3. Backup / PITR Waiver and Risk Disclosure

- **Formal Status:** **`OWNER-ACCEPTED BACKUP WAIVER — NOT VERIFIED`**
- **Factual Disclosure:**
  - **No backup has been verified to exist** for the current Production Supabase database, and **no restore or Point-in-Time Recovery (PITR) test has been performed or verified**.
  - Do **not** treat this sign-off as evidence that backups exist or that Production recovery works.
- **Owner Waiver Rationale:**
  - The project owner waived Production backup/PITR verification because the current Production database and its existing contents are temporary/disposable and are intended to be replaced and discarded later.
- **Consequences & Operational Risk:**
  - **Unrecoverable Data Loss:** Any destructive mistake, wrong target host/connection string, accidental deletion/overwrite, or storage/platform corruption prior to replacing the database can result in permanent loss of all current Production database state and user/test records.
  - **Production Outage:** If an unrecoverable failure or outage occurs before the planned database replacement, service restoration will require rebuilding an empty database cleanly (`db_migrate`), re-seeding reference data (`seed_reference_data`), recreating admin accounts (`provision_admin`), and reconciling Supabase Auth users (`auth.users`) with potential downtime.
  - **Transactional Limit:** While `manage.py db_migrate` runs SQL migrations inside a single PostgreSQL transaction, transaction rollback only protects against SQL errors within that migration batch—it provides zero protection against post-migration issues, operator mistakes, or environment mismatches.

---

## 4. State A Migration-History Explanation

- **Classification Clarification:**
  - In [production-migration-safety-assessment.md](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/docs/production-migration-safety-assessment.md#L141-L147), **State A** denotes an existing database where `app.schema_migrations` exists, `'0001_init.sql'` is already recorded, and the baseline schema passes verification. *(Note: `V0a` in `production-baseline-verification-plan.md` routes an existing `app.schema_migrations` table via `RUN_V0B_TO_CLASSIFY_STATE_B_OR_D` to `V0b`; inspecting `V0b` confirmed `'0001_init.sql'` is present, establishing **State A** rather than State B or State C.)*
- **Operational Consequence:**
  - `app.schema_migrations` already tracks `'0001_init.sql'` as applied.
  - **`0001_init.sql` MUST NOT be rerun** (its DDL lacks `IF NOT EXISTS` / `OR REPLACE` and will fail on existing objects) and **MUST NOT be inserted/marked applied again** (no manual baseline-adoption step is required).
  - Comparing against [supabase/migrations/](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/supabase/migrations) (`0001_init.sql`, `0002_revoked_sessions.sql`), the sole pending migration is **[0002_revoked_sessions.sql](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/supabase/migrations/0002_revoked_sessions.sql)**.

---

## 5. Remaining Risks & Conditions Before Applying `0002_revoked_sessions.sql`

Before executing `0002_revoked_sessions.sql` during a future authorized maintenance window, confirm the following remaining conditions and unverified boundaries:

1. **Migration-Before-Deploy Ordering:**
   - Apply `0002_revoked_sessions.sql` to Production **before** pushing/deploying application code that queries `app.revoked_sessions`, so live traffic never encounters `relation "app.revoked_sessions" does not exist`.
2. **Target Environment Confirmation & Backup Waiver Acceptance:**
   - Verify the target `DATABASE_URL` / Supabase SQL Editor project is the exact intended Production instance before executing any DDL.
   - Re-confirm owner acceptance of **`OWNER-ACCEPTED BACKUP WAIVER — NOT VERIFIED`** immediately prior to execution (acknowledging no tested recovery path exists if the current database contents turn out to have unexpected value).
3. **Ensure `app.schema_migrations` Hardening & Post-0002 Read-Only Verification:**
   - Whether applied via `manage.py db_migrate` (which skips `0001_init.sql`, applies `0002_revoked_sessions.sql` transactionally, and records `'0002_revoked_sessions.sql'`) or inside a single `BEGIN; ... COMMIT;` SQL Editor transaction, verify afterward (read-only) that:
     - `app.revoked_sessions` exists with `revoked_sessions_expires_idx`, `ENABLE ROW LEVEL SECURITY`, `0` policies, and `0` `anon`/`authenticated` grants;
     - `app.schema_migrations` retains `ENABLE ROW LEVEL SECURITY`, `0` policies, `0` `anon`/`authenticated` grants, and records both `'0001_init.sql'` and `'0002_revoked_sessions.sql'`.
4. **Unverified Runtime & Non-`app`-DDL Items (Outside Static Baseline Verification Scope):**
   - **Sequence Watermarks:** Runtime `last_value` / `is_called` vs. `MAX(id)` on the `11` `bigserial` tables was not verified by V6; stale sequence values can cause duplicate-key `INSERT` errors if data was imported without `setval()`.
   - **Physical / Collation Details:** Index tablespaces, `indisclustered`, index bloat, physical B-tree integrity (`amcheck`), and OS glibc/ICU collation-version consistency were not verified by V5.
   - **Seed Data & Auth Alignment:** Reference catalog rows (`crops`, `units`, `varieties`, `quality_grades`, `markets`), admin user provisioning, Supabase `auth.users` <-> `app.users(uid)` consistency, Supabase Auth redirect URLs/JWT configuration, non-`app` schemas (`public`, `auth`, `storage`), and Vercel environment variables sit outside `0001_init.sql` schema verification and must be validated separately before Production cutover.

---

## 6. No-Changes Attestation

- **No Production changes were performed** as part of preparing this sign-off addendum.
- Specifically: no Supabase database connection was made, no SQL queries or migrations were executed, no records were inserted into `app.schema_migrations`, no environment variables were changed, and no Git commits, pushes, or deployments were executed.
