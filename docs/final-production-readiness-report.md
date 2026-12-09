# Krishi Vyapar — Final Production Readiness Report

> **Execution Boundary:** All code, migrations, tests, and documentation in this repository were implemented and verified locally against embedded PostgreSQL (`pgserver`) and `LocalDevAuthProvider` / offline-mocked Supabase Auth. **No** changes were committed, pushed, deployed to Vercel, or applied to hosted Supabase Production databases.

---

## 1. Completed Work Summary

### Phase 2 — Consolidated P0 Security Controls (Verified & Reviewed)
- **P0.1 Supabase JWT Session Revocation:** Added `supabase/migrations/0002_revoked_sessions.sql` (`app.revoked_sessions` with `revoked_sessions_expires_idx`, RLS enabled, zero client policies, `anon`/`authenticated` privileges revoked) and wired fail-closed revocation checks into `SupabaseAuthProvider.verify()` and `sign_out()` in `services/auth.py`.
- **P0.2 Client IP Spoofing Hardening:** Created `services/client_ip.py` (`TRUSTED_CLIENT_IP_HEADERS = ()` in dev/test; `("HTTP_X_VERCEL_FORWARDED_FOR", "HTTP_X_REAL_IP")` in `config/settings/production.py`), ignoring arbitrary `X-Forwarded-For` headers across web/API login, recovery, and registration auto-login.
- **P0.3 Staff User Directory & Anti-Enumeration:** Added `users.view` permission (`{support_agent, admin}`), masked emails via `mask_email()`, and restricted email `ILIKE` search to `roles.manage` (`admin` only).
- **P0.4 Atomic Database Writes & Race Handling:** Wrapped multi-step database writes and `audit.record()` calls inside `with db.transaction():` across `accounts`, `profiles`, `support`, `orders`, `listings`, `market_prices`, and `catalog`, returning HTTP 409 `Conflict` on `db.UniqueViolation` in `accounts.register()`.
- **P0.5 FPO Order Scope & Deduplication:** Replaced unrestricted join in `orders.list_for_user` with a parameterized `WHERE EXISTS (...)` semi-join enforcing active `respond_offers` authorization in the operator's groups.

### Part 4 — P1 Security & Reliability Hardening (`docs/p1-security-hardening-report.md`)
- **P1.1 API Pagination Validation:** Created `services/pagination.py` (`parse_pagination()` raising HTTP 400 on malformed/negative/zero/oversized parameters + `clamp_pagination()` defense-in-depth in service queries).
- **P1.2 Backup/Restore SQL Safety:** Hardened `apps/core/management/commands/backup_restore.py` with `psycopg.sql.Identifier`, `ALLOWED_TABLES` (including `revoked_sessions`), live `information_schema.columns` column allowlisting, and transactional `setval(...)` resets on all 11 `bigserial` tables.
- **P1.3 CSV Formula Injection:** Created `services/csv_safe.py` and applied `sanitize_csv_row()` across all datasets in `apps/staff/services.py::export_csv()`.
- **P1.4 PgBouncer Compatibility:** Configured `DB_PREPARE_THRESHOLD = None` in `config/settings/base.py` and `services/db.py::get_conn()` for Supabase transaction-mode pooling compatibility while keeping local PostgreSQL identical.
- **P1.5 Production Security Settings, Cookies & CSP:** Replaced inline `onclick` confirm handlers with declarative `data-confirm` + `static/js/app.js`; added `SecurityHeadersMiddleware` enforcing strict `script-src 'self'` CSP and `Permissions-Policy`; centralized `set_language_cookie()` (`HttpOnly`, `SameSite=Lax`, `Secure` in production); disallowed `ALLOWED_HOSTS=['*']` and enabled `SECURE_HSTS_INCLUDE_SUBDOMAINS=True` in `config/settings/production.py`.
- **P1.6 Login-Attempt Storage & Throttling:** Fixed dual-row failure over-counting in `services/auth.py::recent_failures()` (`max(id_failures, ip_failures)`) and added `prune_login_attempts()` (`LOGIN_ATTEMPT_RETENTION_HOURS = 24`) inside `record_attempt()`.
- **P1.7 Narrowed Exception Handling & Middleware 503:** Replaced broad `except Exception:` handlers across API, context processor, listing search, and notifications; caught `(DatabaseUnavailable, AuthUnavailable)` directly inside `SupabaseSessionMiddleware` via `render_service_unavailable()` so web outages return HTTP 503 instead of HTTP 500.

