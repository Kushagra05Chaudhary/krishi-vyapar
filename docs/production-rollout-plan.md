# Krishi Vyapar — Baseline, Consolidated P0 Security Review & Production Rollout Plan

> **Manual Execution Boundary:** All hosted Supabase, Vercel, and GitHub operations described in this document are **manual operator procedures**. Do **not** execute hosted migrations, deploy, commit, or push during local engineering verification, and **never** commit or print real credentials, passwords, API keys, JWT secrets, or `DATABASE_URL` values.

---

## Part 1 — Project Architecture & Baseline Status

### 1.1 Existing Architecture (Preserved)
- **Project Root:** `c:\Users\kushc\OneDrive\Desktop\Farmer to market`
- **Repository:** `https://github.com/Kushagra05Chaudhary/krishi-vyapar`
- **Production URL:** `https://krishi-vyapar.vercel.app/`
- **Framework Stack:** Django 5.2 + Django REST Framework 3.16 (`config/settings/base.py`, `config/settings/production.py`)
- **Database:** Supabase PostgreSQL schema `app` accessed strictly via raw parameterized SQL in `services/db.py` (`DATABASES = {}`; Django ORM and Django Admin are intentionally unused)
- **Authentication:** Supabase Auth in deployed environments (`AUTH_PROVIDER=supabase`); `LocalDevAuthProvider` (`devauth` schema) strictly restricted to local development/testing
- **Hosting:** Vercel Python serverless WSGI (`api/index.py` -> `config.wsgi.application`, routed via `vercel.json`) with WhiteNoise (`CompressedStaticFilesStorage` in production)
- **Local Tooling:** Windows PowerShell with `.venv` Python 3.10 virtual environment, `pytest`, `ruff`, and `pgserver` for isolated test runs

### 1.2 Git Status & Migration Sequence
- **Branch / HEAD:** `master` at `f861870` (`Add regression tests for login failure clearing and web lockout`) with uncommitted Phase 2 P0 fixes (`P0.1`–`P0.5`) and signup diagnostics in the local working tree.
- **SQL Migration Sequence (`supabase/migrations/`):**
  1. `0001_init.sql` — Creates 38 domain tables in schema `app` (`users`, `login_attempts`, `farmer_profiles`, `buyer_profiles`, `transporter_profiles`, `farms`, `farmer_groups`, `group_authorisations`, `facilitator_actions`, `verification_cases`, `crops`, `varieties`, `units`, `quality_grades`, `markets`, `listings`, `listing_versions`, `listing_reports`, `price_sources`, `market_prices`, `price_import_logs`, `offers`, `offer_versions`, `orders`, `order_events`, `weighments`, `transport_jobs`, `payment_records`, `notifications`, `push_subscriptions`, `notification_failures`, `support_tickets`, `ticket_replies`, `disputes`, `dispute_notes`, `data_requests`, `consents`, `audit_events`), enables Row Level Security (RLS), and revokes client privileges from `anon`/`authenticated`.
  2. `0002_revoked_sessions.sql` — Additive migration creating `app.revoked_sessions`, `revoked_sessions_expires_idx`, enabling RLS, and revoking `anon`/`authenticated` privileges.
  3. `supabase/dev/local_auth.sql` — Local dev/test only (`devauth` schema); refused by `db_migrate --dev-auth` unless `AUTH_PROVIDER=local`.

### 1.3 Baseline & Final Verification Status
- At P0.5 baseline: `32` tests passed.
- Following P1–P3 completion (`docs/final-production-readiness-report.md`): `53` tests passed.
- Following final pre-production blocker & independent review remediation (**B-1, B-2, H-1, M-1..M-5, L-1, L-2, M-R1, M-R2, L-R1..L-R4** — documented in `docs/final-blocker-remediation-report.md`):
  - **Test suite (`.\.venv\Scripts\pytest -v`):** **67 passed** across 10 test modules (`test_atomicity.py`: 4, `test_auth_security.py`: 17, `test_blocker_remediation.py`: 14, `test_marketplace_e2e.py`: 5, `test_p1_hardening.py`: 7, `test_p2_admin_consoles.py`: 4, `test_p2_staff_and_fpo.py`: 4, `test_p3_workflows.py`: 4, `test_rbac_matrix.py`: 2, `test_unit.py`: 6).
  - **Linter (`.\.venv\Scripts\ruff check .`):** All checks passed.
  - **Django check (`.\.venv\Scripts\python manage.py check`):** System check identified no issues (0 silenced).
  - **Diff check (`git diff --check`):** Clean.

