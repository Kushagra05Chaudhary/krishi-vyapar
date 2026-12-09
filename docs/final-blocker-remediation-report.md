# Krishi Vyapar — Final Pre-Production Blocker Remediation Report

> **Execution Boundary:** All code, tests, local `collectstatic` verification, and documentation updates were carried out strictly locally against embedded PostgreSQL (`pgserver`) and `LocalDevAuthProvider` / offline-mocked Supabase Auth. **No** changes were committed, pushed to GitHub, deployed to Vercel, or applied to hosted Supabase Production.

---

## 1. Executive Summary

- **Previous Audit Verdict:** `READY AFTER SPECIFIC BLOCKERS ARE FIXED`
- **Current Verdict:** **READY FOR CONTROLLED PRODUCTION ROLLOUT (Code & Local Controls Verified; Hosted Migration & Env Setup Pending Manual Operator Execution)**

All identified **BLOCKER (`B-1`, `B-2`)**, **HIGH (`H-1`)**, **MEDIUM (`M-1`–`M-5`, `M-R1`, `M-R2`)**, and **LOW (`L-1`, `L-2`, `L-R1`–`L-R4`)** findings from the pre-production audit and independent pre-deployment review have been resolved locally and verified end-to-end across unit, service, web, API, CSRF, and RBAC regression tests.

---

## 2. Remediated Findings Summary

