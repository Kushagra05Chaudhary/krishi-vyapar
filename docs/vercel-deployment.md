# Vercel Deployment Guide (Hobby Plan — Non-Commercial Caveat)

> **IMPORTANT — Vercel Hobby Eligibility:**
> Vercel Hobby is restricted under Vercel's current Terms of Service (`https://vercel.com/legal/terms`, `https://vercel.com/docs/plans/hobby`) to **non-commercial personal, academic, and demonstration projects**. A commercial agricultural marketplace must not deploy on Vercel Hobby and must evaluate Vercel Pro or an eligible alternative Django/PostgreSQL host.

## Configuration Files
- `api/index.py`: Exposes Django WSGI `application` as `app` for Vercel's `@vercel/python` runtime.
- `vercel.json`: Routes all requests `/(.*)` to `api/index.py`.
- `.vercelignore`: Excludes `.env`, `.env.*`, `.venv/`, `.pgdata/`, `staticfiles/`, and test/cache artifacts so stale locally collected static files are never uploaded to Vercel.
- `config/settings/production.py`: Enforces `DEBUG=False`, `DJANGO_SECRET_KEY` length `>= 32`, `AUTH_PROVIDER=supabase`, explicit non-wildcard `DJANGO_ALLOWED_HOSTS` (no `*` or leading-dot wildcards), non-empty valid `https://` `DJANGO_CSRF_TRUSTED_ORIGINS`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, `LANGUAGE_COOKIE_SECURE=True`, `TRUSTED_CLIENT_IP_HEADERS`, and WhiteNoise static asset serving (`WHITENOISE_USE_FINDERS = True`, `CompressedStaticFilesStorage`).

## Required & Supported Environment Variables in Vercel
Configure these in Vercel Project Settings (never commit real values):
- `DJANGO_SETTINGS_MODULE=config.settings.production`
- `DJANGO_SECRET_KEY` (required; at least 32 random characters — startup fails otherwise)
- `AUTH_PROVIDER=supabase` (required; non-supabase provider is rejected at startup)
- `DATABASE_URL` (required; server-only Supabase PostgreSQL connection string with `sslmode=require`)
- `SUPABASE_URL`, `SUPABASE_ANON_KEY` (required)
- `DJANGO_ALLOWED_HOSTS=krishi-vyapar.vercel.app` (required; comma-separated **exact** hostnames only — `*` and leading-dot wildcards such as `.vercel.app` are rejected at startup)
- `DJANGO_CSRF_TRUSTED_ORIGINS=https://krishi-vyapar.vercel.app` (required; comma-separated valid `https://` origins with no path, query, fragment, or wildcard)
- `APP_BASE_URL=https://krishi-vyapar.vercel.app` (strongly recommended; sets Supabase password recovery `redirect_to` to `https://<host>/auth/reset-password/`)
- `SUPABASE_JWT_SECRET` (recommended/conditional for HS256 projects; optional if project uses ES256/RS256 JWKS), `SUPABASE_JWT_AUDIENCE` (optional, default `authenticated`)
- Optional database tuning: `DB_CONNECT_TIMEOUT` (default `10` seconds), `DB_CONNECTION_OPTIONS` (default `-c search_path=app,public`; note `-c statement_timeout=...` can also be included or set per-transaction)
- Optional staff/feature flags: `SUPABASE_SERVICE_ROLE_KEY` (server-only, only if staff-assisted direct password reset via Admin API is enabled), `WEBPUSH_VAPID_PUBLIC_KEY`, `WEBPUSH_VAPID_PRIVATE_KEY`, `WEBPUSH_CONTACT`, `WEBPUSH_ALLOWED_HOST_SUFFIXES` (optional comma-separated push endpoint hostname allowlist suffixes, e.g. `push.services.mozilla.com,fcm.googleapis.com`).

## Supabase Auth Redirect Allowlist (Password Recovery)
In the Supabase Dashboard (**Authentication -> URL Configuration -> Redirect URLs**), add the exact recovery completion URL:
- `https://krishi-vyapar.vercel.app/auth/reset-password/`
Without this allowlist entry, Supabase Auth falls back to the project Site URL instead of sending recovery links to `/auth/reset-password/`.

## Static Asset Pipeline & Build Notes
- There is no Node/`package.json` frontend bundler. Canonical assets live in `static/` (`static/js/app.js`, `static/css/app.css`, `static/js/sw.js`).
- Because `.vercelignore` excludes `staticfiles/`, Vercel deployments either run `python manage.py collectstatic --noinput` during build or serve `static/` cleanly via WhiteNoise (`WHITENOISE_USE_FINDERS = True`). Never deploy a stale local `staticfiles/` directory.
- Before deploying, verify locally that `python manage.py collectstatic --noinput --clear` succeeds and `static/js/app.js` hash matches `staticfiles/js/app.js`.

## Deployment Checklist & Rollback
1. Run `python manage.py db_migrate` (or manual SQL with `app.schema_migrations` RLS enabled and `anon`/`authenticated` grants revoked) and `seed_reference_data` against Supabase PostgreSQL before switching traffic.
2. Verify `.vercelignore` excludes `staticfiles/` and confirm `/static/js/app.js` serves the current `data-confirm` and `#ftm-reset-password-form` script.
3. Deploy a **Preview Deployment** first and smoke-test `/`, `/prices/`, `/static/js/app.js`, `/api/v1/health/`, login, logout revocation, `/auth/recover/` -> `/auth/reset-password/`, read-only staff 403 on order mutation, and malformed UUID -> HTTP 400.
4. **Rollback:** Use Vercel Dashboard -> Deployments -> Promote previous verified deployment to Production; roll back schema changes only via forward compensating SQL migrations (never drop `app.revoked_sessions` while new code may still run).
