import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import date, timedelta
from pathlib import Path

import pytest
from django.core.management import call_command

from apps.accounts import roles
from apps.listings import services as listings
from apps.market_prices import services as prices
from apps.notifications import services as notifications
from apps.offers import services as offers
from apps.orders import services as orders
from apps.profiles import services as profiles
from apps.support import services as support
from services import db
from services.errors import Conflict, Forbidden, ValidationFailed


def test_public_landing_and_language_switching(web_client):
    r_en = web_client.get("/")
    assert r_en.status_code == 200
    assert b"Sell Your Produce Directly" in r_en.content

    r_switch = web_client.post("/language/", {"language": "pa", "next": "/"}, follow=True)
    assert r_switch.status_code == 200
    assert "ਕਿਸਾਨ-ਤੋਂ-ਮੰਡੀ".encode("utf-8") in r_switch.content

    r_hi = web_client.post("/language/", {"language": "hi", "next": "/"}, follow=True)
    assert "किसान-से-मंडी".encode("utf-8") in r_hi.content


def test_full_marketplace_lifecycle_and_staff_portal(make_user, web_client):
    verifier = make_user("staff_ver", role=roles.VERIFIER)
    price_mgr = make_user("staff_price", role=roles.PRICE_MANAGER)
    finance = make_user("staff_fin", role=roles.FINANCE)
    dispute_off = make_user("staff_disp", role=roles.DISPUTE_OFFICER)

    farmer = make_user("e2e_farmer", role=roles.FARMER, verified=False, lang="pa")
    buyer = make_user("e2e_buyer", role=roles.BUYER, verified=False)
    transporter = make_user("e2e_driver", role=roles.TRANSPORTER, verified=True)
    fpo = make_user("e2e_fpo", role=roles.FPO, verified=True)

    # 1. Onboarding profiles & unverified buyer restriction
    profiles.save_farmer_profile(
        farmer,
        {"full_name": "Balbir Singh", "village": "Jagraon", "district": "Ludhiana", "state": "Punjab", "contact_phone": "+919876543210"},
    )
    assert profiles.farmer_profile(farmer["uid"])["phone_verified"] is False

    profiles.save_buyer_profile(
        buyer,
        {
            "buyer_type": "wholesaler",
            "organisation_name": "Punjab Grain Co",
            "business_address": "Market Yard, Ludhiana",
            "district": "Ludhiana",
            "state": "Punjab",
            "contact_person": "Meera",
        },
    )
    lst = listings.create(
        farmer,
        {
            "crop_id": "wheat",
            "variety_id": "hd_2967",
            "grade_id": "faq",
            "quantity": "30",
            "unit_id": "quintal",
            "village": "Jagraon",
            "district": "Ludhiana",
            "state": "Punjab",
            "available_from": date.today() + timedelta(days=1),
            "pickup_terms": "buyer_picks_up",
        },
        publish=True,
    )
    with pytest.raises(Forbidden):
        offers.create_offer(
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

    # 2. Staff approves buyer
    profiles.decide_verification(verifier, buyer["uid"], "approved", "Checked business registration details")
    buyer = db.fetch_one("SELECT * FROM app.users WHERE uid = %s", (buyer["uid"],))

    # 3. FPO authorisation workflow (FR-024)
    gid = profiles.create_group(fpo, "Jagraon Kisan FPO", "Ludhiana", "Punjab")
    profiles.request_authorisation(fpo, gid, "e2e_farmer", "respond_offers")
    assert profiles.operator_can_act(fpo["uid"], farmer["uid"], "respond_offers") is None
    auth_row = profiles.authorisations_for_farmer(farmer["uid"])[0]
    profiles.farmer_respond_authorisation(farmer, auth_row["id"], True)
    assert profiles.operator_can_act(fpo["uid"], farmer["uid"], "respond_offers") is not None

    # 4. Market price provenance, demo marking, CSV import & offer comparison
    src = prices.create_source(
        price_mgr,
        name="[DEMO] Sample Bulletin",
        licence_notes="Demo test data",
        retrieval_method="CSV",
        is_demo=True,
    )
    imp = prices.import_csv(
        price_mgr,
        f"crop_id,market_id,observed_on,unit_id,min_price,modal_price,max_price,variety_id,grade_id,note\n"
        f"wheat,ludhiana_mandi,{date.today().isoformat()},quintal,2200,2350,2420,hd_2967,faq,Sample",
        str(src["id"]),
    )
    assert imp["rows_ok"] == 1
    found_prices = prices.search_prices({"q": "kanak"})
    assert len(found_prices) == 1 and found_prices[0]["freshness"] == "fresh"

    # 5. Offer -> Counter-offer (immutable version 2) -> Accept -> Order
    off = offers.create_offer(
        buyer,
        lst["id"],
        {
            "quantity": "15",
            "rate_rupees": "2300",
            "rate_unit_id": "quintal",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "transport_cost_rupees": "500",
            "commission_rupees": "0",
            "other_deductions_rupees": "100",
            "payment_method": "bank_transfer",
            "payment_due_days": 3,
            "expires_in_hours": 48,
        },
        idem_key="offer-idem-001",
    )
    # Farmer edits listing -> notifies buyer (FR-032)
    listings.update(
        farmer,
        lst["id"],
        {
            "crop_id": "wheat",
            "variety_id": "hd_2967",
            "grade_id": "faq",
            "quantity": "30",
            "unit_id": "quintal",
            "village": "Jagraon",
            "district": "Ludhiana",
            "state": "Punjab",
            "available_from": date.today() + timedelta(days=1),
            "pickup_terms": "buyer_picks_up",
            "notes": "Updated moisture info",
        },
    )
    assert any(n["kind"] == "listing.changed" for n in notifications.inbox(buyer["uid"]))

    # Farmer counters via authorised FPO operator
    off2 = offers.counter_offer(
        fpo,
        off["id"],
        {
            "quantity": "15",
            "rate_rupees": "2400",
            "rate_unit_id": "quintal",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "payment_method": "bank_transfer",
            "payment_due_days": 2,
            "expires_in_hours": 48,
        },
    )
    assert off2["current_version"] == 2
    assert len(off2["versions"]) == 2
    cmp_ref = prices.compare_offer_to_reference(listings.get(lst["id"]), off2["latest"])
    assert cmp_ref is not None and cmp_ref["diff_paise"] == 5000  # 2400 - 2350 = +50 INR

    # Buyer counters back v3, farmer accepts
    offers.counter_offer(
        buyer,
        off["id"],
        {
            "quantity": "15",
            "rate_rupees": "2380",
            "rate_unit_id": "quintal",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "payment_method": "upi",
            "payment_due_days": 1,
            "expires_in_hours": 48,
        },
    )
    order = orders.accept_offer(farmer, off["id"], idem_key="accept-idem-001")
    # Retrying with same idempotency key returns same order without double-reserving
    order_retry = orders.accept_offer(farmer, off["id"], idem_key="accept-idem-001")
    assert order_retry["id"] == order["id"]
    assert listings.get(lst["id"])["available_quantity"] == 15

    # 6. Fulfilment, weighment, transporter isolation, payment declaration & dispute
    orders.transition_order(farmer, order["id"], "scheduled", note="Morning pickup")
    orders.assign_transport(
        farmer,
        order["id"],
        {"pickup_location": "Jagraon", "destination": "Ludhiana Mandi", "transporter_username": "e2e_driver"},
    )
    jobs = orders.jobs_for_transporter(transporter["uid"])
    assert len(jobs) == 1 and jobs[0]["order_reference"] == order["reference"]
    orders.update_transport_status(transporter, jobs[0]["id"], "picked_up")

    wid = orders.record_weighment(buyer, order["id"], {"measured_quantity": "14.9", "unit_id": "quintal"})
    orders.acknowledge_weighment(farmer, order["id"], wid)

    # Sensitive payment credential rejection (FR-063)
    with pytest.raises(ValidationFailed):
        orders.declare_payment(
            buyer,
            order["id"],
            {"amount_rupees": "35462", "paid_on": date.today().isoformat(), "method": "upi", "reference_note": "UPI PIN 1234"},
        )
    pid = orders.declare_payment(
        buyer,
        order["id"],
        {"amount_rupees": "35462", "paid_on": date.today().isoformat(), "method": "upi", "reference_note": "UTR 889911"},
    )
    assert orders.get_order(farmer, order["id"])["payment_status"] == "self_reported"
    orders.verify_payment(finance, pid, "verified", "Confirmed via bank statement")
    assert orders.get_order(farmer, order["id"])["payment_status"] == "verified"

    # Dispute open & resolution
    disp = support.open_dispute(farmer, order["id"], "weight", "Scale variance of 0.1 quintal")
    assert orders.get_order(farmer, order["id"])["status"] == "disputed"
    support.resolve_dispute(dispute_off, disp["id"], "resolved", "Parties agreed on 14.9 quintals", final_order_status="delivered")
    orders.transition_order(farmer, order["id"], "completed")
    assert orders.get_order(farmer, order["id"])["status"] == "completed"


def test_concurrent_offer_acceptance_prevents_oversell(make_user):
    farmer = make_user("conc_farmer", role=roles.FARMER)
    b1 = make_user("conc_b1", role=roles.BUYER, verified=True)
    b2 = make_user("conc_b2", role=roles.BUYER, verified=True)
    for b in (b1, b2):
        profiles.save_buyer_profile(
            b,
            {
                "buyer_type": "trader",
                "organisation_name": b["username"],
                "business_address": "Addr",
                "district": "Ludhiana",
                "state": "Punjab",
                "contact_person": "X",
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
            "available_from": date.today(),
            "pickup_terms": "buyer_picks_up",
        },
        publish=True,
    )
    o1 = offers.create_offer(
        b1,
        lst["id"],
        {
            "quantity": "10",
            "rate_rupees": "2400",
            "rate_unit_id": "quintal",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "payment_method": "cash",
            "payment_due_days": 0,
            "expires_in_hours": 24,
        },
    )
    o2 = offers.create_offer(
        b2,
        lst["id"],
        {
            "quantity": "10",
            "rate_rupees": "2450",
            "rate_unit_id": "quintal",
            "delivery_responsibility": "buyer_picks_up",
            "transport_payer": "buyer",
            "payment_method": "cash",
            "payment_due_days": 0,
            "expires_in_hours": 24,
        },
    )

    def _accept(offer_id):
        try:
            return ("ok", orders.accept_offer(farmer, offer_id)["id"])
        except Conflict as exc:
            return ("conflict", str(exc))
        finally:
            db.close_conn()

    with ThreadPoolExecutor(max_workers=2) as pool:
        results = list(pool.map(_accept, [o1["id"], o2["id"]]))

    statuses = sorted(r[0] for r in results)
    assert statuses == ["conflict", "ok"]
    assert listings.get(lst["id"])["available_quantity"] == 0
    assert listings.get(lst["id"])["status"] == "sold"


def test_web_ui_views_render_and_logout(make_user, web_client):
    make_user("ui_farmer", role=roles.FARMER)
    make_user("ui_admin", role=roles.ADMIN)

    # Unauthenticated protected page redirects to login
    assert web_client.get("/farmer/dashboard/").status_code == 302

    # Farmer logs in via HTML form, views dashboard, listing form, market prices, notifications, and logs out
    r_login = web_client.post("/auth/login/", {"identifier": "ui_farmer", "password": "StrongPassword123"}, follow=True)
    assert r_login.status_code == 200
    assert b"Sell Produce" in r_login.content

    assert web_client.get("/farmer/profile/").status_code == 200
    assert web_client.get("/farmer/listings/new/").status_code == 200
    assert web_client.get("/prices/").status_code == 200
    assert web_client.get("/notifications/").status_code == 200
    assert web_client.get("/support/").status_code == 200

    # Farmer cannot access staff portal
    assert web_client.get("/staff/").status_code == 403

    # Logout clears session
    r_out = web_client.post("/auth/logout/", follow=True)
    assert r_out.status_code == 200
    assert web_client.get("/farmer/dashboard/").status_code == 302

    # Admin logs in and accesses custom staff portal
    web_client.post("/auth/login/", {"identifier": "ui_admin", "password": "StrongPassword123"})
    r_staff = web_client.get("/staff/")
    assert r_staff.status_code == 200
    assert b"Staff Operations Portal" in r_staff.content
    assert web_client.get("/staff/verifications/").status_code == 200
    assert web_client.get("/staff/prices/").status_code == 200
    assert web_client.get("/staff/audit/").status_code == 200


def test_push_failure_does_not_rollback_notification_and_backup_roundtrip(make_user, monkeypatch):
    u = make_user("notif_user", role=roles.FARMER)
    monkeypatch.setattr(notifications, "send_push", lambda *_args, **_kw: (_ for _ in ()).throw(RuntimeError("push down")))
    nid = notifications.notify(u["uid"], "order.created", {"ref": "FTM-TEST"}, "/orders/")
    assert any(str(n["id"]) == str(nid) for n in notifications.inbox(u["uid"]))
    assert len(notifications.failures()) >= 1

    # Backup export -> clean -> restore roundtrip
    with tempfile.NamedTemporaryFile(suffix=".json", delete=False) as tf:
        bpath = tf.name
    try:
        call_command("backup_restore", export=bpath)
        db.execute("TRUNCATE TABLE app.users, app.audit_events, app.notification_failures RESTART IDENTITY CASCADE")
        call_command("backup_restore", restore=bpath)
        assert db.fetch_one("SELECT 1 FROM app.users WHERE uid = %s", (u["uid"],)) is not None
    finally:
        Path(bpath).unlink(missing_ok=True)