| ID | Severity | Finding | Implemented Fix |
|---|---|---|---|
| **B-1** | BLOCKER | `orders.view_all` granted `support_agent`, `dispute_officer`, and `finance_staff` permission to mutate order status and record weighments in `apps/orders/services.py`. | Added `"orders.manage": {ADMIN}` in `apps/accounts/roles.py`. Restricted `transition_order()` and `record_weighment()` to `_party_side(user, order) is not None or roles.has_perm(user, "orders.manage")`. Added `can_mutate_order()` and dual-party notifications on admin interventions. Updated `apps/orders/views.py` to return HTTP 403 on `Forbidden` POSTs, and gated mutation forms in `templates/orders/detail.html` (`can_mutate`, `is_party`, `can_assign_transport`). Read-only staff visibility, `payment.verify`, and `dispute.manage` workflows remain intact. |
| **B-2** | BLOCKER | Self-service password recovery stopped at `/auth/recover/` email dispatch (`redirect_to` pointed to `/auth/login/`), with no completion route/UI or backend `PUT /auth/v1/user` handler. | Updated `SupabaseAuthProvider.send_password_reset()` `redirect_to` to `/auth/reset-password/`. Added `templates/auth/reset_password.html` (zero inline `<script>`) and hash-fragment handling in `static/js/app.js` that reads `#access_token` (`type=recovery`), immediately strips the URL hash via `window.history.replaceState()`, keeps the token only in closure memory (never `localStorage`/`sessionStorage`/`console.*`), submits via CSRF-protected JSON `fetch()` to `/auth/reset-password/`, clears input/token state in `finally:`, and redirects to `/auth/login/`. Added backend `accounts.complete_password_reset()` (IP rate-limited, password-validated, non-secret audit logging), web route `/auth/reset-password/`, API route `POST /api/v1/auth/reset-password/`, `SupabaseAuthProvider.complete_password_reset()` (`PUT /auth/v1/user` using `Bearer <recovery_token>` + `apikey`, **never** `SUPABASE_SERVICE_ROLE_KEY`, followed by `sign_out()` revocation), and `LocalDevAuthProvider.issue_recovery_token()` / `complete_password_reset()`. Responses carry `Cache-Control: no-store` and `Referrer-Policy: no-referrer`. |
| **H-1** | HIGH | Local `staticfiles/` was not excluded in `.vercelignore`, risking stale `static/js/app.js` deployment on Vercel. | Added `staticfiles/` to `.vercelignore`. Verified `.\.venv\Scripts\python manage.py collectstatic --noinput --clear` copies all 39 files and produces an identical SHA-256 digest (`4C7C9A43F07999C56C750CB243F310FCE087612A683E1B9B310B596CB8C1F873`) between `static/js/app.js` and `staticfiles/js/app.js`. |
| **M-1** | MEDIUM | `services/db.py::transaction()` did not catch `psycopg.OperationalError` or `psycopg.InterfaceError` during begin/execute/commit, risking unhandled HTTP 500s on serverless DB disconnects. | Wrapped `transaction()`, `get_conn()`, `_run()`, and `close_conn()` in `services/db.py` to close broken connections and raise `DatabaseUnavailable` (HTTP 503) on `(psycopg.OperationalError, psycopg.InterfaceError)` without auto-retrying writes or swallowing `IntegrityError`/`UniqueViolation`. |
| **M-2** | MEDIUM | `config/settings/production.py` did not reject missing or malformed `CSRF_TRUSTED_ORIGINS` (or leading-dot `ALLOWED_HOSTS` wildcards) at startup. | Added startup validation in `config/settings/production.py` requiring non-empty `CSRF_TRUSTED_ORIGINS` where every entry is a strict `https://` origin with host and no wildcard/credentials/path/query/fragment, and rejecting both `*` and leading-dot wildcards (`.vercel.app`) in `ALLOWED_HOSTS`. |
| **M-3** | MEDIUM | `app.schema_migrations` created by `apps/core/management/commands/db_migrate.py` lacked Row Level Security and client-role revocations. | Updated `db_migrate.py` to idempotently execute `ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY` and `REVOKE ALL` from `anon` and `authenticated`, and documented matching SQL in `docs/production-rollout-plan.md`. Verified `staff_svc.system_health_snapshot()` reports `rls_disabled_tables: []` and `failures: []`. |
| **M-4** | MEDIUM | Malformed UUID values submitted in POST/JSON/query parameters could reach PostgreSQL `%s` bindings and fail with `InvalidTextRepresentation` (HTTP 500). | Added `services/ids.py::parse_uuid()` raising `ValidationFailed` (HTTP 400) for non-string/empty/malformed UUID inputs, and applied it prior to SQL across `apps/orders/services.py`, `apps/offers/services.py`, `apps/listings/services.py`, `apps/profiles/services.py`, `apps/accounts/services.py`, `apps/support/services.py`, `apps/market_prices/services.py`, and `apps/notifications/services.py` (with `apps/notifications/views.py` handling `DomainError`). |
| **M-5** | MEDIUM | Deployment and readiness documentation contained stale P0 counts/statuses, omitted new env vars, and showed wildcard `DJANGO_ALLOWED_HOSTS=.vercel.app`. | Updated `docs/vercel-deployment.md`, `docs/production-rollout-plan.md`, and `docs/final-production-readiness-report.md` with exact `DJANGO_ALLOWED_HOSTS` examples, `DJANGO_CSRF_TRUSTED_ORIGINS`, `DJANGO_SECRET_KEY >= 32`, `APP_BASE_URL`, Supabase Auth Redirect URL allowlist (`https://<host>/auth/reset-password/`), `DB_CONNECT_TIMEOUT`, `DB_CONNECTION_OPTIONS`, `WEBPUSH_ALLOWED_HOST_SUFFIXES`, `app.schema_migrations` RLS SQL, `.vercelignore` static-file handling, and updated smoke checks. |
| **L-1** | LOW | `services/auth.py::_decode_jwt()` caught `jwt.PyJWTError` before `jwt.PyJWKClientConnectionError`, mapping JWKS network outages to HTTP 401 instead of 503. | Caught `jwt.PyJWKClientConnectionError` before `jwt.PyJWTError` and raised `AuthUnavailable` (HTTP 503 across API & web middleware); also handled `AuthUnavailable` gracefully in `sign_out()` token inspection. |
| **L-2** | LOW | `config/settings/production.py` allowed weak `SECRET_KEY` values as long as non-empty. | Enforced `len(SECRET_KEY) >= 32` at startup in `config/settings/production.py` (`ImproperlyConfigured`). |
| **M-R1** | MEDIUM | `apps/accounts/services.py::complete_password_reset()` did not check `app.users.account_status == "active"` immediately before updating the password via Supabase `PUT /auth/v1/user`. | Added `verify_recovery_token()` on `SupabaseAuthProvider` and `LocalDevAuthProvider`, and enforced active `account_status == "active"` check in `complete_password_reset()` immediately prior to updating the password; suspended/closed accounts receive a generic 401 rejection, have their recovery session revoked, never trigger `PUT /auth/v1/user`, and write no completion audit event. |
| **M-R2** | MEDIUM | `config/settings/production.py` accepted trailing slashes (`/`) in `DJANGO_CSRF_TRUSTED_ORIGINS`, which Django 5.2 `CsrfViewMiddleware.allowed_origins_exact` stores verbatim without matching browser `Origin` headers. | Changed `config/settings/production.py` check to reject any non-empty `_parsed.path != ""` (including trailing `/`), and verified `CsrfViewMiddleware.allowed_origins_exact` contains exact `https://<host>` entries. |
| **L-R1** | LOW | No explicit test exercised `/auth/reset-password/` or account-changing web forms using `Client(enforce_csrf_checks=True)`. | Added `test_lr1_explicit_csrf_enforcement_web_forms_and_recovery` verifying missing CSRF tokens (403), invalid HTTPS origins (403), and valid CSRF + matching origin (`200`/`302`) across `/auth/reset-password/`, `/account/`, and `/auth/logout/`. |
| **L-R2** | LOW | Supabase HTTP `422` password-policy failures on `PUT /auth/v1/user` mapped to generic `401` instead of a controlled validation error. | Added `PasswordPolicyError` and `_is_password_policy_error()` in `services/auth.py` and mapped `422` `weak_password` / `same_password` / password-rule responses to `ValidationFailed` (HTTP `400`) in `apps/accounts/services.py` without exposing raw Supabase payloads or secrets, preserving `401`/`503` for invalid tokens/outages. |
| **L-R3** | LOW | Verified HTML form invalid-UUID submissions display user-facing validation errors without reaching PostgreSQL. | Confirmed all user and staff HTML POST views catch `DomainError` (`parse_uuid` `ValidationFailed`) and flash user-facing errors without querying SQL (`test_lr3_html_form_invalid_uuid_controlled_errors_and_no_sql`), while DRF API endpoints continue returning HTTP `400`. |
| **L-R4** | LOW | Documentation consistency gaps across `.env.example`, `docs/roles-permissions.md`, and `docs/production-rollout-plan.md`. | Updated `.env.example` (32-char secret / no-trailing-slash notes, optional `DB_CONNECT_TIMEOUT`, `DB_CONNECTION_OPTIONS`, `WEBPUSH_ALLOWED_HOST_SUFFIXES`), `docs/roles-permissions.md` (`orders.manage` vs read-only `orders.view_all`), and `docs/production-rollout-plan.md` (marked historical P0 notes as resolved in P1/P2/P3 and documented no-trailing-slash `DJANGO_CSRF_TRUSTED_ORIGINS`). |

