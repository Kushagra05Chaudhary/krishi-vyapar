import hashlib
import importlib
import sys
import time
import uuid
from contextlib import contextmanager
from datetime import date, timedelta
from pathlib import Path

import jwt
import psycopg
import pytest
import requests
from django.contrib.staticfiles import finders
from django.core.exceptions import ImproperlyConfigured
from django.core.management import call_command
from django.middleware.csrf import CsrfViewMiddleware
from django.test import Client, override_settings

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.listings import services as listings
from apps.offers import services as offers
from apps.orders import services as orders
from apps.profiles import services as profiles
from apps.staff import services as staff_svc
from apps.support import services as support_svc
from services import auth, db
from services.errors import Forbidden, ValidationFailed
from services.ids import parse_uuid

ROOT_DIR = Path(__file__).resolve().parent.parent


def _setup_b1_scenario(make_user):
    farmer = make_user("b1_farmer", role=roles.FARMER)
    other_farmer = make_user("b1_other_f", role=roles.FARMER)
    buyer = make_user("b1_buyer", role=roles.BUYER, verified=True)
    fpo_auth = make_user("b1_fpo_auth", role=roles.FPO)
    fpo_unauth = make_user("b1_fpo_unauth", role=roles.FPO)
    support = make_user("b1_support", role=roles.SUPPORT)
    finance = make_user("b1_finance", role=roles.FINANCE)
    dispute_off = make_user("b1_dispute", role=roles.DISPUTE_OFFICER)
    admin = make_user("b1_admin", role=roles.ADMIN)

    profiles.save_buyer_profile(
        buyer,
        {
            "buyer_type": "wholesaler",
            "organisation_name": "B1 Mandi Buyers",
            "business_address": "Yard 2",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "Asha",
        },
    )

    g_auth = profiles.create_group(fpo_auth, "B1 Auth Co-op", "Ludhiana", "Punjab")
    profiles.request_authorisation(fpo_auth, g_auth, farmer["username"], "respond_offers")
    auth_row = profiles.authorisations_for_farmer(farmer["uid"])[0]
    profiles.farmer_respond_authorisation(farmer, auth_row["id"], True)

    g_other = profiles.create_group(fpo_unauth, "B1 Other Co-op", "Patiala", "Punjab")
    profiles.request_authorisation(fpo_unauth, g_other, other_farmer["username"], "respond_offers")
    other_row = profiles.authorisations_for_farmer(other_farmer["uid"])[0]
    profiles.farmer_respond_authorisation(other_farmer, other_row["id"], True)

    lst = listings.create(
        farmer,
        {
            "crop_id": "wheat",
            "quantity": "20",
            "unit_id": "quintal",
            "village": "Raikot",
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
    order = orders.accept_offer(farmer, off["id"])
    return {
        "farmer": farmer,
        "buyer": buyer,
        "fpo_auth": fpo_auth,
        "fpo_unauth": fpo_unauth,
        "support": support,
        "finance": finance,
        "dispute": dispute_off,
        "admin": admin,
        "order": order,
    }


def test_b1_order_mutation_rbac_isolation(make_user, web_client, api_client, auth_token):
    ctx = _setup_b1_scenario(make_user)
    order_id = ctx["order"]["id"]

    # Read-only staff (support_agent, finance_staff, dispute_officer) retain GET visibility
    # but have no mutation forms on /orders/<id>/ and are blocked (403) on every mutation surface.
    for ro_user in (ctx["support"], ctx["finance"], ctx["dispute"]):
        web_client.post("/auth/logout/")
        r_login = web_client.post("/auth/login/", {"identifier": ro_user["username"], "password": "StrongPassword123"})
        assert r_login.status_code == 302

        r_order_web = web_client.get(f"/orders/{order_id}/")
        assert r_order_web.status_code == 200
        assert b'name="action" value="transition"' not in r_order_web.content
        assert b'name="action" value="weighment"' not in r_order_web.content

        r_staff_web = web_client.get(f"/staff/orders/{order_id}/")
        assert r_staff_web.status_code == 200

        with pytest.raises(Forbidden):
            orders.transition_order(ro_user, order_id, "scheduled", note="Unauthorized staff attempt")
        with pytest.raises(Forbidden):
            orders.record_weighment(ro_user, order_id, {"measured_quantity": "9.5", "unit_id": "quintal"})

        r_post_tr = web_client.post(f"/orders/{order_id}/", {"action": "transition", "target": "scheduled"})
        assert r_post_tr.status_code == 403
        r_post_wt = web_client.post(
            f"/orders/{order_id}/",
            {"action": "weighment", "measured_quantity": "9.5", "unit_id": "quintal"},
        )
        assert r_post_wt.status_code == 403

        tok = auth_token(ro_user["username"])
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok}")
        assert api_client.get(f"/api/v1/orders/{order_id}/").status_code == 200
        assert api_client.post(f"/api/v1/orders/{order_id}/transition/", {"status": "scheduled"}, format="json").status_code == 403
        assert (
            api_client.post(
                f"/api/v1/orders/{order_id}/weighments/",
                {"measured_quantity": "9.5", "unit_id": "quintal"},
                format="json",
            ).status_code
            == 403
        )

    assert db.fetch_val("SELECT status FROM app.orders WHERE id = %s", (order_id,)) == "confirmed"

    # Unrelated FPO cannot read or mutate
    with pytest.raises(Forbidden):
        orders.transition_order(ctx["fpo_unauth"], order_id, "scheduled")
    with pytest.raises(Forbidden):
        orders.record_weighment(ctx["fpo_unauth"], order_id, {"measured_quantity": "9.5", "unit_id": "quintal"})

    # Authorized parties (farmer, authorized FPO, buyer) and admin CAN mutate
    orders.transition_order(ctx["fpo_auth"], order_id, "scheduled", note="FPO scheduled")
    wid = orders.record_weighment(ctx["buyer"], order_id, {"measured_quantity": "10", "unit_id": "quintal"})
    assert wid is not None

    # Admin intervention succeeds via orders.manage and notifies both farmer and buyer
    admin_tok = auth_token(ctx["admin"]["username"])
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {admin_tok}")
    r_adm = api_client.post(
        f"/api/v1/orders/{order_id}/transition/",
        {"status": "ready_for_pickup", "note": "Admin operational assist"},
        format="json",
    )
    assert r_adm.status_code == 200
    assert db.fetch_val("SELECT status FROM app.orders WHERE id = %s", (order_id,)) == "ready_for_pickup"
    notified = db.fetch_all(
        "SELECT DISTINCT uid::text AS uid FROM app.notifications WHERE link = %s AND kind = 'order.status' AND params->>'status' = 'ready_for_pickup'",
        (f"/orders/{order_id}/",),
    )
    notified_uids = {row["uid"] for row in notified}
    assert {str(ctx["farmer"]["uid"]), str(ctx["buyer"]["uid"])}.issubset(notified_uids)

    # Finance staff retains payment verification workflow
    pid = orders.declare_payment(
        ctx["buyer"],
        order_id,
        {"amount_rupees": "23000", "paid_on": date.today().isoformat(), "method": "bank_transfer"},
    )
    orders.verify_payment(ctx["finance"], pid, "verified", "Matched UTR")
    assert db.fetch_val("SELECT status FROM app.payment_records WHERE id = %s", (pid,)) == "verified"

    # Dispute officer retains dispute resolution with final_order_status
    dispute = support_svc.open_dispute(ctx["farmer"], order_id, "weight", "Short quantity on weighing.")
    support_svc.resolve_dispute(
        ctx["dispute"],
        dispute["id"],
        "resolved",
        "Settled between parties.",
        final_order_status="completed",
    )
    assert db.fetch_val("SELECT status FROM app.orders WHERE id = %s", (order_id,)) == "completed"


def test_b2_password_recovery_local_end_to_end_and_security(make_user, web_client, api_client, settings):
    farmer = make_user("b2_farmer", role=roles.FARMER)
    web_client.post("/auth/login/", {"identifier": farmer["username"], "password": "StrongPassword123"})

    r_get = web_client.get("/auth/reset-password/")
    assert r_get.status_code == 200
    assert "no-store" in r_get["Cache-Control"]
    assert r_get["Referrer-Policy"] == "no-referrer"
    assert b'id="ftm-reset-password-form"' in r_get.content
    assert b"<script>" not in r_get.content
    assert b'<script src="/static/js/app.js" defer></script>' in r_get.content

    prov = auth.provider()
    tok1 = prov.issue_recovery_token(farmer["uid"], farmer["email"])
    expired_tok = prov.issue_recovery_token(farmer["uid"], farmer["email"], ttl=-60)

    # Missing, weak, mismatched, expired, and malformed tokens rejected cleanly
    for payload, expected_status in (
        ({"recovery_token": "", "new_password": "NewStrongPassword1!", "confirm_password": "NewStrongPassword1!"}, 400),
        ({"recovery_token": tok1, "new_password": "short", "confirm_password": "short"}, 400),
        ({"recovery_token": tok1, "new_password": "NewStrongPassword1!", "confirm_password": "DifferentPassword1!"}, 400),
        ({"recovery_token": expired_tok, "new_password": "NewStrongPassword1!", "confirm_password": "NewStrongPassword1!"}, 401),
        ({"recovery_token": "not-a-valid-jwt", "new_password": "NewStrongPassword1!", "confirm_password": "NewStrongPassword1!"}, 401),
    ):
        r_bad = web_client.post("/auth/reset-password/", data=payload, content_type="application/json")
        assert r_bad.status_code == expected_status
        assert "no-store" in r_bad["Cache-Control"]

    # Valid completion via JSON POST /auth/reset-password/
    tok_fresh = prov.issue_recovery_token(farmer["uid"], farmer["email"])
    r_ok = web_client.post(
        "/auth/reset-password/",
        data={
            "recovery_token": tok_fresh,
            "new_password": "NewStrongPassword99",
            "confirm_password": "NewStrongPassword99",
        },
        content_type="application/json",
    )
    assert r_ok.status_code == 200
    assert r_ok.json() == {"ok": True, "redirect": "/auth/login/"}
    assert "no-store" in r_ok["Cache-Control"]

    # Old password fails; new password works; recovery token cannot be replayed
    with pytest.raises(auth.AuthError):
        accounts.login(farmer["username"], "StrongPassword123", ip="127.0.0.1")
    user_logged, _sess = accounts.login(farmer["username"], "NewStrongPassword99", ip="127.0.0.1")
    assert str(user_logged["uid"]) == str(farmer["uid"])

    r_replay = web_client.post(
        "/auth/reset-password/",
        data={
            "recovery_token": tok_fresh,
            "new_password": "AnotherPassword88",
            "confirm_password": "AnotherPassword88",
        },
        content_type="application/json",
    )
    assert r_replay.status_code == 401

    # Audit event recorded without exposing password or token
    ev = db.fetch_one(
        "SELECT action, details FROM app.audit_events WHERE action = 'account.password_reset_completed' AND actor_uid = %s",
        (farmer["uid"],),
    )
    assert ev is not None
    assert "NewStrongPassword99" not in str(ev["details"])
    assert tok_fresh not in str(ev["details"])

    # API endpoint works and rejects replay
    tok_api = prov.issue_recovery_token(farmer["uid"], farmer["email"])
    r_api = api_client.post(
        "/api/v1/auth/reset-password/",
        {
            "recovery_token": tok_api,
            "new_password": "ApiStrongPassword77",
            "confirm_password": "ApiStrongPassword77",
        },
        format="json",
    )
    assert r_api.status_code == 200
    assert "no-store" in r_api["Cache-Control"]
    assert (
        api_client.post(
            "/api/v1/auth/reset-password/",
            {
                "recovery_token": tok_api,
                "new_password": "ApiStrongPassword66",
                "confirm_password": "ApiStrongPassword66",
            },
            format="json",
        ).status_code
        == 401
    )

    # Rate limiting protects /auth/reset-password/ completion attempts
    for _ in range(settings.LOGIN_MAX_FAILURES):
        api_client.post(
            "/api/v1/auth/reset-password/",
            {
                "recovery_token": "bogus.token.value",
                "new_password": "ApiStrongPassword77",
                "confirm_password": "ApiStrongPassword77",
            },
            format="json",
            REMOTE_ADDR="198.51.100.88",
        )
    r_rl = api_client.post(
        "/api/v1/auth/reset-password/",
        {
            "recovery_token": prov.issue_recovery_token(farmer["uid"], farmer["email"]),
            "new_password": "ApiStrongPassword55",
            "confirm_password": "ApiStrongPassword55",
        },
        format="json",
        REMOTE_ADDR="198.51.100.88",
    )
    assert r_rl.status_code == 401


def test_b2_supabase_password_recovery_provider_contract(make_user, api_client, monkeypatch, settings):
    farmer = make_user("b2_sup_farmer", role=roles.FARMER)
    secret = "test-supabase-jwt-secret-32-bytes-long!"
    settings.AUTH_PROVIDER = "supabase"
    settings.SUPABASE_URL = "https://example.supabase.co"
    settings.SUPABASE_ANON_KEY = "anon-public-key"
    settings.SUPABASE_JWT_SECRET = secret
    settings.SUPABASE_JWT_AUDIENCE = "authenticated"
    settings.SUPABASE_SERVICE_ROLE_KEY = "never-use-this-service-role-key"
    settings.APP_BASE_URL = "https://krishi-vyapar.vercel.app"
    auth.reset_provider()

    class _Resp:
        def __init__(self, status_code, body=None):
            self.status_code = status_code
            self._body = body or {}
            self.content = b"{}"
            self.text = "{}"

        def json(self):
            return self._body

    calls = []

    def fake_post(url, **kwargs):
        calls.append(("POST", url, kwargs))
        return _Resp(200, {})

    def fake_put(url, **kwargs):
        calls.append(("PUT", url, kwargs))
        return _Resp(200, {"id": str(farmer["uid"])})

    try:
        monkeypatch.setattr(auth.requests, "post", fake_post)
        monkeypatch.setattr(auth.requests, "put", fake_put)

        # 1. send_password_reset targets /auth/reset-password/
        auth.provider().send_password_reset(farmer["email"])
        assert len(calls) == 1
        assert calls[0][0] == "POST" and calls[0][1].endswith("/auth/v1/recover")
        assert calls[0][2]["json"]["redirect_to"] == "https://krishi-vyapar.vercel.app/auth/reset-password/"

        # 2. complete_password_reset validates JWT, calls PUT /auth/v1/user WITHOUT service_role_key,
        #    and revokes recovery session so replay is blocked immediately.
        calls.clear()
        now = int(time.time())
        rec_tok = jwt.encode(
            {
                "sub": str(farmer["uid"]),
                "email": farmer["email"],
                "aud": "authenticated",
                "role": "authenticated",
                "session_id": "b2-sup-rec-sess",
                "iat": now,
                "exp": now + 900,
            },
            secret,
            algorithm="HS256",
        )
        uid = accounts.complete_password_reset(rec_tok, "SupabaseNewPw123", "SupabaseNewPw123", ip="198.51.100.10")
        assert uid == str(farmer["uid"])
        assert len(calls) == 2
        assert calls[0][0] == "PUT" and calls[0][1] == "https://example.supabase.co/auth/v1/user"
        assert calls[0][2]["headers"]["Authorization"] == f"Bearer {rec_tok}"
        assert calls[0][2]["headers"]["apikey"] == "anon-public-key"
        assert "never-use-this-service-role-key" not in str(calls[0][2])
        assert calls[1][0] == "POST" and calls[1][1] == "https://example.supabase.co/auth/v1/logout?scope=local"
        assert auth.is_session_revoked("b2-sup-rec-sess") is True

        # Replay rejected before even touching Supabase PUT /user
        calls.clear()
        with pytest.raises(auth.AuthError):
            accounts.complete_password_reset(rec_tok, "SupabaseNewPw999", "SupabaseNewPw999", ip="198.51.100.11")
        assert calls == []

        # 3. Expired token rejected locally without remote call
        expired = jwt.encode(
            {
                "sub": str(farmer["uid"]),
                "email": farmer["email"],
                "aud": "authenticated",
                "role": "authenticated",
                "session_id": "b2-sup-expired",
                "iat": now - 1000,
                "exp": now - 10,
            },
            secret,
            algorithm="HS256",
        )
        with pytest.raises(auth.AuthError):
            auth.provider().complete_password_reset(expired, "SupabaseNewPw999")

        # 4. Network error and 5xx map to AuthUnavailable (HTTP 503 via API); 4xx maps to AuthError (401)
        valid2 = jwt.encode(
            {
                "sub": str(farmer["uid"]),
                "email": farmer["email"],
                "aud": "authenticated",
                "role": "authenticated",
                "session_id": "b2-sup-rec-sess-2",
                "iat": now,
                "exp": now + 900,
            },
            secret,
            algorithm="HS256",
        )
        monkeypatch.setattr(
            auth.requests,
            "put",
            lambda *a, **kw: (_ for _ in ()).throw(requests.Timeout("supabase timeout")),
        )
        r_timeout = api_client.post(
            "/api/v1/auth/reset-password/",
            {"recovery_token": valid2, "new_password": "SupabaseNewPw456", "confirm_password": "SupabaseNewPw456"},
            format="json",
            REMOTE_ADDR="198.51.100.12",
        )
        assert r_timeout.status_code == 503

        monkeypatch.setattr(auth.requests, "put", lambda *a, **kw: _Resp(422, {"msg": "Rejected"}))
        r_422 = api_client.post(
            "/api/v1/auth/reset-password/",
            {"recovery_token": valid2, "new_password": "SupabaseNewPw456", "confirm_password": "SupabaseNewPw456"},
            format="json",
            REMOTE_ADDR="198.51.100.13",
        )
        assert r_422.status_code == 401
    finally:
        settings.AUTH_PROVIDER = "local"
        auth.reset_provider()


def test_h1_static_files_vercelignore_and_whitenoise():
    vercelignore = (ROOT_DIR / ".vercelignore").read_text(encoding="utf-8").splitlines()
    assert "staticfiles/" in [line.strip() for line in vercelignore]

    src_js = ROOT_DIR / "static" / "js" / "app.js"
    js_text = src_js.read_text(encoding="utf-8")
    assert "[data-confirm]" in js_text
    assert "ftm-reset-password-form" in js_text
    assert "history.replaceState" in js_text
    assert "localStorage" not in js_text
    assert "console." not in js_text

    found = finders.find("js/app.js")
    assert found is not None
    found_path = Path(found)
    assert found_path.resolve() == src_js.resolve()

    src_hash = hashlib.sha256(src_js.read_bytes()).hexdigest()
    collected_js = ROOT_DIR / "staticfiles" / "js" / "app.js"
    if collected_js.exists():
        assert hashlib.sha256(collected_js.read_bytes()).hexdigest() == src_hash


def test_m1_db_transaction_operational_and_interface_errors(make_user, web_client, api_client, auth_token, monkeypatch):
    # 1. Pre-begin connection failure maps to DatabaseUnavailable
    db.close_conn()
    monkeypatch.setattr(
        db.psycopg,
        "connect",
        lambda *a, **kw: (_ for _ in ()).throw(psycopg.OperationalError("connect refused")),
    )
    with pytest.raises(db.DatabaseUnavailable):
        with db.transaction():
            pass
    monkeypatch.undo()
    db.close_conn()

    # 2. Fake connections raising InterfaceError / OperationalError at __enter__, body, and __exit__
    for err_cls in (psycopg.OperationalError, psycopg.InterfaceError):
        class _FailEnterConn:
            closed = False
            broken = False

            def close(self):
                self.closed = True

            @contextmanager
            def transaction(self):
                raise err_cls("begin failed")
                yield

        db.close_conn()
        db._local.conn = _FailEnterConn()
        with pytest.raises(db.DatabaseUnavailable):
            with db.transaction():
                pass
        assert db._local.conn is None

        class _FailExitConn:
            closed = False
            broken = False

            def close(self):
                self.closed = True

            @contextmanager
            def transaction(self):
                yield self
                raise err_cls("commit disconnect")

        db.close_conn()
        db._local.conn = _FailExitConn()
        with pytest.raises(db.DatabaseUnavailable):
            with db.transaction():
                pass
        assert db._local.conn is None

    # 3. Mid-transaction query failure maps to DatabaseUnavailable without swallowing UniqueViolation
    db.close_conn()
    real_conn = db.get_conn()
    orig_execute = real_conn.execute

    def _boom_exec(*args, **kwargs):
        raise psycopg.InterfaceError("socket closed mid-tx")

    monkeypatch.setattr(real_conn, "execute", _boom_exec)
    with pytest.raises(db.DatabaseUnavailable):
        with db.transaction():
            db.execute("SELECT 1")
    monkeypatch.undo()
    db.close_conn()

    # Normal commit, application rollback, nested savepoint, and UniqueViolation remain intact
    u = make_user("m1_user", role=roles.FARMER)
    with db.transaction():
        with pytest.raises(RuntimeError):
            with db.transaction():
                raise RuntimeError("inner rollback")
        assert db.fetch_val("SELECT username FROM app.users WHERE uid = %s", (u["uid"],)) == "m1_user"

    with pytest.raises(db.UniqueViolation):
        with db.transaction():
            db.execute(
                "INSERT INTO app.users (uid, email, username, display_name, role) VALUES (%s, %s, %s, %s, %s)",
                (u["uid"], u["email"], u["username"], "Dup", roles.FARMER),
            )

    # HTTP 503 mapping on DatabaseUnavailable during web session/API call
    tok = auth_token(u["username"])
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok}")
    monkeypatch.setattr(
        accounts,
        "set_language",
        lambda *a, **kw: (_ for _ in ()).throw(db.DatabaseUnavailable("pool lost")),
    )
    r_api_503 = api_client.patch("/api/v1/auth/me/", {"preferred_language": "hi"}, format="json")
    assert r_api_503.status_code == 503
    assert callable(orig_execute)


