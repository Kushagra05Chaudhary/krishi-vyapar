"""Orders, concurrency-safe offer acceptance, weighments, transport jobs, and payment declarations (FR-052..FR-064)."""
from __future__ import annotations

import re
from datetime import date, datetime, timezone

from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from apps.catalog import services as catalog
from apps.listings import services as listings
from apps.notifications import services as notify
from apps.profiles import services as profiles
from services import db
from services.errors import Conflict, Forbidden, NotFound, ValidationFailed
from services.ids import idempotency_key as norm_idem
from services.ids import new_id, order_reference, parse_uuid
from services.money import CURRENCY, MoneyError, offer_economics, parse_quantity, parse_rupees
from services.pagination import clamp_pagination

# Explicit order state machine (FR-054)
ORDER_TRANSITIONS = {
    "confirmed": {"scheduled", "ready_for_pickup", "cancelled"},
    "scheduled": {"ready_for_pickup", "picked_up", "cancelled"},
    "ready_for_pickup": {"picked_up", "cancelled"},
    "picked_up": {"in_transit", "delivered"},
    "in_transit": {"delivered"},
    "delivered": {"completed"},
}

TRANSPORT_TRANSITIONS = {
    "assigned": {"picked_up", "cancelled"},
    "picked_up": {"in_transit", "delivered"},
    "in_transit": {"delivered"},
}

PAYMENT_METHODS = ("cash", "bank_transfer", "upi", "cheque")

# Reject notes containing 12+ digit card numbers or credential keywords (FR-063)
_CARD_RE = re.compile(r"(?:\d[\s-]?){12,19}")
_SECRET_KW_RE = re.compile(r"\b(cvv|cvc|upi\s*pin|atm\s*pin|mpin|password|netbanking)\b", re.I)


