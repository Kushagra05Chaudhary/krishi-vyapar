# Vercel Deployment Guide (Hobby Plan — Non-Commercial Caveat)

> **IMPORTANT — Vercel Hobby Eligibility:**
> Vercel Hobby is restricted under Vercel's current Terms of Service (`https://vercel.com/legal/terms`, `https://vercel.com/docs/plans/hobby`) to **non-commercial personal, academic, and demonstration projects**. A commercial agricultural marketplace must not deploy on Vercel Hobby and must evaluate Vercel Pro or an eligible alternative Django/PostgreSQL host.

## Configuration Files
- `api/index.py`: Exposes Django WSGI `application` as `app` for Vercel's `@vercel/python` runtime.
- `vercel.json`: Routes all requests `/(.*)` to `api/index.py`.
- `config/settings/production.py`: Enforces `DEBUG=False`, `AUTH_PROVIDER=supabase`, `SESSION_COOKIE_SECURE=True`, `CSRF_COOKIE_SECURE=True`, and WhiteNoise static asset serving.

## Required Environment Variables in Vercel
Configure these in Vercel Project Settings (never commit real values):
- `DJANGO_SECRET_KEY` (long random string)
- `DJANGO_SETTINGS_MODULE=config.settings.production`
- `DJANGO_ALLOWED_HOSTS=.vercel.app` (plus any custom domain)
- `DJANGO_CSRF_TRUSTED_ORIGINS=https://your-app.vercel.app`
- `DATABASE_URL` (Supabase PostgreSQL connection string — **server-only**)
- `AUTH_PROVIDER=supabase`
- `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JWT_SECRET`
- Optional: `SUPABASE_SERVICE_ROLE_KEY` (only if staff-assisted password reset via Admin API is enabled), `WEBPUSH_VAPID_PUBLIC_KEY`, `WEBPUSH_VAPID_PRIVATE_KEY`, `WEBPUSH_CONTACT`.

## Deployment Checklist & Rollback
1. Run `python manage.py collectstatic --noinput` in build step or verify WhiteNoise serves `/static/`.
2. Ensure `python manage.py db_migrate` and `seed_reference_data` have been applied against Supabase PostgreSQL before switching traffic.
3. Deploy a **Preview Deployment** first and smoke-test `/`, `/prices/`, `/api/v1/health/`, login, and listing creation.
4. **Rollback:** Use Vercel Dashboard -> Deployments -> Promote previous verified deployment to Production; roll back schema changes only via forward compensating SQL migrations.
