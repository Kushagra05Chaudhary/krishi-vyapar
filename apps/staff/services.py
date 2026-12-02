"""Staff dashboard metrics and audited operational CSV exports (FR-079, FR-080, FR-083)."""
from __future__ import annotations

import csv
import io

from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from services import db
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
            w.writerow([r["reference"], r["status"], r["payment_status"], r["quantity"], r["crop_id"],
                        r["district"], r["created_at"].isoformat()])
    elif dataset == "listings":
        w.writerow(["id", "crop_id", "quantity", "available_quantity", "unit_id", "district", "status", "created_at"])
        for r in db.fetch_all("SELECT * FROM app.listings ORDER BY created_at DESC LIMIT 2000"):
            w.writerow([r["id"], r["crop_id"], r["quantity"], r["available_quantity"], r["unit_id"],
                        r["district"], r["status"], r["created_at"].isoformat()])
    elif dataset == "market_prices":
        w.writerow(["id", "crop_id", "market_id", "observed_on", "min_paise", "modal_paise", "max_paise",
                    "unit_id", "status"])
        for r in db.fetch_all("SELECT * FROM app.market_prices ORDER BY observed_on DESC LIMIT 2000"):
            w.writerow([r["id"], r["crop_id"], r["market_id"], r["observed_on"].isoformat(), r["min_paise"],
                        r["modal_paise"], r["max_paise"], r["unit_id"], r["status"]])
    elif dataset == "verifications":
        w.writerow(["uid", "username", "role", "verification_status", "account_status", "created_at"])
        for r in db.fetch_all("SELECT * FROM app.users ORDER BY created_at DESC LIMIT 2000"):
            w.writerow([r["uid"], r["username"], r["role"], r["verification_status"], r["account_status"],
                        r["created_at"].isoformat()])
    else:
        raise ValidationFailed(_("Unknown report dataset."))

    audit.record(staff["uid"], "report.export", "report", dataset, {"dataset": dataset})
    return f"ftm-{dataset}.csv", buf.getvalue()
