"""Account registration, login, logout, recovery, consent and closure."""
from __future__ import annotations

import re

from django.conf import settings
from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from services import auth, db
from services.errors import Conflict, Forbidden, NotFound, ValidationFailed

USERNAME_RE = re.compile(r"^[a-z0-9_.]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LANGS = ("en", "hi", "pa")

PUBLIC_USER_FIELDS = ("uid", "username", "display_name", "role", "account_status",
                      "verification_status", "preferred_language", "created_at")


def normalise_username(value: str) -> str:
    return (value or "").strip().lower()


def get_user(uid):
    return db.fetch_one("SELECT * FROM app.users WHERE uid = %s", (uid,))


def public_user(user):
    return {k: user[k] for k in PUBLIC_USER_FIELDS} if user else None


def validate_password(password: str):
    errs = []
    if len(password or "") < 10:
        errs.append(_("Password must have at least 10 characters."))
    if password and password.isdigit():
        errs.append(_("Password cannot be only numbers."))
    return errs


def register(*, email, username, password, display_name, role, language, consent_terms, consent_privacy,
             created_by=None, allow_staff=False):
    email = (email or "").strip().lower()
    username = normalise_username(username)
    errors = {}
    if not EMAIL_RE.match(email):
        errors["email"] = [_("Enter a valid email address.")]
    if not USERNAME_RE.match(username):
        errors["username"] = [_("Use 3-30 lowercase letters, numbers, dots or underscores.")]
    pw = validate_password(password)
    if pw:
        errors["password"] = pw
    if not (display_name or "").strip() or len(display_name) > 100:
        errors["display_name"] = [_("Enter your name.")]
    allowed = roles.ROLE_LABELS if allow_staff else roles.SELF_REGISTER_ROLES
    if role not in allowed:
        errors["role"] = [_("Choose a valid role.")]
    if language not in LANGS:
        language = "en"
    if not (consent_terms and consent_privacy):
        errors["consent"] = [_("You must accept the terms and privacy notice to continue.")]
    if errors:
        raise ValidationFailed(_("Please correct the highlighted fields."), errors)
    if db.fetch_one("SELECT 1 FROM app.users WHERE username = %s OR email = %s", (username, email)):
        # Registration necessarily reveals taken usernames; message stays generic for email.
        raise Conflict(_("That username or email cannot be used. Try another."))
    try:
        uid = auth.provider().sign_up(email, password)
    except auth.EmailTaken:
        raise Conflict(_("That username or email cannot be used. Try another."))
    status = "approved" if role in roles.STAFF_ROLES else "pending"
    with db.transaction():
        db.execute(
            """INSERT INTO app.users (uid, email, username, display_name, role, preferred_language, verification_status)
               VALUES (%s, %s, %s, %s, %s, %s, %s)""",
            (uid, email, username, display_name.strip(), role, language, status))
        for ctype in ("terms", "privacy"):
            db.execute("""INSERT INTO app.consents (uid, consent_type, notice_version, granted, source)
                          VALUES (%s, %s, %s, true, %s)""",
                       (uid, ctype, settings.PRIVACY_NOTICE_VERSION, "registration_form"))
        audit.record(created_by or uid, "account.register", "user", uid, {"role": role})
    return get_user(uid)


def resolve_email(identifier: str) -> str | None:
    ident = (identifier or "").strip().lower()
    if "@" in ident:
        return ident
    return db.fetch_val("SELECT email FROM app.users WHERE username = %s", (ident,))


def login(identifier, password, ip="0.0.0.0"):
    """Returns (user, Session). Raises auth.AuthError with a generic message on any failure."""
    ident = (identifier or "").strip().lower()
    # Rate limiting / login throttling disabled (commented out):
    # if auth.is_locked(ident, ip):
    #     raise auth.AuthError(_("Too many attempts. Please wait 15 minutes and try again."))
    # failures = auth.recent_failures(ident, ip)
    # auth.progressive_delay(failures)
    email = resolve_email(ident) or f"unknown-{abs(hash(ident))}@invalid.invalid"
    generic = _("Login failed. Check your username/email and password.")
    try:
        session = auth.provider().sign_in(email, password or "")
    except auth.AuthError:
        # auth.record_attempt(ident, ip, False)
        raise auth.AuthError(generic)
    user = get_user(session.uid)
    if not user or user["account_status"] != "active":
        auth.provider().sign_out(session.access_token)
        # auth.record_attempt(ident, ip, False)
        # Suspended/closed accounts get the same generic message plus a help hint.
        raise auth.AuthError(generic)
    # auth.record_attempt(ident, ip, True)
    audit.record(user["uid"], "account.login", "user", user["uid"])
    return user, session


def logout(user, access_token):
    if access_token:
        auth.provider().sign_out(access_token)
    if user:
        db.execute("UPDATE app.push_subscriptions SET revoked_at = now() WHERE uid = %s AND revoked_at IS NULL",
                   (user["uid"],))
        audit.record(user["uid"], "account.logout", "user", user["uid"])


def set_language(user, language):
    if language not in LANGS:
        raise ValidationFailed(_("Unsupported language."))
    db.execute("UPDATE app.users SET preferred_language = %s, updated_at = now() WHERE uid = %s",
               (language, user["uid"]))


def record_consent(uid, consent_type, granted, source):
    db.execute("""INSERT INTO app.consents (uid, consent_type, notice_version, granted, source)
                  VALUES (%s, %s, %s, %s, %s)""",
               (uid, consent_type, settings.PRIVACY_NOTICE_VERSION, bool(granted), source))
    audit.record(uid, "consent.record", "consent", consent_type, {"granted": bool(granted)})


def list_consents(uid):
    return db.fetch_all("SELECT * FROM app.consents WHERE uid = %s ORDER BY id DESC LIMIT 50", (uid,))


# ---- data requests: correction / closure / staff-assisted recovery (FR-014, FR-084, FR-085)
def create_data_request(user, kind, details):
    if kind not in ("correction", "closure"):
        raise ValidationFailed(_("Invalid request type."))
    if not (details or "").strip() or len(details) > 2000:
        raise ValidationFailed(_("Describe your request (up to 2000 characters)."))
    from services.ids import new_id
    rid = new_id()
    db.execute("INSERT INTO app.data_requests (id, uid, kind, details) VALUES (%s, %s, %s, %s)",
               (rid, user["uid"], kind, details.strip()))
    audit.record(user["uid"], f"data_request.{kind}", "data_request", rid)
    return rid


def list_data_requests(status="open", limit=50):
    return db.fetch_all("""SELECT r.*, u.username, u.display_name FROM app.data_requests r
                           JOIN app.users u ON u.uid = r.uid WHERE r.status = %s
                           ORDER BY r.created_at LIMIT %s""", (status, limit))


def handle_data_request(staff, request_id, decision, note=""):
    if not roles.has_perm(staff, "data_requests.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    req = db.fetch_one("SELECT * FROM app.data_requests WHERE id = %s", (request_id,))
    if not req or req["status"] != "open":
        raise NotFound(_("Request not found."))
    if decision not in ("completed", "rejected"):
        raise ValidationFailed(_("Invalid decision."))
    with db.transaction():
        db.execute("UPDATE app.data_requests SET status = %s, handled_by = %s WHERE id = %s",
                   (decision, staff["uid"], request_id))
        if req["kind"] == "closure" and decision == "completed":
            # Retain transaction records for lawful retention; disable access (FR-084).
            db.execute("""UPDATE app.users SET account_status = 'closed', closed_at = now(), updated_at = now()
                          WHERE uid = %s""", (req["uid"],))
        audit.record(staff["uid"], f"data_request.{decision}", "data_request", request_id,
                     {"kind": req["kind"], "note": note}, on_behalf_of=req["uid"])


def staff_assisted_recovery(staff, username, new_password, identity_check_note):
    """FR-014: staff resets password after an approved identity check. Always audited."""
    if not roles.has_perm(staff, "account.recover"):
        raise Forbidden(_("You do not have permission for this action."))
    if len((identity_check_note or "").strip()) < 10:
        raise ValidationFailed(_("Record the identity check performed (at least 10 characters)."))
    errs = validate_password(new_password)
    if errs:
        raise ValidationFailed(errs[0])
    user = db.fetch_one("SELECT * FROM app.users WHERE username = %s", (normalise_username(username),))
    if not user:
        raise NotFound(_("User not found."))
    if user["role"] in roles.STAFF_ROLES and staff["role"] != roles.ADMIN:
        raise Forbidden(_("Only an administrator can recover staff accounts."))
    auth.provider().admin_set_password(user["uid"], new_password)
    audit.record(staff["uid"], "account.recovery", "user", user["uid"], {"identity_check": identity_check_note})


def set_account_status(staff, uid, status, reason):
    if not roles.has_perm(staff, "roles.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    if status not in ("active", "suspended"):
        raise ValidationFailed(_("Invalid status."))
    if str(uid) == str(staff["uid"]):
        raise Forbidden(_("You cannot change your own account status."))
    db.execute("UPDATE app.users SET account_status = %s, updated_at = now() WHERE uid = %s", (status, uid))
    audit.record(staff["uid"], f"account.{status}", "user", uid, {"reason": reason})


def change_role(staff, uid, new_role):
    if not roles.has_perm(staff, "roles.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    if new_role not in roles.ROLE_LABELS:
        raise ValidationFailed(_("Invalid role."))
    if str(uid) == str(staff["uid"]):
        raise Forbidden(_("You cannot change your own role."))
    old = get_user(uid)
    if not old:
        raise NotFound(_("User not found."))
    db.execute("UPDATE app.users SET role = %s, updated_at = now() WHERE uid = %s", (new_role, uid))
    audit.record(staff["uid"], "account.role_change", "user", uid, {"from": old["role"], "to": new_role})


def search_users(q="", role=None, verification=None, limit=50, offset=0):
    sql = "SELECT uid, username, display_name, email, role, account_status, verification_status, created_at FROM app.users WHERE true"
    params = []
    if q:
        sql += " AND (username ILIKE %s OR display_name ILIKE %s OR email ILIKE %s)"
        like = f"%{q}%"
        params += [like, like, like]
    if role:
        sql += " AND role = %s"
        params.append(role)
    if verification:
        sql += " AND verification_status = %s"
        params.append(verification)
    sql += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
    params += [min(limit, 100), offset]
    return db.fetch_all(sql, params)
