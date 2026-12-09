from datetime import date, timedelta
from pathlib import Path

import psycopg
import pytest
from django.conf import settings

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.listings import services as listings
from apps.offers import services as offers
from apps.orders import services as orders
from apps.profiles import services as profiles
from services import auth, db
from services.errors import Forbidden


def test_public_cannot_self_register_staff(api_client):
    resp = api_client.post(
        "/api/v1/auth/register/",
        {
            "email": "evil@example.test",
            "username": "evil_staff",
            "password": "StrongPassword123",
            "display_name": "Evil",
            "role": "admin",
            "consent_terms": True,
            "consent_privacy": True,
        },
        format="json",
    )
    assert resp.status_code == 400


def test_login_throttling_lockout_and_non_revealing_errors(make_user, api_client):
    make_user("farmer_lock", role=roles.FARMER)
    r_bad_user = api_client.post(
        "/api/v1/auth/login/", {"identifier": "no_such_user", "password": "wrong"}, format="json"
    )
    r_bad_pw = api_client.post(
        "/api/v1/auth/login/", {"identifier": "farmer_lock", "password": "wrong"}, format="json"
    )
    assert r_bad_user.status_code == 401
    assert r_bad_pw.status_code == 401
    assert r_bad_user.json()["error"]["message"] == r_bad_pw.json()["error"]["message"]

    for _ in range(settings.LOGIN_MAX_FAILURES):
        api_client.post("/api/v1/auth/login/", {"identifier": "farmer_lock", "password": "wrong"}, format="json")

    # Even the right password is rejected while locked out
    r_locked = api_client.post(
        "/api/v1/auth/login/", {"identifier": "farmer_lock", "password": "StrongPassword123"}, format="json"
    )
    assert r_locked.status_code == 401
    assert "15" in r_locked.json()["error"]["message"]

    # Another user from a different IP: 1 failure followed by valid login clears identifier failures
    make_user("farmer_ok", role=roles.FARMER)
    r_one_fail = api_client.post(
        "/api/v1/auth/login/",
        {"identifier": "farmer_ok", "password": "wrong"},
        format="json",
        REMOTE_ADDR="10.0.0.2",
    )
    assert r_one_fail.status_code == 401
    r_ok = api_client.post(
        "/api/v1/auth/login/",
        {"identifier": "farmer_ok", "password": "StrongPassword123"},
        format="json",
        REMOTE_ADDR="10.0.0.2",
    )
    assert r_ok.status_code == 200
    assert "access_token" in r_ok.json()
    assert auth.recent_failures("farmer_ok", "10.0.0.3") == 0

    # Web login path also enforces lockout for the locked account
    from django.test import Client

    web = Client()
    r_web_locked = web.post(
        "/auth/login/",
        {"identifier": "farmer_lock", "password": "StrongPassword123"},
    )
    assert r_web_locked.status_code == 200
    assert b"15" in r_web_locked.content


def test_protected_api_rejects_missing_invalid_and_logged_out_tokens(make_user, auth_token, api_client):
    assert api_client.get("/api/v1/auth/me/").status_code == 401
    api_client.credentials(HTTP_AUTHORIZATION="Bearer invalid.token.here")
    assert api_client.get("/api/v1/auth/me/").status_code == 401

    make_user("tok_user")
    tok = auth_token("tok_user")
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok}")
    assert api_client.get("/api/v1/auth/me/").status_code == 200

    assert api_client.post("/api/v1/auth/logout/").status_code == 200
    assert api_client.get("/api/v1/auth/me/").status_code == 401


def test_suspended_user_rejected_and_token_invalidated(make_user, auth_token, api_client):
    u = make_user("susp_user")
    admin = make_user("sec_admin", role=roles.ADMIN)
    tok = auth_token("susp_user")
    accounts.set_account_status(admin, u["uid"], "suspended", "Policy breach")
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok}")
    assert api_client.get("/api/v1/auth/me/").status_code == 401


