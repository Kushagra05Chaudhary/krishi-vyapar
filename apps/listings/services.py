"""Produce listings and inventory (FR-026..FR-033, FR-041..FR-044)."""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation

from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from apps.catalog import services as catalog
from apps.notifications import services as notify
from apps.profiles import services as profiles
from services import db
from services.errors import Conflict, Forbidden, NotFound, ValidationFailed
from services.ids import new_id, parse_uuid
from services.money import MoneyError, parse_quantity
from services.pagination import clamp_pagination

PICKUP_TERMS = ("buyer_picks_up", "farmer_delivers", "negotiable")
EDITABLE = ("draft", "active", "paused", "partially_reserved")
OPEN_FOR_OFFERS = ("active", "partially_reserved")

# Manual transitions an owner/representative may request. System transitions
# (partially_reserved, sold, expired) happen only inside service functions.
OWNER_TRANSITIONS = {
    "draft": {"active", "withdrawn"},
    "active": {"paused", "closed", "withdrawn"},
    "paused": {"active", "closed", "withdrawn"},
    "partially_reserved": {"paused", "closed"},
}
MODERATOR_TRANSITIONS = {
    "pending_review": {"active", "rejected"},
    "active": {"rejected", "paused"},
    "paused": {"rejected", "active"},
    "draft": {"rejected"},
}


def can_transition(current, target, moderator=False):
    table = MODERATOR_TRANSITIONS if moderator else OWNER_TRANSITIONS
    return target in table.get(current, set())


def validate(data):
    errors = {}
    clean = {}
    c = catalog.crop(data.get("crop_id"))
    if not c or not c["active"]:
        errors["crop_id"] = [_("Choose a crop from the list.")]
    clean["crop_id"] = data.get("crop_id")
    for f in ("variety_id", "grade_id"):
        clean[f] = data.get(f) or None
    if clean["variety_id"] and not db.fetch_one("SELECT 1 FROM app.varieties WHERE id = %s AND crop_id = %s",
                                                (clean["variety_id"], clean["crop_id"])):
        errors["variety_id"] = [_("Variety does not match the crop.")]
    if clean["grade_id"] and not db.fetch_one("SELECT 1 FROM app.quality_grades WHERE id = %s", (clean["grade_id"],)):
        errors["grade_id"] = [_("Unknown grade.")]
    try:
        clean["quantity"] = parse_quantity(data.get("quantity"))
    except MoneyError:
        errors["quantity"] = [_("Enter a positive quantity (up to 3 decimals).")]
    if not catalog.unit(data.get("unit_id")):
        errors["unit_id"] = [_("Choose a unit.")]
    clean["unit_id"] = data.get("unit_id")
    for f in ("village", "district", "state"):
        v = (data.get(f) or "").strip()
        if not v or len(v) > 100:
            errors[f] = [_("This field is required.")]
        clean[f] = v
    try:
        af = data.get("available_from")
        clean["available_from"] = af if isinstance(af, date) else date.fromisoformat(str(af))
        if clean["available_from"] < date.today() - timedelta(days=30) or \
                clean["available_from"] > date.today() + timedelta(days=365):
            raise ValueError
    except (TypeError, ValueError):
        errors["available_from"] = [_("Enter a valid availability date (within the next year).")]
    if data.get("pickup_terms") not in PICKUP_TERMS:
        errors["pickup_terms"] = [_("Choose a pickup/delivery option.")]
    clean["pickup_terms"] = data.get("pickup_terms")
    notes = (data.get("notes") or "").strip()
    if len(notes) > 1000:
        errors["notes"] = [_("Notes can have at most 1000 characters.")]
    clean["notes"] = notes
    if errors:
        raise ValidationFailed(_("Please correct the highlighted fields."), errors)
    return clean


def _actor_for(user, farmer_uid):
    """Return (farmer_uid, group_id) if `user` may manage listings for that farmer (FR-031, FR-024)."""
    if user["role"] == roles.FARMER and str(user["uid"]) == str(farmer_uid):
        return farmer_uid, None
    if user["role"] == roles.FPO:
        a = profiles.operator_can_act(user["uid"], farmer_uid, "manage_listings")
        if a:
            return farmer_uid, a["gid"]
    raise Forbidden(_("You can only manage your own listings."))