def _load_prod_settings(overrides):
    base_mod = importlib.import_module("config.settings.base")
    defaults = {
        "DJANGO_SECRET_KEY": "prod-secret-key-with-at-least-32-characters-0123",
        "AUTH_PROVIDER": "supabase",
        "DATABASE_URL": "postgresql://user:pass@db.example:5432/postgres?sslmode=require",
        "SUPABASE_URL": "https://example.supabase.co",
        "SUPABASE_ANON_KEY": "anon-public-key",
        "DJANGO_ALLOWED_HOSTS": "krishi-vyapar.vercel.app",
        "DJANGO_CSRF_TRUSTED_ORIGINS": "https://krishi-vyapar.vercel.app",
    }
    defaults.update(overrides)
    with pytest.MonkeyPatch.context() as mp:
        for k, v in defaults.items():
            if v is None:
                mp.delenv(k, raising=False)
            else:
                mp.setenv(k, v)
        try:
            importlib.reload(base_mod)
            if "config.settings.production" in sys.modules:
                del sys.modules["config.settings.production"]
            return importlib.import_module("config.settings.production")
        finally:
            if "config.settings.production" in sys.modules:
                del sys.modules["config.settings.production"]
            mp.undo()
            importlib.reload(base_mod)


def test_m2_l2_production_startup_validation():
    # L-2: short or empty DJANGO_SECRET_KEY rejected
    for bad_key in ("", "too-short-secret-key"):
        with pytest.raises(ImproperlyConfigured, match="at least 32 characters"):
            _load_prod_settings({"DJANGO_SECRET_KEY": bad_key})

    # M-2: missing or invalid CSRF_TRUSTED_ORIGINS rejected
    with pytest.raises(ImproperlyConfigured, match="DJANGO_CSRF_TRUSTED_ORIGINS is required"):
        _load_prod_settings({"DJANGO_CSRF_TRUSTED_ORIGINS": ""})

    for bad_origin in (
        "http://krishi-vyapar.vercel.app",
        "https://krishi-vyapar.vercel.app/path",
        "https://krishi-vyapar.vercel.app?x=1",
        "https://*.vercel.app",
        "krishi-vyapar.vercel.app",
    ):
        with pytest.raises(ImproperlyConfigured, match="valid https:// origins"):
            _load_prod_settings({"DJANGO_CSRF_TRUSTED_ORIGINS": bad_origin})

    # Explicit hostnames enforced (reject * and leading-dot wildcards)
    for bad_host in ("*", ".vercel.app"):
        with pytest.raises(ImproperlyConfigured, match="explicit hostnames"):
            _load_prod_settings({"DJANGO_ALLOWED_HOSTS": bad_host})

    # Valid production config loads cleanly
    prod = _load_prod_settings({})
    assert prod.DEBUG is False
    assert prod.ALLOWED_HOSTS == ["krishi-vyapar.vercel.app"]
    assert prod.CSRF_TRUSTED_ORIGINS == ["https://krishi-vyapar.vercel.app"]


