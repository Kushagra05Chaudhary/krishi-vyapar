# Krishi Vyapar — Final Pre-Deployment Release Inventory

> **Read-Only Inventory & Verification Boundary:** Prepared strictly via read-only repository and configuration inspection (`git`, `config/`, `apps/`, `services/`, `supabase/`, `templates/`, `static/`, `docs/`). **No** files were staged, committed, pushed, or deployed; **no** hosted Supabase SQL or Vercel configuration changes were made; and **no** credentials, tokens, keys, or database URIs are printed.

---

## Verification Confidence Classification Legend

Throughout this inventory, each statement is tagged with its verification basis:
- **[Verified from source code]** — Directly observed in repository files read during this inventory.
- **[Verified by local tests]** — Directly observed in local `pytest`, `ruff check .`, `manage.py check`, `collectstatic`, or local Django `Client` runs against embedded `pgserver` PostgreSQL and `LocalDevAuthProvider` / mocked Supabase HTTP/JWKS.
- **[Inferred from configuration]** — Derived from deployment/runtime configuration behavior (e.g., Vercel `@vercel/python` builder rules or Git-based deploy mechanics) without invoking hosted cloud builds.
- **[Not verified against live services]** — Requires live hosted Supabase PostgreSQL, Supabase Auth Cloud, Vercel Edge/Runtime, or real browser Push endpoints after rollout.

---

## 1. Current Repository State

- **Local Workspace Root:** `c:\Users\kushc\OneDrive\Desktop\Farmer to market` `[Verified from source code]`
- **Branch & Tracking State:** `master...origin/master [ahead 1]` `[Verified from source code]`
- **HEAD Commit:** `f861870 Add regression tests for login failure clearing and web lockout` (`HEAD` is 1 commit ahead of `origin/master`; working tree also holds all P0–P3 and blocker/review remediation changes uncommitted). `[Verified from source code]`
- **Latest Local Verification State:**
  - Focused remediation suite (`.\.venv\Scripts\pytest -v tests/test_blocker_remediation.py`): **14 passed** (`56.31s`, `exit 0`). `[Verified by local tests]`
  - Complete test suite (`.\.venv\Scripts\pytest -v`): **67 passed** across 10 modules (`157.10s`, `exit 0`). `[Verified by local tests]`
  - Linter (`.\.venv\Scripts\ruff check .`): **All checks passed!** (`exit 0`). `[Verified by local tests]`
  - Django system check (`.\.venv\Scripts\python manage.py check`): **System check identified no issues (0 silenced).** (`exit 0`). `[Verified by local tests]`
  - `git diff --check`: **clean** (`exit 0`, CRLF/LF working-copy line-ending warnings only). `[Verified from source code]`
- **Working Tree Summary (`git status --short`):** `52` modified tracked files, `31` untracked new files, `0` deleted files (`git diff --name-only --diff-filter=D` returned empty). `[Verified from source code]`

---

## 2. Git Release Inventory

### 2.1 Modified Tracked Files (52)

- **Config & Environment:** `.env.example`, `.vercelignore`, `config/settings/base.py`, `config/settings/production.py`, `config/urls.py`
- **Services:** `services/auth.py`, `services/db.py`, `services/ids.py`
- **Apps (`apps/`):**
  - `apps/accounts/middleware.py`, `apps/accounts/roles.py`, `apps/accounts/services.py`, `apps/accounts/views.py`
  - `apps/api/urls.py`, `apps/api/views.py`
  - `apps/audit/services.py`
  - `apps/catalog/services.py`
  - `apps/core/context_processors.py`, `apps/core/management/commands/backup_restore.py`, `apps/core/management/commands/db_migrate.py`, `apps/core/management/commands/provision_admin.py`, `apps/core/middleware.py`, `apps/core/views.py`
  - `apps/listings/services.py`
  - `apps/market_prices/services.py`
  - `apps/notifications/services.py`, `apps/notifications/views.py`
  - `apps/offers/services.py`, `apps/offers/views.py`
  - `apps/orders/services.py`, `apps/orders/views.py`
  - `apps/profiles/services.py`, `apps/profiles/views.py`
  - `apps/staff/services.py`, `apps/staff/views.py`
  - `apps/support/services.py`
- **Static & Templates:** `static/js/app.js`, `templates/auth/login.html`, `templates/buyer/offer_detail.html`, `templates/farmer/listing_detail.html`, `templates/farmer/offer_detail.html`, `templates/orders/detail.html`, `templates/pages/privacy.html`, `templates/staff/audit.html`, `templates/staff/dashboard.html`, `templates/staff/users.html`, `templates/staff/verifications.html`, `templates/transporter/dashboard.html`, `templates/transporter/profile.html`
- **Documentation & Tests:** `docs/roles-permissions.md`, `docs/vercel-deployment.md`, `tests/conftest.py`, `tests/test_auth_security.py`

### 2.2 Untracked New Files (31 + this inventory = 32)

All untracked files below exist only in the local working tree and **must be committed and pushed to Git** before a Git-integrated Vercel deployment can include them (`[Verified from source code]`):
- **SQL Migrations:** `supabase/migrations/0002_revoked_sessions.sql`
- **Shared Security Helpers:** `services/client_ip.py`, `services/csv_safe.py`, `services/pagination.py`, `services/webpush_safe.py`
- **Templates:** `templates/auth/recover.html`, `templates/auth/reset_password.html`, `templates/staff/consents.html`, `templates/staff/offer_detail.html`, `templates/staff/offers.html`, `templates/staff/order_detail.html`, `templates/staff/orders.html`, `templates/staff/profile_detail.html`, `templates/staff/profiles.html`, `templates/staff/system.html`, `templates/staff/transport.html`, `templates/staff/verification_detail.html`
- **Test Suites:** `tests/test_atomicity.py`, `tests/test_blocker_remediation.py`, `tests/test_p1_hardening.py`, `tests/test_p2_admin_consoles.py`, `tests/test_p2_staff_and_fpo.py`, `tests/test_p3_workflows.py`, `tests/test_rbac_matrix.py`
- **Reports & Docs:** `docs/final-blocker-remediation-report.md`, `docs/final-independent-predeployment-review.md`, `docs/final-production-readiness-report.md`, `docs/final-release-inventory.md`, `docs/language-legal-review.md`, `docs/p1-security-hardening-report.md`, `docs/p2-staff-admin-completion-report.md`, `docs/production-rollout-plan.md`

