from datetime import date, timedelta

import pytest

from apps.accounts import roles
from apps.listings import services as listings
from apps.offers import services as offers
from apps.orders import services as orders
from apps.profiles import services as profiles
from services import db
from services.errors import Conflict, Forbidden


def _setup_order_scenario(make_user):
    farmer = make_user("p2_farmer", role=roles.FARMER, verified=False)
    buyer = make_user("p2_buyer", role=roles.BUYER, verified=True)
    transporter1 = make_user("p2_driver1", role=roles.TRANSPORTER, verified=True)
    transporter2 = make_user("p2_driver2", role=roles.TRANSPORTER, verified=True)

    profiles.save_farmer_profile(
        farmer,
        {
            "full_name": "Harpreet Singh",
            "village": "Raikot",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_phone": "+919811122233",
            "crops_grown": "Wheat",
        },
    )
    profiles.add_farm(
        farmer,
        {"name": "North Plot", "village": "Raikot", "district": "Ludhiana", "approx_area_acres": "4.5"},
    )
    profiles.save_buyer_profile(
        buyer,
        {
            "buyer_type": "wholesaler",
            "organisation_name": "Malwa Grains",
            "business_address": "Grain Market",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "Ritu",
        },
    )
    profiles.save_transporter_profile(
        transporter1,
        {"full_name": "Driver One", "vehicle_type": "Tata Ace", "district": "Ludhiana", "state": "Punjab"},
    )
    profiles.save_transporter_profile(
        transporter2,
        {"full_name": "Driver Two", "vehicle_type": "Pickup", "district": "Ludhiana", "state": "Punjab"},
    )
    lst = listings.create(
        farmer,
        {
            "crop_id": "wheat",
            "variety_id": "hd_2967",
            "grade_id": "faq",
            "quantity": "25",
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
    return farmer, buyer, transporter1, transporter2, lst, off, order


def test_p2_1_enhanced_verification_inspector(make_user, web_client):
    verifier = make_user("p2_verifier", role=roles.VERIFIER)
    support = make_user("p2_sup_no_ver", role=roles.SUPPORT)
    farmer, *_ = _setup_order_scenario(make_user)

    # Support agent cannot access verification inspector
    web_client.post("/auth/login/", {"identifier": support["username"], "password": "StrongPassword123"})
    assert web_client.get(f"/staff/verifications/{farmer['uid']}/").status_code == 403
    web_client.post("/auth/logout/")

    # Verifier inspects farmer dossier, farm, masked email, and submits decision
    web_client.post("/auth/login/", {"identifier": verifier["username"], "password": "StrongPassword123"})
    r_queue = web_client.get("/staff/verifications/?status=pending")
    assert r_queue.status_code == 200
    assert str(farmer["uid"]).encode() in r_queue.content

    r_detail = web_client.get(f"/staff/verifications/{farmer['uid']}/")
    assert r_detail.status_code == 200
    assert b"Harpreet Singh" in r_detail.content
    assert b"North Plot" in r_detail.content
    assert b"p***@example.test" in r_detail.content
    assert b"p2_farmer@example.test" not in r_detail.content

    r_decide = web_client.post(
        f"/staff/verifications/{farmer['uid']}/",
        {"status": "approved", "reason": "Verified land and contact info"},
    )
    assert r_decide.status_code == 302
    assert db.fetch_val("SELECT verification_status FROM app.users WHERE uid = %s", (farmer["uid"],)) == "approved"

    # History & audit recorded
    r_after = web_client.get(f"/staff/verifications/{farmer['uid']}/")
    assert b"Verified land and contact info" in r_after.content
    assert b"verification.decide" in r_after.content

    # Staff accounts cannot be modified via verification inspector
    assert web_client.get(f"/staff/verifications/{support['uid']}/").status_code == 404
    with pytest.raises(Forbidden):
        profiles.decide_verification(verifier, support["uid"], "rejected", "Not allowed")


def test_p2_2_staff_orders_and_offers_consoles(make_user, web_client):
    farmer, buyer, *_rest, off, order = _setup_order_scenario(make_user)
    support = make_user("p2_ord_sup", role=roles.SUPPORT)
    finance = make_user("p2_ord_fin", role=roles.FINANCE)
    verifier = make_user("p2_ord_ver", role=roles.VERIFIER)

    # Verification staff has neither orders.view_all nor offers.view_all
    web_client.post("/auth/login/", {"identifier": verifier["username"], "password": "StrongPassword123"})
    assert web_client.get("/staff/orders/").status_code == 403
    assert web_client.get(f"/staff/orders/{order['id']}/").status_code == 403
    assert web_client.get("/staff/offers/").status_code == 403
    web_client.post("/auth/logout/")

    # Finance staff can view orders (orders.view_all) but NOT offers
    web_client.post("/auth/login/", {"identifier": finance["username"], "password": "StrongPassword123"})
    assert web_client.get("/staff/orders/").status_code == 200
    assert web_client.get("/staff/offers/").status_code == 403
    web_client.post("/auth/logout/")

    # Support agent views filtered orders & offers and read-only details (POST denied)
    web_client.post("/auth/login/", {"identifier": support["username"], "password": "StrongPassword123"})
    r_orders = web_client.get(f"/staff/orders/?q={order['reference']}&status=confirmed&crop_id=wheat")
    assert r_orders.status_code == 200
    assert order["reference"].encode() in r_orders.content

    assert web_client.get(f"/staff/orders/{order['id']}/").status_code == 200
    assert web_client.post(f"/staff/orders/{order['id']}/", {}).status_code == 403

    r_offers = web_client.get(f"/staff/offers/?party={buyer['username']}&status=accepted")
    assert r_offers.status_code == 200
    assert b"Malwa Grains" in r_offers.content
    assert web_client.get(f"/staff/offers/{off['id']}/").status_code == 200
    assert web_client.post(f"/staff/offers/{off['id']}/", {}).status_code == 403


def test_p2_3_transport_console_permissions_and_reassignment(make_user, web_client):
    farmer, buyer, t1, t2, _lst, _off, order = _setup_order_scenario(make_user)
    verifier = make_user("p2_tr_ver", role=roles.VERIFIER)
    dispute_off = make_user("p2_tr_disp", role=roles.DISPUTE_OFFICER)
    support = make_user("p2_tr_sup", role=roles.SUPPORT)

    jid = orders.assign_transport(
        buyer,
        order["id"],
        {
            "pickup_location": "Raikot Farm",
            "destination": "Ludhiana Yard",
            "transporter_username": t1["username"],
            "vehicle_details": "PB-10-1234",
        },
    )

    # Verification staff blocked
    web_client.post("/auth/login/", {"identifier": verifier["username"], "password": "StrongPassword123"})
    assert web_client.get("/staff/transport/").status_code == 403
    web_client.post("/auth/logout/")

    # Dispute officer has transport.view (GET 200) but NOT transport.assign (POST 403)
    web_client.post("/auth/login/", {"identifier": dispute_off["username"], "password": "StrongPassword123"})
    r_view = web_client.get(f"/staff/transport/?q={order['reference']}&status=assigned")
    assert r_view.status_code == 200
    assert order["reference"].encode() in r_view.content
    assert web_client.post(
        "/staff/transport/",
        {"action": "reassign", "job_id": str(jid), "transporter_username": t2["username"], "reason": "Try"},
    ).status_code == 403
    web_client.post("/auth/logout/")

    # Support agent reassigns with mandatory reason -> audited in audit_events & order_events
    web_client.post("/auth/login/", {"identifier": support["username"], "password": "StrongPassword123"})
    r_re = web_client.post(
        "/staff/transport/",
        {
            "action": "reassign",
            "job_id": str(jid),
            "transporter_username": t2["username"],
            "reason": "Original vehicle breakdown",
        },
    )
    assert r_re.status_code == 302
    assert db.fetch_val("SELECT transporter_uid FROM app.transport_jobs WHERE id = %s", (jid,)) == t2["uid"]
    ev = db.fetch_one(
        "SELECT actor_uid, details FROM app.audit_events WHERE action = 'transport.reassign' AND entity_id = %s",
        (str(jid),),
    )
    assert ev is not None and ev["actor_uid"] == support["uid"]

    # Delivered jobs cannot be reassigned
    orders.update_transport_status(t2, jid, "picked_up")
    orders.update_transport_status(t2, jid, "delivered")
    with pytest.raises(Conflict):
        orders.staff_reassign_transport(support, jid, t1["username"], "Too late to reassign")


def test_p2_8_fpo_offers_authorised_farmers_dedup_and_order_identity(make_user, web_client, api_client, auth_token):
    farmer1 = make_user("p2_fpo_f1", role=roles.FARMER)
    farmer2 = make_user("p2_fpo_f2", role=roles.FARMER)
    buyer = make_user("p2_fpo_buyer", role=roles.BUYER, verified=True)
    fpo1 = make_user("p2_fpo_op1", role=roles.FPO)
    fpo2 = make_user("p2_fpo_op2", role=roles.FPO)

    profiles.save_buyer_profile(
        buyer,
        {
            "buyer_type": "wholesaler",
            "organisation_name": "FPO Buyer Org",
            "business_address": "Market",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "Karan",
        },
    )

    def _make_listing_and_offer(f_user, rate):
        lst = listings.create(
            f_user,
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
        return offers.create_offer(
            buyer,
            lst["id"],
            {
                "quantity": "10",
                "rate_rupees": rate,
                "delivery_responsibility": "buyer_picks_up",
                "transport_payer": "buyer",
                "payment_method": "bank_transfer",
                "payment_due_days": 2,
                "expires_in_hours": 48,
            },
        )

    off1 = _make_listing_and_offer(farmer1, "2300")
    _off2 = _make_listing_and_offer(farmer2, "2400")

    g1a = profiles.create_group(fpo1, "FPO Group A", "Ludhiana", "Punjab")
    g1b = profiles.create_group(fpo1, "FPO Group B", "Ludhiana", "Punjab")
    g2 = profiles.create_group(fpo2, "FPO2 Group", "Amritsar", "Punjab")

    # Approve fpo2 respond_offers on farmer2
    profiles.request_authorisation(fpo2, g2, farmer2["username"], "respond_offers")
    a_f2 = profiles.authorisations_for_farmer(farmer2["uid"])[0]
    profiles.farmer_respond_authorisation(farmer2, a_f2["id"], True)

    # A. authorised_farmers deduplication across two groups for manage_listings
    profiles.request_authorisation(fpo1, g1a, farmer1["username"], "manage_listings")
    profiles.request_authorisation(fpo1, g1b, farmer1["username"], "manage_listings")
    f1_manage = [a for a in profiles.authorisations_for_farmer(farmer1["uid"]) if a["scope"] == "manage_listings"]
    for row in f1_manage:
        profiles.farmer_respond_authorisation(farmer1, row["id"], True)
    deduped = profiles.authorised_farmers(fpo1["uid"], "manage_listings")
    assert [u["uid"] for u in deduped] == [farmer1["uid"]]

    # B. manage_listings alone must NOT grant FPO offers access
    tok1 = auth_token(fpo1["username"])
    api_client.credentials(HTTP_AUTHORIZATION=f"Bearer {tok1}")
    assert api_client.get("/api/v1/offers/").json()["results"] == []

    # Active respond_offers across TWO groups returns off1 ONCE (never off2, never duplicate)
    profiles.request_authorisation(fpo1, g1a, farmer1["username"], "respond_offers")
    profiles.request_authorisation(fpo1, g1b, farmer1["username"], "respond_offers")
    f1_respond = [a for a in profiles.authorisations_for_farmer(farmer1["uid"]) if a["scope"] == "respond_offers"]
    for row in f1_respond:
        profiles.farmer_respond_authorisation(farmer1, row["id"], True)

    api_offers = api_client.get("/api/v1/offers/").json()["results"]
    assert [o["id"] for o in api_offers] == [str(off1["id"])]

    web_client.post("/auth/login/", {"identifier": fpo1["username"], "password": "StrongPassword123"})
    r_web_offers = web_client.get("/farmer/offers/")
    assert r_web_offers.status_code == 200
    assert r_web_offers.content.count(str(off1["id"]).encode()) == 1
    assert str(_off2["id"]).encode() not in r_web_offers.content

    # C. FPO order actions preserve farmer side identity, audit attribution, and notify buyer (not farmer)
    order1 = orders.accept_offer(fpo1, off1["id"])
    wid = orders.record_weighment(fpo1, order1["id"], {"measured_quantity": "10", "unit_id": "quintal"})
    w_after_record = db.fetch_one("SELECT farmer_ack_at, buyer_ack_at FROM app.weighments WHERE id = %s", (wid,))
    assert w_after_record["farmer_ack_at"] is not None
    assert w_after_record["buyer_ack_at"] is None

    # Create a buyer-recorded weighment and verify FPO acknowledgment marks farmer_ack_at (NOT buyer_ack_at)
    wid2 = orders.record_weighment(buyer, order1["id"], {"measured_quantity": "9.8", "unit_id": "quintal"})
    orders.acknowledge_weighment(fpo1, order1["id"], wid2)
    w_row = db.fetch_one("SELECT farmer_ack_at, buyer_ack_at FROM app.weighments WHERE id = %s", (wid2,))
    assert w_row["farmer_ack_at"] is not None
    assert w_row["buyer_ack_at"] is not None  # set when buyer recorded it; farmer_ack_at was set by fpo1!

    orders.transition_order(fpo1, order1["id"], "scheduled", note="FPO confirmed schedule")
    orders.declare_payment(
        fpo1,
        order1["id"],
        {"amount_rupees": "23000", "method": "bank_transfer", "paid_on": date.today().isoformat()},
    )

    # Buyer received notifications for weighment, transition, and payment; farmer did not get buyer notifications
    buyer_notifs = db.fetch_all("SELECT kind FROM app.notifications WHERE uid = %s", (buyer["uid"],))
    assert {n["kind"] for n in buyer_notifs} >= {"order.weighment", "order.status", "payment.declared"}
    farmer_order_notifs = db.fetch_all(
        "SELECT kind FROM app.notifications WHERE uid = %s AND kind IN ('order.status', 'payment.declared')",
        (farmer1["uid"],),
    )
    assert farmer_order_notifs == []

    ack_audit = db.fetch_one(
        "SELECT actor_uid, on_behalf_of FROM app.audit_events WHERE action = 'order.weighment_ack' AND entity_id = %s",
        (str(order1["id"]),),
    )
    assert ack_audit is not None
    assert ack_audit["actor_uid"] == fpo1["uid"]
    assert ack_audit["on_behalf_of"] == farmer1["uid"]

    # Revoking respond_offers removes FPO offers access while manage_listings revocation removes authorised_farmers
    for row in f1_respond:
        profiles.farmer_respond_authorisation(farmer1, row["id"], False)
    assert api_client.get("/api/v1/offers/").json()["results"] == []
    for row in f1_manage:
        profiles.farmer_respond_authorisation(farmer1, row["id"], False)
    assert profiles.authorised_farmers(fpo1["uid"], "manage_listings") == []