def test_ownership_confidentiality_and_role_least_privilege(make_user, auth_token, api_client):
    f1 = make_user("farmer_a", role=roles.FARMER)
    f2 = make_user("farmer_b", role=roles.FARMER)
    b1 = make_user("buyer_a", role=roles.BUYER, verified=True)
    b2 = make_user("buyer_b", role=roles.BUYER, verified=True)
    support_staff = make_user("sup_agent", role=roles.SUPPORT)

    profiles.save_buyer_profile(
        b1,
        {
            "buyer_type": "trader",
            "organisation_name": "Org A",
            "business_address": "Addr A",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "A",
        },
    )
    lst = listings.create(
        f1,
        {
            "crop_id": "wheat",
            "quantity": "20",
            "unit_id": "quintal",
            "village": "V1",
            "district": "Ludhiana",
            "state": "Punjab",
            "available_from": date.today(),
            "pickup_terms": "buyer_picks_up",
        },
        publish=True,
    )

    # Farmer B cannot edit Farmer A's listing
    with pytest.raises(Forbidden):
        listings.update(
            f2,
            lst["id"],
            {
                "crop_id": "wheat",
                "quantity": "25",
                "unit_id": "quintal",
                "village": "V1",
                "district": "Ludhiana",
                "state": "Punjab",
                "available_from": date.today(),
                "pickup_terms": "buyer_picks_up",
            },
        )

    offer = offers.create_offer(
        b1,
        lst["id"],
        {
            "quantity": "10",
            "rate_rupees": "2300",
            "rate_unit_id": "quintal",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "payment_method": "bank_transfer",
            "payment_due_days": 2,
            "expires_in_hours": 24,
        },
    )

    # Buyer B cannot read Buyer A's confidential offer (FR-051)
    with pytest.raises(Forbidden):
        offers.get_offer(b2, offer["id"])

    # Support agent cannot approve verifications or view audit logs (least privilege)
    tok_sup = auth_token("sup_agent")
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok_sup}")
    assert api_client.get("/api/v1/staff/verifications/").status_code == 403
    assert api_client.get("/api/v1/staff/audit/").status_code == 403
    assert support_staff["role"] == roles.SUPPORT


def test_staff_assisted_recovery_and_account_closure(make_user):
    f = make_user("rec_farmer", role=roles.FARMER)
    sup = make_user("rec_sup", role=roles.SUPPORT)
    accounts.staff_assisted_recovery(sup, "rec_farmer", "NewPassWord999", "Verified in person with FPO chair")
    _u, sess = accounts.login("rec_farmer", "NewPassWord999", ip="127.0.0.1")
    assert sess.uid == str(f["uid"])

    rid = accounts.create_data_request(f, "closure", "Closing my demo account")
    accounts.handle_data_request(sup, rid, "completed", "Closed as requested")
    with pytest.raises(auth.AuthError):
        accounts.login("rec_farmer", "NewPassWord999", ip="127.0.0.1")


def test_postgresql_rls_default_deny_for_anon_and_authenticated(pg_uri, make_user):
    make_user("rls_farmer", role=roles.FARMER)
    for client_role in ("anon", "authenticated"):
        with psycopg.connect(pg_uri) as conn:
            conn.execute(f"SET LOCAL ROLE {client_role}")
            with pytest.raises(psycopg.errors.InsufficientPrivilege):
                conn.execute("SELECT * FROM app.users").fetchall()


def test_immutable_order_snapshot_and_append_only_triggers(make_user):
    f = make_user("trig_farmer", role=roles.FARMER)
    b = make_user("trig_buyer", role=roles.BUYER, verified=True)
    profiles.save_buyer_profile(
        b,
        {
            "buyer_type": "wholesaler",
            "organisation_name": "Trig Corp",
            "business_address": "Mandi",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "B",
        },
    )
    lst = listings.create(
        f,
        {
            "crop_id": "wheat",
            "quantity": "10",
            "unit_id": "quintal",
            "village": "V1",
            "district": "Ludhiana",
            "state": "Punjab",
            "available_from": date.today(),
            "pickup_terms": "buyer_picks_up",
        },
        publish=True,
    )
    off = offers.create_offer(
        b,
        lst["id"],
        {
            "quantity": "5",
            "rate_rupees": "2400",
            "rate_unit_id": "quintal",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "payment_method": "upi",
            "payment_due_days": 1,
            "expires_in_hours": 24,
        },
    )
    order = orders.accept_offer(f, off["id"])

    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("UPDATE app.orders SET quantity = 999 WHERE id = %s", (order["id"],))
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("DELETE FROM app.order_events WHERE order_id = %s", (order["id"],))
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("DELETE FROM app.audit_events")


def test_no_prohibited_dependencies_present():
    req = (Path(settings.BASE_DIR) / "requirements.txt").read_text(encoding="utf-8").lower()
    for banned in ("firebase", "pymongo", "celery", "redis", "sqlite", "stripe", "razorpay", "twilio"):
        assert banned not in req
    assert settings.DATABASES == {} or settings.DATABASES.get("default", {}).get("ENGINE") == "django.db.backends.dummy"


