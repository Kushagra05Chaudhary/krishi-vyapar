"""Staff dashboard metrics and audited operational CSV exports (FR-079, FR-080, FR-083)."""
from __future__ import annotations

import csv
import io
from pathlib import Path

import django
from django.conf import settings
from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from apps.core.management.commands.backup_restore import TABLES as EXPECTED_APP_TABLES
from services import db
from services.csv_safe import sanitize_csv_row
from services.errors import Forbidden, ValidationFailed


def dashboard_metrics(staff) -> dict:
    if not roles.is_staff(staff):
        raise Forbidden(_("Staff access required."))
    metrics = {}
    if roles.has_perm(staff, "verification.review"):
        metrics["pending_verifications"] = int(
            db.fetch_val("SELECT count(*) FROM app.users WHERE verification_status = 'pending'") or 0
        )
    if roles.has_perm(staff, "listing.moderate"):
        metrics["open_listing_reports"] = int(
            db.fetch_val("SELECT count(*) FROM app.listing_reports WHERE status = 'open'") or 0
        )
        metrics["active_listings"] = int(
            db.fetch_val("SELECT count(*) FROM app.listings WHERE status IN ('active','partially_reserved')") or 0
        )
    if roles.has_perm(staff, "support.manage"):
        metrics["open_tickets"] = int(
            db.fetch_val("SELECT count(*) FROM app.support_tickets WHERE status IN ('open','in_progress')") or 0
        )
    if roles.has_perm(staff, "dispute.manage"):
        metrics["open_disputes"] = int(
            db.fetch_val("SELECT count(*) FROM app.disputes WHERE status IN ('open','under_review')") or 0
        )
    if roles.has_perm(staff, "payment.verify"):
        metrics["pending_payments"] = int(
            db.fetch_val("SELECT count(*) FROM app.payment_records WHERE status = 'self_reported'") or 0
        )
    if roles.has_perm(staff, "data_requests.manage"):
        metrics["open_data_requests"] = int(
            db.fetch_val("SELECT count(*) FROM app.data_requests WHERE status = 'open'") or 0
        )
    if roles.has_perm(staff, "notifications.failures"):
        metrics["notification_failures"] = int(
            db.fetch_val("SELECT count(*) FROM app.notification_failures") or 0
        )
    return metrics


def export_csv(staff, dataset: str) -> tuple[str, str]:
    """Export bounded operational CSV report with audit logging (FR-083)."""
    if not roles.has_perm(staff, "reports.export"):
        raise Forbidden(_("You do not have permission to export operational reports."))
    buf = io.StringIO()
    w = csv.writer(buf)
    if dataset == "orders":
        w.writerow(["reference", "status", "payment_status", "quantity", "crop_id", "district", "created_at"])
        rows = db.fetch_all(
            """SELECT reference, status, payment_status, quantity, terms_snapshot->>'crop_id' AS crop_id,
                      terms_snapshot->>'pickup_district' AS district, created_at
               FROM app.orders ORDER BY created_at DESC LIMIT 2000"""
        )
        for r in rows:
            w.writerow(
                sanitize_csv_row(
                    [
                        r["reference"],
                        r["status"],
                        r["payment_status"],
                        r["quantity"],
                        r["crop_id"],
                        r["district"],
                        r["created_at"].isoformat(),
                    ]
                )
            )
    elif dataset == "listings":
        w.writerow(["id", "crop_id", "quantity", "available_quantity", "unit_id", "district", "status", "created_at"])
        for r in db.fetch_all("SELECT * FROM app.listings ORDER BY created_at DESC LIMIT 2000"):
            w.writerow(
                sanitize_csv_row(
                    [
                        r["id"],
                        r["crop_id"],
                        r["quantity"],
                        r["available_quantity"],
                        r["unit_id"],
                        r["district"],
                        r["status"],
                        r["created_at"].isoformat(),
                    ]
                )
            )
    elif dataset == "market_prices":
        w.writerow(["id", "crop_id", "market_id", "observed_on", "min_paise", "modal_paise", "max_paise",
                    "unit_id", "status"])
        for r in db.fetch_all("SELECT * FROM app.market_prices ORDER BY observed_on DESC LIMIT 2000"):
            w.writerow(
                sanitize_csv_row(
                    [
                        r["id"],
                        r["crop_id"],
                        r["market_id"],
                        r["observed_on"].isoformat(),
                        r["min_paise"],
                        r["modal_paise"],
                        r["max_paise"],
                        r["unit_id"],
                        r["status"],
                    ]
                )
            )
    elif dataset == "verifications":
        w.writerow(["uid", "username", "role", "verification_status", "account_status", "created_at"])
        for r in db.fetch_all("SELECT * FROM app.users ORDER BY created_at DESC LIMIT 2000"):
            w.writerow(
                sanitize_csv_row(
                    [
                        r["uid"],
                        r["username"],
                        r["role"],
                        r["verification_status"],
                        r["account_status"],
                        r["created_at"].isoformat(),
                    ]
                )
            )
    else:
        raise ValidationFailed(_("Unknown report dataset."))

    audit.record(staff["uid"], "report.export", "report", dataset, {"dataset": dataset})
    return f"ftm-{dataset}.csv", buf.getvalue()


