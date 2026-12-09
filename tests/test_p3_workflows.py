import sys
import types
from datetime import date, timedelta

import pytest
import requests

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.listings import services as listings
from apps.notifications import services as notifications
from apps.offers import services as offers
from apps.orders import services as orders
from apps.profiles import services as profiles
from services import auth, db, webpush_safe
from services.errors import Forbidden, ValidationFailed


def test_p3_1_fpo_offer_detail_and_counter_cross_group_isolation(make_user, api_client, auth_token):
    farmer1 = make_user("p31_f1", role=roles.FARMER)
    farmer2 = make_user("p31_f2", role=roles.FARMER)
    buyer = make_user("p31_buyer", role=roles.BUYER, verified=True)
    fpo1 = make_user("p31_fpo1", role=roles.FPO)
    fpo2 = make_user("p31_fpo2", role=roles.FPO)

    profiles.save_buyer_profile(
        buyer,
        {
            "buyer_type": "wholesaler",
            "organisation_name": "P3 Buyer",
            "business_address": "Yard",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "Dev",
        },
    )
    lst2 = listings.create(
        farmer2,
        {
            "crop_id": "wheat",
            "quantity": "20",
            "unit_id": "quintal",
            "village": "Jagraon",
            "district": "Ludhiana",
            "state": "Punjab",
            "available_from": date.today() + timedelta(days=1),
            "pickup_terms": "buyer_picks_up",
        },
        publish=True,
    )
    off2 = offers.create_offer(
        buyer,
        lst2["id"],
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

    g1 = profiles.create_group(fpo1, "P31 G1", "Ludhiana", "Punjab")
    g2 = profiles.create_group(fpo2, "P31 G2", "Ludhiana", "Punjab")
    profiles.request_authorisation(fpo1, g1, farmer1["username"], "respond_offers")
    profiles.request_authorisation(fpo2, g2, farmer2["username"], "respond_offers")
    profiles.farmer_respond_authorisation(farmer1, profiles.authorisations_for_farmer(farmer1["uid"])[0]["id"], True)
    profiles.farmer_respond_authorisation(farmer2, profiles.authorisations_for_farmer(farmer2["uid"])[0]["id"], True)

    tok1 = auth_token(fpo1["username"])
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok1}")
    assert api_client.get(f"/api/v1/offers/{off2['id']}/").status_code == 403
    assert api_client.post(f"/api/v1/offers/{off2['id']}/reject/", {"reason": "no"}, format="json").status_code == 403

    tok2 = auth_token(fpo2["username"])
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok2}")
    assert api_client.get(f"/api/v1/offers/{off2['id']}/").status_code == 200


def test_p3_2_transporter_onboarding_completeness_and_ownership(make_user, web_client, api_client, auth_token):
    t1 = make_user("p32_driver1", role=roles.TRANSPORTER, verified=False)
    t2 = make_user("p32_driver2", role=roles.TRANSPORTER, verified=True)
    farmer = make_user("p32_farmer", role=roles.FARMER)
    buyer = make_user("p32_buyer", role=roles.BUYER, verified=True)

    profiles.save_buyer_profile(
        buyer,
        {
            "buyer_type": "trader",
            "organisation_name": "P32 Buyer",
            "business_address": "Market",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "Raju",
        },
    )

    # Dashboard shows pending verification accurately & incomplete profile prompt before profile exists
    web_client.post("/auth/login/", {"identifier": t1["username"], "password": "StrongPassword123"})
    r_dash0 = web_client.get("/transporter/dashboard/")
    assert r_dash0.status_code == 200
    assert r_dash0.context["completeness"]["complete"] is False
    assert b"Complete Your Transporter Profile" in r_dash0.content
    assert b"Pending" in r_dash0.content

    # Saving profile via API checks completeness and opens pending verification case
    tok1 = auth_token(t1["username"])
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok1}")
    r_put = api_client.put(
        "/api/v1/profiles/transporter/",
        {
            "full_name": "P32 Driver One",
            "vehicle_type": "Pickup",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_phone": "+919876500001",
        },
        format="json",
    )
    assert r_put.status_code == 200
    assert r_put.json()["completeness"]["complete"] is True
    assert r_put.json()["verification_status"] == "pending"
    assert len(profiles.verification_history(t1["uid"])) == 1

    # Assign job to t2 -> t1 must NOT see or update t2's job (403)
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
            "quantity": "10",
            "rate_rupees": "2300",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "payment_method": "cash",
            "payment_due_days": 1,
            "expires_in_hours": 24,
        },
    )
    order = orders.accept_offer(farmer, off["id"])
    jid = orders.assign_transport(
        buyer,
        order["id"],
        {"pickup_location": "Farm", "destination": "Mandi", "transporter_username": t2["username"]},
    )

    assert api_client.get("/api/v1/transporter/jobs/").json()["results"] == []
    assert api_client.post(f"/api/v1/transporter/jobs/{jid}/status/", {"status": "picked_up"}, format="json").status_code == 403

    tok2 = auth_token(t2["username"])
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok2}")
    assert len(api_client.get("/api/v1/transporter/jobs/").json()["results"]) == 1
    assert api_client.post(f"/api/v1/transporter/jobs/{jid}/status/", {"status": "picked_up"}, format="json").status_code == 200
    assert db.fetch_val("SELECT status FROM app.transport_jobs WHERE id = %s", (jid,)) == "picked_up"