### 1.4 Roles & Permission Matrix (`apps/accounts/roles.py`)
- **Public self-registration roles (`SELF_REGISTER_ROLES`):** `farmer`, `buyer`, `transporter`, `fpo_operator`.
- **Staff roles (`STAFF_ROLES`):** `support_agent`, `verification_staff`, `listing_moderator`, `price_manager`, `dispute_officer`, `finance_staff`, `admin`, `facilitator` (note: `facilitator` holds only `facilitate` and is separate from operational portal staff).
- **24 permissions (`PERMISSIONS`):**
  - `verification.review` (`verification_staff`, `admin`)
  - `listing.moderate` (`listing_moderator`, `admin`)
  - `price.manage` (`price_manager`, `admin`)
  - `reference.manage` (`price_manager`, `listing_moderator`, `admin`)
  - `dispute.manage` (`dispute_officer`, `admin`)
  - `support.manage` (`support_agent`, `admin`)
  - `payment.verify` (`finance_staff`, `admin`)
  - `audit.view` (`admin`)
  - `users.view` (`support_agent`, `admin`)
  - `profiles.view` (`support_agent`, `verification_staff`, `dispute_officer`, `admin`)
  - `profiles.correct` (`support_agent`, `admin`)
  - `consents.view` (`support_agent`, `dispute_officer`, `admin`)
  - `roles.manage` (`admin`)
  - `reports.export` (`admin`, `finance_staff`)
  - `orders.view_all` (`support_agent`, `dispute_officer`, `finance_staff`, `admin`) — read-only visibility across orders
  - `orders.manage` (`admin`) — operational order status/weighment mutation by non-party admins (`support_agent`, `dispute_officer`, and `finance_staff` are explicitly excluded from direct order status/weighment mutations)
  - `offers.view_all` (`support_agent`, `dispute_officer`, `admin`)
  - `notifications.failures` (`support_agent`, `admin`)
  - `account.recover` (`support_agent`, `admin`)
  - `data_requests.manage` (`support_agent`, `admin`)
  - `transport.view` (`support_agent`, `dispute_officer`, `admin`)
  - `transport.assign` (`support_agent`, `admin`)
  - `system.health` (`admin`)
  - `facilitate` (`facilitator`)

### 1.5 Completed P1–P3 Hardening & Blocker Remediation Summary
- **P1–P3 Implementation:** Completed locally and detailed in `docs/p1-security-hardening-report.md`, `docs/p2-staff-admin-completion-report.md`, `docs/language-legal-review.md`, and `docs/final-production-readiness-report.md`.
- **Final Pre-Production Blocker Remediation:** Resolved `B-1` (`orders.manage` separation from `orders.view_all`), `B-2` (complete Supabase fragment-based `/auth/reset-password/` & `/api/v1/auth/reset-password/` recovery flow), `H-1` (`.vercelignore` excludes `staticfiles/` + `collectstatic` parity verification), `M-1` (`db.transaction()` operational/interface outage handling), `M-2`/`L-2` (strict `DJANGO_SECRET_KEY >= 32`, explicit `DJANGO_ALLOWED_HOSTS`, valid `https://` `DJANGO_CSRF_TRUSTED_ORIGINS`), `M-3` (`app.schema_migrations` RLS + `REVOKE ALL`), `M-4` (`parse_uuid` validation before SQL across POST/JSON/query UUID inputs), and `L-1` (JWKS outage -> HTTP 503 `AuthUnavailable`). See `docs/final-blocker-remediation-report.md`.

---

## Part 2 — Consolidated P0 Security Review

### 2.1 P0 Security Review Matrix

