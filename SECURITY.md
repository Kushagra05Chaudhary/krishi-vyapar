# Security Policy

- **Authentication:** Supabase Auth manages password hashing and credential storage in production (`AUTH_PROVIDER=supabase`). `LocalDevAuthProvider` is permitted only in local development/test settings (`config/settings/production.py` refuses to boot with it).
- **Database Access:** Row Level Security is enabled on every `app.*` table with no grants to `anon` or `authenticated`. Django connects with a server-only `DATABASE_URL` and enforces role and object-level checks in the service layer.
- **Secrets:** Never commit `.env`, `DATABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, or `WEBPUSH_VAPID_PRIVATE_KEY` to Git.
- **Reporting:** Report suspected security issues via the repository maintainer or create a restricted issue without posting credentials or PII.