def test_supabase_signup_error_diagnostics_and_sanitization(monkeypatch, settings, caplog):
    import json
    import logging

    settings.SUPABASE_URL = "  https://example.supabase.co/  "
    settings.SUPABASE_ANON_KEY = "  test-anon-key  "
    provider = auth.SupabaseAuthProvider()
    assert provider.url == "https://example.supabase.co"
    assert provider.anon == "test-anon-key"

    class _FakeResponse:
        def __init__(self, status_code, body):
            self.status_code = status_code
            self.content = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
            self.text = self.content.decode("utf-8", errors="replace")

        def json(self):
            return json.loads(self.text)

    calls = []

    def _mock_post(status_code, body):
        def _fake_post(url, json=None, headers=None, timeout=None):
            calls.append((url, headers))
            return _FakeResponse(status_code, body)

        monkeypatch.setattr(auth.requests, "post", _fake_post)

    # 1. 401 invalid API key (Kong "message" key)
    _mock_post(401, {"message": "Invalid API key", "hint": "check key"})
    with caplog.at_level(logging.WARNING, logger="services.auth"):
        with pytest.raises(auth.AuthError) as exc_401:
            provider.sign_up("person@example.test", "StrongPassword123")
    assert str(exc_401.value) == "signup failed"
    assert "HTTP 401" in exc_401.value.diagnostic
    assert "Invalid API key" in exc_401.value.diagnostic
    assert "HTTP 401" in caplog.text

    # 2. 404 invalid endpoint
    _mock_post(404, {"message": "no Route matched with those values"})
    with pytest.raises(auth.AuthError) as exc_404:
        provider.sign_up("person@example.test", "StrongPassword123")
    assert str(exc_404.value) == "signup failed"
    assert "HTTP 404" in exc_404.value.diagnostic
    assert "no Route matched with those values" in exc_404.value.diagnostic

    # 3. Non-JSON HTML error response
    _mock_post(404, b"<html><body>Not Found</body></html>")
    with pytest.raises(auth.AuthError) as exc_html:
        provider.sign_up("person@example.test", "StrongPassword123")
    assert "HTTP 404" in exc_html.value.diagnostic
    assert "non-JSON response" in exc_html.value.diagnostic
    assert "<html>" not in exc_html.value.diagnostic

    # 4. Empty error response
    _mock_post(403, b"")
    with pytest.raises(auth.AuthError) as exc_empty:
        provider.sign_up("person@example.test", "StrongPassword123")
    assert "HTTP 403" in exc_empty.value.diagnostic
    assert "empty response" in exc_empty.value.diagnostic

    # 5. Sanitization of sensitive values (email, Bearer token, JWT, password)
    caplog.clear()
    _mock_post(
        400,
        {
            "error_description": (
                "Failed for user@example.com with Bearer secret123 "
                "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.sig password=mysecret"
            ),
            "error_code": "bad_req",
        },
    )
    with caplog.at_level(logging.WARNING, logger="services.auth"):
        with pytest.raises(auth.AuthError) as exc_san:
            provider.sign_up("user@example.com", "mysecretpassword")
    assert str(exc_san.value) == "signup failed"
    assert "HTTP 400" in exc_san.value.diagnostic
    assert "[bad_req]" in exc_san.value.diagnostic
    for leaked in ("user@example.com", "secret123", "eyJhbGciOiJIUzI1NiJ9", "mysecret", "test-anon-key"):
        assert leaked not in exc_san.value.diagnostic
        assert leaked not in str(exc_san.value)
        assert leaked not in caplog.text

    # 6. Successful signup regression
    calls.clear()
    _mock_post(200, {"user": {"id": "11111111-1111-1111-1111-111111111111"}})
    uid = provider.sign_up("ok@example.test", "StrongPassword123")
    assert uid == "11111111-1111-1111-1111-111111111111"
    assert calls[0][0] == "https://example.supabase.co/auth/v1/signup"
    assert calls[0][1]["apikey"] == "test-anon-key"


def test_provision_admin_reports_clean_command_error_on_auth_failure(monkeypatch):
    from django.core.management import CommandError, call_command

    def _raise_auth_err(**kwargs):
        raise auth.AuthError("signup failed", diagnostic="HTTP 401 (example.supabase.co): Invalid API key")

    monkeypatch.setattr(accounts, "register", _raise_auth_err)
    with pytest.raises(CommandError) as exc_auth:
        call_command(
            "provision_admin",
            email="staff@example.test",
            username="staff_ver",
            password="StrongPassword123",
            name="Staff Verifier",
            role=roles.VERIFIER,
        )
    assert "HTTP 401" in str(exc_auth.value)
    assert "Invalid API key" in str(exc_auth.value)

    def _raise_unavail(**kwargs):
        raise auth.AuthUnavailable("supabase 503")

    monkeypatch.setattr(accounts, "register", _raise_unavail)
    with pytest.raises(CommandError) as exc_unavail:
        call_command(
            "provision_admin",
            email="staff@example.test",
            username="staff_ver",
            password="StrongPassword123",
            name="Staff Verifier",
            role=roles.VERIFIER,
        )
    assert "supabase 503" in str(exc_unavail.value)