### 2.3 Deleted Tracked Files

- **None** (`0` files deleted in working tree). `[Verified from source code]`

### 2.4 Ignored Files & Release Exclusion Audit (`git status --ignored --short`)

Observed ignored entries:
- Secrets & local env files: `.env`, `.env.local` (never committed). `[Verified from source code]`
- Local databases, virtualenvs, and caches: `.pgdata/`, `.venv/`, `.pytest_cache/`, `.ruff_cache/`, `.vercel/`, `VERCEL.TXT`, all `**/__pycache__/` directories. `[Verified from source code]`
- Collected static directory: `staticfiles/`. `[Verified from source code]`

Assessment of `.gitignore` and `.vercelignore`:
- **`.gitignore`:** Excludes `.venv/`, `.pgdata/`, `__pycache__/`, `*.pyc`, `*.pyo`, `.env`, `staticfiles/`, `.pytest_cache/`, `.ruff_cache/`, `*.egg-info/`, `.coverage`, `htmlcov/`, `backup_*.json`, `VERCEL.TXT`, `.vercel/`, `.vercel`, and `.env*`. Compiled translation binaries (`locale/{en,hi,pa}/LC_MESSAGES/django.mo`) and canonical static files (`static/css/app.css`, `static/js/app.js`, `static/js/sw.js`) are **tracked** in Git. `[Verified from source code]`
- **`.vercelignore`:** Excludes `.env`, `.env.*` (with `!.env.example`), `.venv/`, `.pgdata/`, `staticfiles/`, `VERCEL.TXT`, `.pytest_cache/`, `.ruff_cache/`, `__pycache__/`, `*.pyc`, `htmlcov/`, `.coverage`, and `backup_*.json`. `staticfiles/` **is confirmed excluded** from Vercel upload (`test_h1_static_files_vercelignore_and_whitenoise`). `[Verified from source code]`
- **Git-Based Release Omission Risk:** Because `HEAD` (`f861870`) predates P0–P3 and remediation, **deploying before committing all `52` modified files and `32` untracked files** (especially `0002_revoked_sessions.sql`, `services/*.py`, and `templates/**/*.html`) would omit critical code and templates from a Git-triggered Vercel release. Also note `git status -sb` shows `master` is `ahead 1` of `origin/master`. `[Verified from source code]`

---

## 3. Database Migration Inventory

### 3.1 Migration Runner & Connection Architecture

- **Note on File Path:** `services/db_migrate.py` does **not** exist in this repository; migration execution is implemented in `apps/core/management/commands/db_migrate.py` backed by `services/db.py`. `[Verified from source code]`
- **Connection Behavior (`services/db.py`):** Opens `psycopg` connections lazily per thread with `autocommit=True`, `row_factory=dict_row`, `connect_timeout=DB_CONNECT_TIMEOUT` (default `10`), `prepare_threshold=None` (for PgBouncer transaction pooler compatibility), and `options=DB_CONNECTION_OPTIONS` (default `-c search_path=app,public`). `db.transaction()` wraps `conn.transaction()` (savepoints when nested) and maps `(psycopg.OperationalError, psycopg.InterfaceError)` to `DatabaseUnavailable` without automatic retries. `[Verified from source code]`
- **Tracking & RLS Behavior (`apps/core/management/commands/db_migrate.py:23-50`):**
  1. Executes inside a single `with db.transaction():` block.
  2. Runs `CREATE SCHEMA IF NOT EXISTS app` and `CREATE TABLE IF NOT EXISTS app.schema_migrations (version text PRIMARY KEY, applied_at timestamptz NOT NULL DEFAULT now())`.
  3. Idempotently runs `ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY` and a conditional `DO $$` block revoking `ALL ON TABLE app.schema_migrations` from `anon` and `authenticated`.
  4. Queries `SELECT version FROM app.schema_migrations` and executes all unapplied `supabase/migrations/*.sql` files in sorted filename order.
  5. Refuses `--dev-auth` unless `AUTH_PROVIDER == "local"`. `[Verified from source code]`

### 3.2 SQL Migrations in Execution Order

