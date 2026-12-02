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
import secrets
import time
import uuid
from dataclasses import dataclass

import jwt
import requests
from django.conf import settings
from django.contrib.auth.hashers import check_password, make_password

from services import db

log = logging.getLogger(__name__)

ACCESS_TTL = 60 * 60          # 1 hour, matches Supabase default
REFRESH_TTL = 60 * 60 * 24 * 7


class AuthError(Exception):
    """Generic, non-revealing authentication failure."""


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


class SupabaseAuthProvider:
    timeout = 10

    def __init__(self):
        self.url = settings.SUPABASE_URL.rstrip("/")
        self.anon = settings.SUPABASE_ANON_KEY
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

    @staticmethod
    def _session(data) -> Session:
        return Session(uid=data["user"]["id"], access_token=data["access_token"],
                       refresh_token=data["refresh_token"],
                       expires_at=int(data.get("expires_at") or time.time() + int(data.get("expires_in", 3600))))

    def sign_up(self, email, password) -> str:
        r = self._post("signup", {"email": email, "password": password})
        if r.status_code in (400, 422) and "already" in r.text.lower():
            raise EmailTaken()
        if r.status_code >= 400:
            raise AuthError(r.json().get("msg", "signup failed") if r.content else "signup failed")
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

    def sign_out(self, access_token):
        try:
            self._post("logout?scope=local", {}, token=access_token)
        except AuthUnavailable:
            log.warning("supabase logout unreachable; local session still cleared")

    def admin_set_password(self, uid, new_password):
        key = getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", "")
        if not key:
            raise AuthUnavailable("SUPABASE_SERVICE_ROLE_KEY not configured for staff-assisted recovery")
        r = requests.put(f"{self.url}/auth/v1/admin/users/{uid}", json={"password": new_password},
                         headers={"apikey": key, "Authorization": f"Bearer {key}"}, timeout=self.timeout)
        if r.status_code >= 400:
            raise AuthError("recovery failed")

    def verify(self, token) -> Claims:
        try:
            alg = jwt.get_unverified_header(token).get("alg", "")
            if alg == "HS256" and settings.SUPABASE_JWT_SECRET:
                payload = jwt.decode(token, settings.SUPABASE_JWT_SECRET, algorithms=["HS256"],
                                     audience=settings.SUPABASE_JWT_AUDIENCE)
            else:
                if self._jwks is None:
                    self._jwks = jwt.PyJWKClient(f"{self.url}/auth/v1/.well-known/jwks.json")
                key = self._jwks.get_signing_key_from_jwt(token)
                payload = jwt.decode(token, key.key, algorithms=["ES256", "RS256"],
                                     audience=settings.SUPABASE_JWT_AUDIENCE)
        except jwt.PyJWTError as exc:
            raise AuthError("invalid token") from exc
        return Claims(uid=payload["sub"], email=payload.get("email", ""),
                      session_id=payload.get("session_id", ""), exp=int(payload["exp"]))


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


# ------------------------------------------------------------------ throttling (FR-010)
def _key(kind, value):
    return hashlib.sha256(f"{kind}:{value}".encode()).hexdigest()


def recent_failures(identifier: str, ip: str) -> int:
    window = settings.LOGIN_WINDOW_MINUTES
    return int(db.fetch_val(
        """SELECT count(*) FROM app.login_attempts
           WHERE key_hash = ANY(%s) AND success = false
             AND attempted_at > now() - make_interval(mins => %s)""",
        ([_key("id", identifier), _key("ip", ip)], window)) or 0)


def is_locked(identifier: str, ip: str) -> bool:
    return recent_failures(identifier, ip) >= settings.LOGIN_MAX_FAILURES


def record_attempt(identifier: str, ip: str, success: bool):
    for k in (_key("id", identifier), _key("ip", ip)):
        db.execute("INSERT INTO app.login_attempts (key_hash, success) VALUES (%s, %s)", (k, success))
    if success:
        db.execute("DELETE FROM app.login_attempts WHERE key_hash = %s AND success = false",
                   (_key("id", identifier),))


def progressive_delay(failures: int):
    delay = min(0.25 * failures, 2.0)
    if delay and not getattr(settings, "AUTH_DISABLE_DELAY", False):
        time.sleep(delay)
