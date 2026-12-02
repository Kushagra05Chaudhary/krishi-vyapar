# ADR-0001: Supabase PostgreSQL Only (No Django ORM Application Tables)

- **Status:** Accepted
- **Context:** `Farmer_to_Market_SRS.md` v1.4 mandates Supabase PostgreSQL as the sole application database and explicitly prohibits Django ORM models for application data (`FR-080`, `3.9.4`).
- **Decision:** Keep `DATABASES = {}` in Django settings, model all application tables in schema `app` via sequential SQL migrations (`supabase/migrations/`), and isolate SQL behind `services/db.py` and `apps/*/services.py` using `psycopg`.
- **Consequences:** Enables full PostgreSQL foreign keys, check constraints, `SELECT ... FOR UPDATE` inventory reservation, immutability triggers, and default-deny RLS while avoiding a second SQLite/ORM database.
