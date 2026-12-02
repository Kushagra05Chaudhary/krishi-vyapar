"""In-app notifications (authoritative, FR-065) + optional Web Push (best-effort, FR-066/072).

Notifications store a `kind` and minimal non-sensitive `params`; text is rendered at display
time in the reader's preferred language (FR-068). Push payloads contain only a generic title
and a link — no names, prices, phone numbers or negotiation details (FR-070).
"""
from __future__ import annotations

import json
import logging

from django.conf import settings
from django.utils import translation
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

from services import db
from services.ids import new_id

log = logging.getLogger(__name__)

MESSAGES = {
    "offer.new": gettext_lazy("You received a new offer for your %(crop)s listing."),
    "offer.countered": gettext_lazy("A counter-offer was made on %(crop)s. Please review it."),
    "offer.accepted": gettext_lazy("Your offer for %(crop)s was accepted. Order %(ref)s created."),
    "offer.rejected": gettext_lazy("Your offer for %(crop)s was rejected."),
    "offer.withdrawn": gettext_lazy("An offer for %(crop)s was withdrawn."),
    "offer.expiring": gettext_lazy("An offer for %(crop)s expires soon."),
    "order.created": gettext_lazy("Order %(ref)s was created."),
    "order.status": gettext_lazy("Order %(ref)s status changed to: %(status)s."),
    "order.weighment": gettext_lazy("Weighment was recorded for order %(ref)s. Please acknowledge."),
    "transport.assigned": gettext_lazy("You were assigned a transport job for order %(ref)s."),
    "payment.declared": gettext_lazy("A payment declaration was recorded for order %(ref)s."),
    "payment.status": gettext_lazy("Payment for order %(ref)s is now: %(status)s."),
    "dispute.opened": gettext_lazy("A dispute was opened on order %(ref)s."),
    "dispute.updated": gettext_lazy("Dispute on order %(ref)s was updated: %(status)s."),
    "verification.updated": gettext_lazy("Your verification status is now: %(status)s."),
    "listing.changed": gettext_lazy("A listing you made an offer on (%(crop)s) was changed."),
    "listing.moderated": gettext_lazy("Your %(crop)s listing was reviewed by a moderator: %(status)s."),
    "support.reply": gettext_lazy("Support replied to your ticket."),
}

ALLOWED_PARAM_KEYS = {"crop", "ref", "status"}


def sanitise_params(params: dict) -> dict:
    """Keep only whitelisted, short, non-sensitive params."""
    return {k: str(v)[:60] for k, v in (params or {}).items() if k in ALLOWED_PARAM_KEYS}


def render(n: dict, language: str | None = None) -> str:
    tmpl = MESSAGES.get(n["kind"])
    if not tmpl:
        return _("You have a new update.")
    params = dict(n.get("params") or {})
    with translation.override(language or translation.get_language()):
        if "status" in params:
            params["status"] = _(params["status"].replace("_", " "))
        try:
            return str(tmpl) % params
        except (KeyError, ValueError):
            return str(tmpl)


def notify(uid, kind, params=None, link=""):
    """Create the authoritative in-app record, then attempt push. Push failure never raises."""
    nid = new_id()
    clean = sanitise_params(params)
    db.execute("INSERT INTO app.notifications (id, uid, kind, params, link) VALUES (%s, %s, %s, %s, %s)",
               (nid, uid, kind, db.json(clean), link))
    try:
        send_push(uid, link)
    except Exception as exc:  # noqa: BLE001 — push must never break a transaction (NFR-REL-003)
        log.warning("push failed: %s", type(exc).__name__)
        _record_failure(uid, "webpush", type(exc).__name__)
    return nid


def _record_failure(uid, channel, error):
    try:
        db.execute("INSERT INTO app.notification_failures (uid, channel, error) VALUES (%s, %s, %s)",
                   (uid, channel, str(error)[:300]))
    except Exception:  # noqa: BLE001
        log.exception("could not record notification failure")


def push_enabled() -> bool:
    if not (settings.WEBPUSH_VAPID_PUBLIC_KEY and settings.WEBPUSH_VAPID_PRIVATE_KEY):
        return False
    try:
        import pywebpush  # noqa: F401
    except ImportError:
        return False
    return True


def send_push(uid, link):
    if not push_enabled():
        return 0
    from pywebpush import WebPushException, webpush

    subs = db.fetch_all("SELECT * FROM app.push_subscriptions WHERE uid = %s AND revoked_at IS NULL LIMIT 10", (uid,))
    payload = json.dumps({"title": "Krishi Vyapar", "body": "You have a new update.", "url": link or "/"})
    sent = 0
    for s in subs:
        try:
            webpush({"endpoint": s["endpoint"], "keys": {"p256dh": s["p256dh"], "auth": s["auth"]}},
                    payload, vapid_private_key=settings.WEBPUSH_VAPID_PRIVATE_KEY,
                    vapid_claims={"sub": settings.WEBPUSH_CONTACT}, timeout=5)
            sent += 1
        except WebPushException as exc:
            code = getattr(getattr(exc, "response", None), "status_code", None)
            if code in (404, 410):  # invalid/expired subscription cleanup (FR-069)
                db.execute("UPDATE app.push_subscriptions SET revoked_at = now(), last_error = %s WHERE id = %s",
                           (f"gone {code}", s["id"]))
            _record_failure(uid, "webpush", f"http {code}")
    return sent


def inbox(uid, limit=30, offset=0, unread_only=False):
    sql = "SELECT * FROM app.notifications WHERE uid = %s"
    if unread_only:
        sql += " AND read_at IS NULL"
    sql += " ORDER BY created_at DESC LIMIT %s OFFSET %s"
    return db.fetch_all(sql, (uid, min(limit, 100), offset))


def unread_count(uid) -> int:
    return int(db.fetch_val("SELECT count(*) FROM app.notifications WHERE uid = %s AND read_at IS NULL", (uid,)) or 0)


def mark_read(uid, notification_id=None):
    if notification_id:
        return db.execute("UPDATE app.notifications SET read_at = now() WHERE uid = %s AND id = %s AND read_at IS NULL",
                          (uid, notification_id))
    return db.execute("UPDATE app.notifications SET read_at = now() WHERE uid = %s AND read_at IS NULL", (uid,))


def register_subscription(uid, endpoint, p256dh, auth_key, user_agent=""):
    if not (endpoint or "").startswith("https://") or len(endpoint) > 1000 or not p256dh or not auth_key:
        from services.errors import ValidationFailed
        raise ValidationFailed(_("Invalid push subscription."))
    # Endpoint is unique: re-registration from another account moves it (shared family phone).
    db.execute(
        """INSERT INTO app.push_subscriptions (id, uid, endpoint, p256dh, auth, user_agent)
           VALUES (%s, %s, %s, %s, %s, %s)
           ON CONFLICT (endpoint) DO UPDATE SET uid = EXCLUDED.uid, p256dh = EXCLUDED.p256dh,
             auth = EXCLUDED.auth, revoked_at = NULL, last_error = ''""",
        (new_id(), uid, endpoint, p256dh, auth_key, (user_agent or "")[:200]))


def revoke_subscription(uid, endpoint):
    return db.execute("UPDATE app.push_subscriptions SET revoked_at = now() WHERE uid = %s AND endpoint = %s",
                      (uid, endpoint))


def failures(limit=50):
    return db.fetch_all("SELECT * FROM app.notification_failures ORDER BY id DESC LIMIT %s", (limit,))