def test_m3_schema_migrations_rls_and_system_health(make_user):
    admin = make_user("m3_admin", role=roles.ADMIN)
    row = db.fetch_one(
        "SELECT rowsecurity FROM pg_tables WHERE schemaname = 'app' AND tablename = 'schema_migrations'"
    )
    assert row is not None and row["rowsecurity"] is True

    # Re-running db_migrate keeps RLS enabled idempotently
    call_command("db_migrate")
    row_after = db.fetch_one(
        "SELECT rowsecurity FROM pg_tables WHERE schemaname = 'app' AND tablename = 'schema_migrations'"
    )
    assert row_after is not None and row_after["rowsecurity"] is True

    snap = staff_svc.system_health_snapshot(admin)
    assert snap["rls_disabled_tables"] == []
    assert snap["missing_tables"] == []
    assert snap["failures"] == []


def test_m4_uuid_validation_before_sql(make_user, web_client, api_client, auth_token):
    sample_id = uuid.uuid4()
    assert parse_uuid(sample_id) == str(sample_id)
    assert parse_uuid(str(sample_id).upper()) == str(sample_id)
    for bad in (None, "", "   ", "not-a-uuid", 123, True, {"id": 1}):
        with pytest.raises(ValidationFailed):
            parse_uuid(bad, "test_field")

    admin = make_user("m4_admin", role=roles.ADMIN)
    buyer = make_user("m4_buyer", role=roles.BUYER, verified=True)
    farmer = make_user("m4_farmer", role=roles.FARMER)
    fpo = make_user("m4_fpo", role=roles.FPO)

    profiles.save_buyer_profile(
        buyer,
        {
            "buyer_type": "wholesaler",
            "organisation_name": "M4 Buyer",
            "business_address": "Yard",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "Dev",
        },
    )
    lst = listings.create(
        farmer,
        {
            "crop_id": "wheat",
            "quantity": "15",
            "unit_id": "quintal",
            "village": "V",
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
            "quantity": "5",
            "rate_rupees": "2300",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "payment_method": "cash",
            "payment_due_days": 1,
            "expires_in_hours": 24,
        },
    )
    order = orders.accept_offer(farmer, off["id"])

    # API JSON endpoints return clean HTTP 400 (never 500) on malformed UUIDs
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {auth_token(buyer['username'])}")
    assert api_client.post("/api/v1/offers/", {"listing_id": "bad-uuid"}, format="json").status_code == 400
    assert (
        api_client.post(
            "/api/v1/disputes/",
            {"order_id": "bad-uuid", "category": "weight", "description": "Valid length description"},
            format="json",
        ).status_code
        == 400
    )
    assert api_client.post("/api/v1/notifications/", {"notification_id": "bad-uuid"}, format="json").status_code == 400
    assert (
        api_client.post(
            f"/api/v1/orders/{order['id']}/weighments/",
            {"ack_weighment_id": "bad-uuid"},
            format="json",
        ).status_code
        == 400
    )

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {auth_token(fpo['username'])}")
    assert (
        api_client.post(
            "/api/v1/fpo/authorisations/",
            {"group_id": "bad-uuid", "farmer_username": farmer["username"], "scope": "respond_offers"},
            format="json",
        ).status_code
        == 400
    )

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {auth_token(farmer['username'])}")
    assert api_client.post("/api/v1/fpo/authorisations/", {"auth_id": "bad-uuid", "approve": True}, format="json").status_code == 400

    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {auth_token(admin['username'])}")
    assert (
        api_client.post(
            "/api/v1/staff/verifications/",
            {"subject_uid": "bad-uuid", "status": "approved"},
            format="json",
        ).status_code
        == 400
    )
    assert (
        api_client.post(
            "/api/v1/market-prices/",
            {"crop_id": "wheat", "market_id": "ludhiana", "unit_id": "quintal", "source_id": "bad-uuid"},
            format="json",
        ).status_code
        == 400
    )

    # Web POST endpoints handle malformed UUIDs cleanly without 500
    web_client.post("/auth/login/", {"identifier": admin["username"], "password": "StrongPassword123"})
    for path, post_data in (
        ("/staff/transport/", {"action": "assign", "order_id": "bad-uuid"}),
        ("/staff/transport/", {"action": "reassign", "job_id": "bad-uuid", "transporter_username": "x", "reason": "valid reason"}),
        ("/staff/verifications/", {"subject_uid": "bad-uuid", "status": "approved"}),
        ("/staff/users/", {"action": "role", "uid": "bad-uuid", "role": "farmer"}),
        ("/staff/users/", {"action": "data_request", "request_id": "bad-uuid", "decision": "completed"}),
        ("/staff/listings/", {"action": "moderate_listing", "listing_id": "bad-uuid", "target": "rejected", "reason": "bad"}),
        ("/staff/listings/", {"action": "decide_report", "report_id": "bad-uuid", "decision": "dismissed", "note": "ok"}),
        ("/staff/payments/", {"payment_id": "bad-uuid", "decision": "verified"}),
        ("/staff/support/", {"ticket_id": "bad-uuid", "status": "resolved"}),
        ("/staff/disputes/", {"dispute_id": "bad-uuid", "status": "resolved", "resolution": "done"}),
        ("/staff/prices/", {"action": "retract", "price_id": "bad-uuid"}),
    ):
        resp = web_client.post(path, post_data)
        assert resp.status_code in (200, 302)


