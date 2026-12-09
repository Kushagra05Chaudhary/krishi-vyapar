"""Profiles, farms, FPO authorisations, facilitator assistance, and verification (FR-015..FR-025, FR-040)."""
from __future__ import annotations

from decimal import Decimal, InvalidOperation

from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from apps.notifications import services as notify
from services import db
from services.errors import Forbidden, NotFound, ValidationFailed
from services.ids import new_id, parse_uuid
from services.pagination import clamp_pagination

BUYER_TYPES = ("trader", "wholesaler", "retailer", "processor", "institution")
VERIFICATION_STATES = ("pending", "approved", "rejected", "more_info", "suspended")


def _req(data, fields):
    errors = {}
    clean = {}
    for f, maxlen in fields.items():
        v = (data.get(f) or "").strip()
        if not v:
            errors[f] = [_("This field is required.")]
        elif len(v) > maxlen:
            errors[f] = [_("Too long.")]
        clean[f] = v
    return clean, errors


def _opt(data, f, maxlen=200):
    return (data.get(f) or "").strip()[:maxlen]


def _phone(value):
    v = (value or "").strip().replace(" ", "")
    if v and not (v.lstrip("+").isdigit() and 8 <= len(v.lstrip("+")) <= 15):
        raise ValidationFailed(_("Enter a valid phone number."), {"contact_phone": [_("Enter a valid phone number.")]})
    return v


# ------------------------------------------------------------------ farmer
def farmer_profile(uid):
    return db.fetch_one("SELECT * FROM app.farmer_profiles WHERE uid = %s", (uid,))


def save_farmer_profile(user, data):
    if user["role"] != roles.FARMER:
        raise Forbidden(_("Only farmers have a farmer profile."))
    clean, errors = _req(data, {"full_name": 100, "village": 100, "district": 100, "state": 100})
    radius = data.get("market_radius_km") or None
    if radius not in (None, ""):
        try:
            radius = int(radius)
            if not 1 <= radius <= 1000:
                raise ValueError
        except (TypeError, ValueError):
            errors["market_radius_km"] = [_("Enter a distance between 1 and 1000 km.")]
    else:
        radius = None
    if errors:
        raise ValidationFailed(_("Please correct the highlighted fields."), errors)
    phone = _phone(data.get("contact_phone"))
    with db.transaction():
        db.execute(
            """INSERT INTO app.farmer_profiles (uid, full_name, village, block, district, state, contact_phone,
                    market_radius_km, crops_grown)
               VALUES (%(uid)s, %(full_name)s, %(village)s, %(block)s, %(district)s, %(state)s, %(phone)s, %(radius)s, %(crops)s)
               ON CONFLICT (uid) DO UPDATE SET full_name = EXCLUDED.full_name, village = EXCLUDED.village,
                 block = EXCLUDED.block, district = EXCLUDED.district, state = EXCLUDED.state,
                 contact_phone = EXCLUDED.contact_phone, market_radius_km = EXCLUDED.market_radius_km,
                 crops_grown = EXCLUDED.crops_grown, updated_at = now()""",
            {**clean, "uid": user["uid"], "block": _opt(data, "block", 100), "phone": phone, "radius": radius,
             "crops": _opt(data, "crops_grown", 300)})
        audit.record(user["uid"], "profile.farmer_save", "farmer_profile", user["uid"])
    return farmer_profile(user["uid"])


def farms(uid):
    return db.fetch_all("SELECT * FROM app.farms WHERE farmer_uid = %s ORDER BY created_at LIMIT 50", (uid,))


