"""Apply versioned SQL migrations in supabase/migrations/*.sql (NFR-MNT-003)."""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand, CommandError

from services import db


class Command(BaseCommand):
    help = "Apply SQL migrations in supabase/migrations/ to PostgreSQL."

    def add_arguments(self, parser):
        parser.add_argument(
            "--dev-auth",
            action="store_true",
            help="Also apply supabase/dev/local_auth.sql (only allowed when AUTH_PROVIDER=local).",
        )

    def handle(self, *args, **options):
        base = Path(settings.BASE_DIR)
        mig_dir = base / "supabase" / "migrations"
        with db.transaction():
            db.execute("CREATE SCHEMA IF NOT EXISTS app")
            db.execute(
                """CREATE TABLE IF NOT EXISTS app.schema_migrations (
                       version text PRIMARY KEY,
                       applied_at timestamptz NOT NULL DEFAULT now()
                   )"""
            )
            db.execute("ALTER TABLE app.schema_migrations ENABLE ROW LEVEL SECURITY")
            db.execute(
                """DO $$
                BEGIN
                  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
                    EXECUTE 'REVOKE ALL ON TABLE app.schema_migrations FROM anon';
                  END IF;
                  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
                    EXECUTE 'REVOKE ALL ON TABLE app.schema_migrations FROM authenticated';
                  END IF;
                END $$;"""
            )
            applied = {r["version"] for r in db.fetch_all("SELECT version FROM app.schema_migrations")}
            for path in sorted(mig_dir.glob("*.sql")):
                if path.name in applied:
                    continue
                self.stdout.write(f"Applying {path.name}...")
                db.execute(path.read_text(encoding="utf-8"))
                db.execute("INSERT INTO app.schema_migrations (version) VALUES (%s)", (path.name,))
                self.stdout.write(self.style.SUCCESS(f"Applied {path.name}"))

            if options["dev_auth"]:
                if settings.AUTH_PROVIDER != "local":
                    raise CommandError("--dev-auth is only permitted when AUTH_PROVIDER=local.")
                dev_sql = base / "supabase" / "dev" / "local_auth.sql"
                db.execute(dev_sql.read_text(encoding="utf-8"))
                self.stdout.write(self.style.SUCCESS("Applied dev/local_auth.sql"))