def create(user, data, farmer_uid=None, publish=False):
    farmer_uid = parse_uuid(farmer_uid, "farmer_uid") if farmer_uid is not None else user["uid"]
    farmer_uid, group_id = _actor_for(user, farmer_uid)
    farmer = db.fetch_one("SELECT * FROM app.users WHERE uid = %s AND role = 'farmer'", (farmer_uid,))
    if not farmer or farmer["account_status"] != "active":
        raise Forbidden(_("This farmer account cannot create listings."))
    clean = validate(data)
    lid = new_id()
    status = "active" if publish else "draft"
    expires = datetime.now(timezone.utc) + timedelta(days=30)
    with db.transaction():
        db.execute(
            """INSERT INTO app.listings (id, farmer_uid, created_by_uid, on_behalf_group_id, crop_id, variety_id, grade_id,
                    quantity, available_quantity, unit_id, village, district, state, available_from, pickup_terms,
                    notes, status, expires_at)
               VALUES (%(id)s, %(farmer)s, %(by)s, %(gid)s, %(crop_id)s, %(variety_id)s, %(grade_id)s, %(quantity)s,
                    %(quantity)s, %(unit_id)s, %(village)s, %(district)s, %(state)s, %(available_from)s,
                    %(pickup_terms)s, %(notes)s, %(status)s, %(expires)s)""",
            {**clean, "id": lid, "farmer": farmer_uid, "by": user["uid"], "gid": group_id, "status": status,
             "expires": expires})
        _snapshot(lid, user["uid"])
        audit.record(user["uid"], "listing.create", "listing", lid, {"status": status},
                     on_behalf_of=farmer_uid if group_id else None)
    return get(lid)


def _snapshot(listing_id, actor_uid):
    row = db.fetch_one("SELECT * FROM app.listings WHERE id = %s", (listing_id,))
    snap = {k: (str(v) if not isinstance(v, (str, int, bool, type(None))) else v) for k, v in row.items()}
    db.execute("""INSERT INTO app.listing_versions (listing_id, version, snapshot, changed_by)
                  VALUES (%s, %s, %s, %s) ON CONFLICT (listing_id, version) DO NOTHING""",
               (listing_id, row["version"], db.json(snap), actor_uid))


def get(listing_id):
    listing_id = parse_uuid(listing_id, "listing_id")
    return db.fetch_one("""SELECT l.*, c.name_en AS crop_name_en, c.name_hi AS crop_name_hi, c.name_pa AS crop_name_pa,
                                  u.name_en AS unit_name_en, u.name_hi AS unit_name_hi, u.name_pa AS unit_name_pa,
                                  v.name AS variety_name, g.code AS grade_code
                           FROM app.listings l JOIN app.crops c ON c.id = l.crop_id JOIN app.units u ON u.id = l.unit_id
                           LEFT JOIN app.varieties v ON v.id = l.variety_id
                           LEFT JOIN app.quality_grades g ON g.id = l.grade_id
                           WHERE l.id = %s""", (listing_id,))


def get_for_manage(user, listing_id):
    listing = get(listing_id)
    if not listing:
        raise NotFound(_("Listing not found."))
    _actor_for(user, listing["farmer_uid"])
    return listing


def update(user, listing_id, data):
    listing_id = parse_uuid(listing_id, "listing_id")
    with db.transaction():
        current = db.fetch_one("SELECT * FROM app.listings WHERE id = %s FOR UPDATE", (listing_id,))
        if not current:
            raise NotFound(_("Listing not found."))
        _fid, group_id = _actor_for(user, current["farmer_uid"])
        if current["status"] not in EDITABLE:
            raise Conflict(_("This listing can no longer be edited."))
        clean = validate(data)
        reserved = current["quantity"] - current["available_quantity"]
        if clean["quantity"] < reserved:
            raise ValidationFailed(_("Quantity cannot be less than the quantity already reserved by orders."),
                                   {"quantity": [_("At least %(q)s is already reserved.") % {"q": reserved}]})
        new_available = clean["quantity"] - reserved
        db.execute(
            """UPDATE app.listings SET crop_id=%(crop_id)s, variety_id=%(variety_id)s, grade_id=%(grade_id)s,
                   quantity=%(quantity)s, available_quantity=%(avail)s, unit_id=%(unit_id)s, village=%(village)s,
                   district=%(district)s, state=%(state)s, available_from=%(available_from)s,
                   pickup_terms=%(pickup_terms)s, notes=%(notes)s, version = version + 1, updated_at = now()
               WHERE id = %(id)s""", {**clean, "avail": new_available, "id": listing_id})
        _snapshot(listing_id, user["uid"])
        audit.record(user["uid"], "listing.update", "listing", listing_id, on_behalf_of=current["farmer_uid"] if group_id else None)
        buyers = db.fetch_all("SELECT DISTINCT buyer_uid FROM app.offers WHERE listing_id = %s AND status IN ('pending','countered')",
                              (listing_id,))
    crop_name = catalog.crop(clean["crop_id"])["name_en"]
    for b in buyers:  # FR-032: notify buyers with open offers
        notify.notify(b["buyer_uid"], "listing.changed", {"crop": crop_name}, f"/buyer/listings/{listing_id}/")
    return get(listing_id)