def test_supabase_session_revocation_and_fail_closed(monkeypatch, settings):
    import time
    from datetime import datetime, timedelta, timezone

    import jwt

    settings.SUPABASE_URL = "https://example.supabase.co"
    settings.SUPABASE_ANON_KEY = "test-anon"
    settings.SUPABASE_JWT_SECRET = "test-supabase-jwt-secret-32-bytes-long!"
    settings.SUPABASE_JWT_AUDIENCE = "authenticated"
    provider = auth.SupabaseAuthProvider()

    class _FakeResp:
        status_code = 204
        content = b""
        text = ""

    monkeypatch.setattr(auth.requests, "post", lambda *args, **kwargs: _FakeResp())

    now = int(time.time())

    def _tok(sid=None, exp_offset=3600):
        payload = {
            "sub": "22222222-2222-2222-2222-222222222222",
            "email": "user@example.test",
            "aud": "authenticated",
            "role": "authenticated",
            "iat": now,
            "exp": now + exp_offset,
        }
        if sid is not None:
            payload["session_id"] = sid
        return jwt.encode(payload, settings.SUPABASE_JWT_SECRET, algorithm="HS256")

    tok1 = _tok("sess-1")
    tok2 = _tok("sess-2")
    expired_tok = _tok("sess-expired", exp_offset=-60)
    no_sid_tok = _tok(None)

    # Valid token passes before logout
    claims1 = provider.verify(tok1)
    assert claims1.session_id == "sess-1"

    # Logout revokes sess-1 immediately, leaving sess-2 valid
    provider.sign_out(tok1)
    row = db.fetch_one("SELECT session_id FROM app.revoked_sessions WHERE session_id = %s", ("sess-1",))
    assert row is not None
    with pytest.raises(auth.AuthError, match="session revoked"):
        provider.verify(tok1)
    assert provider.verify(tok2).session_id == "sess-2"

    # Expired token is rejected and does not insert a stale revocation record
    with pytest.raises(auth.AuthError, match="invalid token"):
        provider.verify(expired_tok)
    provider.sign_out(expired_tok)
    assert db.fetch_one("SELECT 1 FROM app.revoked_sessions WHERE session_id = %s", ("sess-expired",)) is None

    # Token without session_id is handled safely on both verify and sign_out
    assert provider.verify(no_sid_tok).session_id == ""
    provider.sign_out(no_sid_tok)

    # Pruning removes expired rows while preserving active revocations
    db.execute(
        "INSERT INTO app.revoked_sessions (session_id, expires_at) VALUES (%s, %s)",
        ("sess-stale", datetime.now(timezone.utc) - timedelta(minutes=5)),
    )
    pruned = auth.prune_revoked_sessions()
    assert pruned >= 1
    assert db.fetch_one("SELECT 1 FROM app.revoked_sessions WHERE session_id = %s", ("sess-stale",)) is None
    assert db.fetch_one("SELECT 1 FROM app.revoked_sessions WHERE session_id = %s", ("sess-1",)) is not None

    # Fail closed if revocation check fails due to database unavailability or SQL error
    monkeypatch.setattr(db, "fetch_one", lambda *a, **kw: (_ for _ in ()).throw(db.DatabaseUnavailable("db down")))
    with pytest.raises(db.DatabaseUnavailable):
        provider.verify(tok2)

    monkeypatch.setattr(
        db, "fetch_one", lambda *a, **kw: (_ for _ in ()).throw(psycopg.ProgrammingError("missing table"))
    )
    with pytest.raises(db.DatabaseUnavailable):
        provider.verify(tok2)


def test_supabase_api_logout_invalidates_bearer_token(make_user, api_client, monkeypatch, settings):
    import time

    import jwt

    u = make_user("supa_logout_user")
    settings.AUTH_PROVIDER = "supabase"
    settings.SUPABASE_URL = "https://example.supabase.co"
    settings.SUPABASE_ANON_KEY = "test-anon"
    settings.SUPABASE_JWT_SECRET = "test-supabase-jwt-secret-32-bytes-long!"
    settings.SUPABASE_JWT_AUDIENCE = "authenticated"
    auth.reset_provider()

    class _FakeResp:
        status_code = 204
        content = b""
        text = ""

    monkeypatch.setattr(auth.requests, "post", lambda *args, **kwargs: _FakeResp())
    try:
        now = int(time.time())
        tok = jwt.encode(
            {
                "sub": str(u["uid"]),
                "email": u["email"],
                "aud": "authenticated",
                "role": "authenticated",
                "session_id": "api-sess-1",
                "iat": now,
                "exp": now + 3600,
            },
            settings.SUPABASE_JWT_SECRET,
            algorithm="HS256",
        )
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok}")
        assert api_client.get("/api/v1/auth/me/").status_code == 200
        assert api_client.post("/api/v1/auth/logout/").status_code == 200
        assert api_client.get("/api/v1/auth/me/").status_code == 401
    finally:
        auth.reset_provider()


