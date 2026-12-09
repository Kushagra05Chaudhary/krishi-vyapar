"""Authentication adapters (FR-005..FR-013).

* SupabaseAuthProvider — the only provider allowed outside dev/test. Supabase Auth
  owns password hashing/storage; Django never sees or stores password hashes (FR-006).
* LocalDevAuthProvider — dev/test stand-in that mimics Supabase's token contract so the
  whole app can run offline with the embedded PostgreSQL. It stores PBKDF2 hashes in a
  separate `devauth` schema that is never created in Supabase. Production settings
  refuse to start with it (see ADR-0003).

Both issue/verify JWTs with claims: sub (uid), aud, exp, iat, session_id, email, role.
"""
from __future__ import annotations

import hashlib
import logging
import re
import secrets
import time
import uuid
from dataclasses import dataclass
from datetime import datetime, timezone
from urllib.parse import urlparse

import jwt
import psycopg
import requests
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password

from services import db

log = logging.getLogger(__name__)

ACCESS_TTL = 60 * 60          # 1 hour, matches Supabase default
REFRESH_TTL = 60 * 60 * 24 * 7


_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_JWT_RE = re.compile(r"eyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]*")
_SB_KEY_RE = re.compile(r"sb_(?:publishable|secret)_[A-Za-z0-9_-]+")
_SECRET_KV_RE = re.compile(r"(?i)\b(?:bearer|apikey|api[_-]?key|token|password|secret)\s*[:= ]\s*\S+")


def _sanitize_diagnostic(text: str) -> str:
    """Redact credentials, emails, and tokens before logging or displaying diagnostics."""
    cleaned = _EMAIL_RE.sub("[redacted-email]", text or "")
    cleaned = _JWT_RE.sub("[redacted-token]", cleaned)
    cleaned = _SB_KEY_RE.sub("[redacted-token]", cleaned)
    cleaned = _SECRET_KV_RE.sub("[redacted]", cleaned)
    return " ".join(cleaned.split())[:160]


class AuthError(Exception):
    """Generic, non-revealing authentication failure."""

    def __init__(self, message: str = "", *, diagnostic: str = ""):
        super().__init__(message)
        self.diagnostic = diagnostic


class PasswordPolicyError(AuthError):
    """Supabase Auth rejected the new password due to password policy."""


class AuthUnavailable(Exception):
    """Supabase Auth could not be reached."""


class EmailTaken(Exception):
    pass


@dataclass
class Session:
    uid: str
    access_token: str
    refresh_token: str
    expires_at: int


@dataclass
class Claims:
    uid: str
    email: str
    session_id: str
    exp: int


def prune_revoked_sessions() -> int:
    """Remove expired revocation records so app.revoked_sessions stays bounded."""
    return db.execute("DELETE FROM app.revoked_sessions WHERE expires_at <= now()")


def revoke_session(session_id: str, expires_at: int | float | datetime) -> None:
    """Persist a revoked Supabase session_id until the access token's expiration."""
    sid = (session_id or "").strip()
    if not sid or len(sid) > 128:
        return
    if isinstance(expires_at, (int, float)):
        exp_dt = datetime.fromtimestamp(int(expires_at), tz=timezone.utc)
    else:
        exp_dt = expires_at
    if exp_dt <= datetime.now(timezone.utc):
        return
    with db.transaction():
        prune_revoked_sessions()
        db.execute(
            """INSERT INTO app.revoked_sessions (session_id, expires_at)
               VALUES (%s, %s)
               ON CONFLICT (session_id) DO UPDATE
               SET expires_at = GREATEST(app.revoked_sessions.expires_at, EXCLUDED.expires_at),
                   revoked_at = now()""",
            (sid, exp_dt),
        )


def is_session_revoked(session_id: str) -> bool:
    """Fail-closed check against app.revoked_sessions for active session revocations."""
    sid = (session_id or "").strip()
    if not sid:
        return False
    try:
        row = db.fetch_one(
            "SELECT 1 FROM app.revoked_sessions WHERE session_id = %s AND expires_at > now()",
            (sid,),
        )
    except db.DatabaseUnavailable:
        raise
    except psycopg.Error as exc:
        log.error("session revocation lookup failed: %s", type(exc).__name__)
        raise db.DatabaseUnavailable("session revocation check unavailable") from exc
    return row is not None