def accept_offer(user, offer_id, idem_key=None):
    """Concurrency-safe acceptance and inventory reservation (FR-052, FR-053, NFR-REL-001).

    Locks the offer row and listing row with `SELECT ... FOR UPDATE` inside a single
    PostgreSQL transaction so two concurrent buyers/acceptances cannot oversell the last
    available quantity. Idempotent on `idem_key`.
    """
    offer_id = parse_uuid(offer_id, "offer_id")
    ikey = norm_idem(idem_key)

    # Check idempotency early
    prior = db.fetch_one("SELECT id, farmer_uid, offer_id FROM app.orders WHERE idempotency_key = %s", (ikey,))
    if prior:
        if str(prior["offer_id"]) != str(offer_id):
            raise Conflict(_("Idempotency key belongs to another operation."))
        return get_order(user, prior["id"])

    with db.transaction():
        offer = db.fetch_one("SELECT * FROM app.offers WHERE id = %s FOR UPDATE", (offer_id,))
        if not offer:
            raise NotFound(_("Offer not found."))

        # Re-check idempotency inside transaction in case of concurrent retry
        prior = db.fetch_one("SELECT id FROM app.orders WHERE idempotency_key = %s", (ikey,))
        if prior:
            return get_order(user, prior["id"])

        # Verify farmer or authorised FPO operator
        group_id = None
        if user["role"] == roles.FARMER and str(user["uid"]) == str(offer["farmer_uid"]):
            pass
        elif user["role"] == roles.FPO:
            auth_row = profiles.operator_can_act(user["uid"], offer["farmer_uid"], "respond_offers")
            if not auth_row:
                raise Forbidden(_("You do not have permission to accept offers for this farmer."))
            group_id = auth_row["gid"]
        else:
            raise Forbidden(_("Only the farmer or an authorised FPO operator can accept this offer."))

        if offer["status"] not in ("pending", "countered") or offer["awaiting"] != "farmer":
            raise Conflict(_("This offer cannot be accepted right now."))

        latest = db.fetch_one(
            "SELECT * FROM app.offer_versions WHERE offer_id = %s AND version = %s",
            (offer_id, offer["current_version"]),
        )
        if not latest or latest["expires_at"] < datetime.now(timezone.utc):
            db.execute("UPDATE app.offers SET status = 'expired', awaiting = 'none', updated_at = now() WHERE id = %s",
                       (offer_id,))
            raise Conflict(_("This offer has expired."))

        # Lock the shared inventory row
        listing = db.fetch_one("SELECT * FROM app.listings WHERE id = %s FOR UPDATE", (offer["listing_id"],))
        if not listing or listing["status"] not in listings.OPEN_FOR_OFFERS:
            raise Conflict(_("This listing is no longer available."))
        if listing["available_quantity"] < latest["quantity"]:
            raise Conflict(
                _("Insufficient remaining quantity (%(avail)s available).") % {"avail": listing["available_quantity"]}
            )

        new_avail = listing["available_quantity"] - latest["quantity"]
        new_listing_status = "sold" if new_avail == 0 else "partially_reserved"
        db.execute(
            "UPDATE app.listings SET available_quantity = %s, status = %s, updated_at = now() WHERE id = %s",
            (new_avail, new_listing_status, listing["id"]),
        )
        db.execute("UPDATE app.offers SET status = 'accepted', awaiting = 'none', updated_at = now() WHERE id = %s",
                   (offer_id,))

        crop = catalog.crop(listing["crop_id"])
        econ = offer_economics(latest)
        snapshot = {
            "offer_version": latest["version"],
            "crop_id": listing["crop_id"],
            "crop_name_en": crop["name_en"],
            "variety_id": listing["variety_id"],
            "grade_id": listing["grade_id"],
            "quantity": str(latest["quantity"]),
            "rate_paise": int(latest["rate_paise"]),
            "currency": latest["currency"],
            "rate_unit_id": latest["rate_unit_id"],
            "delivery_responsibility": latest["delivery_responsibility"],
            "destination": latest["destination"],
            "transport_payer": latest["transport_payer"],
            "transport_cost_paise": int(latest["transport_cost_paise"]),
            "commission_paise": int(latest["commission_paise"]),
            "other_deductions_paise": int(latest["other_deductions_paise"]),
            "deduction_notes": latest["deduction_notes"],
            "quality_requirements": latest["quality_requirements"],
            "quality_adjustment_terms": latest["quality_adjustment_terms"],
            "payment_method": latest["payment_method"],
            "payment_due_days": int(latest["payment_due_days"]),
            "notes": latest["notes"],
            "economics": econ,
            "pickup_village": listing["village"],
            "pickup_district": listing["district"],
            "pickup_state": listing["state"],
        }
        order_id = new_id()
        ref = order_reference()
        db.execute(
            """INSERT INTO app.orders (id, reference, offer_id, listing_id, farmer_uid, buyer_uid,
                   quantity, terms_snapshot, status, payment_status, idempotency_key)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'confirmed', 'unpaid', %s)""",
            (
                order_id,
                ref,
                offer_id,
                listing["id"],
                offer["farmer_uid"],
                offer["buyer_uid"],
                latest["quantity"],
                db.json(snapshot),
                ikey,
            ),
        )
        db.execute(
            """INSERT INTO app.order_events (order_id, event_type, from_status, to_status, actor_uid, note)
               VALUES (%s, 'created', NULL, 'confirmed', %s, %s)""",
            (order_id, user["uid"], f"Accepted offer v{latest['version']}"),
        )
        audit.record(
            user["uid"],
            "order.create",
            "order",
            order_id,
            {"reference": ref, "offer_id": str(offer_id), "quantity": str(latest["quantity"])},
            on_behalf_of=offer["farmer_uid"] if group_id else None,
        )

    # Best-effort notifications outside DB commit (NFR-REL-003)
    notify.notify(offer["buyer_uid"], "offer.accepted", {"crop": crop["name_en"], "ref": ref}, f"/orders/{order_id}/")
    notify.notify(offer["farmer_uid"], "order.created", {"ref": ref}, f"/orders/{order_id}/")
    return get_order(user, order_id)


def _party_side(user, order) -> str | None:
    if str(user["uid"]) == str(order["farmer_uid"]):
        return "farmer"
    if str(user["uid"]) == str(order["buyer_uid"]):
        return "buyer"
    if user["role"] == roles.FPO and profiles.operator_can_act(user["uid"], order["farmer_uid"], "respond_offers"):
        return "farmer"
    return None


def _is_party(user, order) -> bool:
    return _party_side(user, order) is not None


def can_mutate_order(user, order) -> bool:
    return _party_side(user, order) is not None or roles.has_perm(user, "orders.manage")