| Task | Files Reviewed | Verified Security Properties | Defects / Nuances Discovered | Test Coverage |
|---|---|---|---|---|
| **P0.1** Supabase JWT Session Revocation | `supabase/migrations/0002_revoked_sessions.sql`, `services/auth.py`, `apps/accounts/middleware.py`, `apps/api/authentication.py`, `tests/conftest.py`, `tests/test_auth_security.py` | - `app.revoked_sessions` stores only `session_id` (`CHECK char_length BETWEEN 1 AND 128`), `expires_at`, `revoked_at` with `revoked_sessions_expires_idx` index.<br>- RLS enabled; zero `anon`/`authenticated` policies; `REVOKE ALL` on `anon`/`authenticated`.<br>- `SupabaseAuthProvider.verify()` validates JWT signature/audience/expiry, then runs fail-closed `is_session_revoked(sid)`.<br>- `sign_out()` calls Supabase `logout?scope=local` and upserts `(sid, GREATEST(expires_at))` in a transaction, pruning only `expires_at <= now()` and skipping already-expired tokens.<br>- `LocalDevAuthProvider` unaffected. | **Middleware ordering defect [Resolved in P1.7]:** In the P0.5 baseline, `SupabaseSessionMiddleware` ran before `ServiceUnavailableMiddleware` and could surface `DatabaseUnavailable` as HTTP 500; P1.7 caught `(DatabaseUnavailable, AuthUnavailable)` inside `SupabaseSessionMiddleware` to return HTTP 503.<br>- **Limitation:** Access tokens lacking a `session_id` claim skip revocation lookup (Supabase user session JWTs include `session_id`).<br>- **Performance note:** Every `revoke_session()` call runs `DELETE ... WHERE expires_at <= now()`; at high logout volume this is bounded by `revoked_sessions_expires_idx`. | `test_supabase_session_revocation_and_fail_closed`, `test_supabase_api_logout_invalidates_bearer_token` (covers revocation, multi-session isolation, expired tokens, missing `session_id`, pruning, DB outage fail-closed). |
| **P0.2** Client IP Spoofing | `services/client_ip.py`, `config/settings/base.py`, `config/settings/production.py`, `apps/accounts/views.py`, `apps/api/views.py`, `apps/accounts/services.py` | - `HTTP_X_FORWARDED_FOR` is never read.<br>- Dev/test `TRUSTED_CLIENT_IP_HEADERS = ()`; production sets `("HTTP_X_VERCEL_FORWARDED_FOR", "HTTP_X_REAL_IP")`.<br>- `services/client_ip.py` takes only the rightmost entry, validates IPv4/IPv6 via `ipaddress.ip_address()`, converts IPv4-mapped IPv6 to canonical IPv4, falls back cleanly to `REMOTE_ADDR` -> `0.0.0.0`.<br>- All web/API login and auto-login paths pass `get_client_ip(request)`. | - **Limitation (proxy architecture):** If an additional reverse proxy/CDN (e.g., Cloudflare) is placed in front of Vercel, `x-vercel-forwarded-for` will contain the upstream proxy IP rather than the end-user IP unless origin authentication and header extraction are updated accordingly.<br>- **Adjacent throttling defect [Resolved in P1.6]:** Dual-row `app.login_attempts` over-counting and unbounded row retention were fixed in P1.6 via `max(id_failures, ip_failures)` and `prune_login_attempts()`. | Covered in `tests/test_auth_security.py` (IP spoofing ignored in login throttling, IPv4/IPv6/fallback normalization). |
| **P0.3** Staff User Directory Security | `apps/accounts/roles.py`, `apps/accounts/services.py`, `apps/staff/views.py`, `templates/staff/dashboard.html`, `templates/staff/users.html` | - Dedicated `users.view` permission (`{support_agent, admin}`).<br>- Both `@perm_required("users.view")` on `staff_users` and `roles.has_perm(staff, "users.view")` inside `accounts.search_users()`.<br>- `verification_staff` receives HTTP 403 and does not see `/staff/users/` in `dashboard.html`.<br>- `mask_email()` masks all rendered emails.<br>- Email `ILIKE` filtering is restricted to `roles.manage` (`admin`) so `support_agent` cannot enumerate accounts via email guesses.<br>- Role change, account status, recovery, and data requests check independent permissions (`roles.manage`, `account.recover`, `data_requests.manage`) and record audit events. | None remaining inside P0.3 scope. Note: `staff_users` intentionally retains search + role/status actions while profile browsing/pagination lives in `/staff/profiles/` (added in P2.4). | Covered in `tests/test_auth_security.py` (permission enforcement, email masking, email enumeration block for support agents, admin actions & audit logs). |
| **P0.4** Atomic Database Writes | `apps/accounts/services.py`, `apps/profiles/services.py`, `apps/support/services.py`, `apps/orders/services.py`, `apps/listings/services.py`, `apps/market_prices/services.py`, `apps/catalog/services.py` | - All multi-step writes + `audit.record()` are wrapped in `with db.transaction():` (`psycopg` savepoints on nested calls).<br>- `accounts.register()` handles `db.UniqueViolation` -> `Conflict` (HTTP 409) with generic non-leaking errors.<br>- External Supabase Auth calls (`sign_up`) execute before the DB transaction so network waits never hold DB locks open. | - **Limitation 1 (Orphaned Auth user):** If `SupabaseAuthProvider.sign_up` succeeds and the subsequent PostgreSQL `INSERT INTO app.users` fails (e.g., DB outage or username race), an orphaned account remains in Supabase Auth without an `app.users` profile. Re-registration hits `EmailTaken` unless cleaned up manually.<br>- **Limitation 2 (Duplicate verification cases):** Concurrent first-time `save_buyer_profile()` calls can each insert a `pending` row into `app.verification_cases` because no partial unique index constrains open pending cases per `subject_uid`. (Safe operationally; queue shows latest/pending cases — candidate for future cleanup). | Covered in `tests/test_atomicity.py` (4 tests covering rollback, concurrent duplicate registration -> 409, order/dispute atomicity). |
| **P0.5** FPO Order Scope & Deduplication | `apps/orders/services.py`, `apps/orders/views.py`, `apps/profiles/views.py`, `apps/api/views.py`, `apps/profiles/services.py`, `apps/support/services.py` | - `orders.list_for_user` uses `WHERE EXISTS (...)` checking `a.farmer_uid = o.farmer_uid AND g.operator_uid = %s AND a.scope = 'respond_offers' AND a.status = 'active'`.<br>- `manage_listings`, `pending`, `revoked`, and other-operator groups grant zero order access.<br>- Multiple active groups for the same farmer produce 1 row per order with intact pagination.<br>- Detail/action endpoints enforce `_is_party()` -> `operator_can_act(..., "respond_offers")`. | **All three functional follow-up issues [Resolved in P2.8 / P3.1]:**<br>1. Fixed FPO `_party_side` identity in `orders.py` (`farmer` ack + notifications + `on_behalf_of` attribution).<br>2. Deduplicated `profiles.authorised_farmers` with `SELECT DISTINCT`.<br>3. Wired `offers.list_for_fpo` (`respond_offers` scope) into `OffersAPIView` and `farmer_offers`. | `test_fpo_order_scope_isolation_and_no_duplicate_rows` (verified web, API, and service layer across all scopes/statuses/multi-group cases). |