def test_client_ip_resolution_production_and_local(settings):
    from django.test import RequestFactory

    from services.client_ip import get_client_ip

    rf = RequestFactory()

    # Production mode: Vercel-managed headers trusted; spoofed X-Forwarded-For ignored
    settings.TRUSTED_CLIENT_IP_HEADERS = ("HTTP_X_VERCEL_FORWARDED_FOR", "HTTP_X_REAL_IP")

    req_spoof = rf.post(
        "/api/v1/auth/login/",
        HTTP_X_FORWARDED_FOR="10.0.0.1",
        HTTP_X_VERCEL_FORWARDED_FOR="198.51.100.10",
        HTTP_X_REAL_IP="198.51.100.10",
        REMOTE_ADDR="127.0.0.1",
    )
    assert get_client_ip(req_spoof) == "198.51.100.10"

    # Multi-value header: uses rightmost canonical IP and ignores prepended spoofed values
    req_multi = rf.post(
        "/api/v1/auth/login/",
        HTTP_X_VERCEL_FORWARDED_FOR="10.9.9.1, 203.0.113.9",
        REMOTE_ADDR="127.0.0.1",
    )
    assert get_client_ip(req_multi) == "203.0.113.9"

    # Malformed rightmost value rejects that header (never falls back to leftmost) and uses next trusted/REMOTE_ADDR
    req_bad_right = rf.post(
        "/api/v1/auth/login/",
        HTTP_X_VERCEL_FORWARDED_FOR="10.9.9.1, not-an-ip",
        HTTP_X_REAL_IP="203.0.113.15",
        REMOTE_ADDR="127.0.0.1",
    )
    assert get_client_ip(req_bad_right) == "203.0.113.15"

    # IPv6 canonicalization & IPv4-mapped IPv6 unwrapping + whitespace stripping
    req_v6 = rf.post(
        "/api/v1/auth/login/",
        HTTP_X_VERCEL_FORWARDED_FOR="  2001:0db8:0000::0001  ",
    )
    assert get_client_ip(req_v6) == "2001:db8::1"

    req_v4_mapped = rf.post(
        "/api/v1/auth/login/",
        HTTP_X_REAL_IP="::ffff:203.0.113.5",
    )
    assert get_client_ip(req_v4_mapped) == "203.0.113.5"

    # Missing or malformed headers and REMOTE_ADDR fall back safely to 0.0.0.0
    req_invalid_all = rf.post(
        "/api/v1/auth/login/",
        HTTP_X_VERCEL_FORWARDED_FOR="invalid-ip",
        HTTP_X_REAL_IP="also-invalid",
        REMOTE_ADDR="bad-addr",
    )
    assert get_client_ip(req_invalid_all) == "0.0.0.0"

    # Local/test mode: all forwarding headers ignored; validated REMOTE_ADDR used
    settings.TRUSTED_CLIENT_IP_HEADERS = ()
    req_local = rf.post(
        "/api/v1/auth/login/",
        HTTP_X_FORWARDED_FOR="10.0.0.1",
        HTTP_X_VERCEL_FORWARDED_FOR="198.51.100.10",
        HTTP_X_REAL_IP="198.51.100.10",
        REMOTE_ADDR="  2001:0db8::0042  ",
    )
    assert get_client_ip(req_local) == "2001:db8::42"


def test_spoofed_xff_cannot_bypass_login_throttling(make_user, api_client, settings):
    settings.TRUSTED_CLIENT_IP_HEADERS = ("HTTP_X_VERCEL_FORWARDED_FOR", "HTTP_X_REAL_IP")
    make_user("spray_target", role=roles.FARMER)

    for i in range(settings.LOGIN_MAX_FAILURES):
        r = api_client.post(
            "/api/v1/auth/login/",
            {"identifier": f"unknown_user_{i}", "password": "wrong"},
            format="json",
            HTTP_X_FORWARDED_FOR=f"10.1.0.{i}",
            HTTP_X_VERCEL_FORWARDED_FOR=f"10.9.0.{i}, 198.51.100.42",
        )
        assert r.status_code == 401

    # Attacker IP 198.51.100.42 is locked out even for a valid password and fresh spoofed XFF
    r_locked = api_client.post(
        "/api/v1/auth/login/",
        {"identifier": "spray_target", "password": "StrongPassword123"},
        format="json",
        HTTP_X_FORWARDED_FOR="10.1.0.250",
        HTTP_X_VERCEL_FORWARDED_FOR="198.51.100.42",
    )
    assert r_locked.status_code == 401
    assert "15" in r_locked.json()["error"]["message"]

    # Legitimate user from another trusted IP is unaffected
    r_ok = api_client.post(
        "/api/v1/auth/login/",
        {"identifier": "spray_target", "password": "StrongPassword123"},
        format="json",
        HTTP_X_VERCEL_FORWARDED_FOR="198.51.100.99",
    )
    assert r_ok.status_code == 200
    assert "access_token" in r_ok.json()


