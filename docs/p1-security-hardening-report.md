# Krishi Vyapar — P1 Security & Reliability Hardening Report

## 1. Completed P1 Tasks

| Task | Summary of Changes | Key Files |
|---|---|---|
| **P1.1** API Pagination Validation | Added `parse_pagination()` (HTTP 400 `ValidationFailed` on malformed, boolean, float, non-integer, negative, zero, or oversized `limit`/`offset`) and defense-in-depth `clamp_pagination()` in list services. | `services/pagination.py`, `apps/api/views.py`, `apps/audit/services.py`, `apps/listings/services.py`, `apps/market_prices/services.py`, `apps/notifications/services.py`, `apps/offers/services.py`, `apps/orders/services.py`, `apps/profiles/services.py` |
| **P1.2** Backup/Restore SQL Safety | Replaced f-string SQL with `psycopg.sql.Identifier` & parameterized placeholders; added strict table allowlist (`ALLOWED_TABLES`, including `revoked_sessions`) and live `information_schema.columns` column allowlist before executing SQL; added post-restore `setval(...)` resets for all 11 `bigserial` tables inside the restore transaction. | `apps/core/management/commands/backup_restore.py` |
| **P1.3** CSV Formula Injection | Added `sanitize_csv_cell()` / `sanitize_csv_row()` prefixing leading `=`, `+`, `-`, `@` (including after leading whitespace/control chars) and leading `\t`/`\r`/`\n` with `'`, preserving numbers and Unicode text; applied to all 4 datasets in `staff_svc.export_csv()`. | `services/csv_safe.py`, `apps/staff/services.py` |
| **P1.4** PgBouncer Compatibility | Configured `DB_PREPARE_THRESHOLD = None`, `DB_CONNECT_TIMEOUT`, and `DB_CONNECTION_OPTIONS` in base settings and wired `prepare_threshold=getattr(settings, "DB_PREPARE_THRESHOLD", None)` into `services/db.py::get_conn()` so Supabase PgBouncer/Supavisor transaction pooling and local PostgreSQL both work reliably without prepared-statement collisions. | `config/settings/base.py`, `services/db.py` |
| **P1.5** Production Security Settings, Cookies & Strict Script CSP | Removed inline `onclick` confirm handlers across templates in favor of declarative `data-confirm` + delegated listener in `static/js/app.js`; added `SecurityHeadersMiddleware` (`Content-Security-Policy` with `script-src 'self'`, `frame-ancestors 'none'`, `object-src 'none'`; `Permissions-Policy`); centralized `ftm_lang` cookie helper `set_language_cookie()` with `httponly=True`, `samesite="Lax"`, and `LANGUAGE_COOKIE_SECURE=True` in production; enforced explicit `DJANGO_ALLOWED_HOSTS` (no `*`) and `SECURE_HSTS_INCLUDE_SUBDOMAINS=True` in production. | `apps/core/middleware.py`, `apps/core/views.py`, `apps/accounts/views.py`, `config/settings/base.py`, `config/settings/production.py`, `static/js/app.js`, `templates/buyer/offer_detail.html`, `templates/farmer/listing_detail.html`, `templates/farmer/offer_detail.html` |
| **P1.6** Login-Attempt Storage & Throttling | Fixed dual-row counting bug in `services/auth.py::recent_failures()` (`max(id_failures, ip_failures)` so 1 failed attempt counts as 1, enforcing the intended 5-failure / 15-minute lockout); added `prune_login_attempts()` (`LOGIN_ATTEMPT_RETENTION_HOURS = 24`) executed atomically inside `record_attempt()`. | `services/auth.py`, `config/settings/base.py` |
| **P1.7** Narrow Broad Exceptions & 503 Handling | Narrowed `ListingDetailAPIView.get` catch to `(Forbidden, NotFound)` so `DatabaseUnavailable` returns 503 instead of 404; narrowed `apps/core/context_processors.py`, `apps/listings/services.py::search`, and `apps/notifications/services.py`; moved `ServiceUnavailableMiddleware` ahead of `SupabaseSessionMiddleware` and caught `(DatabaseUnavailable, AuthUnavailable)` inside `SupabaseSessionMiddleware` via shared `render_service_unavailable()` so web DB/auth outages during session verification return HTTP 503 cleanly. | `apps/api/views.py`, `apps/core/context_processors.py`, `apps/core/middleware.py`, `apps/accounts/middleware.py`, `apps/listings/services.py`, `apps/notifications/services.py`, `config/settings/base.py` |

---

## 2. Verification Results
Executed sequentially after the final P1 edit:
- **Focused P1 tests (`.\.venv\Scripts\pytest -v tests/test_p1_hardening.py`):** **7 passed** in `43.50s` (`exit 0`).
- **Full suite (`.\.venv\Scripts\pytest -v`):** **39 passed** in `92.08s` (`test_atomicity.py`: 4, `test_auth_security.py`: 17, `test_marketplace_e2e.py`: 5, `test_p1_hardening.py`: 7, `test_unit.py`: 6; `exit 0`).
- **Linter (`.\.venv\Scripts\ruff check .`):** **All checks passed!** (`exit 0`).
- **Django system check (`.\.venv\Scripts\python manage.py check`):** **System check identified no issues (0 silenced).** (`exit 0`).
- **Diff check (`git diff --check`):** **clean** (`exit 0`).

---

## 3. Configuration Notes & Residual Risks
- **CSP `style-src` Temporary Exception:** Templates currently use inline `style="..."` attributes for layout grid/spacing alongside `/static/css/app.css`. Therefore `style-src 'self' 'unsafe-inline'` is retained while **`script-src` is strictly `'self'` with zero `'unsafe-inline'`**. Removing inline `style="..."` attributes in templates can later allow dropping `'unsafe-inline'` from `style-src`.
- **PgBouncer Recommendation:** `DB_PREPARE_THRESHOLD = None` is safe for both Supabase Transaction-mode pooler (port `6543`) and Session-mode/Direct connections (port `5432`). Serverless Vercel functions should use the Supabase transaction pooler URI (`sslmode=require`) to stay within connection limits.
- **Residual items carried into P2/P3:**
  - Web Push SSRF protections and URL/DNS validation (`P3.4`).
  - Password reset email vs temporary password flow (`P3.3`).
  - Staff portal modules (`P2.1`–`P2.7`) and FPO functional fixes (`P2.8`).
