"""Structured offers, counter-offers, immutable offer versions, and confidentiality (FR-045..FR-051)."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone

from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from apps.catalog import services as catalog
from apps.listings import services as listings
from apps.notifications import services as notify
from apps.profiles import services as profiles
from services import db
from services.errors import Conflict, Forbidden, NotFound, ValidationFailed
from services.ids import idempotency_key as norm_idem
from services.ids import new_id, parse_uuid
from services.money import CURRENCY, MoneyError, offer_economics, parse_quantity, parse_rupees
from services.pagination import clamp_pagination

PAYMENT_METHODS = ("cash", "bank_transfer", "upi", "cheque")
DELIVERY_OPTIONS = ("buyer_picks_up", "farmer_delivers")
PAYERS = ("buyer", "farmer")


def expire_stale_offers():
    db.execute(
        """UPDATE app.offers o SET status = 'expired', awaiting = 'none', updated_at = now()
           FROM app.offer_versions v
           WHERE v.offer_id = o.id AND v.version = o.current_version
             AND o.status IN ('pending','countered') AND v.expires_at < now()"""
    )


def _validate_terms(data, listing):
    errors = {}
    clean = {}
    try:
        qty = parse_quantity(data.get("quantity"))
        if qty > listing["available_quantity"]:
            errors["quantity"] = [
                _("Offer quantity exceeds available listing quantity (%(avail)s).")
                % {"avail": listing["available_quantity"]}
            ]
        clean["quantity"] = qty
    except MoneyError:
        errors["quantity"] = [_("Enter a positive quantity.")]

    rate_unit = data.get("rate_unit_id") or listing["unit_id"]
    if rate_unit != listing["unit_id"]:
        errors["rate_unit_id"] = [_("Rate unit must match the listing unit (%(u)s).") % {"u": listing["unit_id"]}]
    clean["rate_unit_id"] = rate_unit

    try:
        rate_p = parse_rupees(data.get("rate_rupees"))
        if rate_p <= 0:
            raise MoneyError("must be positive")
        clean["rate_paise"] = rate_p
    except MoneyError:
        errors["rate_rupees"] = [_("Enter a positive rate per unit in INR.")]

    if data.get("delivery_responsibility") not in DELIVERY_OPTIONS:
        errors["delivery_responsibility"] = [_("Choose who handles pickup or delivery.")]
    clean["delivery_responsibility"] = data.get("delivery_responsibility")

    if data.get("transport_payer") not in PAYERS:
        errors["transport_payer"] = [_("Specify who pays transport cost.")]
    clean["transport_payer"] = data.get("transport_payer")

    for raw_key, col_key in (
        ("transport_cost_rupees", "transport_cost_paise"),
        ("commission_rupees", "commission_paise"),
        ("other_deductions_rupees", "other_deductions_paise"),
    ):
        raw = data.get(raw_key)
        if raw in (None, ""):
            clean[col_key] = 0
        else:
            try:
                clean[col_key] = parse_rupees(raw)
            except MoneyError:
                errors[raw_key] = [_("Enter a valid non-negative INR amount.")]

    if data.get("payment_method") not in PAYMENT_METHODS:
        errors["payment_method"] = [_("Choose a payment method.")]
    clean["payment_method"] = data.get("payment_method")

    try:
        due = int(data.get("payment_due_days", 0))
        if not 0 <= due <= 90:
            raise ValueError
        clean["payment_due_days"] = due
    except (TypeError, ValueError):
        errors["payment_due_days"] = [_("Payment deadline must be between 0 and 90 days.")]

    try:
        hours = int(data.get("expires_in_hours", 48))
        if not 1 <= hours <= 24 * 30:
            raise ValueError
        clean["expires_at"] = datetime.now(timezone.utc) + timedelta(hours=hours)
    except (TypeError, ValueError):
        errors["expires_in_hours"] = [_("Expiry must be between 1 and 720 hours.")]

    clean["destination"] = (data.get("destination") or "").strip()[:200]
    clean["quality_requirements"] = (data.get("quality_requirements") or "").strip()[:300]
    clean["deduction_notes"] = (data.get("deduction_notes") or "").strip()[:300]
    clean["quality_adjustment_terms"] = (data.get("quality_adjustment_terms") or "").strip()[:300]
    clean["notes"] = (data.get("notes") or "").strip()[:1000]

    if not errors:
        econ = offer_economics(clean)
        if econ["net_paise"] <= 0:
            errors["other_deductions_rupees"] = [_("Deductions cannot equal or exceed the gross amount.")]

    if errors:
        raise ValidationFailed(_("Please correct the highlighted offer terms."), errors)
    return clean


def _insert_version(offer_id, version, actor_uid, side, terms):
    db.execute(
        """INSERT INTO app.offer_versions (offer_id, version, proposed_by_uid, proposed_by_side,
               quantity, rate_paise, currency, rate_unit_id, quality_requirements, delivery_responsibility,
               destination, transport_payer, transport_cost_paise, commission_paise, other_deductions_paise,
               deduction_notes, quality_adjustment_terms, payment_method, payment_due_days, expires_at, notes)
           VALUES (%(oid)s, %(ver)s, %(actor)s, %(side)s, %(quantity)s, %(rate_paise)s, %(currency)s,
               %(rate_unit_id)s, %(quality_requirements)s, %(delivery_responsibility)s, %(destination)s,
               %(transport_payer)s, %(transport_cost_paise)s, %(commission_paise)s, %(other_deductions_paise)s,
               %(deduction_notes)s, %(quality_adjustment_terms)s, %(payment_method)s, %(payment_due_days)s,
               %(expires_at)s, %(notes)s)""",
        {**terms, "oid": offer_id, "ver": version, "actor": actor_uid, "side": side, "currency": CURRENCY},
    )


def create_offer(buyer, listing_id, data, idem_key=None):
    if buyer["role"] != roles.BUYER:
        raise Forbidden(_("Only verified buyers can submit offers."))
    if buyer["verification_status"] != "approved":
        raise Forbidden(_("Your buyer account must be verified by staff before submitting offers."))
    if not profiles.buyer_profile(buyer["uid"]):
        raise Forbidden(_("Complete your buyer profile before submitting offers."))
    listing_id = parse_uuid(listing_id, "listing_id")

    ikey = norm_idem(idem_key)
    existing = db.fetch_one("SELECT id, buyer_uid FROM app.offers WHERE idempotency_key = %s", (ikey,))
    if existing:
        if str(existing["buyer_uid"]) != str(buyer["uid"]):
            raise Conflict(_("Duplicate request key."))
        return get_offer(buyer, existing["id"])

    listings.expire_stale()
    listing = db.fetch_one("SELECT * FROM app.listings WHERE id = %s", (listing_id,))
    if not listing:
        raise NotFound(_("Listing not found."))
    if listing["status"] not in listings.OPEN_FOR_OFFERS or listing["available_quantity"] <= 0:
        raise Conflict(_("This listing is not open for offers."))

    terms = _validate_terms(data, listing)
    oid = new_id()
    with db.transaction():
        db.execute(
            """INSERT INTO app.offers (id, listing_id, buyer_uid, farmer_uid, status, current_version, awaiting, idempotency_key)
               VALUES (%s, %s, %s, %s, 'pending', 1, 'farmer', %s)""",
            (oid, listing_id, buyer["uid"], listing["farmer_uid"], ikey),
        )
        _insert_version(oid, 1, buyer["uid"], "buyer", terms)
        audit.record(buyer["uid"], "offer.create", "offer", oid, {"listing_id": str(listing_id)})

    crop = catalog.crop(listing["crop_id"])
    notify.notify(listing["farmer_uid"], "offer.new", {"crop": crop["name_en"]}, f"/farmer/offers/{oid}/")
    return get_offer(buyer, oid)


def _farmer_side_actor(user, offer) -> tuple[str, str | None]:
    """Return ('farmer', group_id_or_None) if user can respond on the farmer side."""
    if user["role"] == roles.FARMER and str(user["uid"]) == str(offer["farmer_uid"]):
        return "farmer", None
    if user["role"] == roles.FPO:
        auth_row = profiles.operator_can_act(user["uid"], offer["farmer_uid"], "respond_offers")
        if auth_row:
            return "farmer", str(auth_row["gid"])
    raise Forbidden(_("You are not authorised to act on this offer."))


def _offer_side(user, offer) -> tuple[str, str | None]:
    if user["role"] == roles.BUYER and str(user["uid"]) == str(offer["buyer_uid"]):
        return "buyer", None
    return _farmer_side_actor(user, offer)


def counter_offer(user, offer_id, data):
    offer_id = parse_uuid(offer_id, "offer_id")
    expire_stale_offers()
    with db.transaction():
        offer = db.fetch_one("SELECT * FROM app.offers WHERE id = %s FOR UPDATE", (offer_id,))
        if not offer:
            raise NotFound(_("Offer not found."))
        side, group_id = _offer_side(user, offer)
        if offer["status"] not in ("pending", "countered"):
            raise Conflict(_("This offer can no longer be countered."))
        if offer["awaiting"] != side:
            raise Conflict(_("Waiting for the other party to respond before sending another counter-offer."))
        latest = db.fetch_one(
            "SELECT * FROM app.offer_versions WHERE offer_id = %s AND version = %s",
            (offer_id, offer["current_version"]),
        )
        if latest["expires_at"] < datetime.now(timezone.utc):
            db.execute("UPDATE app.offers SET status = 'expired', awaiting = 'none', updated_at = now() WHERE id = %s",
                       (offer_id,))
            raise Conflict(_("This offer has expired."))

        listing = db.fetch_one("SELECT * FROM app.listings WHERE id = %s", (offer["listing_id"],))
        if listing["status"] not in listings.OPEN_FOR_OFFERS:
            raise Conflict(_("The listing is no longer open."))

        terms = _validate_terms(data, listing)
        new_ver = offer["current_version"] + 1
        next_awaiting = "buyer" if side == "farmer" else "farmer"
        _insert_version(offer_id, new_ver, user["uid"], side, terms)
        db.execute(
            """UPDATE app.offers SET status = 'countered', current_version = %s, awaiting = %s, updated_at = now()
               WHERE id = %s""",
            (new_ver, next_awaiting, offer_id),
        )
        audit.record(
            user["uid"],
            "offer.counter",
            "offer",
            offer_id,
            {"version": new_ver, "side": side},
            on_behalf_of=offer["farmer_uid"] if group_id else None,
        )
    crop = catalog.crop(listing["crop_id"])
    recipient = offer["buyer_uid"] if side == "farmer" else offer["farmer_uid"]
    path = f"/buyer/offers/{offer_id}/" if side == "farmer" else f"/farmer/offers/{offer_id}/"
    notify.notify(recipient, "offer.countered", {"crop": crop["name_en"]}, path)
    return get_offer(user, offer_id)


def reject_offer(user, offer_id, reason=""):
    offer_id = parse_uuid(offer_id, "offer_id")
    expire_stale_offers()
    with db.transaction():
        offer = db.fetch_one("SELECT * FROM app.offers WHERE id = %s FOR UPDATE", (offer_id,))
        if not offer:
            raise NotFound(_("Offer not found."))
        side, group_id = _offer_side(user, offer)
        if offer["status"] not in ("pending", "countered"):
            raise Conflict(_("This offer is already closed."))
        db.execute("UPDATE app.offers SET status = 'rejected', awaiting = 'none', updated_at = now() WHERE id = %s",
                   (offer_id,))
        audit.record(
            user["uid"],
            "offer.reject",
            "offer",
            offer_id,
            {"side": side, "reason": (reason or "")[:300]},
            on_behalf_of=offer["farmer_uid"] if group_id else None,
        )
    listing = db.fetch_one("SELECT crop_id FROM app.listings WHERE id = %s", (offer["listing_id"],))
    crop = catalog.crop(listing["crop_id"])
    recipient = offer["buyer_uid"] if side == "farmer" else offer["farmer_uid"]
    notify.notify(recipient, "offer.rejected", {"crop": crop["name_en"]}, "/dashboard/")
    return get_offer(user, offer_id)


def withdraw_offer(buyer, offer_id):
    offer_id = parse_uuid(offer_id, "offer_id")
    expire_stale_offers()
    with db.transaction():
        offer = db.fetch_one("SELECT * FROM app.offers WHERE id = %s FOR UPDATE", (offer_id,))
        if not offer:
            raise NotFound(_("Offer not found."))
        if buyer["role"] != roles.BUYER or str(offer["buyer_uid"]) != str(buyer["uid"]):
            raise Forbidden(_("Only the buyer who submitted this offer can withdraw it."))
        if offer["status"] not in ("pending", "countered"):
            raise Conflict(_("This offer can no longer be withdrawn."))
        db.execute("UPDATE app.offers SET status = 'withdrawn', awaiting = 'none', updated_at = now() WHERE id = %s",
                   (offer_id,))
        audit.record(buyer["uid"], "offer.withdraw", "offer", offer_id)
    listing = db.fetch_one("SELECT crop_id FROM app.listings WHERE id = %s", (offer["listing_id"],))
    crop = catalog.crop(listing["crop_id"])
    notify.notify(offer["farmer_uid"], "offer.withdrawn", {"crop": crop["name_en"]}, f"/farmer/offers/{offer_id}/")
    return get_offer(buyer, offer_id)


def _can_read(user, offer) -> bool:
    if str(user["uid"]) in (str(offer["buyer_uid"]), str(offer["farmer_uid"])):
        return True
    if user["role"] == roles.FPO and profiles.operator_can_act(user["uid"], offer["farmer_uid"], "respond_offers"):
        return True
    if roles.has_perm(user, "offers.view_all"):
        return True
    return False


def get_offer(user, offer_id):
    offer_id = parse_uuid(offer_id, "offer_id")
    expire_stale_offers()
    offer = db.fetch_one(
        """SELECT o.*, l.crop_id, l.unit_id, l.district, l.village, l.available_quantity, l.status AS listing_status,
                  c.name_en AS crop_name_en, c.name_hi AS crop_name_hi, c.name_pa AS crop_name_pa,
                  bp.organisation_name AS buyer_org, bu.verification_status AS buyer_verification
           FROM app.offers o
           JOIN app.listings l ON l.id = o.listing_id
           JOIN app.crops c ON c.id = l.crop_id
           JOIN app.users bu ON bu.uid = o.buyer_uid
           LEFT JOIN app.buyer_profiles bp ON bp.uid = o.buyer_uid
           WHERE o.id = %s""",
        (offer_id,),
    )
    if not offer:
        raise NotFound(_("Offer not found."))
    if not _can_read(user, offer):
        raise Forbidden(_("You do not have permission to view this offer."))  # FR-051
    versions = db.fetch_all(
        "SELECT * FROM app.offer_versions WHERE offer_id = %s ORDER BY version DESC LIMIT 50", (offer_id,)
    )
    for v in versions:
        v["economics"] = offer_economics(v)
    offer["versions"] = versions
    offer["latest"] = versions[0] if versions else None
    return offer


def _attach_latest(rows):
    if not rows:
        return rows
    for r in rows:
        v = db.fetch_one(
            "SELECT * FROM app.offer_versions WHERE offer_id = %s AND version = %s",
            (r["id"], r["current_version"]),
        )
        r["latest"] = v
        r["economics"] = offer_economics(v) if v else None
    return rows


def list_for_farmer(farmer_uid, limit=40, offset=0):
    lim, off = clamp_pagination(limit, offset, default_limit=40, max_limit=100)
    expire_stale_offers()
    rows = db.fetch_all(
        """SELECT o.*, l.crop_id, l.district, l.available_quantity,
                  c.name_en AS crop_name_en, c.name_hi AS crop_name_hi, c.name_pa AS crop_name_pa,
                  bp.organisation_name AS buyer_org, bu.verification_status AS buyer_verification
           FROM app.offers o
           JOIN app.listings l ON l.id = o.listing_id
           JOIN app.crops c ON c.id = l.crop_id
           JOIN app.users bu ON bu.uid = o.buyer_uid
           LEFT JOIN app.buyer_profiles bp ON bp.uid = o.buyer_uid
           WHERE o.farmer_uid = %s ORDER BY o.updated_at DESC LIMIT %s OFFSET %s""",
        (farmer_uid, lim, off),
    )
    return _attach_latest(rows)


def list_for_buyer(buyer_uid, limit=40, offset=0):
    lim, off = clamp_pagination(limit, offset, default_limit=40, max_limit=100)
    expire_stale_offers()
    rows = db.fetch_all(
        """SELECT o.*, l.crop_id, l.district, l.available_quantity, l.status AS listing_status,
                  c.name_en AS crop_name_en, c.name_hi AS crop_name_hi, c.name_pa AS crop_name_pa
           FROM app.offers o
           JOIN app.listings l ON l.id = o.listing_id
           JOIN app.crops c ON c.id = l.crop_id
           WHERE o.buyer_uid = %s ORDER BY o.updated_at DESC LIMIT %s OFFSET %s""",
        (buyer_uid, lim, off),
    )
    return _attach_latest(rows)


def list_for_fpo(operator_uid, limit=40, offset=0):
    """List offers belonging strictly to farmers with active `respond_offers` scope for this operator."""
    lim, off = clamp_pagination(limit, offset, default_limit=40, max_limit=100)
    expire_stale_offers()
    rows = db.fetch_all(
        """SELECT o.*, l.crop_id, l.district, l.available_quantity,
                  c.name_en AS crop_name_en, c.name_hi AS crop_name_hi, c.name_pa AS crop_name_pa,
                  fu.display_name AS farmer_name, fu.username AS farmer_username,
                  bp.organisation_name AS buyer_org, bu.verification_status AS buyer_verification
           FROM app.offers o
           JOIN app.listings l ON l.id = o.listing_id
           JOIN app.crops c ON c.id = l.crop_id
           JOIN app.users fu ON fu.uid = o.farmer_uid
           JOIN app.users bu ON bu.uid = o.buyer_uid
           LEFT JOIN app.buyer_profiles bp ON bp.uid = o.buyer_uid
           WHERE EXISTS (
               SELECT 1
               FROM app.group_authorisations a
               JOIN app.farmer_groups g ON g.id = a.group_id
               WHERE a.farmer_uid = o.farmer_uid
                 AND g.operator_uid = %s
                 AND a.scope = 'respond_offers'
                 AND a.status = 'active'
           )
           ORDER BY o.updated_at DESC LIMIT %s OFFSET %s""",
        (operator_uid, lim, off),
    )
    return _attach_latest(rows)


def staff_list_offers(staff, *, q="", status="", party="", limit=30, offset=0):
    """Read-only staff offers console listing bounded by pagination."""
    if not roles.has_perm(staff, "offers.view_all"):
        raise Forbidden(_("You do not have permission to view offers."))
    lim, off = clamp_pagination(limit, offset, default_limit=30, max_limit=100)
    expire_stale_offers()
    sql = [
        """SELECT o.*, l.crop_id, l.district, l.status AS listing_status,
                  c.name_en AS crop_name_en, c.name_hi AS crop_name_hi, c.name_pa AS crop_name_pa,
                  fu.username AS farmer_username, fu.display_name AS farmer_name,
                  bu.username AS buyer_username, bu.display_name AS buyer_name,
                  bp.organisation_name AS buyer_org
           FROM app.offers o
           JOIN app.listings l ON l.id = o.listing_id
           JOIN app.crops c ON c.id = l.crop_id
           JOIN app.users fu ON fu.uid = o.farmer_uid
           JOIN app.users bu ON bu.uid = o.buyer_uid
           LEFT JOIN app.buyer_profiles bp ON bp.uid = o.buyer_uid
           WHERE true"""
    ]
    params = []
    q_clean = (q or "").strip()
    if q_clean:
        like = f"%{q_clean}%"
        sql.append("AND (o.id::text ILIKE %s OR c.name_en ILIKE %s OR l.district ILIKE %s)")
        params.extend([like, like, like])
    st = (status or "").strip()
    if st in ("pending", "countered", "accepted", "rejected", "withdrawn", "expired"):
        sql.append("AND o.status = %s")
        params.append(st)
    party_clean = (party or "").strip()
    if party_clean:
        p_like = f"%{party_clean}%"
        sql.append(
            "AND (fu.username ILIKE %s OR fu.display_name ILIKE %s OR bu.username ILIKE %s OR bu.display_name ILIKE %s)"
        )
        params.extend([p_like, p_like, p_like, p_like])
    sql.append("ORDER BY o.updated_at DESC LIMIT %s OFFSET %s")
    params.extend([lim, off])
    return _attach_latest(db.fetch_all(" ".join(sql), params))


def list_for_listing(user, listing_id, limit=50):
    """Only listing owner/FPO or authorised staff may list all offers on a listing (FR-051)."""
    listing_id = parse_uuid(listing_id, "listing_id")
    lim, _offset = clamp_pagination(limit, 0, default_limit=50, max_limit=100)
    expire_stale_offers()
    listing = db.fetch_one("SELECT farmer_uid FROM app.listings WHERE id = %s", (listing_id,))
    if not listing:
        raise NotFound(_("Listing not found."))
    allowed = str(user["uid"]) == str(listing["farmer_uid"]) or roles.has_perm(user, "offers.view_all")
    if not allowed and user["role"] == roles.FPO:
        allowed = bool(profiles.operator_can_act(user["uid"], listing["farmer_uid"], "respond_offers"))
    if not allowed:
        raise Forbidden(_("You cannot view confidential offers on this listing."))
    rows = db.fetch_all(
        """SELECT o.*, l.crop_id, l.district, c.name_en AS crop_name_en,
                  bp.organisation_name AS buyer_org, bu.verification_status AS buyer_verification
           FROM app.offers o
           JOIN app.listings l ON l.id = o.listing_id
           JOIN app.crops c ON c.id = l.crop_id
           JOIN app.users bu ON bu.uid = o.buyer_uid
           LEFT JOIN app.buyer_profiles bp ON bp.uid = o.buyer_uid
           WHERE o.listing_id = %s ORDER BY o.updated_at DESC LIMIT %s""",
        (listing_id, lim),
    )
    return _attach_latest(rows)
