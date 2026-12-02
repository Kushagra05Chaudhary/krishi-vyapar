# ADR-0003: LocalDevAuthProvider & Embedded PostgreSQL for Offline Testing

- **Status:** Accepted
- **Context:** Local development and CI/test verification must run reliably without live Supabase credentials or network access.
- **Decision:** Provide `LocalDevAuthProvider` (storing PBKDF2 hashes in an isolated `devauth` schema that is never deployed to Supabase) and `pgserver` integration in tests and `manage.py dev_server`. `config/settings/production.py` raises `ImproperlyConfigured` if `AUTH_PROVIDER != 'supabase'`.
- **Consequences:** Full end-to-end tests—including RLS checks, triggers, and concurrency—run deterministically offline while production remains strictly locked to Supabase Auth.