---

## 3. Files Modified & Created During Remediation

### Remediation Code, Templates & Config Files
- **Modified:** `.env.example`, `.vercelignore`, `apps/accounts/roles.py`, `apps/accounts/services.py`, `apps/accounts/views.py`, `apps/api/urls.py`, `apps/api/views.py`, `apps/core/management/commands/db_migrate.py`, `apps/listings/services.py`, `apps/market_prices/services.py`, `apps/notifications/services.py`, `apps/notifications/views.py`, `apps/offers/services.py`, `apps/orders/services.py`, `apps/orders/views.py`, `apps/profiles/services.py`, `apps/support/services.py`, `config/settings/base.py`, `config/settings/production.py`, `config/urls.py`, `docs/final-production-readiness-report.md`, `docs/production-rollout-plan.md`, `docs/roles-permissions.md`, `docs/vercel-deployment.md`, `services/auth.py`, `services/db.py`, `services/ids.py`, `static/js/app.js`, `templates/orders/detail.html`, `tests/test_p1_hardening.py`.
- **Created:** `templates/auth/reset_password.html`, `tests/test_blocker_remediation.py`, `docs/final-blocker-remediation-report.md`, `docs/final-independent-predeployment-review.md`.

*(Cumulative uncommitted P0–P3 + remediation working tree totals: `52` modified tracked files and `31` untracked new files.)*