### Part 5 — P2 Staff Administration & FPO Follow-Up (`docs/p2-staff-admin-completion-report.md`)
- **P2.1 Verification Inspector:** `/staff/verifications/<uuid:subject_uid>/` (`verification.review`) displaying masked applicant dossier, role profiles/farms/groups, verification history, audit trail, and guard against modifying staff accounts.
- **P2.2 Staff Orders & Offers Console:** Read-only `/staff/orders/`, `/staff/orders/<uuid:order_id>/`, `/staff/offers/`, and `/staff/offers/<uuid:offer_id>/` (`orders.view_all`, `offers.view_all`) with search, filters, pagination, and immutable views (`POST` -> 403).
- **P2.3 Transport & Delivery Console:** `/staff/transport/` separating `transport.view` from audited `transport.assign` reassignments (requiring intervention reason, preserving `order_events` and blocking delivered/cancelled reassignments).
- **P2.4 Profile Directory & Controlled Corrections:** `/staff/profiles/` and `/staff/profiles/<uuid:uid>/` separating `profiles.view` from audited, allowlisted `profiles.correct` (preserving `before`/`after` values and never altering `role` or `verification_status`).
- **P2.5 Consent & Data-Request Console:** `/staff/consents/` separating `consents.view` from `data_requests.manage`, requiring rejection notes and revoking push subscriptions on closure.
- **P2.6 Enhanced Audit Log Explorer:** Filterable, paginated `/staff/audit/` (`audit.view`, `admin` only) with `POST` blocked and sensitive keys scrubbed.
- **P2.7 Read-Only System Health & Schema Dashboard:** `/staff/system/` (`system.health`, `admin` only) running fixed read-only SQL under `3000ms` timeout without exposing credentials/DSN.
- **P2.8 FPO Functional Follow-Up:** Deduplicated `profiles.authorised_farmers` (`DISTINCT`), added `offers.list_for_fpo` (`respond_offers` scope) for API/web offers, and fixed FPO order action identity (`_party_side`) for weighment acks, notifications, and `on_behalf_of` audit attribution.

### Part 6 — P3 Improvements (`docs/language-legal-review.md`)
- **P3.1 FPO Offers Verification:** Confirmed and regression-tested cross-group offer detail/counter/reject isolation.
- **P3.2 Transporter Onboarding & API:** Added `transporter_profile_completeness()`, automatic initial pending verification case creation, honest status/completeness banners on `/transporter/dashboard/` and `/transporter/profile/`, and ownership-enforced REST endpoints `/api/v1/profiles/transporter/` and `/api/v1/transporter/jobs/<uuid:job_id>/status/`.
- **P3.3 Secure Account Recovery:** Added rate-limited, non-revealing `/auth/recover/` & `POST /api/v1/auth/recover/`, preferred staff `recover_email` workflow, safe fallback notice when `SUPABASE_SERVICE_ROLE_KEY` is unconfigured, and `AuthUnavailable` network-timeout handling on Admin API calls.
- **P3.4 Secure Web Push:** Created `services/webpush_safe.py` blocking non-HTTPS, IP literals, loopback/private/link-local/metadata endpoints, embedded credentials, non-443 ports, and DNS rebinding at send time; blocked cross-user active subscription hijacking; automatically revoked push subscriptions on account suspension or closure.
- **P3.5 Language & Legal Review:** Updated `templates/pages/privacy.html` to disclose logout `session_id` revocation metadata and masked staff emails; documented translation inventory and external legal review items in `docs/language-legal-review.md`.

