# PostgreSQL Row Level Security (RLS) Policies

In Supabase, the `anon` and `authenticated` database roles power the client-facing PostgREST Data API. To prevent direct client tampering, privilege escalation, or leaking private farmer profiles/offers:

1. **Default Deny RLS:** Every table in schema `app` runs:
   ```sql
   ALTER TABLE app.<table> ENABLE ROW LEVEL SECURITY;
   ```
   No `CREATE POLICY` statements are granted for `anon` or `authenticated`.
2. **Schema & Table Revocations:** `REVOKE ALL ON SCHEMA app FROM anon, authenticated;` and `REVOKE ALL ON ALL TABLES IN SCHEMA app FROM anon, authenticated;`.
3. **Trusted Server Access:** Django connects using the privileged PostgreSQL role via server-only `DATABASE_URL` and enforces role, ownership, and object-level rules in `apps/*/services.py`.
4. **Verification:** Tested automatically in `tests/test_auth_security.py::test_postgresql_rls_default_deny_for_anon_and_authenticated`.