def test_l1_jwks_connection_error_maps_to_503(make_user, web_client, api_client, monkeypatch, settings):
    farmer = make_user("l1_farmer", role=roles.FARMER)
    settings.AUTH_PROVIDER = "supabase"
    settings.SUPABASE_URL = "https://example.supabase.co"
    settings.SUPABASE_ANON_KEY = "anon-key"
    settings.SUPABASE_JWT_SECRET = ""
    settings.SUPABASE_JWT_AUDIENCE = "authenticated"
    auth.reset_provider()

    from types import SimpleNamespace

    from cryptography.hazmat.primitives.asymmetric import rsa

    private_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public_key = private_key.public_key()

    class _DownJWKS:
        def get_signing_key_from_jwt(self, _tok):
            raise jwt.PyJWKClientConnectionError("jwks unreachable")

    class _OkJWKS:
        def get_signing_key_from_jwt(self, _tok):
            return SimpleNamespace(key=public_key)

    try:
        prov = auth.provider()
        now = int(time.time())
        rs256_tok = jwt.encode(
            {
                "sub": str(farmer["uid"]),
                "email": farmer["email"],
                "aud": "authenticated",
                "session_id": "l1-sess",
                "iat": now,
                "exp": now + 3600,
            },
            private_key,
            algorithm="RS256",
            headers={"kid": "k1"},
        )

        # Normal RS256 JWKS verification works when signing key is available
        prov._jwks = _OkJWKS()
        claims = prov.verify(rs256_tok)
        assert claims.uid == str(farmer["uid"])

        # JWKS connection error maps to AuthUnavailable (503), NOT AuthError (401)
        prov._jwks = _DownJWKS()
        with pytest.raises(auth.AuthUnavailable):
            prov.verify(rs256_tok)

        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {rs256_tok}")
        assert api_client.get("/api/v1/auth/me/").status_code == 503

        sess = web_client.session
        sess["access_token"] = rs256_tok
        sess["refresh_token"] = "r"
        sess["expires_at"] = now + 3600
        sess.save()
        web_client.cookies[settings.SESSION_COOKIE_NAME] = sess.session_key
        assert web_client.get("/dashboard/").status_code == 503

        # Invalid signature / expired HS256 token still raises AuthError (401)
        settings.SUPABASE_JWT_SECRET = "correct-secret-32-bytes-long-value!"
        wrong_sig = jwt.encode(
            {"sub": str(farmer["uid"]), "aud": "authenticated", "exp": now + 3600},
            "wrong-secret-32-bytes-long-value!!",
            algorithm="HS256",
        )
        with pytest.raises(auth.AuthError):
            prov.verify(wrong_sig)
        api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {wrong_sig}")
        assert api_client.get("/api/v1/auth/me/").status_code == 401
    finally:
        settings.AUTH_PROVIDER = "local"
        auth.reset_provider()