def get_order(user, order_id):
    order_id = parse_uuid(order_id, "order_id")
    order = db.fetch_one(
        """SELECT o.*, fu.display_name AS farmer_name, bu.display_name AS buyer_name,
                  bp.organisation_name AS buyer_org
           FROM app.orders o
           JOIN app.users fu ON fu.uid = o.farmer_uid
           JOIN app.users bu ON bu.uid = o.buyer_uid
           LEFT JOIN app.buyer_profiles bp ON bp.uid = o.buyer_uid
           WHERE o.id = %s""",
        (order_id,),
    )
    if not order:
        raise NotFound(_("Order not found."))
    if not (_is_party(user, order) or roles.has_perm(user, "orders.view_all")):
        raise Forbidden(_("You do not have permission to view this order."))
    order["events"] = db.fetch_all(
        """SELECT e.*, u.display_name AS actor_name FROM app.order_events e
           LEFT JOIN app.users u ON u.uid = e.actor_uid WHERE e.order_id = %s ORDER BY e.id""",
        (order_id,),
    )
    order["weighments"] = db.fetch_all(
        "SELECT * FROM app.weighments WHERE order_id = %s ORDER BY created_at DESC", (order_id,)
    )
    order["transport_jobs"] = db.fetch_all(
        """SELECT t.*, u.display_name AS transporter_name FROM app.transport_jobs t
           LEFT JOIN app.users u ON u.uid = t.transporter_uid WHERE t.order_id = %s ORDER BY t.created_at DESC""",
        (order_id,),
    )
    order["payments"] = db.fetch_all(
        "SELECT * FROM app.payment_records WHERE order_id = %s ORDER BY created_at DESC", (order_id,)
    )
    order["disputes"] = db.fetch_all(
        "SELECT * FROM app.disputes WHERE order_id = %s ORDER BY created_at DESC", (order_id,)
    )
    return order


def list_for_user(user, limit=40, offset=0):
    lim, off = clamp_pagination(limit, offset, default_limit=40, max_limit=100)
    if user["role"] == roles.FARMER:
        return db.fetch_all(
            "SELECT * FROM app.orders WHERE farmer_uid = %s ORDER BY created_at DESC LIMIT %s OFFSET %s",
            (user["uid"], lim, off),
        )
    if user["role"] == roles.BUYER:
        return db.fetch_all(
            "SELECT * FROM app.orders WHERE buyer_uid = %s ORDER BY created_at DESC LIMIT %s OFFSET %s",
            (user["uid"], lim, off),
        )
    if user["role"] == roles.FPO:
        return db.fetch_all(
            """SELECT o.* FROM app.orders o
               WHERE EXISTS (
                   SELECT 1
                   FROM app.group_authorisations a
                   JOIN app.farmer_groups g ON g.id = a.group_id
                   WHERE a.farmer_uid = o.farmer_uid
                     AND g.operator_uid = %s
                     AND a.scope = 'respond_offers'
                     AND a.status = 'active'
               )
               ORDER BY o.created_at DESC LIMIT %s OFFSET %s""",
            (user["uid"], lim, off),
        )
    if roles.has_perm(user, "orders.view_all"):
        return db.fetch_all(
            "SELECT * FROM app.orders ORDER BY created_at DESC LIMIT %s OFFSET %s",
            (lim, off),
        )
    return []


def transition_order(user, order_id, target, note="", scheduled_for=None):
    order_id = parse_uuid(order_id, "order_id")
    with db.transaction():
        order = db.fetch_one("SELECT * FROM app.orders WHERE id = %s FOR UPDATE", (order_id,))
        if not order:
            raise NotFound(_("Order not found."))
        side = _party_side(user, order)
        if not (side is not None or roles.has_perm(user, "orders.manage")):
            raise Forbidden(_("You do not have permission to update this order."))
        if order["status"] == "completed":
            raise Conflict(_("Completed orders cannot be changed."))
        if target not in ORDER_TRANSITIONS.get(order["status"], set()):
            raise Conflict(_("This order status change is not allowed."))

        sched = order["pickup_scheduled_for"]
        if scheduled_for:
            try:
                sched = datetime.fromisoformat(str(scheduled_for))
            except ValueError:
                raise ValidationFailed(_("Invalid pickup schedule date/time."))

        db.execute(
            "UPDATE app.orders SET status = %s, pickup_scheduled_for = %s, updated_at = now() WHERE id = %s",
            (target, sched, order_id),
        )
        db.execute(
            """INSERT INTO app.order_events (order_id, event_type, from_status, to_status, actor_uid, note)
               VALUES (%s, 'status_change', %s, %s, %s, %s)""",
            (order_id, order["status"], target, user["uid"], (note or "")[:500]),
        )
        audit.record(
            user["uid"],
            f"order.{target}",
            "order",
            order_id,
            {"from": order["status"], "note": note},
            on_behalf_of=order["farmer_uid"] if user["role"] == roles.FPO else None,
        )

    recipients = (
        (order["buyer_uid"],)
        if side == "farmer"
        else (order["farmer_uid"],)
        if side == "buyer"
        else (order["farmer_uid"], order["buyer_uid"])
    )
    for recipient in recipients:
        notify.notify(recipient, "order.status", {"ref": order["reference"], "status": target}, f"/orders/{order_id}/")
    return get_order(user, order_id)