def system_health_snapshot(staff) -> dict:
    """Return read-only health, migration, RLS, and schema status (never exposes secrets or DSN)."""
    if not roles.has_perm(staff, "system.health"):
        raise Forbidden(_("Only administrators may inspect system health."))

    mig_dir = Path(settings.BASE_DIR) / "supabase" / "migrations"
    repo_migrations = sorted(p.name for p in mig_dir.glob("*.sql"))

    with db.transaction():
        db.execute("SET LOCAL statement_timeout = '3000ms'")
        db_ok = db.fetch_val("SELECT 1") == 1
        pg_version = db.fetch_val("SELECT current_setting('server_version')") or "unknown"

        applied_rows = db.fetch_all("SELECT version, applied_at FROM app.schema_migrations ORDER BY applied_at")
        applied_names = {r["version"] for r in applied_rows}
        pending_migrations = [m for m in repo_migrations if m not in applied_names]

        table_rows = db.fetch_all(
            """SELECT c.relname AS table_name, c.relrowsecurity AS rls_enabled
               FROM pg_class c
               JOIN pg_namespace n ON n.oid = c.relnamespace
               WHERE n.nspname = 'app' AND c.relkind = 'r'
               ORDER BY c.relname"""
        )
        present_tables = {r["table_name"]: bool(r["rls_enabled"]) for r in table_rows}
        expected_set = set(EXPECTED_APP_TABLES)
        missing_tables = sorted(expected_set - set(present_tables))
        rls_disabled_tables = sorted(t for t, enabled in present_tables.items() if not enabled)

        client_grants = db.fetch_all(
            """SELECT table_name, grantee, privilege_type
               FROM information_schema.role_table_grants
               WHERE table_schema = 'app' AND grantee IN ('anon', 'authenticated')
               ORDER BY table_name, grantee"""
        )

        approx_rows = db.fetch_all(
            """SELECT relname AS table_name, n_live_tup::bigint AS approx_rows
               FROM pg_stat_user_tables
               WHERE schemaname = 'app'
               ORDER BY n_live_tup DESC, relname
               LIMIT 20"""
        )
        operational_counts = {
            "open_data_requests": int(db.fetch_val("SELECT count(*) FROM app.data_requests WHERE status = 'open'") or 0),
            "notification_failures": int(db.fetch_val("SELECT count(*) FROM app.notification_failures") or 0),
            "active_revoked_sessions": int(
                db.fetch_val("SELECT count(*) FROM app.revoked_sessions WHERE expires_at > now()") or 0
            ),
        }

    warnings = []
    failures = []
    if pending_migrations:
        failures.append(f"Unapplied SQL migrations: {', '.join(pending_migrations)}")
    if missing_tables:
        failures.append(f"Missing expected schema tables: {', '.join(missing_tables)}")
    if rls_disabled_tables:
        failures.append(f"Tables without Row Level Security: {', '.join(rls_disabled_tables)}")
    if client_grants:
        failures.append(f"Unexpected client role grants on schema app ({len(client_grants)})")
    if operational_counts["notification_failures"] > 0:
        warnings.append(f"{operational_counts['notification_failures']} notification delivery failure(s) logged.")
    if operational_counts["open_data_requests"] > 0:
        warnings.append(f"{operational_counts['open_data_requests']} open privacy/data request(s) awaiting review.")

    return {
        "db_ok": db_ok,
        "pg_version": pg_version.split(" ")[0],
        "django_version": django.get_version(),
        "auth_provider": settings.AUTH_PROVIDER,
        "debug": bool(settings.DEBUG),
        "db_prepare_threshold": getattr(settings, "DB_PREPARE_THRESHOLD", None),
        "csp_enabled": bool(getattr(settings, "CONTENT_SECURITY_POLICY", "")),
        "webpush_enabled": bool(getattr(settings, "WEBPUSH_VAPID_PUBLIC_KEY", "") and getattr(settings, "WEBPUSH_VAPID_PRIVATE_KEY", "")),
        "applied_migrations": applied_rows,
        "pending_migrations": pending_migrations,
        "table_count": len(present_tables),
        "missing_tables": missing_tables,
        "rls_disabled_tables": rls_disabled_tables,
        "unexpected_client_grants": client_grants,
        "approx_rows": approx_rows,
        "operational_counts": operational_counts,
        "warnings": warnings,
        "failures": failures,
    }
