# Krishi Vyapar — Final Independent Pre-Deployment Review

> **Review Scope & Execution Boundary:** This review independently inspected the repository working tree, changed source files, test suite, and documentation without modifying application code, SQL migrations, or environment configuration. **No** live Supabase database, live Supabase Auth tenant, or live Vercel deployment was accessed or modified.

---

## 1. Overall Verdict

**Verdict: PASS WITH CONDITIONS**

### Rationale
- **Zero BLOCKER or HIGH defects remain** across authentication, session revocation, password recovery, RBAC/authorization, database transaction failure handling, static asset exclusions, UUID input validation, or production startup validation.
- Every remediation claimed in `docs/final-blocker-remediation-report.md` (`B-1`, `B-2`, `H-1`, `M-1`–`M-5`, `L-1`, `L-2`) was independently verified against the actual source code and tests (`9` passed in `tests/test_blocker_remediation.py`; `62` passed across the full `pytest -v` suite; `ruff check .`, `python manage.py check`, `collectstatic`, and `git diff --check` all passed).
- Additional independent empirical verification performed during this review confirmed:
  1. Zero remaining mutation callers of `orders.view_all` across `apps/`, `services/`, and `config/`.
  2. Zero inline `onclick=`, `onload=`, `onerror=`, or `<script` tags in `templates/` (except `templates/base.html`'s external `<script src="/static/js/app.js" defer></script>`).
  3. `WhiteNoiseMiddleware` with `DEBUG=False`, `CompressedStaticFilesStorage`, `WHITENOISE_USE_FINDERS=True`, and a missing `STATIC_ROOT` directory serves `/static/js/app.js` with HTTP `200` and exact `8969`-byte length matching `static/js/app.js`.
  4. `CsrfViewMiddleware.allowed_origins_exact` preserves a trailing slash verbatim when configured in `CSRF_TRUSTED_ORIGINS`, establishing a small config caveat (`M-R2`).
- **Conditions for Production Rollout:** Live hosted Supabase/Vercel behavior has not yet been tested end-to-end; all manual operator prerequisites in Section 5 must be executed in order; and two non-blocking **MEDIUM** observations (`M-R1`, `M-R2`) plus four **LOW** observations (`L-R1`–`L-R4`) are documented for awareness or follow-up.

---

## 2. Finding-by-Finding Verification Matrix

| ID | Original Finding | Source Code Evidence | Test Evidence | Review Status |
|---|---|---|---|---|
| **B-1** | `orders.view_all` allowed read-only staff (`support_agent`, `dispute_officer`, `finance_staff`) to mutate order status and record weighments. | `apps/accounts/roles.py:51-52` adds `"orders.manage": {ADMIN}` separate from `"orders.view_all": {SUPPORT, DISPUTE_OFFICER, FINANCE, ADMIN}`. `apps/orders/services.py:195-196, 279, 329` enforce `side is not None or roles.has_perm(user, "orders.manage")` and notify both farmer and buyer on admin intervention (`lines 309-317, 381-389`). `apps/orders/views.py:52-70` returns `HttpResponseForbidden` (`403`) on `Forbidden` POST and passes `can_mutate`, `is_party`, `can_assign_transport` to `templates/orders/detail.html:35-145` so read-only staff see no mutation forms. `Select-String` confirms all remaining `orders.view_all` references (`apps/orders/services.py:213, 264, 606`; `apps/staff/views.py:397, 428`) are strictly read-only. `dispute.manage` (`apps/support/services.py:203-233`) and `payment.verify` (`apps/orders/services.py:555-580`) remain intact. | `test_b1_order_mutation_rbac_isolation` (`tests/test_blocker_remediation.py:107-200`) verifies read-only GET 200 without transition/weighment forms, 403 on service calls, web POST `/orders/<id>/`, and API `POST /api/v1/orders/<id>/transition/` & `/weighments/` for `support_agent`, `finance_staff`, and `dispute_officer`; verifies unrelated FPO 403; verifies authorized FPO, buyer, and admin (`orders.manage`) succeed and notify both parties; verifies `verify_payment` and `resolve_dispute` still work. | **PASS** |
| **B-2** | Self-service password recovery stopped at `/auth/recover/` email dispatch with `redirect_to` -> `/auth/login/` and had no token-based completion flow. | `services/auth.py:280-295` sets `redirect_to` to `{APP_BASE_URL}/auth/reset-password/` when `APP_BASE_URL` uses `https://`, and `SupabaseAuthProvider.complete_password_reset()` verifies JWT signature/expiry/revocation via `self.verify(recovery_token)`, calls `PUT /auth/v1/user` via `_put()` using ONLY `apikey: self.anon` + `Authorization: Bearer <recovery_token>` (**never** `SUPABASE_SERVICE_ROLE_KEY`), and immediately calls `self.sign_out(recovery_token)`. `LocalDevAuthProvider` (`services/auth.py:375-404`) implements `issue_recovery_token()` and `complete_password_reset()`. `apps/accounts/services.py:289-316` enforces IP rate limiting (`recover_complete:{ip}`), `validate_password()`, password match, audits `account.password_reset_completed` with zero password/token in details. `apps/accounts/views.py:97-153` and `apps/api/views.py:114-126` serve `/auth/reset-password/` and `/api/v1/auth/reset-password/` with `Cache-Control: no-store` and `Referrer-Policy: no-referrer`. `static/js/app.js:114-207` extracts `#access_token` (`type=recovery`), immediately runs `window.history.replaceState(null, "", window.location.pathname)`, keeps token strictly in closure memory, sends CSRF-protected `fetch()`, clears inputs and token in `finally:`, and redirects on success. | `test_b2_password_recovery_local_end_to_end_and_security` (`tests/test_blocker_remediation.py:203-320`) and `test_b2_supabase_password_recovery_provider_contract` (`lines 323-452`) exercise GET headers, missing/weak/mismatched/expired/malformed tokens, full reset + login flip + replay 401 + session revocation in `app.revoked_sessions`, zero secret leakage in audit/service-role key, rate limiting, and mocked Supabase `requests.Timeout` -> 503 and 422 -> 401. (Note minor caveat `M-R1` and test note `L-R1` below.) | **PASS WITH NOTES** (`M-R1`, `L-R1`) |
| **H-1** | `.vercelignore` omitted `staticfiles/`, risking deployment of stale local `static/js/app.js` lacking `data-confirm` and recovery code. | `.vercelignore:6` excludes `staticfiles/`. `config/settings/production.py:46-47` enables `WHITENOISE_USE_FINDERS = True` and `CompressedStaticFilesStorage`. Local `static/js/app.js` and `staticfiles/js/app.js` both have length `8969` bytes and SHA-256 `4C7C9A43F07999C56C750CB243F310FCE087612A683E1B9B310B596CB8C1F873`. | `test_h1_static_files_vercelignore_and_whitenoise` (`lines 455-475`) plus independent review test running Django `Client().get('/static/js/app.js')` under `DEBUG=False`, `CompressedStaticFilesStorage`, `WHITENOISE_USE_FINDERS=True`, and non-existent `STATIC_ROOT`, returning HTTP `200` / `8969` bytes. | **PASS** (see also `L-R2`) |
| **M-1** | `services/db.py::transaction()` did not catch `psycopg.OperationalError` / `psycopg.InterfaceError` on entry, query, or exit. | `services/db.py:31-79` catches `(psycopg.OperationalError, psycopg.InterfaceError)` in `get_conn()`, `transaction()`, and `_run()`, calls hardened `close_conn()` (which catches `psycopg.Error` on `.close()`), and raises `DatabaseUnavailable` without retrying writes or catching `IntegrityError`/`UniqueViolation`. | `test_m1_db_transaction_operational_and_interface_errors` (`lines 478-572`) tests `psycopg.connect` refusal, `__enter__` / body / `__exit__` `OperationalError` & `InterfaceError`, nested savepoint rollback, `UniqueViolation` propagation, and HTTP 503 API response. | **PASS** |
| **M-2** | `config/settings/production.py` lacked validation for `CSRF_TRUSTED_ORIGINS` and leading-dot `ALLOWED_HOSTS` wildcards. | `config/settings/production.py:15-37` rejects empty `ALLOWED_HOSTS`, `*`, and leading-dot wildcards (`.vercel.app`), requires non-empty `CSRF_TRUSTED_ORIGINS`, and validates `scheme == "https"`, non-empty `netloc`/`hostname`, no `*`, no userinfo, no params/query/fragment. | `test_m2_l2_production_startup_validation` (`lines 605-635`) and `tests/test_p1_hardening.py:275-293` verify `ImproperlyConfigured` on empty/http/path/query/wildcard/schemeless CSRF origins and `*`/`.vercel.app` hosts, and verify valid production config load. (Trailing `/` caveat noted in `M-R2`.) | **PASS WITH NOTES** (`M-R2`) |
| **M-3** | `app.schema_migrations` created by `db_migrate.py` lacked RLS and client-role revocations. | `apps/core/management/commands/db_migrate.py:31-42` idempotently executes `ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY` and conditional `REVOKE ALL` from `anon` and `authenticated` inside the migration transaction. Manual SQL Editor steps in `docs/production-rollout-plan.md` include matching statements. | `test_m3_schema_migrations_rls_and_system_health` (`lines 637-654`) verifies `pg_tables.rowsecurity == True` before and after re-running `db_migrate`, and verifies `staff_svc.system_health_snapshot(admin)` returns `rls_disabled_tables == []` and `failures == []`. | **PASS** |
| **M-4** | Malformed UUIDs in request bodies/queries could hit PostgreSQL `%s` parameters and raise DB errors (500). | `services/ids.py:14-26` adds `parse_uuid(value, field_name)` raising `ValidationFailed` (HTTP 400) for non-`str`/`UUID`, empty/whitespace, and malformed UUIDs. Applied before SQL across `apps/orders/services.py`, `apps/offers/services.py`, `apps/listings/services.py`, `apps/profiles/services.py`, `apps/accounts/services.py`, `apps/support/services.py`, `apps/market_prices/services.py`, and `apps/notifications/services.py` (with `apps/notifications/views.py:27-34` catching `DomainError`). | `test_m4_uuid_validation_before_sql` (`lines 657-778`) tests `parse_uuid()` directly (valid, uppercase, `uuid.UUID`, `None`, `""`, `"   "`, `"not-a-uuid"`, `int`, `bool`, `dict`), verifies HTTP 400 across 8 DRF API JSON endpoints, and verifies clean non-500 handling across 11 staff web POST forms. | **PASS** (see `L-R3`) |
| **M-5** | Docs had stale P0 counts, omitted env vars, showed wildcard `.vercel.app`, and missed recovery/RLS/static notes. | `docs/vercel-deployment.md`, `docs/production-rollout-plan.md`, and `docs/final-production-readiness-report.md` now match `roles.py` (24 permissions including `orders.manage`), exact `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_SECRET_KEY >= 32`, `APP_BASE_URL`, `DB_CONNECT_TIMEOUT`, `DB_CONNECTION_OPTIONS`, `WEBPUSH_ALLOWED_HOST_SUFFIXES`, Supabase Redirect URL `/auth/reset-password/`, `.vercelignore` excluding `staticfiles/`, `app.schema_migrations` RLS, and `62`-test results. | Cross-checked against `.env.example`, `config/settings/base.py`, `config/settings/production.py`, `apps/accounts/roles.py`, and observed command outputs. | **PASS** (minor residuals in `L-R4`) |
| **L-1** | `_decode_jwt()` mapped `PyJWKClientConnectionError` to `AuthError` (401) instead of `AuthUnavailable` (503). | `services/auth.py:258-261` catches `jwt.PyJWKClientConnectionError` before `jwt.PyJWTError` and raises `AuthUnavailable`; `sign_out()` (`line 268`) catches `(AuthError, AuthUnavailable)`. Middleware (`apps/accounts/middleware.py:84-85`, `apps/core/middleware.py:95-96`) and DRF (`apps/api/errors.py:17-21`) map `AuthUnavailable` to HTTP 503. | `test_l1_jwks_connection_error_maps_to_503` (`lines 781-856`) signs a real 2048-bit RS256 JWT, verifies success when JWKS returns the public key, verifies `AuthUnavailable` and HTTP 503 on both `/api/v1/auth/me/` and `/dashboard/` when `PyJWKClientConnectionError` is raised, and confirms bad signatures still return 401. | **PASS** |
| **L-2** | `config/settings/production.py` accepted weak short `SECRET_KEY` values. | `config/settings/production.py:8-9` enforces `len(SECRET_KEY) >= 32`. | `test_m2_l2_production_startup_validation` (`lines 606-609`) verifies `""` and 20-char key raise `ImproperlyConfigured`. | **PASS** |

---

## 3. Code & Test Quality Assessment

- **RBAC Enforcement:** Order mutation enforcement (`orders.manage`) sits cleanly inside the PostgreSQL transactional service layer (`apps/orders/services.py`) as well as web views and templates, so neither web form tampering nor direct DRF API calls can bypass it.
- **Recovery Security Hygiene:** Recovery tokens never touch Django logs, templates, cookies, `localStorage`, `sessionStorage`, or `app.audit_events.details`, and `SUPABASE_SERVICE_ROLE_KEY` is never referenced in self-service password recovery. `Cache-Control: no-store` and `Referrer-Policy: no-referrer` are explicitly set on `/auth/reset-password/` and `/api/v1/auth/reset-password/`.
- **SQL & Outage Boundaries:** `parse_uuid()` validates UUID inputs cleanly before psycopg parameter binding, avoiding PostgreSQL `InvalidTextRepresentation` exceptions; `services/db.py::transaction()` closes broken connections on disconnect errors (`OperationalError`/`InterfaceError`) and does not perform blind write retries.
- **Test Rigor:** All 9 new tests in `tests/test_blocker_remediation.py` assert real failure modes (real DB constraints, real 2048-bit RSA JWT headers for JWKS, real DRF error handler responses, real RBAC 403/200 matrices, real `ImproperlyConfigured` startup checks) rather than trivial mocks.

---

## 4. Remaining Issues (Classified by Severity)

### BLOCKER
- None.

### HIGH
- None.

### MEDIUM
1. **M-R1 — Unchecked `account_status` before forwarding recovery token in `complete_password_reset()`:**
   - **Location:** `apps/accounts/services.py:289-316`.
   - **Detail:** `request_password_reset()` checks `user["account_status"] == "active"` before sending a recovery email, and `SupabaseAuthProvider.verify()` / login / API auth block suspended or closed users from accessing Krishi Vyapar. However, if an account is suspended or closed *after* a recovery email is issued (within the token's short lifetime), `complete_password_reset()` validates and forwards the recovery JWT to `PUT /auth/v1/user` before checking `get_user(uid)["account_status"]`. Impact is low because suspended/closed accounts remain blocked at every authentication boundary, and it is straightforward to add an active-account check in a future cleanup if desired.
2. **M-R2 — Trailing slash accepted in `DJANGO_CSRF_TRUSTED_ORIGINS` validation:**
   - **Location:** `config/settings/production.py:30` (`or _parsed.path not in ("", "/")`).
   - **Detail:** Empirical check with Django 5.2 `CsrfViewMiddleware.allowed_origins_exact` showed that configuring `https://krishi-vyapar.vercel.app/` (with trailing slash) stores `'https://krishi-vyapar.vercel.app/'` verbatim in `allowed_origins_exact`, which will **not** match browser `Origin: https://krishi-vyapar.vercel.app` headers on HTTPS form `POST` requests (Django CSRF failure 403). Operators must omit trailing slashes (e.g., `https://krishi-vyapar.vercel.app`), and restricting `_parsed.path != ""` in a follow-up edit would catch that typo at startup.

### LOW
1. **L-R1 — Recovery browser CSRF/policy edge cases not directly exercised:**
   - `tests/test_blocker_remediation.py` uses Django's default `Client()` (`enforce_csrf_checks=False`) rather than an explicit `Client(enforce_csrf_checks=True)` test on `/auth/reset-password/`. Also, if Supabase's configured minimum password requirements (e.g., symbols/uppercase beyond Django's 10-char non-numeric rule) return HTTP `422` from `PUT /auth/v1/user`, `complete_password_reset()` maps it to `401` `"Invalid or expired recovery link"` and `app.js` disables the submit button, requiring the user to request a fresh link.
2. **L-R2 — Static serving integration gap in automated unit test:**
   - `test_h1_static_files_vercelignore_and_whitenoise` checks `finders.find("js/app.js")` and hashes; it does not directly exercise an HTTP `GET /static/js/app.js` through `WhiteNoiseMiddleware` with `DEBUG=False` and absent `STATIC_ROOT` (verified manually during this review: HTTP `200`, `8969` bytes).
3. **L-R3 — Web POST views return 200/302 (flash error) vs API 400 on malformed UUIDs:**
   - All DRF `/api/v1/...` endpoints return HTTP `400` on invalid UUIDs via `exception_handler`, whereas HTML web views (`apps/staff/views.py`, `apps/notifications/views.py`) catch `DomainError` and render HTTP `200` or redirect `302` with error messages rather than HTTP `400`. Neither crashes with HTTP 500 or reaches PostgreSQL.
4. **L-R4 — Minor documentation consistency residuals:**
   - `.env.example` omits optional `DB_CONNECT_TIMEOUT`, `DB_CONNECTION_OPTIONS`, and `WEBPUSH_ALLOWED_HOST_SUFFIXES`.
   - `docs/production-rollout-plan.md` Part 2 (consolidated P0 historical review table) retains future-tense phrasing such as `"Scheduled for P1.7"` and `"P1.6 addresses dual-row counting"` despite those fixes already being implemented and noted in Section 1.5.
   - `docs/roles-permissions.md` (`admin` row) summarizes admin capabilities without naming `orders.manage` explicitly.

---

## 5. Exact Manual Operator Prerequisites Before Deployment

Execute these steps **in order** (none have been performed automatically):

1. **Hosted Supabase Backup & Migration:**
   - Verify automated backup / PITR recovery point in Supabase Dashboard.
   - Apply additive `supabase/migrations/0002_revoked_sessions.sql` to production PostgreSQL and verify `app.revoked_sessions` exists with RLS enabled, `revoked_sessions_expires_idx` present, zero client policies, and `REVOKE ALL` from `anon`/`authenticated`.
   - Ensure `app.schema_migrations` exists with `ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY` and `REVOKE ALL` from `anon`/`authenticated` (run `python manage.py db_migrate` against production DB or run the SQL in `docs/production-rollout-plan.md` Section 3.3).
2. **Hosted Supabase Auth Configuration:**
   - Under **Authentication -> URL Configuration -> Redirect URLs**, add the exact recovery redirect URL: `https://krishi-vyapar.vercel.app/auth/reset-password/`.
   - Confirm Supabase Auth password policy does not contradict Django's 10-character non-numeric hint shown on `templates/auth/reset_password.html`.
3. **Vercel Environment Variables (No Trailing Slashes in Origins):**
   - `DJANGO_SETTINGS_MODULE=config.settings.production`
   - `DJANGO_SECRET_KEY` (at least 32 random characters)
   - `AUTH_PROVIDER=supabase`
   - `DATABASE_URL` (Supabase PostgreSQL pooler URI with `sslmode=require`)
   - `SUPABASE_URL`, `SUPABASE_ANON_KEY`, plus `SUPABASE_JWT_SECRET` (required for HS256 projects; optional if using ES256/RS256 JWKS) and `SUPABASE_JWT_AUDIENCE=authenticated`
   - `DJANGO_ALLOWED_HOSTS=krishi-vyapar.vercel.app` (exact hostname(s); no `*` or `.vercel.app`)
   - `DJANGO_CSRF_TRUSTED_ORIGINS=https://krishi-vyapar.vercel.app` (**no trailing `/`**, valid `https://` origin)
   - `APP_BASE_URL=https://krishi-vyapar.vercel.app` (no trailing `/`)
   - Optional: `SUPABASE_SERVICE_ROLE_KEY`, `DB_CONNECT_TIMEOUT`, `DB_CONNECTION_OPTIONS`, `WEBPUSH_*`
4. **Git & Staged Rollout:**
   - Review `git status` / `git diff`, commit and push to the release branch, deploy **Preview** first, run the smoke checks in `docs/production-rollout-plan.md` Section 3.3 (including `/static/js/app.js`, `/auth/recover/` -> `/auth/reset-password/` live email + fragment clearing + replay rejection, logout JWT revocation, read-only staff 403, malformed UUID -> 400, `/staff/system/` health), and promote to Production.

---

## 6. Verification Boundary (Local vs. Live Services)

- **Verified Locally (Directly Observed):**
  - `.\.venv\Scripts\pytest -v tests/test_blocker_remediation.py`: **9 passed** (`exit 0`, run against embedded `pgserver` PostgreSQL and `LocalDevAuthProvider` / mocked Supabase `requests` & RS256 JWKS).
  - `.\.venv\Scripts\pytest -v`: **62 passed** across all 10 test files (`exit 0`).
  - `.\.venv\Scripts\python manage.py collectstatic --noinput --clear`: **39 static files copied** (`exit 0`); `static/js/app.js` and `staticfiles/js/app.js` identical (`8969` bytes, SHA-256 `4C7C9A43F07999C56C750CB243F310FCE087612A683E1B9B310B596CB8C1F873`).
  - Empirical `WhiteNoiseMiddleware` probe with `DEBUG=False` and absent `STATIC_ROOT`: `/static/js/app.js` -> HTTP `200` (`8969` bytes).
  - `.\.venv\Scripts\ruff check .`: `All checks passed!` (`exit 0`).
  - `.\.venv\Scripts\python manage.py check`: `System check identified no issues (0 silenced).` (`exit 0`).
  - `git diff --check`: clean (`exit 0`), no leaked credentials in diff.
- **NOT Verified Against Live Services:**
  - Live hosted Supabase PostgreSQL execution of `0002_revoked_sessions.sql` or `app.schema_migrations` RLS under Supabase managed roles/PgBouncer pooler.
  - Live Supabase Auth SMTP recovery email delivery, Redirect URL allowlist acceptance of `/auth/reset-password/`, real recovery JWT claims (`type=recovery`, `session_id`), and `PUT /auth/v1/user` + `logout?scope=local` behavior on Supabase Cloud.
  - Live Vercel `@vercel/python` cold start, build/upload exclusion of `staticfiles/`, WhiteNoise response headers behind Vercel Edge CDN, and edge-injected `x-vercel-forwarded-for` / `x-real-ip` headers.
  - Live Web Push delivery to real browser push endpoints (`fcm.googleapis.com` / Mozilla Push).