---

## Part 3 — Production Migration & Deployment Plan

### 3.1 Migration Review: `supabase/migrations/0002_revoked_sessions.sql` & `db_migrate`

#### Inspection of `0002_revoked_sessions.sql`
- **Syntax & Compatibility:** Uses `SET search_path TO app, public;` and explicit schema-qualified `app.revoked_sessions`. Fully compatible with `0001_init.sql`.
- **Schema & Constraints:**
  - `session_id text PRIMARY KEY CHECK (char_length(session_id) BETWEEN 1 AND 128)`
  - `expires_at timestamptz NOT NULL`
  - `revoked_at timestamptz NOT NULL DEFAULT now()`
  - Index `revoked_sessions_expires_idx ON app.revoked_sessions (expires_at)` for fast expired-row pruning.
- **Security (RLS & Grants):**
  - `ALTER TABLE app.revoked_sessions ENABLE ROW LEVEL SECURITY;` with zero policies for `anon` or `authenticated`.
  - Conditional `DO $$` block executes `REVOKE ALL ON TABLE app.revoked_sessions FROM anon` and `authenticated` when those roles exist.
- **Idempotency:** Uses `CREATE TABLE IF NOT EXISTS`, `CREATE INDEX IF NOT EXISTS`, and existence-checked `DO $$` blocks, so re-running the DDL is safe.