def test_mr1_password_recovery_blocks_suspended_and_closed_accounts(make_user, api_client, monkeypatch, settings):
    active_u = make_user("mr1_active", role=roles.FARMER)
    suspended_u = make_user("mr1_susp", role=roles.FARMER)
    closed_u = make_user("mr1_closed", role=roles.FARMER)

    db.execute("UPDATE app.users SET account_status = 'suspended' WHERE uid = %s", (suspended_u["uid"],))
    db.execute("UPDATE app.users SET account_status = 'closed', closed_at = now() WHERE uid = %s", (closed_u["uid"],))

    prov = auth.provider()
    tok_active = prov.issue_recovery_token(active_u["uid"], active_u["email"])
    tok_susp = prov.issue_recovery_token(suspended_u["uid"], suspended_u["email"])
    tok_closed = prov.issue_recovery_token(closed_u["uid"], closed_u["email"])

    # Local provider: suspended & closed blocked with generic error, sessions revoked, no audit completion
    for bad_tok, bad_uid in ((tok_susp, suspended_u["uid"]), (tok_closed, closed_u["uid"])):
        r_bad = api_client.post(
            "/api/v1/auth/reset-password/",
            {
                "recovery_token": bad_tok,
                "new_password": "AttemptNewPassword1!",
                "confirm_password": "AttemptNewPassword1!",
            },
            format="json",
            REMOTE_ADDR="198.51.100.41",
        )
        assert r_bad.status_code == 401
        assert "suspended" not in r_bad.content.decode().lower()
        assert "closed" not in r_bad.content.decode().lower()
        assert (
            db.fetch_val(
                "SELECT count(*) FROM app.audit_events WHERE action = 'account.password_reset_completed' AND actor_uid = %s",
                (bad_uid,),
            )
            == 0
        )

    r_ok = api_client.post(
        "/api/v1/auth/reset-password/",
        {
            "recovery_token": tok_active,
            "new_password": "ActiveNewPassword1!",
            "confirm_password": "ActiveNewPassword1!",
        },
        format="json",
        REMOTE_ADDR="198.51.100.42",
    )
    assert r_ok.status_code == 200
    assert (
        db.fetch_val(
            "SELECT count(*) FROM app.audit_events WHERE action = 'account.password_reset_completed' AND actor_uid = %s",
            (active_u["uid"],),
        )
        == 1
    )

    # Supabase mode: PUT /auth/v1/user is NEVER called for suspended or closed accounts,
    # and recovery session is revoked on block.
    secret = "test-supabase-jwt-secret-32-bytes-long!"
    settings.AUTH_PROVIDER = "supabase"
    settings.SUPABASE_URL = "https://example.supabase.co"
    settings.SUPABASE_ANON_KEY = "anon-public-key"
    settings.SUPABASE_JWT_SECRET = secret
    settings.SUPABASE_JWT_AUDIENCE = "authenticated"
    auth.reset_provider()

    class _Resp:
        def __init__(self, status_code, body=None):
            self.status_code = status_code
            self._body = body or {}
            self.content = b"{}"
            self.text = "{}"

        def json(self):
            return self._body

    calls = []
    monkeypatch.setattr(auth.requests, "put", lambda url, **kw: (calls.append(("PUT", url)), _Resp(200, {}))[1])
    monkeypatch.setattr(auth.requests, "post", lambda url, **kw: (calls.append(("POST", url)), _Resp(200, {}))[1])

    try:
        now = int(time.time())
        for bad_user, sid in ((suspended_u, "mr1-sup-susp"), (closed_u, "mr1-sup-closed")):
            calls.clear()
            sup_tok = jwt.encode(
                {
                    "sub": str(bad_user["uid"]),
                    "email": bad_user["email"],
                    "aud": "authenticated",
                    "session_id": sid,
                    "iat": now,
                    "exp": now + 900,
                },
                secret,
                algorithm="HS256",
            )
            with pytest.raises(auth.AuthError) as exc_info:
                accounts.complete_password_reset(sup_tok, "BlockedPw99!", "BlockedPw99!", ip="198.51.100.43")
            assert "suspended" not in str(exc_info.value).lower()
            assert "closed" not in str(exc_info.value).lower()
            assert all(c[0] != "PUT" for c in calls)
            assert auth.is_session_revoked(sid) is True
    finally:
        settings.AUTH_PROVIDER = "local"
        auth.reset_provider()