def test_p3_3_account_recovery_non_revealing_rate_limited_and_unavailable_guard(make_user, web_client, api_client, monkeypatch, settings):
    farmer = make_user("p33_farmer", role=roles.FARMER)
    support = make_user("p33_support", role=roles.SUPPORT)

    # 1. Public API recovery is non-revealing (identical 200 response for existing & unknown account)
    r_real = api_client.post("/api/v1/auth/recover/", {"identifier": farmer["username"]}, format="json")
    r_fake = api_client.post("/api/v1/auth/recover/", {"identifier": "no_such_account_xyz"}, format="json")
    assert r_real.status_code == 200 and r_fake.status_code == 200
    assert r_real.json() == r_fake.json()
    ev = db.fetch_one(
        "SELECT action FROM app.audit_events WHERE action = 'account.recovery_email_requested' AND actor_uid = %s",
        (farmer["uid"],),
    )
    assert ev is not None

    # Rate limit triggers after LOGIN_MAX_FAILURES from the same IP
    for i in range(settings.LOGIN_MAX_FAILURES):
        api_client.post("/api/v1/auth/recover/", {"identifier": f"spray_{i}"}, format="json", REMOTE_ADDR="198.51.100.77")
    r_limited = api_client.post("/api/v1/auth/recover/", {"identifier": farmer["username"]}, format="json", REMOTE_ADDR="198.51.100.77")
    assert r_limited.status_code == 401

    # 2. Staff recovery email (preferred) works without touching password & records audit event
    web_client.post("/auth/login/", {"identifier": support["username"], "password": "StrongPassword123"})
    r_mail = web_client.post(
        "/staff/users/",
        {"action": "recover_email", "username": farmer["username"], "identity_check_note": "Confirmed phone + village in person"},
    )
    assert r_mail.status_code == 302
    assert db.fetch_val("SELECT count(*) FROM app.audit_events WHERE action = 'account.recovery_email_sent'") == 1

    web_client.post("/auth/logout/")

    # 3. Missing SUPABASE_SERVICE_ROLE_KEY renders safe unavailable notice (no secrets exposed)
    import time

    import jwt

    settings.AUTH_PROVIDER = "supabase"
    settings.SUPABASE_URL = "https://example.supabase.co"
    settings.SUPABASE_ANON_KEY = "anon-key"
    settings.SUPABASE_JWT_SECRET = "test-supabase-jwt-secret-32-bytes-long!"
    settings.SUPABASE_JWT_AUDIENCE = "authenticated"
    settings.SUPABASE_SERVICE_ROLE_KEY = ""
    auth.reset_provider()
    try:
        now = int(time.time())
        sup_tok = jwt.encode(
            {
                "sub": str(support["uid"]),
                "email": support["email"],
                "aud": "authenticated",
                "role": "authenticated",
                "session_id": "p33-sess-1",
                "iat": now,
                "exp": now + 3600,
            },
            settings.SUPABASE_JWT_SECRET,
            algorithm="HS256",
        )
        sess = web_client.session
        sess["access_token"] = sup_tok
        sess["refresh_token"] = "r-tok"
        sess["expires_at"] = now + 3600
        sess.save()
        web_client.cookies[settings.SESSION_COOKIE_NAME] = sess.session_key

        r_users = web_client.get("/staff/users/")
        assert r_users.status_code == 200
        assert b"SUPABASE_SERVICE_ROLE_KEY is not configured" in r_users.content
        with pytest.raises(auth.AuthUnavailable):
            auth.provider().admin_set_password(farmer["uid"], "AnotherStrongPw123")

        # Network outage during Admin API call maps to AuthUnavailable (no key leak)
        settings.SUPABASE_SERVICE_ROLE_KEY = "super-secret-role-key"
        auth.reset_provider()
        monkeypatch.setattr(
            auth.requests,
            "put",
            lambda *a, **kw: (_ for _ in ()).throw(requests.Timeout("admin api timeout")),
        )
        with pytest.raises(auth.AuthUnavailable) as exc_info:
            auth.provider().admin_set_password(farmer["uid"], "AnotherStrongPw123")
        assert "super-secret-role-key" not in str(exc_info.value)
    finally:
        settings.AUTH_PROVIDER = "local"
        auth.reset_provider()


