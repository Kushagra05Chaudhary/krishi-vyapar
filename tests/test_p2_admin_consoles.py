import psycopg
import pytest

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.audit import services as audit
from apps.profiles import services as profiles
from services import db


def test_p2_4_profile_directory_and_controlled_corrections(make_user, web_client):
    farmer = make_user("p24_farmer", role=roles.FARMER, verified=False)
    profiles.save_farmer_profile(
        farmer,
        {
            "full_name": "Gurpreet Kaur",
            "village": "Samrala",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_phone": "+919800011122",
            "crops_grown": "Wheat",
        },
    )
    price_mgr = make_user("p24_price", role=roles.PRICE_MANAGER)
    verifier = make_user("p24_verifier", role=roles.VERIFIER)
    support = make_user("p24_support", role=roles.SUPPORT)

    # price_manager has neither profiles.view nor profiles.correct
    web_client.post("/auth/login/", {"identifier": price_mgr["username"], "password": "StrongPassword123"})
    assert web_client.get("/staff/profiles/").status_code == 403
    assert web_client.get(f"/staff/profiles/{farmer['uid']}/").status_code == 403
    web_client.post("/auth/logout/")

    # verifier can view directory & detail (masked email) but CANNOT submit corrections (403)
    web_client.post("/auth/login/", {"identifier": verifier["username"], "password": "StrongPassword123"})
    r_dir = web_client.get("/staff/profiles/?role=farmer&q=Samrala")
    assert r_dir.status_code == 200
    assert b"p24_farmer" in r_dir.content
    assert b"P24 Farmer" in r_dir.content
    assert b"p***@example.test" in r_dir.content
    assert b"p24_farmer@example.test" not in r_dir.content
    r_detail = web_client.get(f"/staff/profiles/{farmer['uid']}/")
    assert r_detail.status_code == 200
    assert b"Gurpreet Kaur" in r_detail.content
    assert (
        web_client.post(
            f"/staff/profiles/{farmer['uid']}/",
            {
                "full_name": "Tampered",
                "village": "Samrala",
                "district": "Ludhiana",
                "state": "Punjab",
                "reason": "Should fail",
            },
        ).status_code
        == 403
    )
    web_client.post("/auth/logout/")

    # support_agent has profiles.correct -> applies correction, verification_status stays pending, before/after audited
    web_client.post("/auth/login/", {"identifier": support["username"], "password": "StrongPassword123"})
    r_corr = web_client.post(
        f"/staff/profiles/{farmer['uid']}/",
        {
            "full_name": "Gurpreet Kaur Gill",
            "village": "Khanna",
            "block": "Khanna",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_phone": "+919800011122",
            "crops_grown": "Wheat, Paddy",
            "reason": "Farmer requested spelling and village update",
            "verification_status": "approved",  # must be ignored!
        },
    )
    assert r_corr.status_code == 302
    assert profiles.farmer_profile(farmer["uid"])["village"] == "Khanna"
    assert db.fetch_val("SELECT verification_status FROM app.users WHERE uid = %s", (farmer["uid"],)) == "pending"

    ev = db.fetch_one(
        "SELECT actor_uid, details FROM app.audit_events WHERE action = 'profile.staff_correct' AND entity_id = %s",
        (str(farmer["uid"]),),
    )
    assert ev is not None and ev["actor_uid"] == support["uid"]
    assert ev["details"]["before"]["village"] == "Samrala"
    assert ev["details"]["after"]["village"] == "Khanna"


