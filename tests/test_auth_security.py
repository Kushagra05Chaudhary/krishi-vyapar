from datetime import date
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