def test_mr2_strict_csrf_trusted_origins_and_django_middleware():
    # Accepted exact HTTPS origin without trailing slash
    prod = _load_prod_settings({"DJANGO_CSRF_TRUSTED_ORIGINS": "https://krishi-vyapar.vercel.app"})
    assert prod.CSRF_TRUSTED_ORIGINS == ["https://krishi-vyapar.vercel.app"]

    # Trailing slash, HTTP, wildcards, and malformed origins rejected
    for bad_origin in (
        "https://krishi-vyapar.vercel.app/",
        "http://krishi-vyapar.vercel.app",
        "https://*.vercel.app",
        "https://krishi-vyapar.vercel.app/sub",
        "https://user:pw@krishi-vyapar.vercel.app",
        "krishi-vyapar.vercel.app",
    ):
        with pytest.raises(ImproperlyConfigured, match="valid https:// origins"):
            _load_prod_settings({"DJANGO_CSRF_TRUSTED_ORIGINS": bad_origin})

    # Verify exact match behavior in Django 5.2 CsrfViewMiddleware
    with override_settings(CSRF_TRUSTED_ORIGINS=prod.CSRF_TRUSTED_ORIGINS):
        mw = CsrfViewMiddleware(lambda _r: None)
        assert "https://krishi-vyapar.vercel.app" in mw.allowed_origins_exact
        assert "https://krishi-vyapar.vercel.app/" not in mw.allowed_origins_exact


