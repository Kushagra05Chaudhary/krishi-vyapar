"""Support tickets and order disputes (FR-058, FR-073, FR-074)."""
from __future__ import annotations

from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.audit import services as audit
from apps.notifications import services as notify
from apps.profiles import services as profiles
from services import db
from services.errors import Conflict, Forbidden, NotFound, ValidationFailed
from services.ids import new_id, parse_uuid

TICKET_CATEGORIES = ("account", "listing", "offer", "order", "payment", "other")
TICKET_STATUSES = ("open", "in_progress", "resolved", "closed")
DISPUTE_CATEGORIES = ("weight", "quality", "delivery", "cancellation", "payment", "other")
DISPUTE_STATUSES = ("open", "under_review", "resolved", "rejected")


# ------------------------------------------------------------------ support tickets (FR-073)
def create_ticket(user, category, subject, body):
    if category not in TICKET_CATEGORIES:
        raise ValidationFailed(_("Choose a ticket category."))
    subj = (subject or "").strip()
    text = (body or "").strip()
    if len(subj) < 3 or len(subj) > 150 or len(text) < 3 or len(text) > 3000:
        raise ValidationFailed(_("Enter a subject (3-150 chars) and details (3-3000 chars)."))
    tid = new_id()
    with db.transaction():
        db.execute(
            "INSERT INTO app.support_tickets (id, uid, category, subject, body) VALUES (%s, %s, %s, %s, %s)",
            (tid, user["uid"], category, subj, text),
        )
        audit.record(user["uid"], "support_ticket.create", "support_ticket", tid, {"category": category})
    return get_ticket(user, tid)


def list_tickets(user, status=None, limit=50):
    if roles.has_perm(user, "support.manage"):
        if status:
            return db.fetch_all(
                """SELECT t.*, u.username FROM app.support_tickets t JOIN app.users u ON u.uid = t.uid
                   WHERE t.status = %s ORDER BY t.updated_at DESC LIMIT %s""",
                (status, limit),
            )
        return db.fetch_all(
            """SELECT t.*, u.username FROM app.support_tickets t JOIN app.users u ON u.uid = t.uid
               ORDER BY t.updated_at DESC LIMIT %s""",
            (limit,),
        )
    return db.fetch_all(
        "SELECT * FROM app.support_tickets WHERE uid = %s ORDER BY updated_at DESC LIMIT %s",
        (user["uid"], limit),
    )


def get_ticket(user, ticket_id):
    ticket_id = parse_uuid(ticket_id, "ticket_id")
    t = db.fetch_one(
        """SELECT t.*, u.username, u.display_name FROM app.support_tickets t
           JOIN app.users u ON u.uid = t.uid WHERE t.id = %s""",
        (ticket_id,),
    )
    if not t:
        raise NotFound(_("Support ticket not found."))
    if str(t["uid"]) != str(user["uid"]) and not roles.has_perm(user, "support.manage"):
        raise Forbidden(_("You cannot view this ticket."))
    t["replies"] = db.fetch_all(
        """SELECT r.*, u.display_name AS author_name, u.role AS author_role FROM app.ticket_replies r
           JOIN app.users u ON u.uid = r.author_uid WHERE r.ticket_id = %s ORDER BY r.id""",
        (ticket_id,),
    )
    return t


def reply_ticket(user, ticket_id, body):
    t = get_ticket(user, ticket_id)
    text = (body or "").strip()
    if not text or len(text) > 3000:
        raise ValidationFailed(_("Enter a reply (1-3000 characters)."))
    with db.transaction():
        db.execute("INSERT INTO app.ticket_replies (ticket_id, author_uid, body) VALUES (%s, %s, %s)",
                   (ticket_id, user["uid"], text))
        db.execute("UPDATE app.support_tickets SET updated_at = now() WHERE id = %s", (ticket_id,))
        audit.record(user["uid"], "support_ticket.reply", "support_ticket", ticket_id)
    if str(user["uid"]) != str(t["uid"]):
        notify.notify(t["uid"], "support.reply", {}, f"/support/{ticket_id}/")