class SupabaseAuthProvider:
    timeout = 10

    def __init__(self):
        self.url = (settings.SUPABASE_URL or "").strip().rstrip("/")
        self.anon = (settings.SUPABASE_ANON_KEY or "").strip()
        self._jwks = None

    def _headers(self, token=None):
        h = {"apikey": self.anon, "Content-Type": "application/json"}
        if token:
            h["Authorization"] = f"Bearer {token}"
        return h

    def _post(self, path, payload, token=None):
        try:
            r = requests.post(f"{self.url}/auth/v1/{path}", json=payload,
                              headers=self._headers(token), timeout=self.timeout)
        except requests.RequestException as exc:
            raise AuthUnavailable(str(exc)) from exc
        if r.status_code >= 500:
            raise AuthUnavailable(f"supabase {r.status_code}")
        return r

    def _put(self, path, payload, token=None):
        try:
            r = requests.put(
                f"{self.url}/auth/v1/{path}",
                json=payload,
                headers=self._headers(token),
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise AuthUnavailable(str(exc)) from exc
        if r.status_code >= 500:
            raise AuthUnavailable(f"supabase {r.status_code}")
        return r

    @staticmethod
    def _session(data) -> Session:
        return Session(uid=data["user"]["id"], access_token=data["access_token"],
                       refresh_token=data["refresh_token"],
                       expires_at=int(data.get("expires_at") or time.time() + int(data.get("expires_in", 3600))))

    @staticmethod
    def _extract_error(response) -> str:
        if not response.content:
            return "empty response"
        try:
            payload = response.json()
        except (ValueError, TypeError):
            return "non-JSON response"
        if not isinstance(payload, dict):
            return "non-JSON response"

        msg = ""
        for key in ("msg", "message", "error_description", "error"):
            val = payload.get(key)
            if isinstance(val, str) and val.strip():
                msg = val.strip()
                break

        code = ""
        for key in ("error_code", "code"):
            val = payload.get(key)
            if isinstance(val, (str, int)) and not isinstance(val, bool) and str(val).strip():
                code = str(val).strip()
                break

        if msg and code and code not in msg:
            raw = f"{msg} [{code}]"
        elif msg:
            raw = msg
        elif code:
            raw = f"error code {code}"
        else:
            raw = "unrecognized JSON error payload"
        return _sanitize_diagnostic(raw) or "unrecognized error"

    def sign_up(self, email, password) -> str:
        r = self._post("signup", {"email": email, "password": password})
        if r.status_code in (400, 422) and "already" in r.text.lower():
            raise EmailTaken()
        if r.status_code >= 400:
            host = urlparse(self.url).hostname or "unknown-host"
            detail = self._extract_error(r)
            diagnostic = f"HTTP {r.status_code} ({host}): {detail}"
            log.warning("supabase signup failed: %s", diagnostic)
            raise AuthError("signup failed", diagnostic=diagnostic)
        data = r.json()
        user = data.get("user") or data
        return user["id"]

    def sign_in(self, email, password) -> Session:
        r = self._post("token?grant_type=password", {"email": email, "password": password})
        if r.status_code >= 400:
            raise AuthError()
        return self._session(r.json())

    def refresh(self, refresh_token) -> Session:
        r = self._post("token?grant_type=refresh_token", {"refresh_token": refresh_token})
        if r.status_code >= 400:
            raise AuthError()
        return self._session(r.json())

    def _decode_jwt(self, token: str, *, verify_exp: bool = True) -> dict:
        try:
            alg = jwt.get_unverified_header(token).get("alg", "")
            opts = {"verify_exp": verify_exp}
            if alg == "HS256" and settings.SUPABASE_JWT_SECRET:
                return jwt.decode(
                    token,
                    settings.SUPABASE_JWT_SECRET,
                    algorithms=["HS256"],
                    audience=settings.SUPABASE_JWT_AUDIENCE,
                    options=opts,
                )
            if self._jwks is None:
                self._jwks = jwt.PyJWKClient(f"{self.url}/auth/v1/.well-known/jwks.json")
            key = self._jwks.get_signing_key_from_jwt(token)
            return jwt.decode(
                token,
                key.key,
                algorithms=["ES256", "RS256"],
                audience=settings.SUPABASE_JWT_AUDIENCE,
                options=opts,
            )
        except jwt.PyJWKClientConnectionError as exc:
            raise AuthUnavailable("signing keys unavailable") from exc
        except jwt.PyJWTError as exc:
            raise AuthError("invalid token") from exc

    def sign_out(self, access_token):
        if not access_token:
            return
        try:
            payload = self._decode_jwt(access_token, verify_exp=False)
        except (AuthError, AuthUnavailable):
            payload = None
        try:
            self._post("logout?scope=local", {}, token=access_token)
        except AuthUnavailable:
            log.warning("supabase logout unreachable; local session revocation still attempted")
        if payload:
            sid = (payload.get("session_id") or "").strip()
            exp = payload.get("exp")
            if sid and exp is not None:
                revoke_session(sid, int(exp))

    def send_password_reset(self, email: str) -> None:
        """Trigger a standard Supabase password-recovery email without revealing account existence."""
        payload = {"email": email}
        base_url = (getattr(settings, "APP_BASE_URL", "") or "").strip().rstrip("/")
        if base_url.startswith("https://"):
            payload["redirect_to"] = f"{base_url}/auth/reset-password/"
        self._post("recover", payload)

    @staticmethod
    def _is_password_policy_error(response) -> bool:
        try:
            payload = response.json()
        except (ValueError, TypeError):
            return False
        if not isinstance(payload, dict):
            return False
        error_code = str(payload.get("error_code") or "").strip().lower()
        code = str(payload.get("code") or "").strip().lower()
        if error_code in {"weak_password", "same_password"} or code in {"weak_password", "same_password"}:
            return True
        msg = " ".join(
            str(payload.get(k) or "") for k in ("msg", "message", "error_description")
        ).lower()
        return "password" in msg

    def verify_recovery_token(self, recovery_token: str) -> Claims:
        """Validate recovery JWT signature, expiry, audience, and revocation status."""
        return self.verify(recovery_token)

    def complete_password_reset(self, recovery_token: str, new_password: str) -> str:
        """Complete password recovery using the user's short-lived Supabase recovery JWT."""
        claims = self.verify_recovery_token(recovery_token)
        r = self._put("user", {"password": new_password}, token=recovery_token)
        if r.status_code == 422 and self._is_password_policy_error(r):
            raise PasswordPolicyError("password policy rejected")
        if r.status_code >= 400:
            raise AuthError("invalid or expired recovery token")
        self.sign_out(recovery_token)
        return claims.uid

    def admin_set_password(self, uid, new_password):
        key = (getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "") or "").strip()
        if not key:
            raise AuthUnavailable("SUPABASE_SERVICE_ROLE_KEY not configured for staff-assisted recovery")
        try:
            r = requests.put(
                f"{self.url}/auth/v1/admin/users/{uid}",
                json={"password": new_password},
                headers={"apikey": key, "Authorization": f"Bearer {key}"},
                timeout=self.timeout,
            )
        except requests.RequestException as exc:
            raise AuthUnavailable("supabase admin api unreachable") from exc
        if r.status_code >= 500:
            raise AuthUnavailable(f"supabase admin {r.status_code}")
        if r.status_code >= 400:
            raise AuthError("recovery failed")

    def verify(self, token) -> Claims:
        payload = self._decode_jwt(token, verify_exp=True)
        sid = (payload.get("session_id") or "").strip()
        if sid and is_session_revoked(sid):
            raise AuthError("session revoked")
        return Claims(
            uid=payload["sub"],
            email=payload.get("email", ""),
            session_id=sid,
            exp=int(payload["exp"]),
        )