def record_weighment(user, order_id, data):
    order_id = parse_uuid(order_id, "order_id")
    order = db.fetch_one("SELECT * FROM app.orders WHERE id = %s", (order_id,))
    if not order:
        raise NotFound(_("Order not found."))
    side = _party_side(user, order)
    if not (side is not None or roles.has_perm(user, "orders.manage")):
        raise Forbidden(_("You cannot record weighment for this order."))
    if order["status"] in ("cancelled", "completed"):
        raise Conflict(_("Cannot record weighment on a closed order."))
    try:
        qty = parse_quantity(data.get("measured_quantity"))
    except MoneyError:
        raise ValidationFailed(_("Enter a positive measured quantity."), {"measured_quantity": [_("Invalid quantity.")]})
    unit_id = data.get("unit_id") or order["terms_snapshot"]["rate_unit_id"]
    if not catalog.unit(unit_id):
        raise ValidationFailed(_("Invalid unit."))
    ded_raw = data.get("agreed_deductions_rupees")
    try:
        ded_paise = parse_rupees(ded_raw) if ded_raw not in (None, "") else 0
    except MoneyError:
        raise ValidationFailed(_("Invalid deduction amount."))

    wid = new_id()
    now_utc = datetime.now(timezone.utc)
    farmer_ack = now_utc if side == "farmer" else None
    buyer_ack = now_utc if side == "buyer" else None
    with db.transaction():
        db.execute(
            """INSERT INTO app.weighments (id, order_id, measured_quantity, unit_id, quality_observation,
                   agreed_deductions_paise, recorded_by, farmer_ack_at, buyer_ack_at)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)""",
            (
                wid,
                order_id,
                qty,
                unit_id,
                (data.get("quality_observation") or "").strip()[:500],
                ded_paise,
                user["uid"],
                farmer_ack,
                buyer_ack,
            ),
        )
        db.execute(
            """INSERT INTO app.order_events (order_id, event_type, actor_uid, note)
               VALUES (%s, 'weighment_recorded', %s, %s)""",
            (order_id, user["uid"], f"Measured {qty} {unit_id}"),
        )
        audit.record(
            user["uid"],
            "order.weighment",
            "order",
            order_id,
            {"weighment_id": str(wid)},
            on_behalf_of=order["farmer_uid"] if user["role"] == roles.FPO else None,
        )

    recipients = (
        (order["buyer_uid"],)
        if side == "farmer"
        else (order["farmer_uid"],)
        if side == "buyer"
        else (order["farmer_uid"], order["buyer_uid"])
    )
    for recipient in recipients:
        notify.notify(recipient, "order.weighment", {"ref": order["reference"]}, f"/orders/{order_id}/")
    return wid


def acknowledge_weighment(user, order_id, weighment_id):
    order_id = parse_uuid(order_id, "order_id")
    weighment_id = parse_uuid(weighment_id, "weighment_id")
    order = db.fetch_one("SELECT * FROM app.orders WHERE id = %s", (order_id,))
    side = _party_side(user, order) if order else None
    if not order or side is None:
        raise Forbidden(_("You cannot acknowledge this weighment."))
    col = "farmer_ack_at" if side == "farmer" else "buyer_ack_at"
    with db.transaction():
        n = db.execute(f"UPDATE app.weighments SET {col} = COALESCE({col}, now()) WHERE id = %s AND order_id = %s",
                       (weighment_id, order_id))
        if not n:
            raise NotFound(_("Weighment record not found."))
        db.execute(
            "INSERT INTO app.order_events (order_id, event_type, actor_uid, note) VALUES (%s, 'weighment_ack', %s, %s)",
            (order_id, user["uid"], f"Acknowledged by {user['role']}"),
        )
        audit.record(
            user["uid"],
            "order.weighment_ack",
            "order",
            order_id,
            {"weighment_id": str(weighment_id), "side": side},
            on_behalf_of=order["farmer_uid"] if user["role"] == roles.FPO else None,
        )