| Order | File | Scope & Changes | Additive / Reversible? | Production Status Basis |
|---|---|---|---|---|
| **1** | `supabase/migrations/0001_init.sql` | Creates schema `app`, `app.forbid_mutation()`, 38 domain tables (`users`, `login_attempts`, `farmer_profiles`, `buyer_profiles`, `transporter_profiles`, `farms`, `farmer_groups`, `group_authorisations`, `facilitator_actions`, `verification_cases`, `crops`, `varieties`, `units`, `quality_grades`, `markets`, `listings`, `listing_versions`, `listing_reports`, `price_sources`, `market_prices`, `price_import_logs`, `offers`, `offer_versions`, `orders`, `order_events`, `weighments`, `transport_jobs`, `payment_records`, `notifications`, `push_subscriptions`, `notification_failures`, `support_tickets`, `ticket_replies`, `disputes`, `dispute_notes`, `data_requests`, `consents`, `audit_events`), triggers, indexes, enables RLS on all tables in `app`, and revokes schema/table grants from `anon`/`authenticated`. | Initial baseline DDL (not idempotent if tables exist; rollback requires schema drop/restore). | Expected **already applied** in Production (tracked in baseline repo before P0; live DB state `[Not verified against live services]`). |
| **2** | `supabase/migrations/0002_revoked_sessions.sql` | Sets `search_path TO app, public`; runs `CREATE TABLE IF NOT EXISTS app.revoked_sessions (session_id text PRIMARY KEY CHECK (char_length(session_id) BETWEEN 1 AND 128), expires_at timestamptz NOT NULL, revoked_at timestamptz NOT NULL DEFAULT now())`; creates index `revoked_sessions_expires_idx`; enables RLS (`ENABLE ROW LEVEL SECURITY`) with zero policies; revokes `ALL` on table from `anon` and `authenticated` when those roles exist. | Strictly **additive** and **idempotent** (`IF NOT EXISTS`, guarded `DO $$` revokes). Forward-only recommended; table drop would break deployed app. | Expected **PENDING in Production** (file is still untracked locally `??` and added during P0.1). `[Verified from source code]` / `[Not verified against live services]` |
| *(Dev-only, never Production)* | `supabase/dev/local_auth.sql` | Creates `devauth.credentials` and `devauth.sessions` for `LocalDevAuthProvider`. | Local dev/test only (`--dev-auth` raises `CommandError` when `AUTH_PROVIDER != "local"`). | **Never apply** to Supabase Production. `[Verified from source code]` |

- **Additional Schema Tracking Risk in Production:** If `0001_init.sql` was previously run manually in Supabase SQL Editor instead of via `manage.py db_migrate`, `app.schema_migrations` may not yet exist or may lack RLS / client revocations (`M-3`). Applying via `manage.py db_migrate` (or running the SQL in Section 3.4 below) ensures `app.schema_migrations` exists with RLS enabled and `anon`/`authenticated` grants revoked. `[Inferred from configuration]` / `[Not verified against live services]`

### 3.3 Required Database Permissions & Code/Migration Dependencies

- **Database Role Permissions (`DATABASE_URL`):** Must connect using a PostgreSQL role that owns or has `CREATE` / `USAGE` on schema `app`, `SELECT/INSERT/UPDATE/DELETE` on `app.*` tables, sequence `USAGE/UPDATE` (e.g., `postgres` or table-owner role on Supabase, **not** `anon` or `authenticated`). Running DDL (`0002_revoked_sessions.sql` / `db_migrate`) requires `CREATE` on schema `app` and ownership/DDL privileges on `app.schema_migrations` and `app.revoked_sessions`. `[Verified from source code]`
- **Strict Code-Migration Dependency (`0002_revoked_sessions.sql`):**
  - `SupabaseAuthProvider.verify()` (`services/auth.py:345-350`) calls fail-closed `is_session_revoked(sid)` (`SELECT 1 FROM app.revoked_sessions ...`) on **every authenticated request** (`SupabaseSessionMiddleware` & `SupabaseJWTAuthentication`).
  - If `0002_revoked_sessions.sql` is missing when the new code is deployed, authenticated requests fail closed with `DatabaseUnavailable` -> **HTTP 503**.
  - Older deployed code never queries `app.revoked_sessions`, so applying `0002_revoked_sessions.sql` **before** deploying the new Vercel code is safe and zero-downtime. `[Verified from source code]`

### 3.4 Operator Post-Migration Verification Queries (Read-Only)

```sql
-- 1. Confirm app.revoked_sessions and app.schema_migrations exist and have RLS enabled
SELECT c.relname AS table_name, c.relrowsecurity AS rls_enabled
FROM pg_class c
JOIN pg_namespace n ON n.oid = c.relnamespace
WHERE n.nspname = 'app'
  AND c.relname IN ('revoked_sessions', 'schema_migrations')
ORDER BY c.relname;

-- 2. Confirm index on app.revoked_sessions
SELECT indexname, indexdef
FROM pg_indexes
WHERE schemaname = 'app' AND tablename = 'revoked_sessions';

-- 3. Confirm zero policies exist on both tables (default deny for Supabase Data API)
SELECT tablename, policyname, roles
FROM pg_policies
WHERE schemaname = 'app'
  AND tablename IN ('revoked_sessions', 'schema_migrations');

-- 4. Confirm zero grants remain for anon and authenticated across schema app
SELECT table_name, grantee, privilege_type
FROM information_schema.role_table_grants
WHERE table_schema = 'app'
  AND grantee IN ('anon', 'authenticated')
ORDER BY table_name, grantee;

-- 5. Confirm migration history recorded
SELECT version, applied_at
FROM app.schema_migrations
ORDER BY applied_at;
```

---

## 4. Vercel Environment Variable Inventory

All environment-variable lookups in `config/settings/base.py`, `config/settings/development.py`, `config/settings/production.py`, `manage.py`, and `api/index.py` were inspected `[Verified from source code]`:

| Variable | Required? | Production purpose | Validation/default | Sensitive? |
|---|---|---|---|---|
| `DJANGO_SETTINGS_MODULE` | **Mandatory** | Selects production settings module (`config.settings.production`). | Defaults to `config.settings.production` in `api/index.py` and `config/wsgi.py` (and `config.settings.development` in `manage.py`); set explicitly to `config.settings.production` in Vercel. | No |
| `DJANGO_SECRET_KEY` *(mapped to `SECRET_KEY`)* | **Mandatory** | Signs Django session cookies (`signed_cookies`), CSRF tokens, and cryptographic tokens. | Default `""` in `base.py`; `production.py` enforces non-empty and `len(SECRET_KEY) >= 32` (`ImproperlyConfigured` otherwise). | **Yes** |
| `AUTH_PROVIDER` | **Mandatory** | Enforces Supabase Auth backend instead of dev-only local PBKDF2 tables. | Default `"supabase"` in `base.py` (`"local"` in `development.py`); `production.py` enforces `AUTH_PROVIDER == "supabase"` (`ImproperlyConfigured` otherwise). | No |
| `DATABASE_URL` *(mapped to `APP_DATABASE_URL`)* | **Mandatory** | Server-only Supabase PostgreSQL URI (`sslmode=require`) used by `services/db.py`. | Default `""`; `production.py` requires non-empty `APP_DATABASE_URL`; `db.py` raises `DatabaseUnavailable` if blank. | **Yes** |
| `SUPABASE_URL` | **Mandatory** | Base HTTPS root URL for Supabase Auth REST API & JWKS (`/.well-known/jwks.json`). | Default `""`; `production.py` requires non-empty value (`ImproperlyConfigured` otherwise). | No |
| `SUPABASE_ANON_KEY` | **Mandatory** | Supabase project anon/publishable key sent in `apikey` header to Auth API. | Default `""`; `production.py` requires non-empty value (`ImproperlyConfigured` otherwise). Public by Supabase design. | No *(public by design)* |
| `DJANGO_ALLOWED_HOSTS` *(mapped to `ALLOWED_HOSTS`)* | **Mandatory** | Prevents HTTP `Host` header poisoning. | `env_list` default `"localhost,127.0.0.1"` in `base.py`; `production.py` enforces non-empty explicit hostnames and rejects `*` or leading-dot wildcards (e.g. `.vercel.app`). Set to exact host(s), e.g. `krishi-vyapar.vercel.app`. | No |
| `DJANGO_CSRF_TRUSTED_ORIGINS` *(mapped to `CSRF_TRUSTED_ORIGINS`)* | **Mandatory** | Allows HTTPS cross-method CSRF `Origin` header validation for web forms & JSON POSTs. | `env_list` default `""` (`[]`); `production.py` requires non-empty list where each entry parses with `scheme == "https"`, valid `netloc`/`hostname`, **empty path (`""`, no trailing `/`)**, no `*`, no userinfo/params/query/fragment. | No |
| `APP_BASE_URL` | **Strongly Recommended** *(effectively required for email recovery UX)* | Used by `send_password_reset()` to construct `redirect_to=https://<host>/auth/reset-password/`. | Default `"http://127.0.0.1:8000"`; `send_password_reset()` only sets `redirect_to` when value starts with `https://`. Should be `https://krishi-vyapar.vercel.app` (no trailing `/`). | No |
| `SUPABASE_JWT_SECRET` | **Conditional / Recommended** | HS256 JWT signature verification key for Supabase projects signing with HS256; also needed on logout revocation of HS256 tokens. | Default `""`; required at runtime if Supabase issues `HS256` JWTs (not needed if project uses `ES256`/`RS256` JWKS). | **Yes** |
| `SUPABASE_JWT_AUDIENCE` | Optional | Expected JWT `aud` claim during token decode (`verify` / `_decode_jwt`). | Default `"authenticated"`. | No |
| `SUPABASE_SERVICE_ROLE_KEY` | Optional | Enables optional staff-assisted direct password reset (`admin_set_password`) via `/auth/v1/admin/users/{uid}`. **Never** used in self-service password recovery. | Default `""`; `staff_recovery_configured()` returns `False` if empty and `admin_set_password()` raises `AuthUnavailable`. Leave unset unless needed. | **Yes** |
| `DB_CONNECT_TIMEOUT` | Optional | PostgreSQL connection timeout (seconds) passed to `psycopg.connect()`. | `int(env(...))` default `"10"` (10 seconds). Must parse as integer. | No |
| `DB_CONNECTION_OPTIONS` | Optional | PostgreSQL connection startup parameters passed to `psycopg.connect(options=...)`. | Default `"-c search_path=app,public"`. | No |
| `WEBPUSH_VAPID_PUBLIC_KEY` | Optional | Public VAPID key advertised to browser push registration (`/notifications/`). | Default `""`; Web Push disabled unless both public and private keys are non-empty (`notifications.push_enabled()`). | No |
| `WEBPUSH_VAPID_PRIVATE_KEY` | Optional | Private VAPID key used to sign outgoing Web Push requests. | Default `""`; required only if Web Push is enabled. | **Yes** |
| `WEBPUSH_CONTACT` | Optional | `sub` (`mailto:` / `https:`) claim sent in VAPID headers. | Default `"mailto:admin@example.invalid"`. Set real operator contact if Web Push is enabled. | No |
| `WEBPUSH_ALLOWED_HOST_SUFFIXES` | Optional | Comma-separated suffix allowlist restricting permitted push endpoint hosts beyond SSRF IP/hostname checks. | `env_list` default `""` (`[]` = allow any public HTTPS non-blocked hostname resolving to public unicast IP on port 443). | No |
| `DJANGO_DEBUG` *(mapped to `DEBUG`)* | Optional *(ignored in prod)* | Controls Django debug mode in dev only. | `env_bool` default `False` in `base.py`; **hardcoded overridden to `DEBUG = False`** in `config/settings/production.py:7`. | No |
| `LOCAL_AUTH_JWT_SECRET` | **Do Not Set in Prod** | HS256 secret for dev/test `LocalDevAuthProvider` only. | Default `""` in `base.py`; unused when `AUTH_PROVIDER=supabase`. | Yes *(dev only)* |

> **Important Notes on Related Settings Names:**
> - Bare `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `CSRF_TRUSTED_ORIGINS` are **not** read directly from `os.environ`; `base.py` reads the `DJANGO_*` prefixed env vars (`DJANGO_SECRET_KEY`, `DJANGO_DEBUG`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`). `[Verified from source code]`
> - `WEBPUSH_VALIDATE_DNS` (`apps/notifications/services.py:157`) is **only** a Django settings attribute (`getattr(settings, "WEBPUSH_VALIDATE_DNS", True)`), **not** loaded from an OS environment variable; in Production it defaults to `True` (fail-closed DNS resolution). `[Verified from source code]`