def test_staff_user_directory_least_privilege_and_email_masking(make_user, web_client, api_client, auth_token):
    farmer = make_user("dir_farmer", role=roles.FARMER)
    buyer = make_user("dir_buyer", role=roles.BUYER, verified=False)
    make_user("dir_driver", role=roles.TRANSPORTER)
    verifier = make_user("dir_verifier", role=roles.VERIFIER)
    support = make_user("dir_support", role=roles.SUPPORT)
    admin = make_user("dir_admin", role=roles.ADMIN)

    # 1. Anonymous user is redirected to login
    assert web_client.get("/staff/users/").status_code == 302
    assert web_client.post("/staff/users/", {"action": "role"}).status_code == 302

    # 2. Non-staff roles (farmer, buyer, transporter) are denied (403)
    for uname in ("dir_farmer", "dir_buyer", "dir_driver"):
        web_client.post("/auth/login/", {"identifier": uname, "password": "StrongPassword123"})
        assert web_client.get("/staff/users/").status_code == 403
        assert web_client.post("/staff/users/", {"action": "role", "uid": str(farmer["uid"]), "role": "admin"}).status_code == 403
        web_client.post("/auth/logout/")

    # 3. verification_staff cannot see or access /staff/users/, but verification workflow continues working
    web_client.post("/auth/login/", {"identifier": "dir_verifier", "password": "StrongPassword123"})
    r_staff_home = web_client.get("/staff/")
    assert r_staff_home.status_code == 200
    assert b"/staff/verifications/" in r_staff_home.content
    assert b"/staff/users/" not in r_staff_home.content

    assert web_client.get("/staff/verifications/").status_code == 200
    r_verify_ok = web_client.post(
        "/staff/verifications/",
        {"subject_uid": str(buyer["uid"]), "status": "approved", "reason": "Verified docs"},
    )
    assert r_verify_ok.status_code == 302
    assert accounts.get_user(buyer["uid"])["verification_status"] == "approved"

    assert web_client.get("/staff/users/").status_code == 403
    assert web_client.get("/staff/users/?q=dir_farmer").status_code == 403
    for act in ("role", "account_status", "recover", "data_request"):
        assert web_client.post("/staff/users/", {"action": act}).status_code == 403
    assert web_client.post("/staff/export/", {"dataset": "verifications"}).status_code == 403

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {auth_token('dir_verifier')}")
    assert api_client.get("/api/v1/staff/reports/verifications/").status_code == 403

    with pytest.raises(Forbidden):
        accounts.search_users(verifier)
    with pytest.raises(Forbidden):
        accounts.list_data_requests(verifier)
    web_client.post("/auth/logout/")

    # 4. support_agent (has users.view, lacks roles.manage) sees directory with masked emails, cannot mutate roles/status
    web_client.post("/auth/login/", {"identifier": "dir_support", "password": "StrongPassword123"})
    r_sup_home = web_client.get("/staff/")
    assert r_sup_home.status_code == 200
    assert b"/staff/users/" in r_sup_home.content

    r_sup_dir = web_client.get("/staff/users/?q=dir_farmer")
    assert r_sup_dir.status_code == 200
    assert b"dir_farmer" in r_sup_dir.content
    assert b"d***@example.test" in r_sup_dir.content
    assert b"dir_farmer@example.test" not in r_sup_dir.content

    # Support agent can search by display_name, but cannot enumerate accounts via email search
    name_rows = accounts.search_users(support, q="Dir Farmer")
    assert len(name_rows) == 1
    assert name_rows[0]["username"] == "dir_farmer"
    assert "email" not in name_rows[0]
    assert name_rows[0]["email_masked"] == "d***@example.test"

    assert accounts.search_users(support, q="dir_farmer@example.test") == []
    assert accounts.search_users(support, q="@example.test") == []
    r_sup_email = web_client.get("/staff/users/?q=dir_farmer@example.test")
    assert r_sup_email.status_code == 200
    assert b"d***@example.test" not in r_sup_email.content

    assert (
        web_client.post(
            "/staff/users/", {"action": "role", "uid": str(farmer["uid"]), "role": "admin"}
        ).status_code
        == 403
    )
    assert (
        web_client.post(
            "/staff/users/",
            {"action": "account_status", "uid": str(farmer["uid"]), "status": "suspended", "reason": "test"},
        ).status_code
        == 403
    )
    web_client.post("/auth/logout/")

    # 5. admin (has users.view + roles.manage) sees directory with masked emails and can perform audited status change
    web_client.post("/auth/login/", {"identifier": "dir_admin", "password": "StrongPassword123"})
    r_adm_home = web_client.get("/staff/")
    assert b"/staff/users/" in r_adm_home.content

    r_adm_dir = web_client.get("/staff/users/?q=dir_farmer@example.test")
    assert r_adm_dir.status_code == 200
    adm_tbody = r_adm_dir.content.split(b"<tbody>", 1)[1].split(b"</tbody>", 1)[0]
    assert b"d***@example.test" in adm_tbody
    assert b"dir_farmer@example.test" not in adm_tbody

    adm_rows = accounts.search_users(admin, q="dir_farmer@example.test")
    assert len(adm_rows) == 1
    assert adm_rows[0]["username"] == "dir_farmer"
    assert adm_rows[0]["email_masked"] == "d***@example.test"
    assert "email" not in adm_rows[0]

    r_susp = web_client.post(
        "/staff/users/",
        {
            "action": "account_status",
            "uid": str(farmer["uid"]),
            "status": "suspended",
            "reason": "Policy violation check",
        },
    )
    assert r_susp.status_code == 302
    assert accounts.get_user(farmer["uid"])["account_status"] == "suspended"
    ev = db.fetch_one(
        "SELECT action FROM app.audit_events WHERE entity_id = %s AND action = 'account.suspended'",
        (str(farmer["uid"]),),
    )
    assert ev is not None