# ------------------------------------------------------------------ transport (FR-055, 2.3.4)
def assign_transport(user, order_id, data):
    order_id = parse_uuid(order_id, "order_id")
    order = db.fetch_one("SELECT * FROM app.orders WHERE id = %s", (order_id,))
    if not order:
        raise NotFound(_("Order not found."))
    if not (_is_party(user, order) or roles.has_perm(user, "transport.assign")):
        raise Forbidden(_("You cannot assign transport for this order."))
    pickup = (data.get("pickup_location") or "").strip()[:200]
    dest = (data.get("destination") or "").strip()[:200]
    if not pickup or not dest:
        raise ValidationFailed(_("Pickup location and destination are required."))
    t_uid = None
    t_username = (data.get("transporter_username") or "").strip().lower()
    if t_username:
        t_row = db.fetch_one(
            "SELECT uid FROM app.users WHERE username = %s AND role = 'transporter' AND account_status = 'active'",
            (t_username,),
        )
        if not t_row:
            raise NotFound(_("Active transporter with that username was not found."))
        t_uid = t_row["uid"]
    sched = None
    if data.get("scheduled_for"):
        try:
            sched = datetime.fromisoformat(str(data["scheduled_for"]))
        except ValueError:
            raise ValidationFailed(_("Invalid transport schedule."))
    jid = new_id()
    with db.transaction():
        db.execute(
            """INSERT INTO app.transport_jobs (id, order_id, transporter_uid, pickup_location, destination,
                   scheduled_for, vehicle_details, created_by)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s)""",
            (jid, order_id, t_uid, pickup, dest, sched, (data.get("vehicle_details") or "").strip()[:150], user["uid"]),
        )
        db.execute(
            "INSERT INTO app.order_events (order_id, event_type, actor_uid, note) VALUES (%s, 'transport_assigned', %s, %s)",
            (order_id, user["uid"], f"{pickup} -> {dest}"),
        )
        audit.record(user["uid"], "transport.assign", "transport_job", jid, {"order_id": str(order_id)})
    if t_uid:
        notify.notify(t_uid, "transport.assigned", {"ref": order["reference"]}, "/transporter/dashboard/")
    return jid


def jobs_for_transporter(transporter_uid, limit=50):
    """Transporter sees ONLY their assigned jobs and minimal pickup/destination info (2.3.4)."""
    return db.fetch_all(
        """SELECT t.id, t.order_id, t.pickup_location, t.destination, t.scheduled_for, t.vehicle_details,
                  t.status, t.created_at, o.reference AS order_reference,
                  o.terms_snapshot->>'crop_name_en' AS crop_name,
                  o.terms_snapshot->>'quantity' AS quantity,
                  o.terms_snapshot->>'rate_unit_id' AS unit_id
           FROM app.transport_jobs t
           JOIN app.orders o ON o.id = t.order_id
           WHERE t.transporter_uid = %s ORDER BY t.created_at DESC LIMIT %s""",
        (transporter_uid, limit),
    )


def update_transport_status(transporter, job_id, target):
    if transporter["role"] != roles.TRANSPORTER:
        raise Forbidden(_("Only transporters can update transport jobs."))
    job_id = parse_uuid(job_id, "job_id")
    with db.transaction():
        job = db.fetch_one("SELECT * FROM app.transport_jobs WHERE id = %s FOR UPDATE", (job_id,))
        if not job or str(job["transporter_uid"]) != str(transporter["uid"]):
            raise Forbidden(_("You can only update jobs assigned to you."))
        if target not in TRANSPORT_TRANSITIONS.get(job["status"], set()):
            raise Conflict(_("Invalid transport status transition."))
        db.execute("UPDATE app.transport_jobs SET status = %s WHERE id = %s", (target, job_id))
        db.execute(
            "INSERT INTO app.order_events (order_id, event_type, actor_uid, note) VALUES (%s, 'transport_status', %s, %s)",
            (job["order_id"], transporter["uid"], f"Transport job -> {target}"),
        )
        audit.record(transporter["uid"], f"transport.{target}", "transport_job", job_id)
    order = db.fetch_one("SELECT farmer_uid, buyer_uid, reference FROM app.orders WHERE id = %s", (job["order_id"],))
    for uid in (order["farmer_uid"], order["buyer_uid"]):
        notify.notify(uid, "order.status", {"ref": order["reference"], "status": target}, f"/orders/{job['order_id']}/")


