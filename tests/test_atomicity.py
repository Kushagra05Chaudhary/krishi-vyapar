import threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date

import pytest

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.audit import services as audit
from apps.listings import services as listings
from apps.offers import services as offers
from apps.orders import services as orders
from apps.profiles import services as profiles
from apps.support import services as support
from services import db
from services.errors import Conflict, Forbidden


def test_registration_success_and_duplicate_conflict_409(api_client):
    r_ok = api_client.post(
        "/api/v1/auth/register/",
        {
            "email": "atom_user@example.test",
            "username": "atom_user",
            "password": "StrongPassword123",
            "display_name": "Atom User",
            "role": roles.FARMER,
            "consent_terms": True,
            "consent_privacy": True,
        },
        format="json",
    )
    assert r_ok.status_code == 201
    uid = r_ok.json()["uid"]
    assert db.fetch_val("SELECT count(*) FROM app.consents WHERE uid = %s", (uid,)) == 2
    assert db.fetch_one("SELECT 1 FROM app.audit_events WHERE entity_id = %s AND action = 'account.register'", (uid,))

    # Duplicate email returns 409 without leaking SQL/database details
    r_dup_email = api_client.post(
        "/api/v1/auth/register/",
        {
            "email": "atom_user@example.test",
            "username": "atom_other",
            "password": "StrongPassword123",
            "display_name": "Atom Other",
            "role": roles.FARMER,
            "consent_terms": True,
            "consent_privacy": True,
        },
        format="json",
    )
    assert r_dup_email.status_code == 409
    assert r_dup_email.json()["error"]["code"] == "conflict"
    assert "duplicate key" not in r_dup_email.json()["error"]["message"].lower()

    # Duplicate username returns 409
    r_dup_uname = api_client.post(
        "/api/v1/auth/register/",
        {
            "email": "atom_other@example.test",
            "username": "atom_user",
            "password": "StrongPassword123",
            "display_name": "Atom Other",
            "role": roles.BUYER,
            "consent_terms": True,
            "consent_privacy": True,
        },
        format="json",
    )
    assert r_dup_uname.status_code == 409
    assert r_dup_uname.json()["error"]["code"] == "conflict"


def test_concurrent_duplicate_registration_race_returns_409():
    # 1. Concurrent race on the same username (different emails)
    barrier_u = threading.Barrier(4)

    def _race_username(idx):
        try:
            barrier_u.wait(timeout=10)
            accounts.register(
                email=f"race_u_{idx}@example.test",
                username="race_same_user",
                password="StrongPassword123",
                display_name=f"Race {idx}",
                role=roles.FARMER,
                language="en",
                consent_terms=True,
                consent_privacy=True,
            )
            return "ok"
        except Conflict:
            return "conflict"
        finally:
            db.close_conn()

    with ThreadPoolExecutor(max_workers=4) as pool:
        res_u = list(pool.map(_race_username, range(4)))
    assert res_u.count("ok") == 1
    assert res_u.count("conflict") == 3
    assert db.fetch_val("SELECT count(*) FROM app.users WHERE username = 'race_same_user'") == 1

    # 2. Concurrent race on the same email (different usernames)
    barrier_e = threading.Barrier(4)

    def _race_email(idx):
        try:
            barrier_e.wait(timeout=10)
            accounts.register(
                email="race_same@example.test",
                username=f"race_e_{idx}",
                password="StrongPassword123",
                display_name=f"Race {idx}",
                role=roles.BUYER,
                language="en",
                consent_terms=True,
                consent_privacy=True,
            )
            return "ok"
        except Conflict:
            return "conflict"
        finally:
            db.close_conn()

    with ThreadPoolExecutor(max_workers=4) as pool:
        res_e = list(pool.map(_race_email, range(4)))
    assert res_e.count("ok") == 1
    assert res_e.count("conflict") == 3
    assert db.fetch_val("SELECT count(*) FROM app.users WHERE email = 'race_same@example.test'") == 1