def test_p3_4_webpush_ssrf_ownership_and_suspension_revocation(make_user, monkeypatch):
    farmer1 = make_user("p34_farmer1", role=roles.FARMER)
    farmer2 = make_user("p34_farmer2", role=roles.FARMER)
    admin = make_user("p34_admin", role=roles.ADMIN)

    # 1. Malicious schemes, local/private IPs, metadata endpoints, embedded creds, bad ports rejected
    bad_endpoints = [
        "http://fcm.googleapis.com/fcm/send/1",
        "file:///etc/passwd",
        "https://127.0.0.1/push",
        "https://localhost/push",
        "https://169.254.169.254/latest/meta-data/",
        "https://[::1]/push",
        "https://user:pass@fcm.googleapis.com/fcm/send/1",
        "https://fcm.googleapis.com:8443/fcm/send/1",
        "https://internal.local/push",
    ]
    for url in bad_endpoints:
        with pytest.raises(ValidationFailed):
            notifications.register_subscription(farmer1["uid"], url, "p256dh-valid-key", "auth-valid-key")

    # DNS resolving to private/link-local/IPv4-mapped loopback IP is blocked
    for internal_ip in ("10.0.0.5", "192.168.1.10", "169.254.169.254", "::ffff:127.0.0.1"):
        monkeypatch.setattr(webpush_safe, "resolve_host_ips", lambda _h, ip=internal_ip: [ip])
        with pytest.raises(ValidationFailed):
            notifications.register_subscription(
                farmer1["uid"], "https://evil-rebind.example/sub", "p256dh-valid-key", "auth-valid-key"
            )

    # 2. Public hostname resolving to global IP succeeds & ownership prevents hijacking by another user
    monkeypatch.setattr(webpush_safe, "resolve_host_ips", lambda _h: ["93.184.216.34"])
    notifications.register_subscription(
        farmer1["uid"], "https://fcm.googleapis.com/fcm/send/sub-a", "p256dh-valid-key", "auth-valid-key"
    )
    with pytest.raises(Forbidden):
        notifications.register_subscription(
            farmer2["uid"], "https://fcm.googleapis.com/fcm/send/sub-a", "p256dh-valid-key", "auth-valid-key"
        )

    # 3. DNS rebinding at send time blocks delivery and auto-revokes subscription without raising
    fake_pywebpush = types.SimpleNamespace(
        WebPushException=type("WebPushException", (Exception,), {}),
        webpush=lambda *a, **kw: (_ for _ in ()).throw(AssertionError("webpush must not be called on rebind")),
    )
    monkeypatch.setitem(sys.modules, "pywebpush", fake_pywebpush)
    monkeypatch.setattr(notifications, "push_enabled", lambda: True)
    monkeypatch.setattr(webpush_safe, "resolve_host_ips", lambda _h: ["127.0.0.1"])
    nid = notifications.notify(farmer1["uid"], "order.created", {"ref": "FTM-REBIND"}, "/orders/")
    assert nid is not None
    sub_row = db.fetch_one(
        "SELECT revoked_at, last_error FROM app.push_subscriptions WHERE endpoint = %s",
        ("https://fcm.googleapis.com/fcm/send/sub-a",),
    )
    assert sub_row["revoked_at"] is not None
    assert sub_row["last_error"] == "blocked_endpoint"

    # 4. Account suspension and closure revoke active push subscriptions atomically
    monkeypatch.setattr(webpush_safe, "resolve_host_ips", lambda _h: ["93.184.216.34"])
    notifications.register_subscription(
        farmer2["uid"], "https://fcm.googleapis.com/fcm/send/sub-b", "p256dh-valid-key", "auth-valid-key"
    )
    accounts.set_account_status(admin, farmer2["uid"], "suspended", "Policy check")
    sub_b = db.fetch_one(
        "SELECT revoked_at, last_error FROM app.push_subscriptions WHERE uid = %s", (farmer2["uid"],)
    )
    assert sub_b["revoked_at"] is not None
    assert sub_b["last_error"] == "account_suspended"

    # Closure data request also revokes active subscription
    notifications.register_subscription(
        farmer1["uid"], "https://fcm.googleapis.com/fcm/send/sub-c", "p256dh-valid-key", "auth-valid-key"
    )
    rid = accounts.create_data_request(farmer1, "closure", "Close my account please")
    accounts.handle_data_request(admin, rid, "completed", "Closed per request")
    sub_c = db.fetch_one(
        "SELECT revoked_at, last_error FROM app.push_subscriptions WHERE endpoint = %s",
        ("https://fcm.googleapis.com/fcm/send/sub-c",),
    )
    assert sub_c["revoked_at"] is not None
    assert sub_c["last_error"] == "account_closed"