# ------------------------------------------------------------------ payment records (FR-059..FR-064)
def declare_payment(user, order_id, data):
    """Record a self-reported external payment declaration. Never verifies automatically."""
    order_id = parse_uuid(order_id, "order_id")
    order = db.fetch_one("SELECT * FROM app.orders WHERE id = %s", (order_id,))
    if not order:
        raise NotFound(_("Order not found."))
    side = _party_side(user, order)
    if side is None:
        raise Forbidden(_("Only parties to this order can declare payments."))
    try:
        amount_paise = parse_rupees(data.get("amount_rupees"))
        if amount_paise <= 0:
            raise MoneyError("positive")
    except MoneyError:
        raise ValidationFailed(_("Enter a positive payment amount in INR."), {"amount_rupees": [_("Invalid amount.")]})
    if data.get("method") not in PAYMENT_METHODS:
        raise ValidationFailed(_("Choose a payment method."), {"method": [_("Invalid method.")]})
    try:
        paid_on = date.fromisoformat(str(data.get("paid_on")))
        if paid_on > date.today():
            raise ValueError
    except (TypeError, ValueError):
        raise ValidationFailed(_("Enter a valid payment date (not in the future)."), {"paid_on": [_("Invalid date.")]})

    note = (data.get("reference_note") or "").strip()
    if len(note) > 200 or _CARD_RE.search(note) or _SECRET_KW_RE.search(note):
        raise ValidationFailed(
            _("Do not enter card numbers, PINs, or banking passwords in the reference note."),
            {"reference_note": [_("Remove sensitive payment credentials.")]},
        )

    pid = new_id()
    with db.transaction():
        db.execute(
            """INSERT INTO app.payment_records (id, order_id, submitted_by, amount_paise, currency, paid_on,
                   method, reference_note, status)
               VALUES (%s, %s, %s, %s, %s, %s, %s, %s, 'self_reported')""",
            (pid, order_id, user["uid"], amount_paise, CURRENCY, paid_on, data["method"], note),
        )
        # Keep 'verified' if already verified; otherwise mark as self_reported (FR-062, FR-064)
        db.execute(
            """UPDATE app.orders SET payment_status = CASE WHEN payment_status = 'verified' THEN 'verified'
               ELSE 'self_reported' END, updated_at = now() WHERE id = %s""",
            (order_id,),
        )
        db.execute(
            "INSERT INTO app.order_events (order_id, event_type, actor_uid, note) VALUES (%s, 'payment_declared', %s, %s)",
            (order_id, user["uid"], f"Self-reported {data['method']} payment"),
        )
        audit.record(
            user["uid"],
            "payment.declare",
            "payment_record",
            pid,
            {"order_id": str(order_id)},
            on_behalf_of=order["farmer_uid"] if user["role"] == roles.FPO else None,
        )

    other = order["buyer_uid"] if side == "farmer" else order["farmer_uid"]
    notify.notify(other, "payment.declared", {"ref": order["reference"]}, f"/orders/{order_id}/")
    return pid


def verify_payment(staff, payment_id, decision, note=""):
    if not roles.has_perm(staff, "payment.verify"):
        raise Forbidden(_("Only finance/reconciliation staff can verify payment records."))
    payment_id = parse_uuid(payment_id, "payment_id")
    if decision not in ("verified", "rejected"):
        raise ValidationFailed(_("Invalid decision."))
    rec = db.fetch_one("SELECT * FROM app.payment_records WHERE id = %s", (payment_id,))
    if not rec or rec["status"] != "self_reported":
        raise NotFound(_("Pending payment declaration not found."))
    with db.transaction():
        db.execute(
            "UPDATE app.payment_records SET status = %s, verified_by = %s, verified_at = now() WHERE id = %s",
            (decision, staff["uid"], payment_id),
        )
        new_order_pay = "verified" if decision == "verified" else "disputed"
        db.execute("UPDATE app.orders SET payment_status = %s, updated_at = now() WHERE id = %s",
                   (new_order_pay, rec["order_id"]))
        db.execute(
            "INSERT INTO app.order_events (order_id, event_type, actor_uid, note) VALUES (%s, 'payment_reviewed', %s, %s)",
            (rec["order_id"], staff["uid"], f"Staff marked payment {decision}: {(note or '')[:200]}"),
        )
        audit.record(staff["uid"], f"payment.{decision}", "payment_record", payment_id, {"note": note})

    order = db.fetch_one("SELECT farmer_uid, buyer_uid, reference FROM app.orders WHERE id = %s", (rec["order_id"],))
    for uid in (order["farmer_uid"], order["buyer_uid"]):
        notify.notify(uid, "payment.status", {"ref": order["reference"], "status": decision}, f"/orders/{rec['order_id']}/")