---

## 5. Build and Deployment Inventory

- **Vercel Routing & Build Config (`vercel.json`, `api/index.py`):** `[Verified from source code]`
  - `vercel.json` defines `builds: [{"src": "api/index.py", "use": "@vercel/python"}]` and `routes: [{"src": "/(.*)", "dest": "api/index.py"}]`.
  - **Expected Install Command:** None custom in `vercel.json`; Vercel `@vercel/python` installs packages from `requirements.txt` (`Django>=5.2,<5.3`, `djangorestframework>=3.16,<3.17`, `psycopg[binary]>=3.2,<3.3`, `PyJWT[crypto]>=2.9,<3`, `requests>=2.32,<3`, `whitenoise>=6.7,<7`, `python-dotenv>=1.0,<2`). `[Inferred from configuration]` / `[Verified from source code]`
  - **Expected Build Command & Static Asset Collection:** No custom `buildCommand` or `package.json` exists. Because `.vercelignore` excludes `staticfiles/` and `config/settings/production.py` enables `WHITENOISE_USE_FINDERS = True` (`STORAGES` -> `whitenoise.storage.CompressedStaticFilesStorage`), Vercel does **not** require `collectstatic` during build; `WhiteNoiseMiddleware` serves `/static/*` directly from `static/` (`STATICFILES_DIRS = [BASE_DIR / "static"]`), verified locally under `DEBUG=False` with a missing `STATIC_ROOT` directory returning HTTP `200` (`8969` bytes for `/static/js/app.js`). `[Verified from source code]` / `[Verified by local tests]`
  - **Runtime / WSGI Entrypoint:** `api/index.py` inserts repo root onto `sys.path`, defaults `DJANGO_SETTINGS_MODULE` to `config.settings.production`, imports `config.wsgi.application`, and exports `app`. (`config/wsgi.py` also defaults `DJANGO_SETTINGS_MODULE` to `config.settings.production`). `[Verified from source code]`
  - **Python Version Requirements:** `pyproject.toml:5` declares `requires-python = ">=3.10"` (local `.venv` verified on Python `3.10.11`). No `.python-version` or `runtime.txt` pins an exact runtime in Vercel; Vercel's default supported Python 3.12/3.11/3.10 builder will be used unless configured in Vercel Project Settings. `[Verified from source code]` / `[Inferred from configuration]`
  - **Preview vs. Production Environment Differences:**
    - Vercel assigns unique preview hostnames (`https://<project>-git-<branch>-<team>.vercel.app`) to Preview deployments, while `production.py` rejects wildcard hosts (`*`, `.vercel.app`) and requires exact `DJANGO_ALLOWED_HOSTS` and `DJANGO_CSRF_TRUSTED_ORIGINS`.
    - Therefore, Preview deployments require either adding the exact Preview hostname to Preview-scoped `DJANGO_ALLOWED_HOSTS` and `https://<preview-host>` to `DJANGO_CSRF_TRUSTED_ORIGINS` (plus Preview `APP_BASE_URL` and Supabase Redirect URL if testing email recovery on Preview), **or** setting temporary Preview-only env values in Vercel Dashboard -> Environment Variables -> Preview before promoting. `[Inferred from configuration]` / `[Verified from source code]`
  - **Hosting Eligibility & Serverless Risks:**
    - `docs/vercel-deployment.md` notes Vercel Hobby is limited by Vercel ToS to non-commercial projects; commercial marketplace use requires Vercel Pro or an alternative host.
    - No `pywebpush` dependency is installed in `requirements.txt` (`notifications.push_enabled()` gracefully returns `False` on `ImportError`, keeping Web Push off unless added intentionally). `[Verified from source code]`

---

## 6. Supabase Auth and Password Recovery Prerequisites

- **Confirmed Recovery URL in Code:** `services/auth.py:287-289` sets `payload["redirect_to"] = f"{base_url}/auth/reset-password/"` when `APP_BASE_URL` begins with `https://`. Setting `APP_BASE_URL=https://krishi-vyapar.vercel.app` produces **`https://krishi-vyapar.vercel.app/auth/reset-password/`** exactly as intended. `[Verified from source code]`
- **Implemented End-to-End Recovery Flow:** `[Verified from source code]` / `[Verified by local tests]`
  1. User requests reset via `POST /auth/recover/` or `POST /api/v1/auth/recover/` (non-revealing 200/redirect; IP+identifier rate-limited).
  2. `SupabaseAuthProvider.send_password_reset()` sends `POST /auth/v1/recover` with `email` and `redirect_to="https://krishi-vyapar.vercel.app/auth/reset-password/"`.
  3. Supabase emails a recovery link that redirects browser to `/auth/reset-password/#access_token=<jwt>&type=recovery...`.
  4. `static/js/app.js:115-207` extracts `access_token` (`type=recovery`), immediately strips the URL fragment with `window.history.replaceState(null, "", window.location.pathname)`, retains the token only in closure memory (never `localStorage`, `sessionStorage`, DOM, hidden input, or `console.*`), submits CSRF-protected JSON `POST /auth/reset-password/` with `X-CSRFToken`, clears input and token state in `finally:`, and redirects to `/auth/login/`.
  5. Backend `accounts.complete_password_reset()` (`apps/accounts/services.py:289-336`) validates IP rate limit (`recover_complete:{ip}`), token presence, `validate_password()`, password confirmation, verifies the recovery JWT signature/expiry/revocation via `verify_recovery_token()`, checks **`app.users.account_status == "active"`** immediately prior to update (blocking suspended/closed accounts and revoking their recovery token cleanly), calls `PUT /auth/v1/user` using ONLY `apikey: SUPABASE_ANON_KEY` and `Authorization: Bearer <recovery_token>` (never `SUPABASE_SERVICE_ROLE_KEY`), maps Supabase `422` policy errors to HTTP `400` `ValidationFailed` without exposing raw upstream details, immediately revokes the recovery session (`sign_out()` -> `logout?scope=local` + `app.revoked_sessions`), and records `audit.record(uid, "account.password_reset_completed", "user", uid)` without storing or logging the token or password. Responses return `Cache-Control: no-store` and `Referrer-Policy: no-referrer`.