def test_profile_and_fpo_writes_rollback_on_later_failure(make_user, monkeypatch):
    farmer = make_user("atom_farmer", role=roles.FARMER)
    buyer = make_user("atom_buyer", role=roles.BUYER, verified=False)
    driver = make_user("atom_driver", role=roles.TRANSPORTER)
    fpo = make_user("atom_fpo", role=roles.FPO)

    gid = profiles.create_group(fpo, "Group A", "Ludhiana", "Punjab")
    profiles.request_authorisation(fpo, gid, "atom_farmer", "manage_listings")
    auth_row = profiles.authorisations_for_farmer(farmer["uid"])[0]

    # Buyer profile rolls back if verification case creation fails
    monkeypatch.setattr(
        profiles,
        "open_verification_case",
        lambda _uid: (_ for _ in ()).throw(RuntimeError("case insert failed")),
    )
    with pytest.raises(RuntimeError, match="case insert failed"):
        profiles.save_buyer_profile(
            buyer,
            {
                "buyer_type": "wholesaler",
                "organisation_name": "Rollback Corp",
                "business_address": "Yard 1",
                "district": "Ludhiana",
                "state": "Punjab",
                "contact_person": "R",
            },
        )
    assert profiles.buyer_profile(buyer["uid"]) is None

    # Farmer, transporter, and FPO consent roll back if audit.record fails
    monkeypatch.setattr(audit, "record", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("audit failed")))
    with pytest.raises(RuntimeError, match="audit failed"):
        profiles.save_farmer_profile(
            farmer,
            {"full_name": "F", "village": "V", "district": "Ludhiana", "state": "Punjab"},
        )
    assert profiles.farmer_profile(farmer["uid"]) is None

    with pytest.raises(RuntimeError, match="audit failed"):
        profiles.save_transporter_profile(
            driver,
            {"full_name": "D", "district": "Ludhiana", "state": "Punjab"},
        )
    assert profiles.transporter_profile(driver["uid"]) is None

    with pytest.raises(RuntimeError, match="audit failed"):
        profiles.farmer_respond_authorisation(farmer, auth_row["id"], True)
    refreshed = profiles.authorisations_for_farmer(farmer["uid"])[0]
    assert refreshed["status"] == "pending"
    assert (
        db.fetch_val(
            "SELECT count(*) FROM app.consents WHERE uid = %s AND consent_type LIKE 'fpo_authorisation:%%'",
            (farmer["uid"],),
        )
        == 0
    )


def test_role_status_support_dispute_and_weighment_atomicity(make_user, monkeypatch):
    farmer = make_user("atom_f2", role=roles.FARMER)
    buyer = make_user("atom_b2", role=roles.BUYER, verified=True)
    support_user = make_user("atom_sup", role=roles.SUPPORT)
    admin = make_user("atom_adm", role=roles.ADMIN)

    profiles.save_buyer_profile(
        buyer,
        {
            "buyer_type": "trader",
            "organisation_name": "Atom Trade",
            "business_address": "Mandi",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "B",
        },
    )
    lst = listings.create(
        farmer,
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
        buyer,
        lst["id"],
        {
            "quantity": "5",
            "rate_rupees": "2300",
            "rate_unit_id": "quintal",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "payment_method": "upi",
            "payment_due_days": 1,
            "expires_in_hours": 24,
        },
    )
    order = orders.accept_offer(farmer, off["id"])
    wid = orders.record_weighment(farmer, order["id"], {"measured_quantity": "5"})

    # Normal support ticket + reply + dispute creation succeed
    ticket = support.create_ticket(farmer, "order", "Need help", "Question about weighment")
    dispute = support.open_dispute(buyer, order["id"], "weight", "Weight differs on arrival")

    # Enforce existing role checks
    with pytest.raises(Forbidden):
        accounts.change_role(support_user, farmer["uid"], roles.ADMIN)
    with pytest.raises(Forbidden):
        accounts.set_account_status(support_user, farmer["uid"], "suspended", "Not allowed")

    # Inject audit failure and verify all multi-step DB writes roll back cleanly
    monkeypatch.setattr(audit, "record", lambda *a, **kw: (_ for _ in ()).throw(RuntimeError("audit down")))

    with pytest.raises(RuntimeError, match="audit down"):
        accounts.change_role(admin, farmer["uid"], roles.BUYER)
    assert accounts.get_user(farmer["uid"])["role"] == roles.FARMER

    with pytest.raises(RuntimeError, match="audit down"):
        accounts.set_account_status(admin, farmer["uid"], "suspended", "Rollback test")
    assert accounts.get_user(farmer["uid"])["account_status"] == "active"

    with pytest.raises(RuntimeError, match="audit down"):
        support.create_ticket(farmer, "other", "Should rollback", "Body text here")
    assert db.fetch_val("SELECT count(*) FROM app.support_tickets WHERE uid = %s", (farmer["uid"],)) == 1

    prev_t_upd = db.fetch_val("SELECT updated_at FROM app.support_tickets WHERE id = %s", (ticket["id"],))
    with pytest.raises(RuntimeError, match="audit down"):
        support.reply_ticket(support_user, ticket["id"], "Reply that must rollback")
    assert db.fetch_val("SELECT count(*) FROM app.ticket_replies WHERE ticket_id = %s", (ticket["id"],)) == 0
    assert db.fetch_val("SELECT updated_at FROM app.support_tickets WHERE id = %s", (ticket["id"],)) == prev_t_upd

    with pytest.raises(RuntimeError, match="audit down"):
        support.add_dispute_note(farmer, dispute["id"], "Note that must rollback")
    assert db.fetch_val("SELECT count(*) FROM app.dispute_notes WHERE dispute_id = %s", (dispute["id"],)) == 0

    with pytest.raises(RuntimeError, match="audit down"):
        orders.acknowledge_weighment(buyer, order["id"], wid)
    assert db.fetch_val("SELECT buyer_ack_at FROM app.weighments WHERE id = %s", (wid,)) is None
    assert (
        db.fetch_val(
            "SELECT count(*) FROM app.order_events WHERE order_id = %s AND event_type = 'weighment_ack'",
            (order["id"],),
        )
        == 0
    )
