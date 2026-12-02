"""Run local development server backed by embedded pgserver (no external DB needed)."""
import os
import sys

from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Start embedded PostgreSQL (pgserver), apply migrations, seed demo data, and run Django runserver."

    def add_arguments(self, parser):
        parser.add_argument("addrport", nargs="?", default="127.0.0.1:8000")
        parser.add_argument("--no-demo", action="store_true")

    def handle(self, *args, **options):
        import pgserver
        from django.conf import settings
        from django.core.management import execute_from_command_line

        pg = pgserver.get_server(str(settings.BASE_DIR / ".pgdata"), cleanup_mode="stop")
        try:
            dsn = pg.get_uri()
            os.environ["DATABASE_URL"] = dsn
            settings.APP_DATABASE_URL = dsn
            call_command("db_migrate", dev_auth=True)
            call_command("seed_reference_data")
            if not options["no_demo"]:
                call_command("seed_demo_data")
            call_command("compile_translations")
            self.stdout.write(self.style.SUCCESS(f"Embedded PostgreSQL ready. Starting server on {options['addrport']}"))
            execute_from_command_line([sys.argv[0], "runserver", options["addrport"], "--noreload"])
        finally:
            from services import db
            db.close_conn()
            pg.cleanup()