- **Supabase Dashboard Prerequisites:**
  1. **Redirect URLs Allowlist:** Add `https://krishi-vyapar.vercel.app/auth/reset-password/` (and any Preview URL if tested on Preview) under **Authentication -> URL Configuration -> Redirect URLs**.
  2. **Email / Password Provider:** Enabled; Phone/SMS disabled (`docs/zero-billing-setup.md`).
  3. **Password Policy Alignment:** Ensure Supabase Auth minimum password length (`>= 10` or compatible) aligns with `templates/auth/reset_password.html` & `validate_password()`.
  4. **SMTP / Email Delivery Prerequisites:** Supabase built-in default email has strict hourly rate limits and delivery restrictions on Free plan; verify live delivery or configure custom SMTP in Supabase Auth -> Emails before public rollout. `[Not verified against live services]`
  5. **JWT Signing Settings:** Confirm whether target Supabase project signs user JWTs with `HS256` (requires `SUPABASE_JWT_SECRET` in Vercel) or asymmetric `ES256`/`RS256` (uses `{SUPABASE_URL}/auth/v1/.well-known/jwks.json`). `[Not verified against live services]`
- **Required Live Post-Deployment Recovery Tests:** Request recovery for an active test account -> receive real email -> click link -> verify landing on `/auth/reset-password/` strips fragment immediately -> update password -> verify login succeeds with new password and fails with old -> replay recovery token returns `401` -> verify recovery is blocked for a suspended test account.

---

## 7. Post-Deployment Smoke-Test Checklist

> **Safety Rule:** Every mutating test below must use **dedicated non-farmer/non-customer test accounts** (e.g., `smoke_farmer`, `smoke_buyer`, `smoke_fpo`, `smoke_transporter`, `smoke_staff_*`) and clean test records, never real user accounts or live production customer data.