#### Inspection of `apps/core/management/commands/db_migrate.py`
- **Discovery:** Scans `sorted((Path(settings.BASE_DIR) / "supabase" / "migrations").glob("*.sql"))` in lexical order (`0001_init.sql`, `0002_revoked_sessions.sql`, ...).
- **Tracking:** Ensures schema `app` and table `app.schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())` exist, enables Row Level Security (`ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY`), revokes `anon`/`authenticated` privileges on `app.schema_migrations` idempotently, and skips filenames already recorded in `app.schema_migrations`.
- **Transaction Behavior:** Wraps all unapplied migrations in a single `with db.transaction():` block. If any SQL statement fails, PostgreSQL rolls back the entire unapplied batch and raises the underlying `psycopg` error.
- **Operational Risk Warning:** `db_migrate` reads `DATABASE_URL` directly (via `.env` or environment variables) with **no confirmation prompt or host allowlist check**. Operators **must** verify `DATABASE_URL` points to the intended Supabase host/project before invoking it, and **never** pass `--dev-auth` outside `AUTH_PROVIDER=local` (`db_migrate.py` rejects `--dev-auth` when `AUTH_PROVIDER != "local"`).

---

### 3.2 Production Environment & Readiness Checklist

Inspect and confirm these Vercel Production environment variables before rollout (use Vercel Project Settings; **never** commit values to Git):

| Variable | Required? | Purpose / Verified Code Expectation |
|---|---|---|
| `DJANGO_SETTINGS_MODULE` | **Yes** | Set to `config.settings.production` (`api/index.py` also defaults to this). |
| `DJANGO_SECRET_KEY` | **Yes** | Random secret key **at least 32 characters** long; startup raises `ImproperlyConfigured` if missing or shorter than 32 chars. |
| `AUTH_PROVIDER` | **Yes** | Must be `supabase` (`production.py` raises `ImproperlyConfigured` otherwise). |
| `DATABASE_URL` | **Yes** | Server-only Supabase PostgreSQL URI with `sslmode=require` (read into `APP_DATABASE_URL`). |
| `SUPABASE_URL` | **Yes** | HTTPS Supabase project root URL (`https://<project-ref>.supabase.co`). |
| `SUPABASE_ANON_KEY` | **Yes** | Supabase project anon/publishable key. |
| `DJANGO_ALLOWED_HOSTS` | **Yes** | Exact production domain(s) (e.g., `krishi-vyapar.vercel.app`), comma-separated. Both `*` and leading-dot wildcards (`.vercel.app`) are rejected at startup. |
| `DJANGO_CSRF_TRUSTED_ORIGINS` | **Yes** | Required valid `https://` origin(s) with **no trailing slash** (e.g., `https://krishi-vyapar.vercel.app`), comma-separated; startup validates `https` scheme and rejects empty/trailing-slash/wildcard/path/query entries. |
| `APP_BASE_URL` | **Recommended** | Public HTTPS base URL (`https://krishi-vyapar.vercel.app`). Required for Supabase recovery email links (`redirect_to` -> `https://<host>/auth/reset-password/`). Also add that exact URL to **Supabase Auth -> Redirect URLs**. |
| `SUPABASE_JWT_SECRET` | **Recommended / Conditional** | Required for HS256 token verification (`_decode_jwt`); ES256/RS256 projects verify via JWKS (`/.well-known/jwks.json`). Also required if revoking HS256 tokens cleanly on logout when JWKS does not list HS256 keys. |
| `SUPABASE_JWT_AUDIENCE` | Optional (default `authenticated`) | JWT `aud` claim expected by PyJWT verification. |
| `SUPABASE_SERVICE_ROLE_KEY` | Optional (server-only) | Needed only if staff-assisted direct password reset (`admin_set_password`) is active (never used by self-service password recovery). |
| `DB_CONNECT_TIMEOUT` | Optional (default `10`) | PostgreSQL connection timeout in seconds (`services/db.py`). |
| `DB_CONNECTION_OPTIONS` | Optional (default `-c search_path=app,public`) | PostgreSQL startup options passed to `psycopg.connect()`. |
| `WEBPUSH_VAPID_PUBLIC_KEY` | Optional | Only if Web Push is enabled. |
| `WEBPUSH_VAPID_PRIVATE_KEY` | Optional | Only if Web Push is enabled. |
| `WEBPUSH_CONTACT` | Optional | VAPID `mailto:` contact when Web Push is enabled. |
| `WEBPUSH_ALLOWED_HOST_SUFFIXES` | Optional | Comma-separated allowlist of permitted Web Push endpoint hostname suffixes (e.g., `fcm.googleapis.com,push.services.mozilla.com`). |