def test_fpo_order_scope_isolation_and_no_duplicate_rows(make_user, web_client, api_client, auth_token):
    farmer1 = make_user("fpo_scope_farmer1", role=roles.FARMER)
    farmer2 = make_user("fpo_scope_farmer2", role=roles.FARMER)
    buyer = make_user("fpo_scope_buyer", role=roles.BUYER)
    fpo1 = make_user("fpo_scope_op1", role=roles.FPO)
    fpo2 = make_user("fpo_scope_op2", role=roles.FPO)
    profiles.save_buyer_profile(
        buyer,
        {
            "buyer_type": "wholesaler",
            "organisation_name": "Scope Buyer Co",
            "business_address": "Mandi Yard, Ludhiana",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "Asha",
        },
    )

    def _create_order(farmer_user, village):
        lst = listings.create(
            farmer_user,
            {
                "crop_id": "wheat",
                "variety_id": "hd_2967",
                "grade_id": "faq",
                "quantity": "20",
                "unit_id": "quintal",
                "village": village,
                "district": "Ludhiana",
                "state": "Punjab",
                "available_from": date.today() + timedelta(days=1),
                "pickup_terms": "buyer_picks_up",
            },
            publish=True,
        )
        off = offers.create_offer(
            buyer,
            lst["id"],
            {
                "quantity": "10",
                "rate_rupees": "2300",
                "delivery_responsibility": "buyer_picks_up",
                "transport_payer": "buyer",
                "payment_method": "bank_transfer",
                "payment_due_days": 2,
                "expires_in_hours": 48,
            },
        )
        return orders.accept_offer(farmer_user, off["id"])

    order1 = _create_order(farmer1, "Jagraon")
    order2 = _create_order(farmer2, "Samrala")

    g1a = profiles.create_group(fpo1, "FPO One Alpha", "Ludhiana", "Punjab")
    g1b = profiles.create_group(fpo1, "FPO One Beta", "Ludhiana", "Punjab")
    g2 = profiles.create_group(fpo2, "FPO Two Group", "Amritsar", "Punjab")

    # Give fpo2 active respond_offers on farmer2 so order2 belongs to another FPO group
    profiles.request_authorisation(fpo2, g2, farmer2["username"], "respond_offers")
    f2_auth = profiles.authorisations_for_farmer(farmer2["uid"])[0]
    profiles.farmer_respond_authorisation(farmer2, f2_auth["id"], True)

    fpo1_tok = auth_token(fpo1["username"])
    fpo2_tok = auth_token(fpo2["username"])

    # 1. Active manage_listings ONLY must NOT grant access to orders
    profiles.request_authorisation(fpo1, g1a, farmer1["username"], "manage_listings")
    manage_auth = next(
        a for a in profiles.authorisations_for_farmer(farmer1["uid"]) if a["scope"] == "manage_listings"
    )
    profiles.farmer_respond_authorisation(farmer1, manage_auth["id"], True)

    assert orders.list_for_user(fpo1) == []

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {fpo1_tok}")
    assert api_client.get("/api/v1/orders/").json()["results"] == []
    assert api_client.get(f"/api/v1/orders/{order1['id']}/").status_code == 403
    assert api_client.post(f"/api/v1/orders/{order1['id']}/transition/", {"status": "scheduled"}, format="json").status_code == 403
    assert api_client.post(
        f"/api/v1/orders/{order1['id']}/weighments/",
        {"measured_quantity": "10", "unit_id": "quintal"},
        format="json",
    ).status_code == 403
    assert api_client.post(
        f"/api/v1/orders/{order1['id']}/payments/",
        {"amount_rupees": "100", "method": "cash", "paid_on": date.today().isoformat()},
        format="json",
    ).status_code == 403

    with pytest.raises(Forbidden):
        orders.get_order(fpo1, order1["id"])
    with pytest.raises(Forbidden):
        orders.transition_order(fpo1, order1["id"], "scheduled")
    with pytest.raises(Forbidden):
        orders.record_weighment(fpo1, order1["id"], {"measured_quantity": "10", "unit_id": "quintal"})
    with pytest.raises(Forbidden):
        orders.assign_transport(fpo1, order1["id"], {"pickup_location": "Jagraon", "destination": "Mandi"})
    with pytest.raises(Forbidden):
        orders.declare_payment(
            fpo1, order1["id"], {"amount_rupees": "100", "method": "cash", "paid_on": date.today().isoformat()}
        )

    web_client.post("/auth/login/", {"identifier": fpo1["username"], "password": "StrongPassword123"})
    r_orders_none = web_client.get("/orders/")
    assert r_orders_none.status_code == 200
    assert order1["reference"].encode() not in r_orders_none.content
    assert order2["reference"].encode() not in r_orders_none.content

    r_dash_none = web_client.get("/fpo/dashboard/")
    assert r_dash_none.status_code == 200
    assert r_dash_none.context["orders"] == []
    assert web_client.get(f"/orders/{order1['id']}/").status_code == 404

    # 2. Pending respond_offers must NOT grant access
    profiles.request_authorisation(fpo1, g1a, farmer1["username"], "respond_offers")
    assert orders.list_for_user(fpo1) == []
    assert api_client.get("/api/v1/orders/").json()["results"] == []
    assert api_client.get(f"/api/v1/orders/{order1['id']}/").status_code == 403

    # 3. Active respond_offers in TWO groups owned by fpo1 (+ manage_listings) returns order1 ONCE, never order2
    profiles.request_authorisation(fpo1, g1b, farmer1["username"], "respond_offers")
    pending_respond = [
        a for a in profiles.authorisations_for_farmer(farmer1["uid"]) if a["scope"] == "respond_offers"
    ]
    assert len(pending_respond) == 2
    for row in pending_respond:
        profiles.farmer_respond_authorisation(farmer1, row["id"], True)

    fpo1_rows = orders.list_for_user(fpo1)
    assert len(fpo1_rows) == 1
    assert str(fpo1_rows[0]["id"]) == str(order1["id"])

    api_res = api_client.get("/api/v1/orders/")
    assert api_res.status_code == 200
    assert len(api_res.json()["results"]) == 1
    assert api_res.json()["results"][0]["id"] == str(order1["id"])
    assert api_client.get(f"/api/v1/orders/{order1['id']}/").status_code == 200
    assert api_client.get(f"/api/v1/orders/{order2['id']}/").status_code == 403

    r_orders_one = web_client.get("/orders/")
    assert r_orders_one.status_code == 200
    assert r_orders_one.content.count(order1["reference"].encode()) == 1
    assert order2["reference"].encode() not in r_orders_one.content

    r_dash_one = web_client.get("/fpo/dashboard/")
    assert r_dash_one.status_code == 200
    assert [str(o["id"]) for o in r_dash_one.context["orders"]] == [str(order1["id"])]

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {fpo2_tok}")
    fpo2_api = api_client.get("/api/v1/orders/")
    assert fpo2_api.status_code == 200
    assert [r["id"] for r in fpo2_api.json()["results"]] == [str(order2["id"])]
    assert api_client.get(f"/api/v1/orders/{order1['id']}/").status_code == 403

    # 4. Revoking one group keeps access via second active group; revoking both removes all access
    profiles.farmer_respond_authorisation(farmer1, pending_respond[0]["id"], False)
    assert [str(o["id"]) for o in orders.list_for_user(fpo1)] == [str(order1["id"])]

    profiles.farmer_respond_authorisation(farmer1, pending_respond[1]["id"], False)
    assert orders.list_for_user(fpo1) == []
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {fpo1_tok}")
    assert api_client.get("/api/v1/orders/").json()["results"] == []
    assert api_client.get(f"/api/v1/orders/{order1['id']}/").status_code == 403

    # 5. Existing farmer and buyer workflows remain unchanged
    assert [str(o["id"]) for o in orders.list_for_user(farmer1)] == [str(order1["id"])]
    assert {str(o["id"]) for o in orders.list_for_user(buyer)} == {str(order1["id"]), str(order2["id"])}

    farmer_tok = auth_token(farmer1["username"])
    buyer_tok = auth_token(buyer["username"])
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {farmer_tok}")
    assert api_client.get(f"/api/v1/orders/{order1['id']}/").status_code == 200
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {buyer_tok}")
    assert api_client.get(f"/api/v1/orders/{order1['id']}/").status_code == 200
