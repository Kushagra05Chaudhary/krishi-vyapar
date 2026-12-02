from django import template
from django.utils import translation
from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.notifications import services as notif_svc
from services.money import format_paise

register = template.Library()


@register.filter
def paise(value):
    return format_paise(value)


@register.filter
def crop_name(row):
    if not row:
        return ""
    lang = translation.get_language() or "en"
    return row.get(f"crop_name_{lang}") or row.get(f"name_{lang}") or row.get("crop_name_en") or row.get("name_en") or ""


@register.filter
def unit_name(row):
    if not row:
        return ""
    lang = translation.get_language() or "en"
    return row.get(f"unit_name_{lang}") or row.get(f"name_{lang}") or row.get("unit_name_en") or row.get("name_en") or ""


@register.filter
def role_label(role_code):
    return roles.ROLE_LABELS.get(role_code, role_code)


@register.filter
def has_perm(user, perm):
    return roles.has_perm(user, perm)


@register.filter
def notif_text(notification):
    return notif_svc.render(notification)


@register.filter
def status_badge(status):
    """Return icon + translated label + CSS variant so status is never colour-only (3.1.1)."""
    s = (status or "").lower()
    mapping = {
        "active": ("●", _("Active"), "success"),
        "approved": ("✓", _("Approved"), "success"),
        "completed": ("✓", _("Completed"), "success"),
        "verified": ("✓", _("Verified"), "success"),
        "resolved": ("✓", _("Resolved"), "success"),
        "fresh": ("●", _("Fresh"), "success"),
        "pending": ("◷", _("Pending"), "warning"),
        "pending_review": ("◷", _("Pending Review"), "warning"),
        "more_info": ("?", _("More Info Needed"), "warning"),
        "aging": ("◷", _("Aging"), "warning"),
        "self_reported": ("⚑", _("Self-Reported (Unverified)"), "warning"),
        "countered": ("⇄", _("Countered"), "info"),
        "confirmed": ("✓", _("Confirmed"), "info"),
        "scheduled": ("◷", _("Scheduled"), "info"),
        "ready_for_pickup": ("⚑", _("Ready for Pickup"), "info"),
        "picked_up": ("→", _("Picked Up"), "info"),
        "in_transit": ("→", _("In Transit"), "info"),
        "delivered": ("✓", _("Delivered"), "info"),
        "partially_reserved": ("◐", _("Partially Reserved"), "info"),
        "under_review": ("◷", _("Under Review"), "info"),
        "in_progress": ("◷", _("In Progress"), "info"),
        "open": ("●", _("Open"), "warning"),
        "draft": ("✎", _("Draft"), "neutral"),
        "paused": ("❚❚", _("Paused"), "neutral"),
        "closed": ("■", _("Closed"), "neutral"),
        "sold": ("■", _("Sold"), "neutral"),
        "withdrawn": ("✕", _("Withdrawn"), "neutral"),
        "expired": ("⌛", _("Expired"), "neutral"),
        "stale": ("⌛", _("Stale"), "danger"),
        "rejected": ("✕", _("Rejected"), "danger"),
        "suspended": ("⊘", _("Suspended"), "danger"),
        "cancelled": ("✕", _("Cancelled"), "danger"),
        "disputed": ("⚠", _("Disputed"), "danger"),
    }
    icon, label, tone = mapping.get(s, ("•", s.replace("_", " ").title(), "neutral"))
    return {"icon": icon, "label": str(label), "tone": tone}