> **Static Assets Note:** `.vercelignore` excludes `staticfiles/` so stale locally collected static files are never uploaded. Vercel builds either run `collectstatic --noinput` cleanly or WhiteNoise (`WHITENOISE_USE_FINDERS = True`, `CompressedStaticFilesStorage`) serves directly from `static/`.
> **Hosting Eligibility Note (`docs/vercel-deployment.md`):** Vercel Hobby is restricted to non-commercial personal/academic/demonstration use; commercial marketplace operation requires Vercel Pro or an eligible alternative Django/PostgreSQL host.

---

### 3.3 Exact Deployment Sequence (Migration Before Code Deploy)

Because `SupabaseAuthProvider.verify()` queries `app.revoked_sessions` on every authenticated API/web request and **fails closed** with `DatabaseUnavailable` if the table does not exist, **`0002_revoked_sessions.sql` MUST be applied to Supabase PostgreSQL before deploying the new application code**.

1. **Verify Recoverable Backup (Supabase Dashboard):**
   - Confirm recent automated daily backup or Point-in-Time Recovery (PITR) snapshot is healthy in Supabase Project -> Database -> Backups.
2. **Confirm Target Project & Database:**
   - Verify Supabase project reference matches `SUPABASE_URL` and the Production Vercel environment variables.
3. **Verify Baseline Migration State (Read-Only SQL in Supabase SQL Editor):**
   ```sql
   SELECT version, applied_at
   FROM app.schema_migrations
   ORDER BY applied_at;
   ```
   Confirm `0001_init.sql` is listed and `app.revoked_sessions` does not yet conflict.
4. **Review `supabase/migrations/0002_revoked_sessions.sql`:**
   - Confirm exact file contents match Section 3.1.
5. **Apply Additive Migration `0002` (Manual Operator Step):**
   - **Option A (Preferred CLI, using isolated shell with Production `DATABASE_URL`):**
     ```powershell
     .\.venv\Scripts\python manage.py check --settings=config.settings.production
     .\.venv\Scripts\python manage.py db_migrate
     ```
   - **Option B (Supabase SQL Editor):** Execute the contents of `supabase/migrations/0002_revoked_sessions.sql` verbatim, ensure `app.schema_migrations` has RLS enabled and client grants revoked, then record the version in `app.schema_migrations`:
     ```sql
     CREATE TABLE IF NOT EXISTS app.schema_migrations (
         version text PRIMARY KEY,
         applied_at timestamptz NOT NULL DEFAULT now()
     );
     ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY;
     REVOKE ALL ON TABLE app.schema_migrations FROM anon;
     REVOKE ALL ON TABLE app.schema_migrations FROM authenticated;

     INSERT INTO app.schema_migrations (version)
     VALUES ('0002_revoked_sessions.sql')
     ON CONFLICT (version) DO NOTHING;
     ```
6. **Verify Table, Index, RLS, Policies, and Client Grants (Read-Only SQL):**
   ```sql
   -- 1. Confirm table & RLS enabled
   SELECT c.relname, c.relrowsecurity
   FROM pg_class c
   JOIN pg_namespace n ON n.oid = c.relnamespace
   WHERE n.nspname = 'app' AND c.relname = 'revoked_sessions';

   -- 2. Confirm index
   SELECT indexname FROM pg_indexes
   WHERE schemaname = 'app' AND tablename = 'revoked_sessions';

   -- 3. Confirm zero policies for anon/authenticated
   SELECT policyname, roles FROM pg_policies
   WHERE schemaname = 'app' AND tablename = 'revoked_sessions';

   -- 4. Confirm client privileges revoked
   SELECT grantee, privilege_type
   FROM information_schema.role_table_grants
   WHERE table_schema = 'app' AND table_name = 'revoked_sessions'
     AND grantee IN ('anon', 'authenticated');

   -- 5. Confirm migration recorded
   SELECT * FROM app.schema_migrations WHERE version = '0002_revoked_sessions.sql';
   ```