def update_ticket_status(staff, ticket_id, status):
    if not roles.has_perm(staff, "support.manage"):
        raise Forbidden(_("Only support staff can update ticket status."))
    ticket_id = parse_uuid(ticket_id, "ticket_id")
    if status not in TICKET_STATUSES:
        raise ValidationFailed(_("Invalid ticket status."))
    with db.transaction():
        n = db.execute("UPDATE app.support_tickets SET status = %s, assigned_to = %s, updated_at = now() WHERE id = %s",
                       (status, staff["uid"], ticket_id))
        if not n:
            raise NotFound(_("Support ticket not found."))
        audit.record(staff["uid"], "support_ticket.status", "support_ticket", ticket_id, {"status": status})


# ------------------------------------------------------------------ disputes (FR-058, FR-074)
def _can_access_order_dispute(user, order) -> bool:
    if str(user["uid"]) in (str(order["farmer_uid"]), str(order["buyer_uid"])):
        return True
    if user["role"] == roles.FPO and profiles.operator_can_act(user["uid"], order["farmer_uid"], "respond_offers"):
        return True
    return roles.has_perm(user, "dispute.manage")


def open_dispute(user, order_id, category, description):
    order_id = parse_uuid(order_id, "order_id")
    if category not in DISPUTE_CATEGORIES:
        raise ValidationFailed(_("Choose a dispute category."))
    desc = (description or "").strip()
    if len(desc) < 5 or len(desc) > 3000:
        raise ValidationFailed(_("Describe the issue (5-3000 characters)."))

    with db.transaction():
        order = db.fetch_one("SELECT * FROM app.orders WHERE id = %s FOR UPDATE", (order_id,))
        if not order:
            raise NotFound(_("Order not found."))
        if not _can_access_order_dispute(user, order):
            raise Forbidden(_("You cannot open a dispute for this order."))
        if order["status"] in ("cancelled", "disputed"):
            raise Conflict(_("A dispute cannot be opened for an order in this state."))

        did = new_id()
        db.execute(
            """INSERT INTO app.disputes (id, order_id, raised_by, category, description, order_status_before)
               VALUES (%s, %s, %s, %s, %s, %s)""",
            (did, order_id, user["uid"], category, desc, order["status"]),
        )
        db.execute("UPDATE app.orders SET status = 'disputed', updated_at = now() WHERE id = %s", (order_id,))
        db.execute(
            """INSERT INTO app.order_events (order_id, event_type, from_status, to_status, actor_uid, note)
               VALUES (%s, 'dispute_opened', %s, 'disputed', %s, %s)""",
            (order_id, order["status"], user["uid"], f"Dispute ({category})"),
        )
        audit.record(user["uid"], "dispute.open", "dispute", did, {"order_id": str(order_id), "category": category})

    other = order["buyer_uid"] if str(user["uid"]) == str(order["farmer_uid"]) else order["farmer_uid"]
    notify.notify(other, "dispute.opened", {"ref": order["reference"]}, f"/disputes/{did}/")
    return get_dispute(user, did)


def get_dispute(user, dispute_id):
    dispute_id = parse_uuid(dispute_id, "dispute_id")
    d = db.fetch_one(
        """SELECT d.*, o.reference AS order_reference, o.farmer_uid, o.buyer_uid, o.status AS order_status,
                  u.username AS raised_by_username
           FROM app.disputes d
           JOIN app.orders o ON o.id = d.order_id
           JOIN app.users u ON u.uid = d.raised_by
           WHERE d.id = %s""",
        (dispute_id,),
    )
    if not d:
        raise NotFound(_("Dispute not found."))
    if not _can_access_order_dispute(user, d):
        raise Forbidden(_("You do not have permission to view this dispute."))
    d["notes"] = db.fetch_all(
        """SELECT n.*, u.display_name AS author_name, u.role AS author_role FROM app.dispute_notes n
           JOIN app.users u ON u.uid = n.author_uid WHERE n.dispute_id = %s ORDER BY n.id""",
        (dispute_id,),
    )
    return d


