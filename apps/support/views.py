from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _

from apps.accounts.decorators import login_required_app
from apps.orders import services as orders
from apps.support import services as support
from services.errors import DomainError


@login_required_app
def support_list(request):
    if request.method == "POST":
        try:
            t = support.create_ticket(
                request.app_user,
                request.POST.get("category"),
                request.POST.get("subject"),
                request.POST.get("body"),
            )
            messages.success(request, _("Support request submitted."))
            return redirect(f"/support/{t['id']}/")
        except DomainError as exc:
            messages.error(request, exc.message)

    tickets = support.list_tickets(request.app_user)
    disputes = support.list_disputes(request.app_user)
    return render(
        request,
        "support/index.html",
        {
            "tickets": tickets,
            "disputes": disputes,
            "categories": support.TICKET_CATEGORIES,
        },
    )


@login_required_app
def ticket_detail(request, ticket_id):
    try:
        t = support.get_ticket(request.app_user, ticket_id)
    except DomainError as exc:
        raise Http404(exc.message)
    if request.method == "POST":
        try:
            support.reply_ticket(request.app_user, ticket_id, request.POST.get("body"))
            messages.success(request, _("Reply sent."))
            return redirect(f"/support/{ticket_id}/")
        except DomainError as exc:
            messages.error(request, exc.message)
    return render(request, "support/ticket_detail.html", {"ticket": t})


@login_required_app
def open_dispute_view(request, order_id):
    try:
        order = orders.get_order(request.app_user, order_id)
    except DomainError as exc:
        raise Http404(exc.message)
    if request.method == "POST":
        try:
            d = support.open_dispute(
                request.app_user,
                order_id,
                request.POST.get("category"),
                request.POST.get("description"),
            )
            messages.warning(request, _("Dispute opened and order placed on dispute hold."))
            return redirect(f"/disputes/{d['id']}/")
        except DomainError as exc:
            messages.error(request, exc.message)
    return render(
        request,
        "support/open_dispute.html",
        {"order": order, "categories": support.DISPUTE_CATEGORIES},
    )


@login_required_app
def dispute_detail(request, dispute_id):
    try:
        d = support.get_dispute(request.app_user, dispute_id)
    except DomainError as exc:
        raise Http404(exc.message)
    if request.method == "POST":
        try:
            support.add_dispute_note(request.app_user, dispute_id, request.POST.get("body"))
            messages.success(request, _("Note added to dispute."))
            return redirect(f"/disputes/{dispute_id}/")
        except DomainError as exc:
            messages.error(request, exc.message)
    return render(request, "support/dispute_detail.html", {"dispute": d})