### Final Pre-Production Blocker Remediation (`docs/final-blocker-remediation-report.md`)
- **B-1 Order Mutation RBAC Bypass:** Separated read-only `orders.view_all` (`{support_agent, dispute_officer, finance_staff, admin}`) from mutation-level `orders.manage` (`{admin}`) in `apps/accounts/roles.py`, `apps/orders/services.py` (`transition_order`, `record_weighment`, `can_mutate_order`, dual-party notifications on admin intervention), `apps/orders/views.py` (HTTP 403 on forbidden `POST`), and `templates/orders/detail.html` (hide mutation forms from read-only viewers).
- **B-2 Supabase Password Recovery Completion:** Completed end-to-end password recovery with `redirect_to` -> `/auth/reset-password/`, `templates/auth/reset_password.html`, `static/js/app.js` fragment extraction + immediate `history.replaceState` cleanup + memory-only token submission, CSRF-protected `POST /auth/reset-password/` & `POST /api/v1/auth/reset-password/` endpoints with `Cache-Control: no-store` & `Referrer-Policy: no-referrer`, and `SupabaseAuthProvider.complete_password_reset()` calling `PUT /auth/v1/user` with the user's recovery JWT (never `SUPABASE_SERVICE_ROLE_KEY`) followed by immediate session revocation.
- **H-1 Vercel Static File Deployment:** Excluded `staticfiles/` in `.vercelignore` so stale local builds are never deployed to Vercel; verified `collectstatic --noinput --clear` SHA-256 parity for `static/js/app.js`.
- **M-1 Database Transaction Error Handling:** Wrapped `services/db.py::transaction()`, `get_conn()`, `_run()`, and `close_conn()` to catch `(psycopg.OperationalError, psycopg.InterfaceError)` and fail closed via `DatabaseUnavailable` (HTTP 503) without auto-retrying writes or swallowing `IntegrityError`/`UniqueViolation`.
- **M-2 & L-2 Production Startup Validation:** Enforced `len(DJANGO_SECRET_KEY) >= 32`, explicit non-wildcard `DJANGO_ALLOWED_HOSTS` (rejecting `*` and leading-dot wildcards), and non-empty valid `https://` `DJANGO_CSRF_TRUSTED_ORIGINS` at startup in `config/settings/production.py`.
- **M-3 Migration Table RLS:** Enabled Row Level Security and idempotently revoked `anon`/`authenticated` grants on `app.schema_migrations` in `apps/core/management/commands/db_migrate.py`.
- **M-4 Strict UUID Input Validation:** Added `services/ids.py::parse_uuid()` and applied it before SQL execution across service functions in `orders`, `offers`, `listings`, `profiles`, `accounts`, `support`, `market_prices`, and `notifications`.
- **M-5 Documentation Accuracy:** Updated `docs/vercel-deployment.md`, `docs/production-rollout-plan.md`, and `docs/final-production-readiness-report.md` to reflect all current permissions, environment variables, static asset handling, recovery redirect allowlists, and verification results.
- **L-1 JWKS Availability Error Mapping:** Caught `jwt.PyJWKClientConnectionError` before `jwt.PyJWTError` in `services/auth.py::_decode_jwt()` and mapped it to `AuthUnavailable` (HTTP 503 instead of 401).

---

## 2. Database Migrations Created
- `supabase/migrations/0002_revoked_sessions.sql` — Additive migration creating `app.revoked_sessions`, `revoked_sessions_expires_idx`, enabling RLS, and revoking `anon`/`authenticated` grants.
- Note: `apps/core/management/commands/db_migrate.py` also ensures `app.schema_migrations` has RLS enabled and `anon`/`authenticated` grants revoked.

---

## 3. Verification Results
Run sequentially after all code, test, and documentation changes:
- **`.\.venv\Scripts\pytest -v`:** **67 passed** (`exit 0`):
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
- **`.\.venv\Scripts\ruff check .`:** **All checks passed!** (`exit 0`).
- **`.\.venv\Scripts\python manage.py check`:** **System check identified no issues (0 silenced).** (`exit 0`).
- **`git diff --check`:** **clean** (`exit 0`).
- **Frontend Build Note:** There is no `package.json`, Node build pipeline, or TypeScript toolchain in this project; static assets live in `static/`, `.vercelignore` excludes stale `staticfiles/`, and WhiteNoise (`WHITENOISE_USE_FINDERS = True`, `CompressedStaticFilesStorage`) serves `/static/`.

---