def transition(user, listing_id, target, reason=""):
    listing_id = parse_uuid(listing_id, "listing_id")
    moderator = roles.has_perm(user, "listing.moderate")
    with db.transaction():
        cur = db.fetch_one("SELECT * FROM app.listings WHERE id = %s FOR UPDATE", (listing_id,))
        if not cur:
            raise NotFound(_("Listing not found."))
        group_id = None
        if moderator and user["role"] not in (roles.FARMER, roles.FPO):
            if not can_transition(cur["status"], target, moderator=True):
                raise Conflict(_("This status change is not allowed."))
            if len((reason or "").strip()) < 3:
                raise ValidationFailed(_("A reason is required for moderation decisions."))
        else:
            _fid, group_id = _actor_for(user, cur["farmer_uid"])
            if not can_transition(cur["status"], target):
                raise Conflict(_("This status change is not allowed."))
            if target == "active" and cur["status"] == "draft":
                validate({**cur})  # re-validate before publication (FR-028)
        db.execute("UPDATE app.listings SET status = %s, updated_at = now() WHERE id = %s", (target, listing_id))
        if target in ("closed", "withdrawn", "rejected"):
            _expire_open_offers(listing_id)
        audit.record(user["uid"], f"listing.{target}", "listing", listing_id,
                     {"from": cur["status"], "reason": reason}, on_behalf_of=cur["farmer_uid"] if group_id else None)
    if moderator and user["role"] not in (roles.FARMER, roles.FPO):
        crop = catalog.crop(cur["crop_id"])
        notify.notify(cur["farmer_uid"], "listing.moderated", {"crop": crop["name_en"], "status": target},
                      f"/farmer/listings/{listing_id}/")
    return get(listing_id)


def _expire_open_offers(listing_id):
    db.execute("""UPDATE app.offers SET status = 'expired', awaiting = 'none', updated_at = now()
                  WHERE listing_id = %s AND status IN ('pending','countered')""", (listing_id,))


def expire_stale():
    """Lazy expiry — run cheaply on read paths since there is no background worker on Vercel."""
    db.execute("""UPDATE app.listings SET status = 'expired', updated_at = now()
                  WHERE status IN ('active','paused','partially_reserved') AND expires_at < now()""")


def for_farmer(farmer_uid, limit=50, offset=0):
    lim, off = clamp_pagination(limit, offset, default_limit=50, max_limit=100)
    expire_stale()
    return db.fetch_all("""SELECT l.*, c.name_en AS crop_name_en, c.name_hi AS crop_name_hi, c.name_pa AS crop_name_pa,
                                  u.name_en AS unit_name_en,
                                  (SELECT count(*) FROM app.offers o WHERE o.listing_id = l.id AND o.status IN ('pending','countered')) AS open_offers
                           FROM app.listings l JOIN app.crops c ON c.id = l.crop_id JOIN app.units u ON u.id = l.unit_id
                           WHERE l.farmer_uid = %s ORDER BY l.created_at DESC LIMIT %s OFFSET %s""",
                        (farmer_uid, lim, off))