class LocalDevAuthProvider:
    """Dev/test only. Never enabled by production settings."""

    def __init__(self):
        if not settings.LOCAL_AUTH_JWT_SECRET:
            raise RuntimeError("LOCAL_AUTH_JWT_SECRET missing")
        self.secret = settings.LOCAL_AUTH_JWT_SECRET

    def _issue(self, uid, email, sid) -> Session:
        now = int(time.time())
        access = jwt.encode({"sub": str(uid), "email": email, "aud": "authenticated", "role": "authenticated",
                             "session_id": sid, "iat": now, "exp": now + ACCESS_TTL}, self.secret, "HS256")
        refresh = jwt.encode({"sub": str(uid), "sid": sid, "typ": "refresh", "iat": now,
                              "exp": now + REFRESH_TTL, "jti": secrets.token_hex(8)}, self.secret, "HS256")
        return Session(uid=str(uid), access_token=access, refresh_token=refresh, expires_at=now + ACCESS_TTL)

    def sign_up(self, email, password) -> str:
        uid = uuid.uuid4()
        try:
            db.execute("INSERT INTO devauth.credentials (uid, email, password_hash) VALUES (%s, %s, %s)",
                       (uid, email, make_password(password)))
        except db.UniqueViolation as exc:
            raise EmailTaken() from exc
        return str(uid)

    def sign_in(self, email, password) -> Session:
        row = db.fetch_one("SELECT uid, password_hash FROM devauth.credentials WHERE email = %s", (email,))
        # Always run a hash check to keep timing similar for unknown accounts (FR-011).
        ok = check_password(password, row["password_hash"] if row else make_password(None))
        if not row or not ok:
            raise AuthError()
        sid = secrets.token_hex(16)
        db.execute("INSERT INTO devauth.sessions (sid, uid) VALUES (%s, %s)", (sid, row["uid"]))
        return self._issue(row["uid"], email, sid)

    def _active(self, sid):
        return db.fetch_one("SELECT uid FROM devauth.sessions WHERE sid = %s AND revoked_at IS NULL", (sid,))

    def refresh(self, refresh_token) -> Session:
        try:
            p = jwt.decode(refresh_token, self.secret, algorithms=["HS256"])
        except jwt.PyJWTError as exc:
            raise AuthError() from exc
        if p.get("typ") != "refresh" or not self._active(p["sid"]):
            raise AuthError()
        email = db.fetch_val("SELECT email FROM devauth.credentials WHERE uid = %s", (p["sub"],))
        return self._issue(p["sub"], email, p["sid"])

    def sign_out(self, access_token):
        try:
            p = jwt.decode(access_token, self.secret, algorithms=["HS256"], audience="authenticated",
                           options={"verify_exp": False})
        except jwt.PyJWTError:
            return
        db.execute("UPDATE devauth.sessions SET revoked_at = now() WHERE sid = %s", (p.get("session_id"),))

    def send_password_reset(self, email: str) -> None:
        """Offline dev/test stand-in for password recovery email dispatch."""
        return None

    def issue_recovery_token(self, uid, email, *, ttl: int = 900) -> str:
        """Issue a short-lived local recovery JWT for dev/test recovery flows."""
        sid = secrets.token_hex(16)
        db.execute("INSERT INTO devauth.sessions (sid, uid) VALUES (%s, %s)", (sid, uid))
        now = int(time.time())
        return jwt.encode(
            {
                "sub": str(uid),
                "email": email,
                "aud": "authenticated",
                "role": "authenticated",
                "typ": "recovery",
                "session_id": sid,
                "iat": now,
                "exp": now + ttl,
            },
            self.secret,
            "HS256",
        )

    def verify_recovery_token(self, recovery_token: str) -> Claims:
        try:
            p = jwt.decode(recovery_token, self.secret, algorithms=["HS256"], audience="authenticated")
        except jwt.PyJWTError as exc:
            raise AuthError("invalid or expired recovery token") from exc
        if p.get("typ") != "recovery" or not self._active(p.get("session_id", "")):
            raise AuthError("invalid or expired recovery token")
        return Claims(
            uid=str(p["sub"]),
            email=p.get("email", ""),
            session_id=p["session_id"],
            exp=int(p["exp"]),
        )

    def complete_password_reset(self, recovery_token: str, new_password: str) -> str:
        claims = self.verify_recovery_token(recovery_token)
        uid = claims.uid
        db.execute("UPDATE devauth.credentials SET password_hash = %s WHERE uid = %s",
                   (make_password(new_password), uid))
        db.execute("UPDATE devauth.sessions SET revoked_at = now() WHERE uid = %s AND revoked_at IS NULL", (uid,))
        return uid

    def admin_set_password(self, uid, new_password):
        db.execute("UPDATE devauth.credentials SET password_hash = %s WHERE uid = %s",
                   (make_password(new_password), uid))
        db.execute("UPDATE devauth.sessions SET revoked_at = now() WHERE uid = %s AND revoked_at IS NULL", (uid,))

    def verify(self, token) -> Claims:
        try:
            p = jwt.decode(token, self.secret, algorithms=["HS256"], audience="authenticated")
        except jwt.PyJWTError as exc:
            raise AuthError("invalid token") from exc
        if not self._active(p.get("session_id", "")):
            raise AuthError("session revoked")
        return Claims(uid=p["sub"], email=p.get("email", ""), session_id=p["session_id"], exp=int(p["exp"]))