---

## 4. Verification Results

All checks executed locally in sequence after the final code and test edits:

1. **Focused Blocker & Review Remediation Suite (`.\.venv\Scripts\pytest -v tests/test_blocker_remediation.py`):**
   - **14 passed** in `56.31s` (`exit 0`):
     - `test_b1_order_mutation_rbac_isolation`
     - `test_b2_password_recovery_local_end_to_end_and_security`
     - `test_b2_supabase_password_recovery_provider_contract`
     - `test_h1_static_files_vercelignore_and_whitenoise`
     - `test_m1_db_transaction_operational_and_interface_errors`
     - `test_m2_l2_production_startup_validation`
     - `test_m3_schema_migrations_rls_and_system_health`
     - `test_m4_uuid_validation_before_sql`
     - `test_l1_jwks_connection_error_maps_to_503`
     - `test_mr1_password_recovery_blocks_suspended_and_closed_accounts`
     - `test_mr2_strict_csrf_trusted_origins_and_django_middleware`
     - `test_lr1_explicit_csrf_enforcement_web_forms_and_recovery`
     - `test_lr2_supabase_password_policy_422_error_mapping`
     - `test_lr3_html_form_invalid_uuid_controlled_errors_and_no_sql`
2. **Full Regression Test Suite (`.\.venv\Scripts\pytest -v`):**
   - **67 passed** in `157.10s` (`exit 0`):
     - `tests/test_atomicity.py` (4)
     - `tests/test_auth_security.py` (17)
     - `tests/test_blocker_remediation.py` (14)
     - `tests/test_marketplace_e2e.py` (5)
     - `tests/test_p1_hardening.py` (7)
     - `tests/test_p2_admin_consoles.py` (4)
     - `tests/test_p2_staff_and_fpo.py` (4)
     - `tests/test_p3_workflows.py` (4)
     - `tests/test_rbac_matrix.py` (2)
     - `tests/test_unit.py` (6)
3. **Static Collection & Parity (`.\.venv\Scripts\python manage.py collectstatic --noinput --clear`):**
   - Copied `39` static files (`exit 0`).
   - Verified `static/js/app.js` and `staticfiles/js/app.js` share identical SHA-256 (`4C7C9A43F07999C56C750CB243F310FCE087612A683E1B9B310B596CB8C1F873`).
4. **Linter (`.\.venv\Scripts\ruff check .`):**
   - `All checks passed!` (`exit 0`).
5. **Django System Check (`.\.venv\Scripts\python manage.py check`):**
   - `System check identified no issues (0 silenced).` (`exit 0`).
6. **Diff & Secret Hygiene (`git diff --check` + regex scan of `git diff`):**
   - Clean (`exit 0`); zero real secrets, credentials, JWTs, or database URLs present in the diff.

---

## 5. Remaining Manual Operator Actions Before Production Cutover

1. **Hosted Supabase Database:**
   - Ensure backup/PITR snapshot is healthy.
   - Apply additive `supabase/migrations/0002_revoked_sessions.sql` and ensure `app.schema_migrations` has RLS enabled and `anon`/`authenticated` grants revoked (via `db_migrate` or the SQL documented in `docs/production-rollout-plan.md` Section 3.3).
2. **Supabase Auth URL Configuration:**
   - Add `https://krishi-vyapar.vercel.app/auth/reset-password/` to **Authentication -> URL Configuration -> Redirect URLs**.
3. **Vercel Environment Variables:**
   - Set `DJANGO_SECRET_KEY` (>= 32 random chars), exact `DJANGO_ALLOWED_HOSTS` (no `*` or leading `.`), valid `https://` `DJANGO_CSRF_TRUSTED_ORIGINS`, `APP_BASE_URL=https://krishi-vyapar.vercel.app`, `AUTH_PROVIDER=supabase`, `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, and any optional keys (`SUPABASE_JWT_SECRET`, `SUPABASE_SERVICE_ROLE_KEY`, Web Push VAPID keys).
4. **Git & Vercel Release:**
   - Review `git status` / `git diff`, commit and push to the target release branch, verify Vercel Preview smoke tests, and promote to Production.