def search(filters: dict, limit=20, offset=0):
    """Explainable filter-based matching (FR-043, FR-044): no hidden ranking, newest first."""
    expire_stale()
    sql = ["""SELECT l.id, l.crop_id, l.variety_id, l.grade_id, l.quantity, l.available_quantity, l.unit_id,
                     l.village, l.district, l.state, l.available_from, l.pickup_terms, l.notes, l.status, l.created_at,
                     c.name_en AS crop_name_en, c.name_hi AS crop_name_hi, c.name_pa AS crop_name_pa,
                     u.name_en AS unit_name_en, v.name AS variety_name, g.code AS grade_code,
                     fu.verification_status AS farmer_verification
              FROM app.listings l JOIN app.crops c ON c.id = l.crop_id JOIN app.units u ON u.id = l.unit_id
              LEFT JOIN app.varieties v ON v.id = l.variety_id LEFT JOIN app.quality_grades g ON g.id = l.grade_id
              JOIN app.users fu ON fu.uid = l.farmer_uid
              WHERE l.status IN ('active','partially_reserved') AND fu.account_status = 'active'"""]
    params = []
    if filters.get("q"):
        ids = catalog.resolve_crop_ids(filters["q"])
        sql.append("AND l.crop_id = ANY(%s)")
        params.append(ids or ["__none__"])
    if filters.get("crop_id"):
        sql.append("AND l.crop_id = %s")
        params.append(filters["crop_id"])
    if filters.get("variety_id"):
        sql.append("AND l.variety_id = %s")
        params.append(filters["variety_id"])
    if filters.get("grade_id"):
        sql.append("AND l.grade_id = %s")
        params.append(filters["grade_id"])
    if filters.get("district"):
        sql.append("AND lower(l.district) = lower(%s)")
        params.append(filters["district"].strip())
    if filters.get("min_quantity"):
        try:
            min_qty = Decimal(str(filters["min_quantity"]))
        except (InvalidOperation, ValueError, TypeError):
            min_qty = None
        if min_qty is not None:
            sql.append("AND l.available_quantity >= %s")
            params.append(min_qty)
    if filters.get("available_by"):
        try:
            params.append(date.fromisoformat(filters["available_by"]))
            sql.append("AND l.available_from <= %s")
        except ValueError:
            pass
    lim, off = clamp_pagination(limit, offset, default_limit=20, max_limit=50)
    sql.append("ORDER BY l.created_at DESC LIMIT %s OFFSET %s")
    params += [lim, off]
    return db.fetch_all(" ".join(sql), params)


def public_view(listing_id):
    """Buyer-facing listing detail. Excludes farmer contact/identity (FR-025, FR-042)."""
    lst = get(listing_id)
    if not lst or lst["status"] not in OPEN_FOR_OFFERS + ("paused",):
        return None
    hidden = ("farmer_uid", "created_by_uid", "on_behalf_group_id")
    out = {k: v for k, v in lst.items() if k not in hidden}
    farmer = db.fetch_one("SELECT display_name, verification_status FROM app.users WHERE uid = %s", (lst["farmer_uid"],))
    out["farmer_first_name"] = (farmer["display_name"] or "").split(" ")[0]
    out["farmer_verification"] = farmer["verification_status"]
    return out


def versions(listing_id):
    listing_id = parse_uuid(listing_id, "listing_id")
    return db.fetch_all("SELECT version, snapshot, created_at FROM app.listing_versions WHERE listing_id = %s ORDER BY version DESC LIMIT 50",
                        (listing_id,))


def report(user, listing_id, reason):
    if not get(listing_id):
        raise NotFound(_("Listing not found."))
    if len((reason or "").strip()) < 5:
        raise ValidationFailed(_("Please describe the problem."))
    rid = new_id()
    with db.transaction():
        db.execute("INSERT INTO app.listing_reports (id, listing_id, reporter_uid, reason) VALUES (%s, %s, %s, %s)",
                   (rid, listing_id, user["uid"], reason.strip()[:1000]))
        audit.record(user["uid"], "listing.report", "listing", listing_id)
    return rid


def open_reports(limit=50):
    return db.fetch_all("""SELECT r.*, l.status AS listing_status, l.crop_id, l.district FROM app.listing_reports r
                           JOIN app.listings l ON l.id = r.listing_id WHERE r.status = 'open'
                           ORDER BY r.created_at LIMIT %s""", (limit,))


def decide_report(staff, report_id, decision, note):
    if not roles.has_perm(staff, "listing.moderate"):
        raise Forbidden(_("You do not have permission for this action."))
    report_id = parse_uuid(report_id, "report_id")
    if decision not in ("actioned", "dismissed"):
        raise ValidationFailed(_("Invalid decision."))
    with db.transaction():
        n = db.execute("UPDATE app.listing_reports SET status = %s, decision = %s, decided_by = %s WHERE id = %s AND status = 'open'",
                       (decision, (note or "")[:500], staff["uid"], report_id))
        if not n:
            raise NotFound(_("Report not found."))
        audit.record(staff["uid"], f"listing_report.{decision}", "listing_report", report_id, {"note": note})


def moderation_queue(limit=50):
    return db.fetch_all("""SELECT l.id, l.status, l.crop_id, l.quantity, l.unit_id, l.district, l.created_at, l.notes,
                                  (SELECT count(*) FROM app.listing_reports r WHERE r.listing_id = l.id AND r.status = 'open') AS open_reports
                           FROM app.listings l WHERE l.status IN ('pending_review','active','paused')
                           ORDER BY open_reports DESC, l.created_at DESC LIMIT %s""", (limit,))