def pending_payments(limit=50):
    return db.fetch_all(
        """SELECT p.*, o.reference AS order_reference, u.username AS submitted_by_username
           FROM app.payment_records p
           JOIN app.orders o ON o.id = p.order_id
           JOIN app.users u ON u.uid = p.submitted_by
           WHERE p.status = 'self_reported' ORDER BY p.created_at LIMIT %s""",
        (limit,),
    )


def staff_list_orders(staff, *, q="", status="", crop_id="", party="", date_from="", date_to="", limit=30, offset=0):
    if not roles.has_perm(staff, "orders.view_all"):
        raise Forbidden(_("You do not have permission to view orders."))
    lim, off = clamp_pagination(limit, offset, default_limit=30, max_limit=100)
    sql = [
        """SELECT o.*, fu.username AS farmer_username, fu.display_name AS farmer_name,
                  bu.username AS buyer_username, bu.display_name AS buyer_name,
                  bp.organisation_name AS buyer_org,
                  (SELECT count(*) FROM app.disputes d WHERE d.order_id = o.id AND d.status IN ('open','under_review')) AS open_disputes,
                  (SELECT count(*) FROM app.transport_jobs t WHERE t.order_id = o.id) AS transport_count
           FROM app.orders o
           JOIN app.users fu ON fu.uid = o.farmer_uid
           JOIN app.users bu ON bu.uid = o.buyer_uid
           LEFT JOIN app.buyer_profiles bp ON bp.uid = o.buyer_uid
           WHERE true"""
    ]
    params = []
    q_clean = (q or "").strip()
    if q_clean:
        like = f"%{q_clean}%"
        sql.append("AND (o.reference ILIKE %s OR o.id::text ILIKE %s)")
        params.extend([like, like])
    st = (status or "").strip()
    if st in ("confirmed", "scheduled", "ready_for_pickup", "picked_up", "delivered", "completed", "disputed", "cancelled"):
        sql.append("AND o.status = %s")
        params.append(st)
    crop = (crop_id or "").strip()
    if crop:
        sql.append("AND o.terms_snapshot->>'crop_id' = %s")
        params.append(crop)
    party_clean = (party or "").strip()
    if party_clean:
        p_like = f"%{party_clean}%"
        sql.append(
            "AND (fu.username ILIKE %s OR fu.display_name ILIKE %s OR bu.username ILIKE %s OR bu.display_name ILIKE %s)"
        )
        params.extend([p_like, p_like, p_like, p_like])
    for val, op in ((date_from, ">="), (date_to, "<=")):
        if (val or "").strip():
            try:
                parsed = date.fromisoformat(str(val).strip())
                sql.append(f"AND o.created_at::date {op} %s")
                params.append(parsed)
            except ValueError:
                pass
    sql.append("ORDER BY o.created_at DESC LIMIT %s OFFSET %s")
    params.extend([lim, off])
    return db.fetch_all(" ".join(sql), params)


