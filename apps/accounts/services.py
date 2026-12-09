"""Account registration, login, logout, recovery, consent and closure."""
from __future__ import annotations

import re

from django.conf import settings
from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from services import auth, db
from services.client_ip import normalize_ip
from services.errors import Conflict, Forbidden, NotFound, ValidationFailed
from services.ids import parse_uuid
from services.pagination import clamp_pagination

USERNAME_RE = re.compile(r"^[a-z0-9_.]{3,30}$")
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
LANGS = ("en", "hi", "pa")

PUBLIC_USER_FIELDS = ("uid", "username", "display_name", "role", "account_status",
                      "verification_status", "preferred_language", "created_at")


def normalise_username(value: str) -> str:
    return (value or "").strip().lower()


def mask_email(email: str | None) -> str:
    """Mask email local-part for staff directory display without exposing raw addresses."""
    if not email or "@" not in email:
        return ""
    local, domain = email.split("@", 1)
    if len(local) <= 1:
        return f"***@{domain}"
    return f"{local[0]}***@{domain}"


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
    try:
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
    except db.UniqueViolation as exc:
        raise Conflict(_("That username or email cannot be used. Try another.")) from exc
    return get_user(uid)


def resolve_email(identifier: str) -> str | None:
    ident = (identifier or "").strip().lower()
    if "@" in ident:
        return ident
    return db.fetch_val("SELECT email FROM app.users WHERE username = %s", (ident,))


def login(identifier, password, ip="0.0.0.0"):
    """Returns (user, Session). Raises auth.AuthError with a generic message on any failure."""
    ident = (identifier or "").strip().lower()
    ip = normalize_ip(ip)
    if auth.is_locked(ident, ip):
        raise auth.AuthError(_("Too many attempts. Please wait 15 minutes and try again."))
    failures = auth.recent_failures(ident, ip)
    auth.progressive_delay(failures)
    email = resolve_email(ident) or f"unknown-{abs(hash(ident))}@invalid.invalid"
    generic = _("Login failed. Check your username/email and password.")
    try:
        session = auth.provider().sign_in(email, password or "")
    except auth.AuthError:
        auth.record_attempt(ident, ip, False)
        raise auth.AuthError(generic)
    user = get_user(session.uid)
    if not user or user["account_status"] != "active":
        auth.provider().sign_out(session.access_token)
        auth.record_attempt(ident, ip, False)
        # Suspended/closed accounts get the same generic message plus a help hint.
        raise auth.AuthError(generic)
    auth.record_attempt(ident, ip, True)
    audit.record(user["uid"], "account.login", "user", user["uid"])
    return user, session


def logout(user, access_token):
    if access_token:
        auth.provider().sign_out(access_token)
    if user:
        with db.transaction():
            db.execute("UPDATE app.push_subscriptions SET revoked_at = now() WHERE uid = %s AND revoked_at IS NULL",
                       (user["uid"],))
            audit.record(user["uid"], "account.logout", "user", user["uid"])


def set_language(user, language):
    if language not in LANGS:
        raise ValidationFailed(_("Unsupported language."))
    db.execute("UPDATE app.users SET preferred_language = %s, updated_at = now() WHERE uid = %s",
               (language, user["uid"]))


def record_consent(uid, consent_type, granted, source):
    with db.transaction():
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
    with db.transaction():
        db.execute("INSERT INTO app.data_requests (id, uid, kind, details) VALUES (%s, %s, %s, %s)",
                   (rid, user["uid"], kind, details.strip()))
        audit.record(user["uid"], f"data_request.{kind}", "data_request", rid)
    return rid