def test_lr1_explicit_csrf_enforcement_web_forms_and_recovery(make_user):
    farmer = make_user("lr1_farmer", role=roles.FARMER)
    prov = auth.provider()
    rec_tok = prov.issue_recovery_token(farmer["uid"], farmer["email"])

    csrf_client = Client(enforce_csrf_checks=True)
    https_extra = {"HTTP_HOST": "krishi-vyapar.vercel.app", "wsgi.url_scheme": "https"}

    with override_settings(
        ALLOWED_HOSTS=["krishi-vyapar.vercel.app", "testserver"],
        CSRF_TRUSTED_ORIGINS=["https://krishi-vyapar.vercel.app"],
    ):
        # 1. Password recovery POST with missing CSRF token -> 403
        r_no_csrf = csrf_client.post(
            "/auth/reset-password/",
            data={
                "recovery_token": rec_tok,
                "new_password": "CsrfStrongPassword1!",
                "confirm_password": "CsrfStrongPassword1!",
            },
            content_type="application/json",
            **https_extra,
        )
        assert r_no_csrf.status_code == 403

        # Fetch CSRF cookie cleanly via GET /auth/reset-password/
        r_get = csrf_client.get("/auth/reset-password/", **https_extra)
        assert r_get.status_code == 200
        csrf_tok = csrf_client.cookies["csrftoken"].value

        # 2. Password recovery POST with valid CSRF token + mismatched Origin -> 403
        r_bad_origin = csrf_client.post(
            "/auth/reset-password/",
            data={
                "recovery_token": rec_tok,
                "new_password": "CsrfStrongPassword1!",
                "confirm_password": "CsrfStrongPassword1!",
            },
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_tok,
            HTTP_ORIGIN="https://evil.example",
            **https_extra,
        )
        assert r_bad_origin.status_code == 403

        # 3. Password recovery POST with valid CSRF token + matching Origin -> 200 and updates password
        r_good = csrf_client.post(
            "/auth/reset-password/",
            data={
                "recovery_token": rec_tok,
                "new_password": "CsrfStrongPassword1!",
                "confirm_password": "CsrfStrongPassword1!",
            },
            content_type="application/json",
            HTTP_X_CSRFTOKEN=csrf_tok,
            HTTP_ORIGIN="https://krishi-vyapar.vercel.app",
            **https_extra,
        )
        assert r_good.status_code == 200
        user_logged, _sess = accounts.login(farmer["username"], "CsrfStrongPassword1!", ip="127.0.0.1")
        assert str(user_logged["uid"]) == str(farmer["uid"])

        # 4. Login + account-changing forms (/account/, /auth/logout/) under enforce_csrf_checks=True
        r_login_get = csrf_client.get("/auth/login/", **https_extra)
        csrf_tok = r_login_get.cookies["csrftoken"].value
        r_login = csrf_client.post(
            "/auth/login/",
            {
                "csrfmiddlewaretoken": csrf_tok,
                "identifier": farmer["username"],
                "password": "CsrfStrongPassword1!",
            },
            HTTP_ORIGIN="https://krishi-vyapar.vercel.app",
            **https_extra,
        )
        assert r_login.status_code == 302
        csrf_tok = csrf_client.cookies["csrftoken"].value

        # /account/ missing CSRF -> 403; bad origin -> 403; valid CSRF + origin -> 302 & persisted
        assert (
            csrf_client.post("/account/", {"action": "language", "language": "hi"}, **https_extra).status_code
            == 403
        )
        assert (
            csrf_client.post(
                "/account/",
                {"csrfmiddlewaretoken": csrf_tok, "action": "language", "language": "hi"},
                HTTP_ORIGIN="https://evil.example",
                **https_extra,
            ).status_code
            == 403
        )
        r_lang = csrf_client.post(
            "/account/",
            {"csrfmiddlewaretoken": csrf_tok, "action": "language", "language": "hi"},
            HTTP_ORIGIN="https://krishi-vyapar.vercel.app",
            **https_extra,
        )
        assert r_lang.status_code == 302
        assert db.fetch_val("SELECT preferred_language FROM app.users WHERE uid = %s", (farmer["uid"],)) == "hi"

        # /auth/logout/ missing CSRF -> 403; valid CSRF + origin -> 302
        assert csrf_client.post("/auth/logout/", {}, **https_extra).status_code == 403
        r_logout = csrf_client.post(
            "/auth/logout/",
            {"csrfmiddlewaretoken": csrf_tok},
            HTTP_ORIGIN="https://krishi-vyapar.vercel.app",
            **https_extra,
        )
        assert r_logout.status_code == 302