## 4. Staff Portal Routes & Permissions (`apps/accounts/roles.py`, `config/urls.py`)
All 12 roles verified programmatically in `tests/test_rbac_matrix.py`, with `orders.manage` vs `orders.view_all` additionally verified in `tests/test_blocker_remediation.py`:
- `/staff/` — any `STAFF_ROLES` (`role_required`)
- `/staff/verifications/` & `/staff/verifications/<uuid:subject_uid>/` — `verification.review` (`verification_staff`, `admin`)
- `/staff/listings/` — `listing.moderate` (`listing_moderator`, `admin`)
- `/staff/prices/` — `price.manage` (`price_manager`, `admin`)
- `/staff/reference/` — `reference.manage` (`price_manager`, `listing_moderator`, `admin`)
- `/staff/orders/` & `/staff/orders/<uuid:order_id>/` — `orders.view_all` (`support_agent`, `dispute_officer`, `finance_staff`, `admin`) — strictly read-only; non-party order status/weighment mutation requires `orders.manage` (`admin` only)
- `/staff/offers/` & `/staff/offers/<uuid:offer_id>/` — `offers.view_all` (`support_agent`, `dispute_officer`, `admin`)
- `/staff/transport/` — `transport.view` (`support_agent`, `dispute_officer`, `admin`); assignments require `transport.assign` (`support_agent`, `admin`)
- `/staff/profiles/` & `/staff/profiles/<uuid:uid>/` — `profiles.view` (`support_agent`, `verification_staff`, `dispute_officer`, `admin`); corrections require `profiles.correct` (`support_agent`, `admin`)
- `/staff/consents/` — `consents.view` (`support_agent`, `dispute_officer`, `admin`); decisions require `data_requests.manage` (`support_agent`, `admin`)
- `/staff/support/` — `support.manage` (`support_agent`, `admin`)
- `/staff/disputes/` — `dispute.manage` (`dispute_officer`, `admin`)
- `/staff/payments/` — `payment.verify` (`finance_staff`, `admin`)
- `/staff/users/` — `users.view` (`support_agent`, `admin`); role/status changes require `roles.manage` (`admin`), recovery requires `account.recover` (`support_agent`, `admin`)
- `/staff/audit/` — `audit.view` (`admin`)
- `/staff/system/` — `system.health` (`admin`)
- `/staff/export/` — `reports.export` (`admin`, `finance_staff`)

---

## 5. Production Environment, Rollout, Rollback & Known Limitations
- **Required Production Variables (Placeholders Only):** `DJANGO_SETTINGS_MODULE=config.settings.production`, `DJANGO_SECRET_KEY` (>= 32 chars), `AUTH_PROVIDER=supabase`, `DATABASE_URL` (Supabase pooler URI with `sslmode=require`), `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `DJANGO_ALLOWED_HOSTS` (exact hostnames, no `*`/leading-dot wildcards), `DJANGO_CSRF_TRUSTED_ORIGINS` (valid `https://` origins); recommended `APP_BASE_URL` (plus Supabase Auth Redirect URL allowlist `https://<host>/auth/reset-password/`), `SUPABASE_JWT_SECRET` / `SUPABASE_JWT_AUDIENCE`, and optional `SUPABASE_SERVICE_ROLE_KEY`, `DB_CONNECT_TIMEOUT`, `DB_CONNECTION_OPTIONS`, `WEBPUSH_VAPID_PUBLIC_KEY`, `WEBPUSH_VAPID_PRIVATE_KEY`, `WEBPUSH_CONTACT`, `WEBPUSH_ALLOWED_HOST_SUFFIXES`.
- **Deployment Sequence & Rollback (`docs/production-rollout-plan.md`):** Confirm recoverable Supabase backup -> apply additive `supabase/migrations/0002_revoked_sessions.sql` & verify `app.schema_migrations` RLS -> deploy Vercel Preview -> promote to Production -> smoke-test logout JWT revocation, recovery flow, static JS delivery, and UUID/RBAC hardening. On rollback, revert Vercel deployment only and **do not drop `app.revoked_sessions`**.
- **Known Limitations & External Decisions:**
  1. **CSP `style-src 'unsafe-inline'`:** Retained because templates use inline `style="..."` layout attributes (`script-src` is strictly `'self'`).
  2. **Orphaned Auth User on DB Failure During Registration / Concurrent First Buyer Cases:** Documented in `docs/production-rollout-plan.md` Part 2.
  3. **Vercel Plan Eligibility:** Vercel Hobby is restricted to non-commercial use; commercial deployment requires Vercel Pro or an eligible alternative Django/PostgreSQL host.
  4. **Legal & Localization Sign-off:** DPDP Act 2023 notice finalization, statutory Grievance Officer contact, retention schedules, `makemessages` updates for P1–remediation strings, and optional Marathi (`mr`) translation (`docs/language-legal-review.md`).
  5. **Manual Hosted Actions:** Applying `0002_revoked_sessions.sql`, enabling `app.schema_migrations` RLS in Supabase if `0001_init.sql` was run manually earlier, configuring Supabase Redirect URLs & Vercel env vars (`DJANGO_SECRET_KEY >= 32`, `DJANGO_ALLOWED_HOSTS`, `DJANGO_CSRF_TRUSTED_ORIGINS`, `APP_BASE_URL`), committing, pushing, and deploying to Vercel remain manual operator steps outside this task.
