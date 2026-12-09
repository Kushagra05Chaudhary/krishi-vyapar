"""Logical JSON export and restore for PostgreSQL `app` schema (NFR-REL-005)."""
from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from uuid import UUID

from django.core.management.base import BaseCommand, CommandError
from psycopg import sql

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
    "revoked_sessions",
]

ALLOWED_TABLES = frozenset(TABLES)

SERIAL_TABLES = (
    "login_attempts",
    "facilitator_actions",
    "listing_versions",
    "price_import_logs",
    "offer_versions",
    "order_events",
    "notification_failures",
    "ticket_replies",
    "dispute_notes",
    "consents",
    "audit_events",
)


def _encode(v):
    if isinstance(v, (UUID, Decimal)):
        return str(v)
    if isinstance(v, (datetime, date)):
        return v.isoformat()
    return v


def _schema_columns() -> dict[str, set[str]]:
    rows = db.fetch_all(
        """SELECT table_name, column_name
           FROM information_schema.columns
           WHERE table_schema = 'app'"""
    )
    cols: dict[str, set[str]] = {}
    for row in rows:
        cols.setdefault(row["table_name"], set()).add(row["column_name"])
    return cols


def _validate_restore_payload(payload, schema_cols: dict[str, set[str]]) -> dict[str, list[dict]]:
    if not isinstance(payload, dict) or not isinstance(payload.get("tables"), dict):
        raise CommandError("Invalid backup payload: expected JSON object with a 'tables' mapping.")

    tables = payload["tables"]
    unknown_tables = sorted(set(tables.keys()) - ALLOWED_TABLES)
    if unknown_tables:
        raise CommandError(f"Unknown table(s) in backup payload: {', '.join(unknown_tables)}")

    validated: dict[str, list[dict]] = {}
    for t in TABLES:
        rows = tables.get(t)
        if rows is None:
            continue
        if not isinstance(rows, list):
            raise CommandError(f"Invalid row list for table '{t}'.")
        allowed_cols = schema_cols.get(t, set())
        clean_rows: list[dict] = []
        for idx, r in enumerate(rows):
            if not isinstance(r, dict) or not r:
                raise CommandError(f"Invalid row object in '{t}' at index {idx}.")
            bad_cols = [c for c in r.keys() if not isinstance(c, str) or c not in allowed_cols]
            if bad_cols:
                raise CommandError(f"Disallowed column(s) in '{t}': {', '.join(map(str, bad_cols))}")
            clean_rows.append(r)
        validated[t] = clean_rows
    return validated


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
                query = sql.SQL("SELECT * FROM {}.{}").format(sql.Identifier("app"), sql.Identifier(t))
                rows = db.fetch_all(query)
                data["tables"][t] = [{k: _encode(v) for k, v in r.items()} for r in rows]
            Path(options["export"]).write_text(json.dumps(data, indent=2), encoding="utf-8")
            self.stdout.write(self.style.SUCCESS(f"Exported {len(TABLES)} tables to {options['export']}"))
            return

        try:
            payload = json.loads(Path(options["restore"]).read_text(encoding="utf-8"))
        except (OSError, ValueError) as exc:
            raise CommandError(f"Could not read JSON backup file: {exc}") from exc

        schema_cols = _schema_columns()
        validated_tables = _validate_restore_payload(payload, schema_cols)

        if db.fetch_val("SELECT count(*) FROM app.users"):
            raise CommandError("Refusing to restore into non-empty app.users; truncate or use a clean database first.")

        with db.transaction():
            for t in TABLES:
                rows = validated_tables.get(t) or []
                for r in rows:
                    cols = list(r.keys())
                    stmt = sql.SQL("INSERT INTO {}.{} ({}) VALUES ({}) ON CONFLICT DO NOTHING").format(
                        sql.Identifier("app"),
                        sql.Identifier(t),
                        sql.SQL(", ").join(sql.Identifier(c) for c in cols),
                        sql.SQL(", ").join(sql.Placeholder() for _ in cols),
                    )
                    values = tuple(db.json(r[c]) if isinstance(r[c], (dict, list)) else r[c] for c in cols)
                    db.execute(stmt, values)

            for st in SERIAL_TABLES:
                if st not in schema_cols or "id" not in schema_cols[st]:
                    continue
                seq_stmt = sql.SQL(
                    "SELECT setval(pg_get_serial_sequence(%s, 'id'), "
                    "COALESCE((SELECT MAX(id) FROM {}.{}), 1), "
                    "(SELECT MAX(id) IS NOT NULL FROM {}.{}))"
                ).format(
                    sql.Identifier("app"),
                    sql.Identifier(st),
                    sql.Identifier("app"),
                    sql.Identifier(st),
                )
                db.execute(seq_stmt, (f"app.{st}",))

        self.stdout.write(self.style.SUCCESS(f"Restored snapshot from {options['restore']}"))