def test_lr2_supabase_password_policy_422_error_mapping(make_user, api_client, web_client, monkeypatch, settings):
    farmer = make_user("lr2_farmer", role=roles.FARMER)
    secret = "test-supabase-jwt-secret-32-bytes-long!"
    settings.AUTH_PROVIDER = "supabase"
    settings.SUPABASE_URL = "https://example.supabase.co"
    settings.SUPABASE_ANON_KEY = "anon-public-key"
    settings.SUPABASE_JWT_SECRET = secret
    settings.SUPABASE_JWT_AUDIENCE = "authenticated"
    auth.reset_provider()

    class _Resp:
        def __init__(self, status_code, body=None):
            self.status_code = status_code
            self._body = body or {}
            self.content = b"{}"
            self.text = str(self._body)

        def json(self):
            return self._body

    now = int(time.time())
    tok = jwt.encode(
        {
            "sub": str(farmer["uid"]),
            "email": farmer["email"],
            "aud": "authenticated",
            "session_id": "lr2-sess-1",
            "iat": now,
            "exp": now + 900,
        },
        secret,
        algorithm="HS256",
    )

    try:
        # 1. HTTP 422 weak_password -> HTTP 400 ValidationFailed with sanitized message
        monkeypatch.setattr(
            auth.requests,
            "put",
            lambda *a, **kw: _Resp(422, {"error_code": "weak_password", "msg": "Secret internal Supabase rule detail"}),
        )
        r_weak_api = api_client.post(
            "/api/v1/auth/reset-password/",
            {"recovery_token": tok, "new_password": "aaaaaaaaaa1", "confirm_password": "aaaaaaaaaa1"},
            format="json",
            REMOTE_ADDR="198.51.100.51",
        )
        assert r_weak_api.status_code == 400
        assert "Secret internal Supabase rule detail" not in r_weak_api.content.decode()
        assert "new_password" in r_weak_api.json()["error"]["fields"]

        r_weak_web = web_client.post(
            "/auth/reset-password/",
            data={"recovery_token": tok, "new_password": "aaaaaaaaaa1", "confirm_password": "aaaaaaaaaa1"},
            content_type="application/json",
            REMOTE_ADDR="198.51.100.52",
        )
        assert r_weak_web.status_code == 400
        assert "Secret internal Supabase rule detail" not in r_weak_web.content.decode()

        # 2. HTTP 422 same_password -> HTTP 400 controlled error
        monkeypatch.setattr(
            auth.requests,
            "put",
            lambda *a, **kw: _Resp(422, {"error_code": "same_password", "msg": "New password should be different"}),
        )
        r_same = api_client.post(
            "/api/v1/auth/reset-password/",
            {"recovery_token": tok, "new_password": "ValidPassword99!", "confirm_password": "ValidPassword99!"},
            format="json",
            REMOTE_ADDR="198.51.100.53",
        )
        assert r_same.status_code == 400

        # 3. Valid password -> 200 and revokes recovery session
        monkeypatch.setattr(auth.requests, "put", lambda *a, **kw: _Resp(200, {"id": str(farmer["uid"])}))
        monkeypatch.setattr(auth.requests, "post", lambda *a, **kw: _Resp(200, {}))
        r_ok = api_client.post(
            "/api/v1/auth/reset-password/",
            {"recovery_token": tok, "new_password": "StrongerNewPassword99!", "confirm_password": "StrongerNewPassword99!"},
            format="json",
            REMOTE_ADDR="198.51.100.54",
        )
        assert r_ok.status_code == 200
        assert auth.is_session_revoked("lr2-sess-1") is True

        # 4. Unexpected upstream 500 -> 503 AuthUnavailable
        tok2 = jwt.encode(
            {
                "sub": str(farmer["uid"]),
                "email": farmer["email"],
                "aud": "authenticated",
                "session_id": "lr2-sess-2",
                "iat": now,
                "exp": now + 900,
            },
            secret,
            algorithm="HS256",
        )
        monkeypatch.setattr(auth.requests, "put", lambda *a, **kw: _Resp(502, {"msg": "Bad gateway"}))
        r_503 = api_client.post(
            "/api/v1/auth/reset-password/",
            {"recovery_token": tok2, "new_password": "StrongerNewPassword99!", "confirm_password": "StrongerNewPassword99!"},
            format="json",
            REMOTE_ADDR="198.51.100.55",
        )
        assert r_503.status_code == 503
    finally:
        settings.AUTH_PROVIDER = "local"
        auth.reset_provider()


def test_lr3_html_form_invalid_uuid_controlled_errors_and_no_sql(make_user, web_client, api_client, auth_token, monkeypatch):
    farmer = make_user("lr3_farmer", role=roles.FARMER)
    fpo = make_user("lr3_fpo", role=roles.FPO)
    buyer = make_user("lr3_buyer", role=roles.BUYER, verified=True)
    admin = make_user("lr3_admin", role=roles.ADMIN)

    profiles.save_buyer_profile(
        buyer,
        {
            "buyer_type": "wholesaler",
            "organisation_name": "LR3 Buyer",
            "business_address": "Yard",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "Dev",
        },
    )
    lst = listings.create(
        farmer,
        {
            "crop_id": "wheat",
            "quantity": "10",
            "unit_id": "quintal",
            "village": "V",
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
            "quantity": "5",
            "rate_rupees": "2300",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "payment_method": "cash",
            "payment_due_days": 1,
            "expires_in_hours": 24,
        },
    )
    order = orders.accept_offer(farmer, off["id"])

    seen_params = []
    orig_run = db._run

    def _spy_run(sql, params=None):
        seen_params.append(params)
        return orig_run(sql, params)

    monkeypatch.setattr(db, "_run", _spy_run)
    bad_uuid = "not-a-valid-uuid"

    # Farmer HTML forms with invalid UUIDs never send bad_uuid to SQL and show controlled error
    web_client.post("/auth/login/", {"identifier": farmer["username"], "password": "StrongPassword123"})
    for path, post_data in (
        (f"/orders/{order['id']}/", {"action": "ack_weighment", "weighment_id": bad_uuid}),
        ("/farmer/profile/", {"action": "delete_farm", "farm_id": bad_uuid}),
        ("/farmer/profile/", {"action": "respond_auth", "auth_id": bad_uuid, "decision": "approve"}),
        ("/notifications/read/", {"notification_id": bad_uuid}),
    ):
        resp = web_client.post(path, post_data, follow=True)
        assert resp.status_code == 200
        assert b"Invalid identifier." in resp.content

    # FPO HTML forms with invalid UUIDs
    web_client.post("/auth/logout/")
    web_client.post("/auth/login/", {"identifier": fpo["username"], "password": "StrongPassword123"})
    for path, post_data in (
        ("/fpo/dashboard/", {"action": "request_auth", "group_id": bad_uuid, "farmer_username": farmer["username"], "scope": "respond_offers"}),
        (
            "/farmer/listings/new/",
            {
                "step": "publish",
                "farmer_uid": bad_uuid,
                "crop_id": "wheat",
                "quantity": "5",
                "unit_id": "quintal",
                "village": "V",
                "district": "Ludhiana",
                "state": "Punjab",
                "available_from": (date.today() + timedelta(days=1)).isoformat(),
                "pickup_terms": "buyer_picks_up",
            },
        ),
    ):
        resp = web_client.post(path, post_data, follow=True)
        assert resp.status_code == 200
        assert b"Invalid identifier." in resp.content

    # Admin staff HTML forms with invalid UUIDs
    web_client.post("/auth/logout/")
    web_client.post("/auth/login/", {"identifier": admin["username"], "password": "StrongPassword123"})
    for path, post_data in (
        ("/staff/consents/", {"action": "data_request", "request_id": bad_uuid, "decision": "completed"}),
        ("/staff/prices/", {"action": "import_csv", "source_id": bad_uuid, "csv_text": "crop_id,market_id\n"}),
    ):
        resp = web_client.post(path, post_data, follow=True)
        assert resp.status_code == 200
        assert b"Invalid identifier." in resp.content

    # Confirm bad_uuid NEVER reached any PostgreSQL query parameter
    for p in seen_params:
        assert bad_uuid not in repr(p)

    # Confirm API HTTP 400 behavior preserved
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {auth_token(buyer['username'])}")
    assert api_client.post("/api/v1/offers/", {"listing_id": bad_uuid}, format="json").status_code == 400