def list_data_requests(staff, status="open", limit=50):
    if not roles.has_perm(staff, "data_requests.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    bounded = max(1, min(int(limit), 100))
    return db.fetch_all("""SELECT r.*, u.username, u.display_name FROM app.data_requests r
                           JOIN app.users u ON u.uid = r.uid WHERE r.status = %s
                           ORDER BY r.created_at LIMIT %s""", (status, bounded))


def handle_data_request(staff, request_id, decision, note=""):
    if not roles.has_perm(staff, "data_requests.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    request_id = parse_uuid(request_id, "request_id")
    req = db.fetch_one("SELECT * FROM app.data_requests WHERE id = %s", (request_id,))
    if not req or req["status"] != "open":
        raise NotFound(_("Request not found."))
    if decision not in ("completed", "rejected"):
        raise ValidationFailed(_("Invalid decision."))
    clean_note = (note or "").strip()[:500]
    if decision == "rejected" and len(clean_note) < 3:
        raise ValidationFailed(_("Provide a brief reason when rejecting a data request."))
    with db.transaction():
        db.execute("UPDATE app.data_requests SET status = %s, handled_by = %s WHERE id = %s",
                   (decision, staff["uid"], request_id))
        if req["kind"] == "closure" and decision == "completed":
            # Retain transaction records for lawful retention; disable access (FR-084).
            db.execute("""UPDATE app.users SET account_status = 'closed', closed_at = now(), updated_at = now()
                          WHERE uid = %s""", (req["uid"],))
            db.execute(
                "UPDATE app.push_subscriptions SET revoked_at = now(), last_error = 'account_closed' "
                "WHERE uid = %s AND revoked_at IS NULL",
                (req["uid"],),
            )
        audit.record(staff["uid"], f"data_request.{decision}", "data_request", request_id,
                     {"kind": req["kind"], "note": clean_note}, on_behalf_of=req["uid"])


def staff_list_consents(staff, *, q="", consent_type="", limit=30, offset=0):
    if not roles.has_perm(staff, "consents.view"):
        raise Forbidden(_("You do not have permission to view consent records."))
    lim, off = clamp_pagination(limit, offset, default_limit=30, max_limit=100)
    sql = [
        """SELECT c.id, c.uid, c.consent_type, c.notice_version, c.granted, c.source, c.created_at,
                  u.username, u.display_name, u.role
           FROM app.consents c
           JOIN app.users u ON u.uid = c.uid
           WHERE true"""
    ]
    params = []
    if (consent_type or "").strip():
        sql.append("AND c.consent_type = %s")
        params.append(consent_type.strip())
    q_clean = (q or "").strip()
    if q_clean:
        like = f"%{q_clean}%"
        sql.append("AND (u.username ILIKE %s OR u.display_name ILIKE %s OR c.consent_type ILIKE %s OR c.source ILIKE %s)")
        params.extend([like, like, like, like])
    sql.append("ORDER BY c.id DESC LIMIT %s OFFSET %s")
    params.extend([lim, off])
    return db.fetch_all(" ".join(sql), params)


def staff_list_data_requests(staff, *, status="", q="", limit=30, offset=0):
    if not (roles.has_perm(staff, "consents.view") or roles.has_perm(staff, "data_requests.manage")):
        raise Forbidden(_("You do not have permission to view data requests."))
    lim, off = clamp_pagination(limit, offset, default_limit=30, max_limit=100)
    sql = [
        """SELECT r.*, u.username, u.display_name, u.account_status,
                  hu.username AS handled_by_username, hu.display_name AS handled_by_name
           FROM app.data_requests r
           JOIN app.users u ON u.uid = r.uid
           LEFT JOIN app.users hu ON hu.uid = r.handled_by
           WHERE true"""
    ]
    params = []
    if (status or "").strip() in ("open", "completed", "rejected"):
        sql.append("AND r.status = %s")
        params.append(status.strip())
    q_clean = (q or "").strip()
    if q_clean:
        like = f"%{q_clean}%"
        sql.append("AND (u.username ILIKE %s OR u.display_name ILIKE %s OR r.details ILIKE %s)")
        params.extend([like, like, like])
    sql.append("ORDER BY r.created_at DESC LIMIT %s OFFSET %s")
    params.extend([lim, off])
    return db.fetch_all(" ".join(sql), params)


def request_password_reset(identifier: str, ip: str = "0.0.0.0") -> None:
    """Rate-limited, non-revealing password reset email initiation."""
    ident = (identifier or "").strip().lower()
    norm_ip = normalize_ip(ip)
    key_id = f"recover:{ident or 'blank'}"
    key_ip = f"recover:{norm_ip}"
    if auth.is_locked(key_id, key_ip):
        raise auth.AuthError(_("Too many recovery attempts. Please wait 15 minutes and try again."))
    auth.record_attempt(key_id, key_ip, False)
    if not ident:
        return
    email = resolve_email(ident)
    if not email:
        return
    user = db.fetch_one("SELECT uid, email, account_status FROM app.users WHERE email = %s", (email,))
    if not user or user["account_status"] != "active":
        return
    auth.provider().send_password_reset(user["email"])
    audit.record(user["uid"], "account.recovery_email_requested", "user", user["uid"])


def complete_password_reset(recovery_token: str, new_password: str, confirm_password: str, ip: str = "0.0.0.0") -> str:
    """Validate recovery token, active status & new password, update via Auth provider, and audit."""
    norm_ip = normalize_ip(ip)
    key_id = f"recover_complete:{norm_ip}"
    key_ip = f"recover_complete:{norm_ip}"
    if auth.is_locked(key_id, key_ip):
        raise auth.AuthError(_("Too many password reset attempts. Please wait 15 minutes and try again."))

    token = recovery_token.strip() if isinstance(recovery_token, str) else ""
    if not token or len(token) > 4096:
        raise ValidationFailed(_("Recovery link is missing or invalid. Please request a new recovery email."))

    errs = validate_password(new_password)
    if errs:
        raise ValidationFailed(errs[0], {"new_password": errs})
    if not isinstance(confirm_password, str) or confirm_password != new_password:
        raise ValidationFailed(_("Passwords do not match."), {"confirm_password": [_("Passwords do not match.")]})

    try:
        claims = auth.provider().verify_recovery_token(token)
    except auth.AuthError as exc:
        auth.record_attempt(key_id, key_ip, False)
        raise auth.AuthError(_("Invalid or expired recovery link. Please request a new password reset.")) from exc

    user = get_user(claims.uid)
    if not user or user["account_status"] != "active":
        auth.record_attempt(key_id, key_ip, False)
        try:
            auth.provider().sign_out(token)
        except (auth.AuthError, auth.AuthUnavailable, db.DatabaseUnavailable):
            pass
        raise auth.AuthError(_("Invalid or expired recovery link. Please request a new password reset."))

    try:
        uid = auth.provider().complete_password_reset(token, new_password)
    except auth.PasswordPolicyError as exc:
        raise ValidationFailed(
            _("Password does not meet security requirements. Choose a stronger, different password."),
            {"new_password": [_("Password does not meet security requirements.")]},
        ) from exc
    except auth.AuthError as exc:
        auth.record_attempt(key_id, key_ip, False)
        raise auth.AuthError(_("Invalid or expired recovery link. Please request a new password reset.")) from exc

    audit.record(uid, "account.password_reset_completed", "user", uid)
    auth.record_attempt(key_id, key_ip, True)
    return uid


def staff_send_recovery_email(staff, username, identity_check_note, ip="0.0.0.0") -> None:
    """Preferred staff recovery: verify identity offline, trigger user reset email, never view/set password."""
    if not roles.has_perm(staff, "account.recover"):
        raise Forbidden(_("You do not have permission for this action."))
    norm_ip = normalize_ip(ip)
    key_id = f"staff_recover:{staff['uid']}"
    key_ip = f"staff_recover:{norm_ip}"
    if auth.is_locked(key_id, key_ip):
        raise auth.AuthError(_("Too many recovery attempts. Please wait 15 minutes and try again."))
    auth.record_attempt(key_id, key_ip, False)
    if len((identity_check_note or "").strip()) < 10:
        raise ValidationFailed(_("Record the identity check performed (at least 10 characters)."))
    user = db.fetch_one("SELECT * FROM app.users WHERE username = %s", (normalise_username(username),))
    if not user:
        raise NotFound(_("User not found."))
    if user["role"] in roles.STAFF_ROLES and staff["role"] != roles.ADMIN:
        raise Forbidden(_("Only an administrator can recover staff accounts."))
    if user["account_status"] != "active":
        raise ValidationFailed(_("Cannot initiate password reset for an inactive account."))
    auth.provider().send_password_reset(user["email"])
    audit.record(
        staff["uid"],
        "account.recovery_email_sent",
        "user",
        user["uid"],
        {"identity_check": identity_check_note.strip()[:300]},
    )


def staff_assisted_recovery(staff, username, new_password, identity_check_note, ip="0.0.0.0"):
    """FR-014: staff resets password after an approved identity check. Always audited."""
    if not roles.has_perm(staff, "account.recover"):
        raise Forbidden(_("You do not have permission for this action."))
    norm_ip = normalize_ip(ip)
    key_id = f"staff_recover:{staff['uid']}"
    key_ip = f"staff_recover:{norm_ip}"
    if auth.is_locked(key_id, key_ip):
        raise auth.AuthError(_("Too many recovery attempts. Please wait 15 minutes and try again."))
    auth.record_attempt(key_id, key_ip, False)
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
    audit.record(
        staff["uid"],
        "account.recovery",
        "user",
        user["uid"],
        {"identity_check": identity_check_note.strip()[:300]},
    )


def set_account_status(staff, uid, status, reason):
    if not roles.has_perm(staff, "roles.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    uid = parse_uuid(uid, "uid")
    if status not in ("active", "suspended"):
        raise ValidationFailed(_("Invalid status."))
    if str(uid) == str(staff["uid"]):
        raise Forbidden(_("You cannot change your own account status."))
    with db.transaction():
        n = db.execute("UPDATE app.users SET account_status = %s, updated_at = now() WHERE uid = %s", (status, uid))
        if not n:
            raise NotFound(_("User not found."))
        if status == "suspended":
            db.execute(
                "UPDATE app.push_subscriptions SET revoked_at = now(), last_error = 'account_suspended' "
                "WHERE uid = %s AND revoked_at IS NULL",
                (uid,),
            )
        audit.record(staff["uid"], f"account.{status}", "user", uid, {"reason": reason})


def change_role(staff, uid, new_role):
    if not roles.has_perm(staff, "roles.manage"):
        raise Forbidden(_("You do not have permission for this action."))
    uid = parse_uuid(uid, "uid")
    if new_role not in roles.ROLE_LABELS:
        raise ValidationFailed(_("Invalid role."))
    if str(uid) == str(staff["uid"]):
        raise Forbidden(_("You cannot change your own role."))
    old = get_user(uid)
    if not old:
        raise NotFound(_("User not found."))
    with db.transaction():
        db.execute("UPDATE app.users SET role = %s, updated_at = now() WHERE uid = %s", (new_role, uid))
        audit.record(staff["uid"], "account.role_change", "user", uid, {"from": old["role"], "to": new_role})


def search_users(staff, q="", role=None, verification=None, limit=50, offset=0):
    if not roles.has_perm(staff, "users.view"):
        raise Forbidden(_("You do not have permission to view the user directory."))
    can_search_email = roles.has_perm(staff, "roles.manage")
    sql = "SELECT uid, username, display_name, email, role, account_status, verification_status, created_at FROM app.users WHERE true"
    params = []
    if q:
        like = f"%{q}%"
        if can_search_email:
            sql += " AND (username ILIKE %s OR display_name ILIKE %s OR email ILIKE %s)"
            params += [like, like, like]
        else:
            sql += " AND (username ILIKE %s OR display_name ILIKE %s)"
            params += [like, like]
    if role:
        sql += " AND role = %s"
        params.append(role)
    if verification:
        sql += " AND verification_status = %s"
        params.append(verification)
    sql += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
    params += [max(1, min(int(limit), 100)), max(0, int(offset))]
    rows = db.fetch_all(sql, params)
    for row in rows:
        row["email_masked"] = mask_email(row.pop("email", ""))
    return rows