def test_p2_5_consent_and_data_request_console(make_user, web_client):
    farmer = make_user("p25_farmer", role=roles.FARMER)
    rid = accounts.create_data_request(farmer, "correction", "Correct village name to Khanna")
    rid_rej = accounts.create_data_request(farmer, "closure", "Duplicate accidental click")

    verifier = make_user("p25_ver", role=roles.VERIFIER)
    dispute_off = make_user("p25_disp", role=roles.DISPUTE_OFFICER)
    support = make_user("p25_sup", role=roles.SUPPORT)

    # verification_staff gets 403
    web_client.post("/auth/login/", {"identifier": verifier["username"], "password": "StrongPassword123"})
    assert web_client.get("/staff/consents/").status_code == 403
    web_client.post("/auth/logout/")

    # dispute_officer has consents.view (200) but NOT data_requests.manage (POST -> 403)
    web_client.post("/auth/login/", {"identifier": dispute_off["username"], "password": "StrongPassword123"})
    r_view = web_client.get("/staff/consents/?consent_type=terms")
    assert r_view.status_code == 200
    assert b"p25_farmer" in r_view.content
    assert b"Correct village name to Khanna" in r_view.content
    assert (
        web_client.post(
            "/staff/consents/",
            {"action": "data_request", "request_id": str(rid), "decision": "completed", "note": "No perm"},
        ).status_code
        == 403
    )
    web_client.post("/auth/logout/")

    # support_agent processes data requests; rejection requires a brief reason
    web_client.post("/auth/login/", {"identifier": support["username"], "password": "StrongPassword123"})
    r_missing_note = web_client.post(
        "/staff/consents/",
        {"action": "data_request", "request_id": str(rid_rej), "decision": "rejected", "note": ""},
    )
    assert r_missing_note.status_code == 200  # re-renders with error message; still open
    assert db.fetch_val("SELECT status FROM app.data_requests WHERE id = %s", (rid_rej,)) == "open"

    assert (
        web_client.post(
            "/staff/consents/",
            {
                "action": "data_request",
                "request_id": str(rid_rej),
                "decision": "rejected",
                "note": "Duplicate request per farmer ticket",
            },
        ).status_code
        == 302
    )
    assert db.fetch_val("SELECT status FROM app.data_requests WHERE id = %s", (rid_rej,)) == "rejected"
    assert db.fetch_val("SELECT handled_by FROM app.data_requests WHERE id = %s", (rid_rej,)) == support["uid"]

    assert (
        web_client.post(
            "/staff/consents/",
            {"action": "data_request", "request_id": str(rid), "decision": "completed", "note": "Updated"},
        ).status_code
        == 302
    )
    assert db.fetch_val("SELECT status FROM app.data_requests WHERE id = %s", (rid,)) == "completed"


def test_p2_6_audit_explorer_filters_immutability_and_secret_scrubbing(make_user, web_client):
    admin = make_user("p26_admin", role=roles.ADMIN)
    support = make_user("p26_sup", role=roles.SUPPORT)
    farmer = make_user("p26_farmer", role=roles.FARMER)

    audit.record(
        admin["uid"],
        "custom.audit_test",
        "system_check",
        "ent-99",
        {"note": "alpha-marker", "secret": "should-never-appear", "token": "tok"},
    )

    # Support agent cannot view /staff/audit/
    web_client.post("/auth/login/", {"identifier": support["username"], "password": "StrongPassword123"})
    assert web_client.get("/staff/audit/").status_code == 403
    web_client.post("/auth/logout/")

    # Admin filters audit log; sensitive keys stripped; POST rejected (immutable)
    web_client.post("/auth/login/", {"identifier": admin["username"], "password": "StrongPassword123"})
    r_audit = web_client.get(
        f"/staff/audit/?actor={admin['username']}&action=custom.audit_test&entity_type=system_check&entity_id=ent-99&q=alpha-marker"
    )
    assert r_audit.status_code == 200
    assert b"custom.audit_test" in r_audit.content
    assert b"alpha-marker" in r_audit.content
    assert b"should-never-appear" not in r_audit.content
    assert web_client.post("/staff/audit/", {"action": "delete"}).status_code == 403

    # Database trigger enforces append-only audit_events
    ev_id = db.fetch_val("SELECT id FROM app.audit_events WHERE action = 'custom.audit_test' ORDER BY id DESC LIMIT 1")
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("UPDATE app.audit_events SET action = 'tampered' WHERE id = %s", (ev_id,))
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute("DELETE FROM app.audit_events WHERE id = %s", (ev_id,))
    assert farmer["username"] == "p26_farmer"


def test_p2_7_system_health_dashboard_read_only_and_permissions(make_user, web_client, settings):
    admin = make_user("p27_admin", role=roles.ADMIN)
    support = make_user("p27_sup", role=roles.SUPPORT)

    # Support agent denied
    web_client.post("/auth/login/", {"identifier": support["username"], "password": "StrongPassword123"})
    assert web_client.get("/staff/system/").status_code == 403
    web_client.post("/auth/logout/")

    # Admin sees verified schema/migration/RLS/grant status without secret or DSN exposure
    web_client.post("/auth/login/", {"identifier": admin["username"], "password": "StrongPassword123"})
    r_sys = web_client.get("/staff/system/")
    assert r_sys.status_code == 200
    health = r_sys.context["health"]
    assert health["db_ok"] is True
    assert health["missing_tables"] == []
    assert health["rls_disabled_tables"] == []
    assert health["unexpected_client_grants"] == []
    assert health["pending_migrations"] == []
    assert b"0001_init.sql" in r_sys.content
    assert b"0002_revoked_sessions.sql" in r_sys.content
    assert b"Failures Detected:" not in r_sys.content
    assert settings.APP_DATABASE_URL.encode() not in r_sys.content
    assert web_client.post("/staff/system/", {"sql": "SELECT 1"}).status_code == 403
