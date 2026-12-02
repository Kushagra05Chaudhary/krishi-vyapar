# Contributing

1. Preserve `Farmer_to_Market_SRS.md` constraints: no second database, no paid services, no file/image uploads in the MVP, and no Django ORM application models.
2. Keep all SQL inside `services/` or `apps/*/services.py` using parameterised `psycopg` queries.
3. Add or update schema changes via sequential files in `supabase/migrations/` and update `apps/core/management/commands/backup_restore.py` if tables change.
4. Record major architectural changes as numbered ADRs in `docs/adr/`.
5. Run `ruff check .` and `pytest -v` before merging.