7. **Deploy Application Code to Vercel Preview First, Then Production:**
   - Ensure Supabase Auth **Redirect URLs** includes `https://krishi-vyapar.vercel.app/auth/reset-password/`.
   - Deploy to Vercel Preview, confirm `/static/css/app.css` and `/static/js/app.js` serve cleanly via WhiteNoise, confirm `/api/v1/health/`, and run all smoke checks before promoting to Production.
8. **Post-Deploy Smoke Tests (Production / Preview):**
   - `GET /api/v1/health/` -> HTTP 200 `{"status": "ok", "database": "ok"}`.
   - `GET /static/js/app.js` -> HTTP 200 containing `[data-confirm]` and `ftm-reset-password-form` (no stale cached bundle).
   - Login via web (`/auth/login/`) and API (`POST /api/v1/auth/login/`), verify `GET /api/v1/auth/me/` -> HTTP 200.
   - Call `POST /api/v1/auth/logout/`, then immediately call `GET /api/v1/auth/me/` with the logged-out Bearer token -> **must return HTTP 401**.
   - Password recovery end-to-end: request reset at `/auth/recover/` -> follow emailed link to `/auth/reset-password/#access_token=...&type=recovery` -> verify URL hash is cleared immediately and password update redirects to `/auth/login/` (and replay of the recovery token returns 401).
   - Verify unprivileged/verifier staff access to `/staff/users/` -> **HTTP 403**; verify read-only staff (`support_agent`/`finance_staff`/`dispute_officer`) `POST /api/v1/orders/<id>/transition/` -> **HTTP 403**.
   - Verify malformed UUID payload (e.g. `POST /api/v1/offers/` with `{"listing_id": "not-a-uuid"}`) -> **HTTP 400** (not 500).
   - Verify `/staff/system/` (as `admin`) reports `rls_disabled_tables: []` (including `schema_migrations`).
   - Verify existing farmer/buyer listing, offer, and order flows still operate normally.
9. **Verify Local Development Separately:**
   - Confirm local `.venv` with `AUTH_PROVIDER=local` runs `python manage.py check` and `pytest -v` cleanly without touching Production.
10. **Monitor Post-Release Logs:**
    - Watch Vercel Function Logs and Supabase Postgres Logs for HTTP 500/503 spikes, `session revocation lookup failed`, `DatabaseUnavailable`, or unexpected auth 401/403 spikes.

---

### 3.4 Rollback & Incident Recovery Plan

- **Application Rollback:**
  - In Vercel Dashboard -> Deployments -> select the last known-good Production deployment -> **Promote to Production** (instant edge cutover).
- **Schema Rollback Policy (Do NOT Drop `app.revoked_sessions`):**
  - `0002_revoked_sessions.sql` is strictly additive (`CREATE TABLE IF NOT EXISTS`). Existing older code never queries `app.revoked_sessions`.
  - **Do NOT drop `app.revoked_sessions` during an application rollback:** dropping the table while any serverless instance still serves the new code will immediately fail closed and break authentication for active sessions.
- **Failure Scenarios & Mitigations:**
  1. **Migration succeeds, Vercel deploy fails:** No user impact; existing Production app ignores `app.revoked_sessions`. Diagnose build/deploy issue and re-deploy.
  2. **Code deployed before migration (or table missing):** Authenticated requests fail closed (`DatabaseUnavailable` -> 503 API / 503 web). Immediately apply `0002_revoked_sessions.sql` (Step 5) **or** roll back Vercel deployment immediately if DB change cannot run right away.
  3. **Revocation lookup fails due to DB outage / PgBouncer saturation:** Check Supabase DB connection health and pooler mode (`DB_PREPARE_THRESHOLD = None` for PgBouncer transaction pooler compatibility); restore DB connectivity rather than disabling fail-closed security.
  4. **Unexpected user lockouts:** Verify `SUPABASE_JWT_SECRET` / JWKS availability and inspect `app.login_attempts` (lockout window is 15 minutes).
