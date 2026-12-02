"""Logical JSON export and restore for PostgreSQL `app` schema (NFR-REL-005)."""
from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError

from services import db

# Ordered respecting foreign-key dependencies
TABLES = [
    "schema_migrations",
    "users",
    "login_attempts",
    "farmer_profiles",
    "buyer_profiles",
    "transporter_profiles",
    "farms",
    "farmer_groups",
    "group_authorisations",
    "facilitator_actions",
    "verification_cases",
    "crops",
    "varieties",
    "units",
    "quality_grades",
    "markets",
    "listings",
    "listing_versions",
    "listing_reports",
    "price_sources",
    "market_prices",
    "price_import_logs",
    "offers",
    "offer_versions",
    "orders",
    "order_events",
    "weighments",
    "transport_jobs",
    "payment_records",
    "notifications",
    "push_subscriptions",
    "notification_failures",
    "support_tickets",
    "ticket_replies",
    "disputes",
    "dispute_notes",
    "data_requests",
    "consents",
    "audit_events",
]


def _encode(v):
    if isinstance(v, (UUID, Decimal)):
        return str(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return v


class Command(BaseCommand):
    help = "Export or restore the PostgreSQL app schema as a portable JSON snapshot."

    def add_arguments(self, parser):
        group = parser.add_mutually_exclusive_group(required=True)
        group.add_argument("--export", metavar="FILE", help="Write JSON snapshot to FILE.")
        group.add_argument("--restore", metavar="FILE", help="Restore JSON snapshot from FILE into an empty schema.")

    def handle(self, *args, **options):
        if options["export"]:
            data = {"tables": {}}
            for t in TABLES:
                rows = db.fetch_all(f"SELECT * FROM app.{t}")
                data["tables"][t] = [{k: _encode(v) for k, v in r.items()} for r in rows]
            Path(options["export"]).write_text(json.dumps(data, indent=2), encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Exported {len(TABLES)} tables to {options['export']}"))
            return

        payload = json.loads(Path(options["restore"]).read_text(encoding="utf-8"))
        tables = payload.get("tables") or {}
        if db.fetch_val("SELECT count(*) FROM app.users"):
            raise CommandError("Refusing to restore into non-empty app.users; truncate or use a clean database first.")
        with db.transaction():
            for t in TABLES:
                rows = tables.get(t) or []
                if not rows:
                    continue
                cols = list(rows[0].keys())
                col_list = ", ".join(cols)
                placeholders = ", ".join(f"%({c})s" for c in cols)
                sql = f"INSERT INTO app.{t} ({col_list}) VALUES ({placeholders}) ON CONFLICT DO NOTHING"
                for r in rows:
                    row_clean = {
                        k: (db.json(v) if isinstance(v, (dict, list)) else v) for k, v in r.items()
                    }
                    db.execute(sql, row_clean)
        self.stdout.write(self.style.SUCCESS(f"Restored snapshot from {options['restore']}"))
