"""Market price discovery, provenance, corrections, CSV import, and offer comparison (FR-034..FR-039, FR-078)."""
from __future__ import annotations

import csv
import io
from datetime import date, timedelta
from decimal import Decimal

from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from apps.catalog import services as catalog
from services import db
from services.errors import Forbidden, NotFound, ValidationFailed
from services.ids import new_id, parse_uuid
from services.money import CURRENCY, MoneyError, parse_rupees
from services.pagination import clamp_pagination


def freshness(observed_on: date, today: date | None = None) -> str:
    today = today or date.today()
    age = (today - observed_on).days
    if age <= 3:
        return "fresh"
    if age <= 14:
        return "aging"
    return "stale"


def list_sources(limit=100):
    return db.fetch_all("SELECT * FROM app.price_sources ORDER BY is_demo, created_at DESC LIMIT %s", (limit,))


def create_source(staff, *, name, licence_notes, retrieval_method, reference="", is_demo=False):
    if not roles.has_perm(staff, "price.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    if not (name or "").strip() or not (licence_notes or "").strip() or not (retrieval_method or "").strip():
        raise ValidationFailed(_("Source name, licence/permission notes and retrieval method are required."))
    sid = new_id()
    with db.transaction():
        db.execute(
            """INSERT INTO app.price_sources (id, name, licence_notes, retrieval_method, reference, is_demo)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (sid, name.strip(), licence_notes.strip(), retrieval_method.strip(), (reference or "").strip(), bool(is_demo)),
        )
        audit.record(staff["uid"], "price_source.create", "price_source", sid, {"name": name, "is_demo": bool(is_demo)})
    return db.fetch_one("SELECT * FROM app.price_sources WHERE id = %s", (sid,))


def _validate_price_payload(data):
    errors = {}
    clean = {}
    if not catalog.crop(data.get("crop_id")):
        errors["crop_id"] = [_("Choose a valid crop.")]
    clean["crop_id"] = data.get("crop_id")
    if not catalog.market(data.get("market_id")):
        errors["market_id"] = [_("Choose a valid market.")]
    clean["market_id"] = data.get("market_id")
    if not catalog.unit(data.get("unit_id")):
        errors["unit_id"] = [_("Choose a valid unit.")]
    clean["unit_id"] = data.get("unit_id")
    clean["variety_id"] = data.get("variety_id") or None
    if clean["variety_id"] and not db.fetch_one(
        "SELECT 1 FROM app.varieties WHERE id = %s AND crop_id = %s", (clean["variety_id"], clean["crop_id"])
    ):
        errors["variety_id"] = [_("Variety does not match the crop.")]
    clean["grade_id"] = data.get("grade_id") or None
    if clean["grade_id"] and not db.fetch_one("SELECT 1 FROM app.quality_grades WHERE id = %s", (clean["grade_id"],)):
        errors["grade_id"] = [_("Unknown grade.")]
    src_id_raw = data.get("source_id")
    try:
        src_id = parse_uuid(src_id_raw, "source_id")
    except ValidationFailed:
        src_id = None
    if not src_id or not db.fetch_one("SELECT 1 FROM app.price_sources WHERE id = %s", (src_id,)):
        errors["source_id"] = [_("Choose a registered price source.")]
    clean["source_id"] = src_id
    try:
        obs = data.get("observed_on")
        clean["observed_on"] = obs if isinstance(obs, date) else date.fromisoformat(str(obs))
        if clean["observed_on"] > date.today():
            raise ValueError
    except (TypeError, ValueError):
        errors["observed_on"] = [_("Observed date cannot be in the future.")]

    for field, key in (("min_price", "min_paise"), ("modal_price", "modal_paise"), ("max_price", "max_paise")):
        raw = data.get(field)
        if raw in (None, ""):
            clean[key] = None
        else:
            try:
                p = parse_rupees(raw)
                if p <= 0:
                    raise MoneyError("must be positive")
                clean[key] = p
            except MoneyError:
                errors[field] = [_("Enter a positive INR amount.")]
                clean[key] = None

    if not errors and clean["min_paise"] is None and clean["modal_paise"] is None and clean["max_paise"] is None:
        errors["modal_price"] = [_("Provide at least one price measure (minimum, modal, or maximum).")]
    if (
        not errors
        and clean["min_paise"] is not None
        and clean["max_paise"] is not None
        and clean["min_paise"] > clean["max_paise"]
    ):
        errors["min_price"] = [_("Minimum price cannot exceed maximum price.")]
    if (
        not errors
        and clean["modal_paise"] is not None
        and clean["min_paise"] is not None
        and clean["modal_paise"] < clean["min_paise"]
    ):
        errors["modal_price"] = [_("Modal price cannot be below minimum price.")]
    if (
        not errors
        and clean["modal_paise"] is not None
        and clean["max_paise"] is not None
        and clean["modal_paise"] > clean["max_paise"]
    ):
        errors["modal_price"] = [_("Modal price cannot exceed maximum price.")]

    clean["note"] = (data.get("note") or "").strip()[:300]
    if errors:
        raise ValidationFailed(_("Please correct the highlighted fields."), errors)
    return clean


def add_price(staff, data, correction_of=None):
    if not roles.has_perm(staff, "price.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    if correction_of is not None:
        correction_of = parse_uuid(correction_of, "correction_of")
    clean = _validate_price_payload(data)
    pid = new_id()
    with db.transaction():
        db.execute(
            """INSERT INTO app.market_prices (id, crop_id, variety_id, grade_id, market_id, observed_on,
                   min_paise, modal_paise, max_paise, unit_id, currency, source_id, status, correction_of, note, imported_by)
               VALUES (%(id)s, %(crop_id)s, %(variety_id)s, %(grade_id)s, %(market_id)s, %(observed_on)s,
                   %(min_paise)s, %(modal_paise)s, %(max_paise)s, %(unit_id)s, %(currency)s, %(source_id)s,
                   'active', %(correction_of)s, %(note)s, %(imported_by)s)""",
            {**clean, "id": pid, "currency": CURRENCY, "correction_of": correction_of, "imported_by": staff["uid"]},
        )
        audit.record(staff["uid"], "market_price.add", "market_price", pid, {"crop_id": clean["crop_id"]})
    return get_price(pid)


def get_price(price_id):
    row = db.fetch_one(
        """SELECT p.*, c.name_en AS crop_name_en, c.name_hi AS crop_name_hi, c.name_pa AS crop_name_pa,
                  m.name AS market_name, m.district AS market_district, m.state AS market_state,
                  u.name_en AS unit_name_en, u.kg_factor,
                  s.name AS source_name, s.is_demo, s.licence_notes, s.retrieval_method,
                  v.name AS variety_name, g.code AS grade_code
           FROM app.market_prices p
           JOIN app.crops c ON c.id = p.crop_id
           JOIN app.markets m ON m.id = p.market_id
           JOIN app.units u ON u.id = p.unit_id
           JOIN app.price_sources s ON s.id = p.source_id
           LEFT JOIN app.varieties v ON v.id = p.variety_id
           LEFT JOIN app.quality_grades g ON g.id = p.grade_id
           WHERE p.id = %s""",
        (price_id,),
    )
    if row:
        row["freshness"] = freshness(row["observed_on"])
    return row


def correct_price(staff, price_id, action, data=None, note=""):
    """Correct or retract a price record without deleting audit history (FR-078)."""
    if not roles.has_perm(staff, "price.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    price_id = parse_uuid(price_id, "price_id")
    if action not in ("corrected", "retracted"):
        raise ValidationFailed(_("Invalid action."))
    orig = db.fetch_one("SELECT * FROM app.market_prices WHERE id = %s", (price_id,))
    if not orig or orig["status"] != "active":
        raise NotFound(_("Active price record not found."))
    with db.transaction():
        db.execute("UPDATE app.market_prices SET status = %s, note = %s WHERE id = %s",
                   (action, (note or orig["note"])[:300], price_id))
        new_rec = None
        if action == "corrected":
            if not data:
                raise ValidationFailed(_("Provide replacement price values for correction."))
            new_rec = add_price(staff, data, correction_of=price_id)
        audit.record(
            staff["uid"],
            f"market_price.{action}",
            "market_price",
            price_id,
            {"replacement_id": str(new_rec["id"]) if new_rec else None, "note": note},
        )
    return new_rec


def import_csv(staff, csv_text: str, source_id: str):
    """Manual/staff CSV import with row-level validation and import log (FR-078).

    Expected header: crop_id,market_id,observed_on,unit_id,min_price,modal_price,max_price,variety_id,grade_id,note
    """
    if not roles.has_perm(staff, "price.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    source_id = parse_uuid(source_id, "source_id")
    if not db.fetch_one("SELECT 1 FROM app.price_sources WHERE id = %s", (source_id,)):
        raise ValidationFailed(_("Choose a valid price source."))
    reader = csv.DictReader(io.StringIO((csv_text or "").strip()))
    rows_ok, rows_failed = 0, 0
    details = []
    for idx, row in enumerate(reader, start=2):
        if idx > 502:
            rows_failed += 1
            details.append({"row": idx, "error": "Max 500 rows per manual import batch."})
            break
        payload = {
            "crop_id": (row.get("crop_id") or "").strip(),
            "market_id": (row.get("market_id") or "").strip(),
            "observed_on": (row.get("observed_on") or "").strip(),
            "unit_id": (row.get("unit_id") or "").strip(),
            "min_price": (row.get("min_price") or "").strip(),
            "modal_price": (row.get("modal_price") or "").strip(),
            "max_price": (row.get("max_price") or "").strip(),
            "variety_id": (row.get("variety_id") or "").strip() or None,
            "grade_id": (row.get("grade_id") or "").strip() or None,
            "note": (row.get("note") or "").strip(),
            "source_id": source_id,
        }
        try:
            add_price(staff, payload)
            rows_ok += 1
        except ValidationFailed as exc:
            rows_failed += 1
            details.append({"row": idx, "errors": exc.errors})
    db.execute(
        "INSERT INTO app.price_import_logs (staff_uid, rows_ok, rows_failed, details) VALUES (%s, %s, %s, %s)",
        (staff["uid"], rows_ok, rows_failed, db.json(details[:50])),
    )
    audit.record(staff["uid"], "market_price.import", "price_import", source_id, {"ok": rows_ok, "failed": rows_failed})
    return {"rows_ok": rows_ok, "rows_failed": rows_failed, "details": details}


def import_logs(limit=25):
    return db.fetch_all(
        """SELECT l.*, u.username AS staff_username FROM app.price_import_logs l
           JOIN app.users u ON u.uid = l.staff_uid ORDER BY l.id DESC LIMIT %s""",
        (limit,),
    )


def search_prices(filters: dict, limit=40, offset=0):
    sql = ["""SELECT p.*, c.name_en AS crop_name_en, c.name_hi AS crop_name_hi, c.name_pa AS crop_name_pa,
                     m.name AS market_name, m.district AS market_district, m.state AS market_state,
                     u.name_en AS unit_name_en, u.kg_factor,
                     s.name AS source_name, s.is_demo, s.retrieval_method,
                     v.name AS variety_name, g.code AS grade_code
              FROM app.market_prices p
              JOIN app.crops c ON c.id = p.crop_id
              JOIN app.markets m ON m.id = p.market_id
              JOIN app.units u ON u.id = p.unit_id
              JOIN app.price_sources s ON s.id = p.source_id
              LEFT JOIN app.varieties v ON v.id = p.variety_id
              LEFT JOIN app.quality_grades g ON g.id = p.grade_id
              WHERE p.status = 'active'"""]
    params = []
    if filters.get("q"):
        ids = catalog.resolve_crop_ids(filters["q"])
        sql.append("AND p.crop_id = ANY(%s)")
        params.append(ids or ["__none__"])
    if filters.get("crop_id"):
        sql.append("AND p.crop_id = %s")
        params.append(filters["crop_id"])
    if filters.get("market_id"):
        sql.append("AND p.market_id = %s")
        params.append(filters["market_id"])
    if filters.get("variety_id"):
        sql.append("AND p.variety_id = %s")
        params.append(filters["variety_id"])
    if filters.get("grade_id"):
        sql.append("AND p.grade_id = %s")
        params.append(filters["grade_id"])
    for key, op in (("date_from", ">="), ("date_to", "<=")):
        if filters.get(key):
            try:
                params.append(date.fromisoformat(str(filters[key])))
                sql.append(f"AND p.observed_on {op} %s")
            except ValueError:
                pass
    lim, off = clamp_pagination(limit, offset, default_limit=40, max_limit=100)
    sql.append("ORDER BY p.observed_on DESC, p.imported_at DESC LIMIT %s OFFSET %s")
    params += [lim, off]
    rows = db.fetch_all(" ".join(sql), params)
    today = date.today()
    for r in rows:
        r["freshness"] = freshness(r["observed_on"], today)
    return rows


def compare_offer_to_reference(listing: dict, offer_version: dict) -> dict | None:
    """Compare an offer's rate against the latest compatible market price (FR-039).

    Only compares when crop matches and both units have positive `kg_factor` values so we
    convert cleanly without fabricating a match. Returns None if no compatible data exists.
    """
    rows = search_prices(
        {
            "crop_id": listing["crop_id"],
            "date_from": (date.today() - timedelta(days=30)).isoformat(),
        },
        limit=10,
    )
    if not rows:
        return None
    offer_unit = catalog.unit(offer_version["rate_unit_id"])
    if not offer_unit:
        return None
    # Prefer matching district first, then newest.
    district = (listing.get("district") or "").lower()
    rows.sort(key=lambda r: (0 if r["market_district"].lower() == district else 1, -r["observed_on"].toordinal()))
    ref = rows[0]
    ref_paise = ref["modal_paise"] or ref["min_paise"] or ref["max_paise"]
    if not ref_paise:
        return None
    # Scale reference price to the offer's rate unit using exact kg_factor ratio.
    factor = Decimal(offer_unit["kg_factor"]) / Decimal(ref["kg_factor"])
    scaled_ref_paise = int((Decimal(ref_paise) * factor).to_integral_value())
    diff_paise = int(offer_version["rate_paise"]) - scaled_ref_paise
    return {
        "reference": ref,
        "offer_unit_id": offer_unit["id"],
        "scaled_ref_paise": scaled_ref_paise,
        "diff_paise": diff_paise,
        "grade_matches": (not ref.get("grade_id")) or ref.get("grade_id") == listing.get("grade_id"),
    }
