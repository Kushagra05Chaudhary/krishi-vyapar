import json

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.accounts.decorators import login_required_app
from apps.notifications import services as notifications
from services.errors import DomainError


@login_required_app
def inbox_view(request):
    uid = request.app_user["uid"]
    items = notifications.inbox(uid, limit=50)
    return render(
        request,
        "notifications/inbox.html",
        {"notifications": items, "push_enabled": notifications.push_enabled()},
    )


@require_POST
@login_required_app
def mark_read_view(request):
    nid = request.POST.get("notification_id") or None
    try:
        notifications.mark_read(request.app_user["uid"], nid)
        messages.info(request, _("Notifications marked as read."))
    except DomainError as exc:
        messages.error(request, exc.message)
    return redirect("/notifications/")


@require_POST
@login_required_app
def push_subscribe_view(request):
    try:
        data = json.loads(request.body.decode("utf-8"))
        keys = data.get("keys") or {}
        notifications.register_subscription(
            request.app_user["uid"],
            data.get("endpoint"),
            keys.get("p256dh"),
            keys.get("auth"),
            request.META.get("HTTP_USER_AGENT", ""),
        )
        return JsonResponse({"ok": True})
    except DomainError as exc:
        return JsonResponse({"error": str(exc.message)}, status=exc.status)
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)


@require_POST
@login_required_app
def push_unsubscribe_view(request):
    try:
        data = json.loads(request.body.decode("utf-8"))
        notifications.revoke_subscription(request.app_user["uid"], data.get("endpoint", ""))
        return JsonResponse({"ok": True})
    except ValueError:
        return JsonResponse({"error": "invalid"}, status=400)
