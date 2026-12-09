import logging

import psycopg
from django.conf import settings
from django.utils import translation

from apps.accounts import roles
from apps.notifications import services as notifications
from services import db

log = logging.getLogger(__name__)


def platform(request):
    user = getattr(request, "app_user", None)
    unread = 0
    if user:
        try:
            unread = notifications.unread_count(user["uid"])
        except (db.DatabaseUnavailable, psycopg.Error) as exc:
            log.warning("unread notification count unavailable: %s", type(exc).__name__)
            unread = 0
    return {
        "app_user": user,
        "is_staff_user": roles.is_staff(user),
        "unread_notifications": unread,
        "current_lang": translation.get_language() or settings.LANGUAGE_CODE,
        "supported_languages": settings.LANGUAGES,
        "suggested_language": getattr(request, "suggested_language", None),
        "vapid_public_key": settings.WEBPUSH_VAPID_PUBLIC_KEY,
        "role_labels": roles.ROLE_LABELS,
    }