def add_farm(user, data):
    if user["role"] != roles.FARMER:
        raise Forbidden(_("Only farmers can add farms."))
    clean, errors = _req(data, {"name": 100, "village": 100, "district": 100})
    area = data.get("approx_area_acres") or None
    if area:
        try:
            area = Decimal(str(area))
            if area <= 0 or area > 100000:
                raise InvalidOperation
        except InvalidOperation:
            errors["approx_area_acres"] = [_("Enter a positive area.")]
    if errors:
        raise ValidationFailed(_("Please correct the highlighted fields."), errors)
    fid = new_id()
    with db.transaction():
        db.execute("""INSERT INTO app.farms (id, farmer_uid, name, village, district, approx_area_acres, crops, approx_production)
                      VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
                   (fid, user["uid"], clean["name"], clean["village"], clean["district"], area,
                    _opt(data, "crops", 300), _opt(data, "approx_production", 200)))
        audit.record(user["uid"], "farm.add", "farm", fid)
    return fid


def delete_farm(user, farm_id):
    farm_id = parse_uuid(farm_id, "farm_id")
    with db.transaction():
        n = db.execute("DELETE FROM app.farms WHERE id = %s AND farmer_uid = %s", (farm_id, user["uid"]))
        if not n:
            raise NotFound(_("Farm not found."))
        audit.record(user["uid"], "farm.delete", "farm", farm_id)


# ------------------------------------------------------------------ buyer
def buyer_profile(uid):
    return db.fetch_one("SELECT * FROM app.buyer_profiles WHERE uid = %s", (uid,))


def save_buyer_profile(user, data):
    if user["role"] != roles.BUYER:
        raise Forbidden(_("Only buyers have a buyer profile."))
    clean, errors = _req(data, {"organisation_name": 150, "business_address": 300, "district": 100,
                                "state": 100, "contact_person": 100})
    if data.get("buyer_type") not in BUYER_TYPES:
        errors["buyer_type"] = [_("Choose a buyer type.")]
    if errors:
        raise ValidationFailed(_("Please correct the highlighted fields."), errors)
    phone = _phone(data.get("contact_phone"))
    with db.transaction():
        existed = buyer_profile(user["uid"]) is not None
        db.execute(
            """INSERT INTO app.buyer_profiles (uid, buyer_type, organisation_name, business_address, district, state,
                    operating_markets, produce_categories, contact_person, contact_phone)
               VALUES (%(uid)s, %(bt)s, %(organisation_name)s, %(business_address)s, %(district)s, %(state)s,
                    %(om)s, %(pc)s, %(contact_person)s, %(phone)s)
               ON CONFLICT (uid) DO UPDATE SET buyer_type = EXCLUDED.buyer_type,
                 organisation_name = EXCLUDED.organisation_name, business_address = EXCLUDED.business_address,
                 district = EXCLUDED.district, state = EXCLUDED.state, operating_markets = EXCLUDED.operating_markets,
                 produce_categories = EXCLUDED.produce_categories, contact_person = EXCLUDED.contact_person,
                 contact_phone = EXCLUDED.contact_phone, updated_at = now()""",
            {**clean, "uid": user["uid"], "bt": data["buyer_type"], "om": _opt(data, "operating_markets", 300),
             "pc": _opt(data, "produce_categories", 300), "phone": phone})
        if not existed:
            open_verification_case(user["uid"])
        audit.record(user["uid"], "profile.buyer_save", "buyer_profile", user["uid"])
    return buyer_profile(user["uid"])


# ------------------------------------------------------------------ transporter
def transporter_profile(uid):
    return db.fetch_one("SELECT * FROM app.transporter_profiles WHERE uid = %s", (uid,))


def transporter_profile_completeness(profile: dict | None) -> dict:
    """Compute profile completeness strictly from existing schema fields."""
    if not profile:
        return {"complete": False, "missing_fields": ["full_name", "vehicle_type", "district", "state", "contact_phone"]}
    missing = [
        f
        for f in ("full_name", "vehicle_type", "district", "state", "contact_phone")
        if not (profile.get(f) or "").strip()
    ]
    return {"complete": len(missing) == 0, "missing_fields": missing}


def save_transporter_profile(user, data):
    if user["role"] != roles.TRANSPORTER:
        raise Forbidden(_("Only transporters have a transporter profile."))
    clean, errors = _req(data, {"full_name": 100, "district": 100, "state": 100})
    vehicle = _opt(data, "vehicle_type", 100)
    if errors:
        raise ValidationFailed(_("Please correct the highlighted fields."), errors)
    phone = _phone(data.get("contact_phone"))
    with db.transaction():
        existed = transporter_profile(user["uid"]) is not None
        db.execute(
            """INSERT INTO app.transporter_profiles (uid, full_name, vehicle_type, district, state, contact_phone)
               VALUES (%s, %s, %s, %s, %s, %s)
               ON CONFLICT (uid) DO UPDATE SET full_name = EXCLUDED.full_name, vehicle_type = EXCLUDED.vehicle_type,
                 district = EXCLUDED.district, state = EXCLUDED.state, contact_phone = EXCLUDED.contact_phone,
                 updated_at = now()""",
            (user["uid"], clean["full_name"], vehicle, clean["district"], clean["state"], phone),
        )
        if not existed and user.get("verification_status") == "pending":
            open_verification_case(user["uid"])
        audit.record(user["uid"], "profile.transporter_save", "transporter_profile", user["uid"])
    return transporter_profile(user["uid"])


# ------------------------------------------------------------------ verification (FR-017..019, FR-075)
def open_verification_case(uid):
    db.execute("INSERT INTO app.verification_cases (id, subject_uid, status) VALUES (%s, %s, 'pending')",
               (new_id(), uid))


def verification_history(uid):
    return db.fetch_all("""SELECT v.*, r.display_name AS reviewer_name, r.username AS reviewer_username
                           FROM app.verification_cases v
                           LEFT JOIN app.users r ON r.uid = v.reviewer_uid
                           WHERE v.subject_uid = %s ORDER BY v.created_at DESC LIMIT 20""", (uid,))


def verification_detail(staff, subject_uid) -> dict:
    """Return bounded, masked applicant dossier, role profile, verification history, and audit trail."""
    if not roles.has_perm(staff, "verification.review"):
        raise Forbidden(_("You do not have permission for this action."))
    subject_uid = parse_uuid(subject_uid, "subject_uid")
    from apps.accounts.services import mask_email

    subject = db.fetch_one(
        """SELECT uid, username, display_name, email, role, account_status,
                  verification_status, preferred_language, created_at, updated_at
           FROM app.users WHERE uid = %s""",
        (subject_uid,),
    )
    if not subject or subject["role"] not in roles.SELF_REGISTER_ROLES:
        raise NotFound(_("Applicant not found."))
    subject["email_masked"] = mask_email(subject.pop("email", ""))

    role = subject["role"]
    profile = None
    farms_list = []
    groups_list = []
    authorisations_list = []
    if role == roles.FARMER:
        profile = farmer_profile(subject_uid)
        farms_list = farms(subject_uid)
        authorisations_list = authorisations_for_farmer(subject_uid)
    elif role == roles.BUYER:
        profile = buyer_profile(subject_uid)
    elif role == roles.TRANSPORTER:
        profile = transporter_profile(subject_uid)
    elif role == roles.FPO:
        groups_list = groups_for_operator(subject_uid)
        authorisations_list = authorisations_for_operator(subject_uid)

    audit_events = db.fetch_all(
        """SELECT a.id, a.action, a.entity_type, a.entity_id, a.details, a.created_at,
                  au.username AS actor_username, au.display_name AS actor_name
           FROM app.audit_events a
           LEFT JOIN app.users au ON au.uid = a.actor_uid
           WHERE (a.entity_type = 'user' AND a.entity_id = %s)
              OR (a.actor_uid = %s AND a.entity_type IN (
                    'farmer_profile', 'buyer_profile', 'transporter_profile',
                    'farm', 'farmer_group', 'group_authorisation'
                  ))
           ORDER BY a.id DESC LIMIT 30""",
        (str(subject_uid), subject_uid),
    )
    return {
        "subject": subject,
        "profile": profile,
        "farms": farms_list,
        "groups": groups_list,
        "authorisations": authorisations_list,
        "history": verification_history(subject_uid),
        "audit_events": audit_events,
    }


def verification_queue(status="pending", limit=50, offset=0):
    lim, off = clamp_pagination(limit, offset, default_limit=50, max_limit=100)
    return db.fetch_all("""SELECT uid, username, display_name, role, verification_status, created_at
                           FROM app.users WHERE verification_status = %s
                             AND role IN ('farmer','buyer','transporter','fpo_operator')
                           ORDER BY created_at LIMIT %s OFFSET %s""", (status, lim, off))


def decide_verification(staff, subject_uid, status, reason):
    if not roles.has_perm(staff, "verification.review"):
        raise Forbidden(_("You do not have permission for this action."))
    subject_uid = parse_uuid(subject_uid, "subject_uid")
    if status not in VERIFICATION_STATES:
        raise ValidationFailed(_("Invalid verification status."))
    if status in ("rejected", "more_info", "suspended") and len((reason or "").strip()) < 3:
        raise ValidationFailed(_("A reason is required for this decision."))
    subject = db.fetch_one("SELECT * FROM app.users WHERE uid = %s", (subject_uid,))
    if not subject:
        raise NotFound(_("User not found."))
    if subject["role"] not in roles.SELF_REGISTER_ROLES:
        raise Forbidden(_("Only marketplace applicant accounts can be verified here."))
    if str(subject_uid) == str(staff["uid"]):
        raise Forbidden(_("You cannot verify your own account."))
    with db.transaction():
        db.execute("UPDATE app.users SET verification_status = %s, updated_at = now() WHERE uid = %s",
                   (status, subject_uid))
        db.execute("""INSERT INTO app.verification_cases (id, subject_uid, status, reviewer_uid, reason)
                      VALUES (%s, %s, %s, %s, %s)""", (new_id(), subject_uid, status, staff["uid"], reason or ""))
        audit.record(staff["uid"], "verification.decide", "user", subject_uid, {"status": status, "reason": reason})
    notify.notify(subject_uid, "verification.updated", {"status": status}, "/dashboard/")


# ------------------------------------------------------------------ FPO groups & authorisation (FR-024)
def create_group(user, name, district, state):
    if user["role"] != roles.FPO:
        raise Forbidden(_("Only FPO operators can create groups."))
    if not all((name or "").strip() and len(name) <= 150 for name in (name, district, state)):
        raise ValidationFailed(_("Name, district and state are required."))
    gid = new_id()
    with db.transaction():
        db.execute("INSERT INTO app.farmer_groups (id, name, district, state, operator_uid) VALUES (%s, %s, %s, %s, %s)",
                   (gid, name.strip(), district.strip(), state.strip(), user["uid"]))
        audit.record(user["uid"], "group.create", "farmer_group", gid)
    return gid


def groups_for_operator(uid):
    return db.fetch_all("SELECT * FROM app.farmer_groups WHERE operator_uid = %s ORDER BY created_at LIMIT 20", (uid,))


def request_authorisation(user, group_id, farmer_username, scope):
    """Operator requests; farmer must explicitly approve before it becomes active."""
    group_id = parse_uuid(group_id, "group_id")
    group = db.fetch_one("SELECT * FROM app.farmer_groups WHERE id = %s AND operator_uid = %s", (group_id, user["uid"]))
    if not group:
        raise NotFound(_("Group not found."))
    if scope not in ("manage_listings", "respond_offers"):
        raise ValidationFailed(_("Invalid scope."))
    farmer = db.fetch_one("SELECT uid FROM app.users WHERE username = %s AND role = 'farmer'",
                          ((farmer_username or "").strip().lower(),))
    if not farmer:
        raise NotFound(_("Farmer not found."))
    aid = new_id()
    with db.transaction():
        db.execute("""INSERT INTO app.group_authorisations (id, group_id, farmer_uid, scope) VALUES (%s, %s, %s, %s)
                      ON CONFLICT (group_id, farmer_uid, scope) DO UPDATE SET status = 'pending', farmer_consented_at = NULL""",
                   (aid, group_id, farmer["uid"], scope))
        audit.record(user["uid"], "group.authorisation_request", "farmer_group", group_id,
                     {"scope": scope}, on_behalf_of=farmer["uid"])


def authorisations_for_farmer(uid):
    return db.fetch_all("""SELECT a.*, g.name AS group_name FROM app.group_authorisations a
                           JOIN app.farmer_groups g ON g.id = a.group_id
                           WHERE a.farmer_uid = %s ORDER BY a.created_at DESC LIMIT 50""", (uid,))


def authorisations_for_operator(uid):
    return db.fetch_all("""SELECT a.*, g.name AS group_name, u.display_name AS farmer_name, u.username AS farmer_username
                           FROM app.group_authorisations a JOIN app.farmer_groups g ON g.id = a.group_id
                           JOIN app.users u ON u.uid = a.farmer_uid
                           WHERE g.operator_uid = %s ORDER BY a.created_at DESC LIMIT 100""", (uid,))


def farmer_respond_authorisation(user, auth_id, approve: bool):
    auth_id = parse_uuid(auth_id, "auth_id")
    status = "active" if approve else "revoked"
    with db.transaction():
        row = db.fetch_one(
            "SELECT * FROM app.group_authorisations WHERE id = %s AND farmer_uid = %s FOR UPDATE",
            (auth_id, user["uid"]),
        )
        if not row:
            raise NotFound(_("Authorisation not found."))
        db.execute("""UPDATE app.group_authorisations SET status = %s,
                      farmer_consented_at = CASE WHEN %s THEN now() ELSE farmer_consented_at END WHERE id = %s""",
                   (status, approve, auth_id))
        db.execute("""INSERT INTO app.consents (uid, consent_type, notice_version, granted, source)
                      VALUES (%s, %s, 'fpo-auth-v1', %s, 'farmer_dashboard')""",
                   (user["uid"], f"fpo_authorisation:{row['scope']}", approve))
        audit.record(user["uid"], f"group.authorisation_{status}", "group_authorisation", auth_id, {"scope": row["scope"]})


def operator_can_act(operator_uid, farmer_uid, scope) -> dict | None:
    """Returns the active authorisation row (with group id) or None."""
    return db.fetch_one("""SELECT a.*, g.id AS gid FROM app.group_authorisations a
                           JOIN app.farmer_groups g ON g.id = a.group_id
                           WHERE g.operator_uid = %s AND a.farmer_uid = %s AND a.scope = %s AND a.status = 'active'""",
                        (operator_uid, farmer_uid, scope))


def authorised_farmers(operator_uid, scope):
    return db.fetch_all(
        """SELECT DISTINCT u.uid, u.username, u.display_name
           FROM app.group_authorisations a
           JOIN app.farmer_groups g ON g.id = a.group_id
           JOIN app.users u ON u.uid = a.farmer_uid
           WHERE g.operator_uid = %s AND a.scope = %s AND a.status = 'active'
           ORDER BY u.display_name, u.username
           LIMIT 200""",
        (operator_uid, scope),
    )


# ------------------------------------------------------------------ facilitator (FR-021)
def record_facilitation(facilitator, farmer_username, action, permission_note):
    if not roles.has_perm(facilitator, "facilitate"):
        raise Forbidden(_("Only field facilitators can record assisted actions."))
    if len((permission_note or "").strip()) < 5 or not (action or "").strip():
        raise ValidationFailed(_("Record the action and how the farmer gave permission."))
    farmer = db.fetch_one("SELECT uid FROM app.users WHERE username = %s", ((farmer_username or "").strip().lower(),))
    if not farmer:
        raise NotFound(_("Farmer not found."))
    with db.transaction():
        db.execute("""INSERT INTO app.facilitator_actions (facilitator_uid, farmer_uid, action, permission_note)
                      VALUES (%s, %s, %s, %s)""", (facilitator["uid"], farmer["uid"], action.strip()[:200],
                                                  permission_note.strip()[:500]))
        audit.record(facilitator["uid"], "facilitator.assist", "user", farmer["uid"],
                     {"action": action}, on_behalf_of=farmer["uid"])


def facilitation_log(facilitator_uid, limit=50):
    return db.fetch_all("""SELECT f.*, u.username FROM app.facilitator_actions f JOIN app.users u ON u.uid = f.farmer_uid
                           WHERE f.facilitator_uid = %s ORDER BY f.id DESC LIMIT %s""", (facilitator_uid, limit))


# ------------------------------------------------------------------ P2.4 Staff Profile Directory & Controlled Corrections
def staff_list_profiles(staff, *, role="", q="", verification="", limit=30, offset=0):
    if not roles.has_perm(staff, "profiles.view"):
        raise Forbidden(_("You do not have permission to view profiles."))
    from apps.accounts.services import mask_email

    lim, off = clamp_pagination(limit, offset, default_limit=30, max_limit=100)
    sql = [
        """SELECT u.uid, u.username, u.display_name, u.email, u.role, u.verification_status,
                  u.account_status, u.created_at,
                  COALESCE(fp.district, bp.district, tp.district, '') AS district,
                  COALESCE(fp.state, bp.state, tp.state, '') AS state,
                  bp.organisation_name AS buyer_org,
                  tp.vehicle_type AS vehicle_type,
                  (fp.uid IS NOT NULL OR bp.uid IS NOT NULL OR tp.uid IS NOT NULL) AS has_profile,
                  (SELECT count(*) FROM app.farms fm WHERE fm.farmer_uid = u.uid) AS farms_count,
                  (SELECT count(*) FROM app.farmer_groups fg WHERE fg.operator_uid = u.uid) AS groups_count
           FROM app.users u
           LEFT JOIN app.farmer_profiles fp ON fp.uid = u.uid
           LEFT JOIN app.buyer_profiles bp ON bp.uid = u.uid
           LEFT JOIN app.transporter_profiles tp ON tp.uid = u.uid
           WHERE u.role IN ('farmer', 'buyer', 'transporter', 'fpo_operator')"""
    ]
    params = []
    if (role or "").strip() in roles.SELF_REGISTER_ROLES:
        sql.append("AND u.role = %s")
        params.append(role.strip())
    if (verification or "").strip() in VERIFICATION_STATES:
        sql.append("AND u.verification_status = %s")
        params.append(verification.strip())
    q_clean = (q or "").strip()
    if q_clean:
        like = f"%{q_clean}%"
        sql.append(
            """AND (u.username ILIKE %s OR u.display_name ILIKE %s
                    OR COALESCE(fp.village, '') ILIKE %s
                    OR COALESCE(fp.district, bp.district, tp.district, '') ILIKE %s
                    OR COALESCE(bp.organisation_name, '') ILIKE %s)"""
        )
        params.extend([like, like, like, like, like])
    sql.append("ORDER BY u.created_at DESC LIMIT %s OFFSET %s")
    params.extend([lim, off])
    rows = db.fetch_all(" ".join(sql), params)
    for r in rows:
        r["email_masked"] = mask_email(r.pop("email", ""))
    return rows


def staff_profile_detail(staff, uid) -> dict:
    if not roles.has_perm(staff, "profiles.view"):
        raise Forbidden(_("You do not have permission to view profiles."))
    uid = parse_uuid(uid, "uid")
    from apps.accounts.services import mask_email

    user_row = db.fetch_one(
        """SELECT uid, username, display_name, email, role, account_status,
                  verification_status, preferred_language, created_at, updated_at
           FROM app.users WHERE uid = %s""",
        (uid,),
    )
    if not user_row or user_row["role"] not in roles.SELF_REGISTER_ROLES:
        raise NotFound(_("Marketplace user profile not found."))
    user_row["email_masked"] = mask_email(user_row.pop("email", ""))

    role = user_row["role"]
    profile = None
    farms_list = []
    groups_list = []
    authorisations_list = []
    if role == roles.FARMER:
        profile = farmer_profile(uid)
        farms_list = farms(uid)
        authorisations_list = authorisations_for_farmer(uid)
    elif role == roles.BUYER:
        profile = buyer_profile(uid)
    elif role == roles.TRANSPORTER:
        profile = transporter_profile(uid)
    elif role == roles.FPO:
        groups_list = groups_for_operator(uid)
        authorisations_list = authorisations_for_operator(uid)

    op_counts = {
        "listings_count": int(db.fetch_val("SELECT count(*) FROM app.listings WHERE farmer_uid = %s", (uid,)) or 0),
        "orders_count": int(
            db.fetch_val("SELECT count(*) FROM app.orders WHERE farmer_uid = %s OR buyer_uid = %s", (uid, uid)) or 0
        ),
    }
    corrections = db.fetch_all(
        """SELECT a.id, a.action, a.details, a.created_at, au.username AS actor_username
           FROM app.audit_events a
           LEFT JOIN app.users au ON au.uid = a.actor_uid
           WHERE a.action = 'profile.staff_correct' AND a.entity_id = %s
           ORDER BY a.id DESC LIMIT 20""",
        (str(uid),),
    )
    return {
        "subject": user_row,
        "profile": profile,
        "farms": farms_list,
        "groups": groups_list,
        "authorisations": authorisations_list,
        "history": verification_history(uid),
        "op_counts": op_counts,
        "corrections": corrections,
    }


def staff_correct_profile(staff, uid, data, reason):
    """Apply an allowlisted, audited profile correction without touching verification/role/status."""
    if not roles.has_perm(staff, "profiles.correct"):
        raise Forbidden(_("You do not have permission to correct profiles."))
    uid = parse_uuid(uid, "uid")
    note = (reason or "").strip()[:300]
    if len(note) < 5:
        raise ValidationFailed(_("Record a correction reason (at least 5 characters)."))
    subject = db.fetch_one("SELECT uid, role FROM app.users WHERE uid = %s", (uid,))
    if not subject or subject["role"] not in roles.SELF_REGISTER_ROLES:
        raise NotFound(_("Marketplace user profile not found."))

    role = subject["role"]
    if role == roles.FARMER:
        existing = farmer_profile(uid)
        if not existing:
            raise NotFound(_("Farmer profile has not been submitted yet."))
        clean, errors = _req(data, {"full_name": 100, "village": 100, "district": 100, "state": 100})
        if errors:
            raise ValidationFailed(_("Please correct the highlighted fields."), errors)
        phone = _phone(data.get("contact_phone"))
        after = {
            "full_name": clean["full_name"],
            "village": clean["village"],
            "block": _opt(data, "block", 100),
            "district": clean["district"],
            "state": clean["state"],
            "contact_phone": phone,
            "crops_grown": _opt(data, "crops_grown", 300),
        }
        before = {k: existing.get(k, "") for k in after}
        with db.transaction():
            db.execute(
                """UPDATE app.farmer_profiles
                   SET full_name = %(full_name)s, village = %(village)s, block = %(block)s,
                       district = %(district)s, state = %(state)s, contact_phone = %(contact_phone)s,
                       crops_grown = %(crops_grown)s, updated_at = now()
                   WHERE uid = %(uid)s""",
                {**after, "uid": uid},
            )
            audit.record(
                staff["uid"],
                "profile.staff_correct",
                "farmer_profile",
                uid,
                {"reason": note, "before": before, "after": after},
                on_behalf_of=uid,
            )
        return

    if role == roles.BUYER:
        existing = buyer_profile(uid)
        if not existing:
            raise NotFound(_("Buyer profile has not been submitted yet."))
        clean, errors = _req(
            data,
            {"organisation_name": 150, "business_address": 300, "district": 100, "state": 100, "contact_person": 100},
        )
        if data.get("buyer_type") not in BUYER_TYPES:
            errors["buyer_type"] = [_("Choose a buyer type.")]
        if errors:
            raise ValidationFailed(_("Please correct the highlighted fields."), errors)
        phone = _phone(data.get("contact_phone"))
        after = {
            "buyer_type": data["buyer_type"],
            "organisation_name": clean["organisation_name"],
            "business_address": clean["business_address"],
            "district": clean["district"],
            "state": clean["state"],
            "operating_markets": _opt(data, "operating_markets", 300),
            "produce_categories": _opt(data, "produce_categories", 300),
            "contact_person": clean["contact_person"],
            "contact_phone": phone,
        }
        before = {k: existing.get(k, "") for k in after}
        with db.transaction():
            db.execute(
                """UPDATE app.buyer_profiles
                   SET buyer_type = %(buyer_type)s, organisation_name = %(organisation_name)s,
                       business_address = %(business_address)s, district = %(district)s, state = %(state)s,
                       operating_markets = %(operating_markets)s, produce_categories = %(produce_categories)s,
                       contact_person = %(contact_person)s, contact_phone = %(contact_phone)s, updated_at = now()
                   WHERE uid = %(uid)s""",
                {**after, "uid": uid},
            )
            audit.record(
                staff["uid"],
                "profile.staff_correct",
                "buyer_profile",
                uid,
                {"reason": note, "before": before, "after": after},
                on_behalf_of=uid,
            )
        return

    if role == roles.TRANSPORTER:
        existing = transporter_profile(uid)
        if not existing:
            raise NotFound(_("Transporter profile has not been submitted yet."))
        clean, errors = _req(data, {"full_name": 100, "district": 100, "state": 100})
        if errors:
            raise ValidationFailed(_("Please correct the highlighted fields."), errors)
        phone = _phone(data.get("contact_phone"))
        after = {
            "full_name": clean["full_name"],
            "vehicle_type": _opt(data, "vehicle_type", 100),
            "district": clean["district"],
            "state": clean["state"],
            "contact_phone": phone,
        }
        before = {k: existing.get(k, "") for k in after}
        with db.transaction():
            db.execute(
                """UPDATE app.transporter_profiles
                   SET full_name = %(full_name)s, vehicle_type = %(vehicle_type)s,
                       district = %(district)s, state = %(state)s, contact_phone = %(contact_phone)s,
                       updated_at = now()
                   WHERE uid = %(uid)s""",
                {**after, "uid": uid},
            )
            audit.record(
                staff["uid"],
                "profile.staff_correct",
                "transporter_profile",
                uid,
                {"reason": note, "before": before, "after": after},
                on_behalf_of=uid,
            )
        return

    raise ValidationFailed(_("Controlled corrections apply to farmer, buyer, and transporter profiles."))