_provider = None


def provider():
    global _provider
    name = settings.AUTH_PROVIDER
    if _provider is None or getattr(_provider, "_name", None) != name:
        _provider = LocalDevAuthProvider() if name == "local" else SupabaseAuthProvider()
        _provider._name = name
    return _provider


def reset_provider():
    global _provider
    _provider = None


def staff_recovery_configured() -> bool:
    """Return True if staff-assisted direct password reset has required server credentials."""
    if settings.AUTH_PROVIDER == "local":
        return True
    return bool((getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "") or "").strip())


# ------------------------------------------------------------------ throttling (FR-010)
def _key(kind, value):
    return hashlib.sha256(f"{kind}:{value}".encode()).hexdigest()


def recent_failures(identifier: str, ip: str) -> int:
    window = settings.LOGIN_WINDOW_MINUTES
    id_hash = _key("id", identifier)
    ip_hash = _key("ip", ip)
    row = db.fetch_one(
        """SELECT
               COALESCE(SUM(CASE WHEN key_hash = %s THEN 1 ELSE 0 END), 0) AS id_failures,
               COALESCE(SUM(CASE WHEN key_hash = %s THEN 1 ELSE 0 END), 0) AS ip_failures
           FROM app.login_attempts
           WHERE key_hash IN (%s, %s)
             AND success = false
             AND attempted_at > now() - make_interval(mins => %s)""",
        (id_hash, ip_hash, id_hash, ip_hash, window),
    )
    if not row:
        return 0
    return max(int(row["id_failures"]), int(row["ip_failures"]))


def is_locked(identifier: str, ip: str) -> bool:
    return recent_failures(identifier, ip) >= settings.LOGIN_MAX_FAILURES


def prune_login_attempts(older_than_hours: int | None = None) -> int:
    """Remove expired login-attempt evidence beyond the retention window."""
    hours = max(
        1,
        int(older_than_hours if older_than_hours is not None else getattr(settings, "LOGIN_ATTEMPT_RETENTION_HOURS", 24)),
    )
    return db.execute(
        "DELETE FROM app.login_attempts WHERE attempted_at < now() - make_interval(hours => %s)",
        (hours,),
    )


def record_attempt(identifier: str, ip: str, success: bool):
    with db.transaction():
        prune_login_attempts()
        for k in (_key("id", identifier), _key("ip", ip)):
            db.execute("INSERT INTO app.login_attempts (key_hash, success) VALUES (%s, %s)", (k, success))
        if success:
            db.execute(
                "DELETE FROM app.login_attempts WHERE key_hash = %s AND success = false",
                (_key("id", identifier),),
            )


def progressive_delay(failures: int):
    delay = min(0.25 * failures, 2.0)
    if delay and not getattr(settings, "AUTH_DISABLE_DELAY", False):
        time.sleep(delay)