| # | Area | Procedure (What to Do) | Expected Result | Environment | Mutates Data? |
|---|---|---|---|---|---|
| **1** | **Homepage & Static Assets** | `GET /`, `GET /static/css/app.css`, `GET /static/js/app.js`, `GET /sw.js` | All return HTTP `200`; `/static/js/app.js` contains `[data-confirm]`, `ftm-reset-password-form`, and `history.replaceState` (no stale cached bundle). | Preview, then Production | No |
| **2** | **Health & Security Headers** | Inspect HTTP response headers on `GET /` and `GET /api/v1/health/` | `GET /api/v1/health/` returns `200` `{"status":"ok","database":"ok"}`; responses include `Content-Security-Policy` (`script-src 'self'`), `Permissions-Policy`, `X-Frame-Options: DENY`, `Referrer-Policy: same-origin`, `X-Content-Type-Options: nosniff`, `Strict-Transport-Security`. | Preview, then Production | No |
| **3** | **Registration & Duplicate Conflict** | Register dedicated test user via `POST /auth/register/` (web) or `POST /api/v1/auth/register/`; immediately repeat with same username/email | First succeeds (`302`/`201`); duplicate returns controlled conflict (`409` JSON via API or error flash on web), zero 500s. | Preview *(or dedicated test account in Prod)* | **Yes (test account)** |
| **4** | **Login, Logout & JWT Revocation** | `POST /api/v1/auth/login/` -> `GET /api/v1/auth/me/` -> `POST /api/v1/auth/logout/` -> `GET /api/v1/auth/me/` with same Bearer token | Login returns `200` + JWT; first `/me/` returns `200`; after `/logout/`, immediate second `/me/` returns **`401`** and `app.revoked_sessions` contains the `session_id`. Web session cookies also carry `HttpOnly`, `Secure`, `SameSite=Lax`. | Preview, then Production *(test account)* | **Yes (test session / revocation row)** |
| **5** | **Password Recovery & Update** | Trigger reset on `/auth/recover/` for active test account -> open emailed link -> inspect address bar on `/auth/reset-password/` -> submit new password -> sign in -> replay token | Hash fragment cleared immediately via `replaceState`; `POST /auth/reset-password/` returns `200` (`Cache-Control: no-store`); old password rejected; new password logs in; replaying recovery token fails (`401`). | Preview, then Production *(test account)* | **Yes (test password)** |
| **6** | **Suspended / Closed Account Recovery Rejection** | With a suspended or closed test user holding a recovery token, submit `POST /api/v1/auth/reset-password/` | Returns generic `401` without revealing account status; user cannot sign in; no completion audit entry created. | Preview *(isolated test account)* | Minimal (audit attempt log) |
| **7** | **Farmer Dashboard & Profile** | Sign in as dedicated test farmer -> `GET /farmer/dashboard/`, update `/farmer/profile/`, create & publish a test crop listing | Dashboard loads `200`; profile & test listing persist cleanly and appear in search. | Preview *(test account)* | **Yes (test profile/listing)** |
| **8** | **Buyer Workflows** | Using verified test buyer -> search listings `/buyer/search/`, submit structured offer on test listing, verify privacy (buyer cannot view other buyers' offers) | Offer created with transparent economics snapshot; cross-buyer offer GET returns `403`. | Preview *(test account)* | **Yes (test offer)** |
| **9** | **FPO Access Isolation** | Test FPO (`manage_listings` only) vs order access; second unrelated FPO vs farmer's offer/order | `manage_listings`-only FPO and unrelated FPO receive empty list / `403` on non-authorized orders/offers; only active `respond_offers` scope accesses authorized farmer's offers/orders cleanly without duplicate rows. | Preview *(test accounts)* | No / minimal |
| **10** | **Transporter Workflows** | Unverified test transporter `GET /transporter/dashboard/` -> submit `/transporter/profile/` -> assign job -> attempt access from a second transporter | Completeness & pending verification state display accurately; unassigned transporter gets `403` on job update; assigned transporter transitions job (`picked_up`). | Preview *(test accounts)* | **Yes (test job/profile)** |
| **11** | **Order Transitions & Weighments** | Party transitions test order (`scheduled`), records weighment, partner acknowledges weighment | Transitions & weighment audit events succeed cleanly and create in-app notifications. | Preview *(test order)* | **Yes (test order)** |
| **12** | **Staff RBAC Isolation** | Log in as test `verification_staff`, `support_agent`, `finance_staff`, `dispute_officer`: test `/staff/users/`, `POST /orders/<id>/` (`transition` & `weighment`), `POST /api/v1/orders/<id>/transition/`, `/staff/orders/` | `verification_staff` gets `403` on `/staff/users/`; `support_agent`/`finance_staff`/`dispute_officer` can view `/staff/orders/` (`200`) but have no mutation forms on `/orders/<id>/` and receive **`403`** on order/weighment mutation POSTs (web & API); `admin` passes `/staff/system/` with `rls_disabled_tables: []` and `failures: []`. | Preview, then read-only/403 checks in Production *(staff test accounts)* | No *(all mutation checks are 403)* |
| **13** | **CSV Injection & Invalid UUIDs** | Export `/staff/export/` (`dataset=listings` containing test `=1+1` cell); send `POST /api/v1/offers/` `{"listing_id": "bad-uuid"}` and invalid-UUID staff web POST | Export prefixes dangerous formula cell with `'`; API invalid UUID returns **`400`** JSON (`ValidationFailed`), web returns controlled validation error (zero 500s). | Preview *(test data)* | No |
| **14** | **CSRF Protection & Origin Checks** | Send HTTPS `POST /auth/reset-password/` or `/account/` without CSRF token, then with valid CSRF token + spoofed `Origin: https://evil.example` | Both rejected with HTTP **`403`** by `CsrfViewMiddleware`. | Preview, then Production | No |
| **15** | **Vercel Forwarded IP & Throttling** | Attempt `>= 5` failed logins from spoofed `X-Forwarded-For: 1.2.3.4` header variation for dedicated throwaway test identifier from single real IP | Spoofed `X-Forwarded-For` does not bypass lockout; throttling locks by real Vercel edge IP (`x-vercel-forwarded-for`) + identifier after 5 failures without leaking account existence. | Preview *(throwaway test account)* | Temporary (`login_attempts` row, expires in 15m) |
| **16** | **Database Outage / 503 Handling** | *(Preview/maintenance test only — do NOT disrupt live Prod DB)* Temporarily test invalid `DATABASE_URL` or paused Preview branch -> `GET /dashboard/` & `GET /api/v1/health/` | Web returns `errors/503.html` (`503`), API `/health/` reports `degraded`, no stack traces or DSN exposed. | **Preview / Staging ONLY** | No |
| **17** | **Browser Web Push** | Only if VAPID keys configured and `pywebpush` installed: test `/notifications/` Web Push enablement & SSRF reject test (`https://127.0.0.1/push`) | Disabled safely (`push_enabled=False`) unless VAPID + `pywebpush` present; invalid/local endpoints blocked with `400`. | Preview *(optional)* | No |

---

## 8. Rollback Plan

- **1. Vercel Application Rollback (Primary Cutover Rollback):**
  - Open **Vercel Dashboard -> Project -> Deployments**, locate the previous verified Production deployment, and click **Promote to Production** (instant edge cutover). `[Inferred from configuration]`
  - Note: If rolling back **all the way back** to baseline commit `f861870`, verify `/auth/reset-password/` is not yet linked in old code, while DB remains unaffected. `[Inferred from configuration]`
- **2. Database Migration Compatibility (`0002_revoked_sessions.sql`):**
  - **Keep `0002_revoked_sessions.sql` in place during any application rollback.** It is strictly additive (`app.revoked_sessions` table + index + RLS) and older code ignores it cleanly. `[Verified from source code]`
  - **Never automatically drop `app.revoked_sessions`, `app.schema_migrations`, or any `app.*` domain table** during rollback: dropping `app.revoked_sessions` while any warm Vercel serverless container still runs the new code immediately breaks authentication (`DatabaseUnavailable` -> 503 fail-closed). `[Verified from source code]`
- **3. Scenario Playbooks:**
  - **Migration `0002` succeeds, Vercel build/deploy fails:** Zero impact on currently live Production app (`0002` is additive and untouched by old code). Fix Git/Vercel build error and redeploy Preview -> Production. `[Verified from source code]`
  - **Deployment succeeds, authentication fails:**
    - If HTTP `503` on authenticated routes: inspect Vercel Function logs for `session revocation lookup failed` (`app.revoked_sessions` missing -> apply `0002_revoked_sessions.sql` immediately) or `signing keys unavailable` / `DatabaseUnavailable` (check `DATABASE_URL`, `SUPABASE_URL`, PgBouncer connectivity).
    - If HTTP `401` on all valid JWTs: confirm `SUPABASE_JWT_SECRET` matches Supabase HS256 secret (or unset if project migrated to asymmetric `ES256`/`RS256` JWKS) and `SUPABASE_JWT_AUDIENCE=authenticated`.
    - If startup `ImproperlyConfigured` / 500 on cold start: check Vercel env vars match `production.py` rules (`DJANGO_SECRET_KEY >= 32`, `AUTH_PROVIDER=supabase`, exact `DJANGO_ALLOWED_HOSTS` without `*`/`.`, strict `DJANGO_CSRF_TRUSTED_ORIGINS` without trailing `/`). If root cause is a bad deployment, promote the previous Vercel deployment immediately while fixing env/DB config. `[Verified from source code]`
- **4. Never Delete or Roll Back Automatically:**
  - Never drop `app.revoked_sessions` or `app.schema_migrations`.
  - Never drop or truncate `app.users`, `app.audit_events` (append-only trigger), `app.orders`, `app.consents`, or `app.login_attempts`.
  - Never revert schema changes by deleting rows from `app.schema_migrations`; use forward compensating SQL migrations only after backup verification. `[Verified from source code]`

---

## 9. Outstanding Risks and Unknowns

| ID | Severity | Risk / Unknown | Basis |
|---|---|---|---|
| **RISK-1** | **HIGH** *(Operational Gate)* | **Uncommitted local changes & missing `0002_revoked_sessions.sql` in Production:** Deploying current `origin/master` without committing all working-tree changes, or deploying new code before applying `0002_revoked_sessions.sql` in hosted Supabase, will omit features or fail closed all authenticated sessions (HTTP `503`). | `[Verified from source code]` |
| **RISK-2** | **MEDIUM** | **Live Supabase Cloud & Vercel Runtime Unverified:** Hosted PgBouncer behavior, live Supabase SMTP recovery emails, exact JWT signing algorithm (`HS256` vs `ES256`/`RS256`) on the target Supabase project, live Vercel `x-vercel-forwarded-for` headers, and Supabase Redirect URL allowlist acceptance have not yet been executed against live cloud services. | `[Not verified against live services]` |
| **RISK-3** | **MEDIUM** | **Preview Deployment Strict Host/CSRF Validation:** Vercel Preview URLs are per-deployment hostnames, whereas `config/settings/production.py` rejects wildcard `.vercel.app` hosts/origins and `send_password_reset()` only sets `redirect_to` to `APP_BASE_URL/auth/reset-password/`. Preview testing requires Preview-scoped env vars matching the exact Preview hostname (and matching Supabase Redirect URL if testing recovery on Preview). | `[Inferred from configuration]` |
| **RISK-4** | **MEDIUM** | **Orphaned Supabase Auth User & Concurrent First Buyer Case Edges:** Documented in `docs/production-rollout-plan.md` Part 2 (`P0.4`): if `SupabaseAuthProvider.sign_up()` succeeds right before a PostgreSQL DB outage, Supabase holds an auth user without an `app.users` row; concurrent first buyer profile saves can open duplicate `pending` verification rows. | `[Verified from source code]` |
| **RISK-5** | **LOW** | **Browser Web Push Disabled Unless `pywebpush` Added:** `requirements.txt` intentionally omits `pywebpush`; Web Push silently stays off (`push_enabled() == False`) unless `pywebpush` + VAPID env vars are added later (in-app notifications always remain active). Also CSP retains `style-src 'unsafe-inline'` for template `style="..."` layout attributes (`script-src` remains strictly `'self'`). | `[Verified from source code]` |
| **RISK-6** | **LOW** | **Localization `.po`/`.mo` Refresh & Legal Sign-Off:** User-facing strings introduced during P1–remediation (including recovery & admin consoles) have not yet had `makemessages`/`compilemessages` regenerated for Hindi (`hi`) and Punjabi (`pa`), and DPDP Act notice/grievance placeholders require operator legal sign-off (`docs/language-legal-review.md`). | `[Verified from source code]` |
| **RISK-7** | **INFORMATIONAL** | **Vercel Plan Commercial Eligibility:** Vercel Hobby is restricted under Vercel Terms of Service to non-commercial personal/academic/demonstration projects (`docs/vercel-deployment.md`); commercial rollout requires Vercel Pro or another eligible host. | `[Verified from source code]` |

---

## 10. Recommended Release Sequence

1. **Git Review & Commit (Local Operator):** Inspect `git status` and `git diff`, confirm zero secrets/temp files, stage and commit all intended modified and new files (`52` modified + `32` new docs/code/tests/migration `0002_revoked_sessions.sql`), and push `master` to GitHub.
2. **Supabase Backup & Pre-Migration Check:** Verify healthy daily backup / PITR snapshot in Supabase Dashboard and run read-only `SELECT version, applied_at FROM app.schema_migrations;` (if present).
3. **Apply Database Migration `0002` Before Code Deploy:** Run `python manage.py db_migrate` against Production `DATABASE_URL` (or execute `0002_revoked_sessions.sql` + `app.schema_migrations` creation/RLS/revocations in Supabase SQL Editor) and run the 5 verification queries in Section 3.4. Confirm `seed_reference_data` has been run if new reference entries are needed.
4. **Configure Supabase Auth & Vercel Env Vars:** Add `https://krishi-vyapar.vercel.app/auth/reset-password/` to Supabase Auth Redirect URLs; set all mandatory and conditional Vercel Production variables (exact `DJANGO_ALLOWED_HOSTS`, strict `DJANGO_CSRF_TRUSTED_ORIGINS` with no trailing `/`, `DJANGO_SECRET_KEY >= 32`, `APP_BASE_URL=https://krishi-vyapar.vercel.app`, `AUTH_PROVIDER=supabase`, `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JWT_SECRET` if HS256).
5. **Deploy & Verify Preview First:** Configure Preview hostname/origin env vars cleanly, deploy Preview, verify cold start, static `/static/js/app.js`, `/api/v1/health/`, and run smoke tests #1–#16 using dedicated test accounts.
6. **Promote to Production & Run Live Prod Checks:** Promote verified build to Production; run non-destructive & isolated test-account smoke checks (#1, #2, #4, #5 with test account, #12 403/health checks, #13, #14); monitor Vercel Function Logs and Supabase Postgres logs for HTTP 500/503 spikes.