def list_disputes(user, status=None, limit=50):
    if roles.has_perm(user, "dispute.manage"):
        if status:
            return db.fetch_all(
                """SELECT d.*, o.reference AS order_reference FROM app.disputes d
                   JOIN app.orders o ON o.id = d.order_id WHERE d.status = %s
                   ORDER BY d.updated_at DESC LIMIT %s""",
                (status, limit),
            )
        return db.fetch_all(
            """SELECT d.*, o.reference AS order_reference FROM app.disputes d
               JOIN app.orders o ON o.id = d.order_id ORDER BY d.updated_at DESC LIMIT %s""",
            (limit,),
        )
    return db.fetch_all(
        """SELECT d.*, o.reference AS order_reference FROM app.disputes d
           JOIN app.orders o ON o.id = d.order_id
           WHERE o.farmer_uid = %s OR o.buyer_uid = %s ORDER BY d.updated_at DESC LIMIT %s""",
        (user["uid"], user["uid"], limit),
    )


def add_dispute_note(user, dispute_id, body):
    get_dispute(user, dispute_id)
    text = (body or "").strip()
    if not text or len(text) > 3000:
        raise ValidationFailed(_("Enter a note (1-3000 characters)."))
    with db.transaction():
        db.execute("INSERT INTO app.dispute_notes (dispute_id, author_uid, body) VALUES (%s, %s, %s)",
                   (dispute_id, user["uid"], text))
        db.execute("UPDATE app.disputes SET updated_at = now() WHERE id = %s", (dispute_id,))
        audit.record(user["uid"], "dispute.note", "dispute", dispute_id)


def resolve_dispute(staff, dispute_id, status, resolution, final_order_status=None):
    if not roles.has_perm(staff, "dispute.manage"):
        raise Forbidden(_("Only authorised dispute officers can resolve disputes."))
    dispute_id = parse_uuid(dispute_id, "dispute_id")
    if status not in ("under_review", "resolved", "rejected"):
        raise ValidationFailed(_("Invalid dispute status."))
    if status in ("resolved", "rejected") and len((resolution or "").strip()) < 5:
        raise ValidationFailed(_("Provide a written resolution summary."))

    with db.transaction():
        d = db.fetch_one("SELECT * FROM app.disputes WHERE id = %s FOR UPDATE", (dispute_id,))
        if not d:
            raise NotFound(_("Dispute not found."))
        order = db.fetch_one("SELECT * FROM app.orders WHERE id = %s FOR UPDATE", (d["order_id"],))
        db.execute(
            """UPDATE app.disputes SET status = %s, resolution = %s, resolved_by = %s, updated_at = now()
               WHERE id = %s""",
            (status, (resolution or "").strip()[:2000], staff["uid"], dispute_id),
        )
        if status in ("resolved", "rejected"):
            target_order_status = final_order_status or d["order_status_before"]
            if target_order_status not in ("confirmed", "scheduled", "ready_for_pickup", "picked_up",
                                           "in_transit", "delivered", "completed", "cancelled"):
                target_order_status = d["order_status_before"]
            db.execute("UPDATE app.orders SET status = %s, updated_at = now() WHERE id = %s",
                       (target_order_status, order["id"]))
            db.execute(
                """INSERT INTO app.order_events (order_id, event_type, from_status, to_status, actor_uid, note)
                   VALUES (%s, 'dispute_closed', 'disputed', %s, %s, %s)""",
                (order["id"], target_order_status, staff["uid"], (resolution or "")[:300]),
            )
        audit.record(staff["uid"], f"dispute.{status}", "dispute", dispute_id, {"order_id": str(order["id"])})

    for uid in (order["farmer_uid"], order["buyer_uid"]):
        notify.notify(uid, "dispute.updated", {"ref": order["reference"], "status": status}, f"/disputes/{dispute_id}/")
    return get_dispute(staff, dispute_id)