def staff_list_transport_jobs(staff, *, q="", status="", date_from="", date_to="", limit=30, offset=0):
    if not (roles.has_perm(staff, "transport.view") or roles.has_perm(staff, "transport.assign")):
        raise Forbidden(_("You do not have permission to view transport jobs."))
    lim, off = clamp_pagination(limit, offset, default_limit=30, max_limit=100)
    sql = [
        """SELECT t.*, o.reference AS order_reference, o.status AS order_status,
                  o.terms_snapshot->>'crop_name_en' AS crop_name,
                  o.terms_snapshot->>'quantity' AS quantity,
                  o.terms_snapshot->>'rate_unit_id' AS rate_unit_id,
                  tu.username AS transporter_username, tu.display_name AS transporter_name,
                  tu.verification_status AS transporter_verification,
                  tp.vehicle_type AS transporter_vehicle, tp.district AS transporter_district,
                  (SELECT count(*) FROM app.weighments w WHERE w.order_id = o.id) AS weighment_count
           FROM app.transport_jobs t
           JOIN app.orders o ON o.id = t.order_id
           LEFT JOIN app.users tu ON tu.uid = t.transporter_uid
           LEFT JOIN app.transporter_profiles tp ON tp.uid = t.transporter_uid
           WHERE true"""
    ]
    params = []
    q_clean = (q or "").strip()
    if q_clean:
        like = f"%{q_clean}%"
        sql.append(
            "AND (o.reference ILIKE %s OR o.id::text ILIKE %s OR COALESCE(tu.username, '') ILIKE %s "
            "OR t.pickup_location ILIKE %s OR t.destination ILIKE %s)"
        )
        params.extend([like, like, like, like, like])
    st = (status or "").strip()
    if st == "delayed":
        sql.append(
            "AND t.status IN ('assigned','picked_up','in_transit') "
            "AND t.scheduled_for IS NOT NULL AND t.scheduled_for < now()"
        )
    elif st in ("assigned", "picked_up", "in_transit", "delivered", "cancelled"):
        sql.append("AND t.status = %s")
        params.append(st)
    for val, op in ((date_from, ">="), (date_to, "<=")):
        if (val or "").strip():
            try:
                parsed = date.fromisoformat(str(val).strip())
                sql.append(f"AND t.created_at::date {op} %s")
                params.append(parsed)
            except ValueError:
                pass
    sql.append("ORDER BY t.created_at DESC LIMIT %s OFFSET %s")
    params.extend([lim, off])
    return db.fetch_all(" ".join(sql), params)


def staff_list_transporters(staff, limit=100):
    if not (roles.has_perm(staff, "transport.view") or roles.has_perm(staff, "transport.assign")):
        raise Forbidden(_("You do not have permission to view transporters."))
    lim, _offset = clamp_pagination(limit, 0, default_limit=100, max_limit=100)
    return db.fetch_all(
        """SELECT u.uid, u.username, u.display_name, u.verification_status, u.account_status,
                  tp.vehicle_type, tp.district, tp.state
           FROM app.users u
           LEFT JOIN app.transporter_profiles tp ON tp.uid = u.uid
           WHERE u.role = 'transporter'
           ORDER BY u.verification_status = 'approved' DESC, u.created_at DESC
           LIMIT %s""",
        (lim,),
    )


def staff_reassign_transport(staff, job_id, transporter_username, reason):
    if not roles.has_perm(staff, "transport.assign"):
        raise Forbidden(_("You do not have permission to reassign transport."))
    job_id = parse_uuid(job_id, "job_id")
    note = (reason or "").strip()[:300]
    if len(note) < 5:
        raise ValidationFailed(_("Provide a brief reason for reassigning transport (at least 5 characters)."))
    t_username = (transporter_username or "").strip().lower()
    if not t_username:
        raise ValidationFailed(_("Choose an active transporter username."))
    t_row = db.fetch_one(
        "SELECT uid FROM app.users WHERE username = %s AND role = 'transporter' AND account_status = 'active'",
        (t_username,),
    )
    if not t_row:
        raise NotFound(_("Active transporter with that username was not found."))

    with db.transaction():
        job = db.fetch_one("SELECT * FROM app.transport_jobs WHERE id = %s FOR UPDATE", (job_id,))
        if not job:
            raise NotFound(_("Transport job not found."))
        if job["status"] in ("delivered", "cancelled"):
            raise Conflict(_("Delivered or cancelled transport jobs cannot be reassigned."))
        old_uid = str(job["transporter_uid"] or "")
        db.execute("UPDATE app.transport_jobs SET transporter_uid = %s WHERE id = %s", (t_row["uid"], job_id))
        db.execute(
            "INSERT INTO app.order_events (order_id, event_type, actor_uid, note) VALUES (%s, 'transport_reassigned', %s, %s)",
            (job["order_id"], staff["uid"], f"Reassigned to {t_username}: {note}"),
        )
        audit.record(
            staff["uid"],
            "transport.reassign",
            "transport_job",
            job_id,
            {
                "order_id": str(job["order_id"]),
                "old_transporter_uid": old_uid,
                "new_transporter_uid": str(t_row["uid"]),
                "reason": note,
            },
        )
    order = db.fetch_one("SELECT reference FROM app.orders WHERE id = %s", (job["order_id"],))
    if order:
        notify.notify(t_row["uid"], "transport.assigned", {"ref": order["reference"]}, "/transporter/dashboard/")
    return job_id
