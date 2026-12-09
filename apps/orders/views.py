from django.contrib import messages
from django.http import Http404, HttpResponseForbidden
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.accounts import roles
from apps.accounts.decorators import login_required_app, role_required
from apps.catalog import services as catalog
from apps.orders import services as orders
from services.errors import DomainError, Forbidden


@login_required_app
def order_list(request):
    my_orders = orders.list_for_user(request.app_user)
    return render(request, "orders/list.html", {"orders": my_orders})


@login_required_app
def order_detail(request, order_id):
    try:
        order = orders.get_order(request.app_user, order_id)
    except DomainError as exc:
        raise Http404(exc.message)

    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "transition":
                orders.transition_order(
                    request.app_user,
                    order_id,
                    request.POST.get("target"),
                    note=request.POST.get("note", ""),
                    scheduled_for=request.POST.get("scheduled_for") or None,
                )
                messages.success(request, _("Order status updated."))
            elif action == "weighment":
                orders.record_weighment(request.app_user, order_id, request.POST)
                messages.success(request, _("Weighment recorded."))
            elif action == "ack_weighment":
                orders.acknowledge_weighment(request.app_user, order_id, request.POST.get("weighment_id"))
                messages.success(request, _("Weighment acknowledged."))
            elif action == "transport":
                orders.assign_transport(request.app_user, order_id, request.POST)
                messages.success(request, _("Transport job recorded."))
            elif action == "payment":
                orders.declare_payment(request.app_user, order_id, request.POST)
                messages.success(request, _("Payment declaration recorded as self-reported."))
            return redirect(f"/orders/{order_id}/")
        except Forbidden:
            return HttpResponseForbidden(render(request, "errors/403.html").content)
        except DomainError as exc:
            messages.error(request, exc.message)

    allowed_next = sorted(orders.ORDER_TRANSITIONS.get(order["status"], set()))
    return render(
        request,
        "orders/detail.html",
        {
            "order": order,
            "allowed_next": allowed_next,
            "units": catalog.units(),
            "payment_methods": orders.PAYMENT_METHODS,
            "can_mutate": orders.can_mutate_order(request.app_user, order),
            "is_party": orders._party_side(request.app_user, order) is not None,
            "can_assign_transport": orders._is_party(request.app_user, order) or roles.has_perm(request.app_user, "transport.assign"),
        },
    )


@require_POST
@role_required(roles.TRANSPORTER)
def transporter_job_status(request, job_id):
    try:
        orders.update_transport_status(request.app_user, job_id, request.POST.get("target"))
        messages.success(request, _("Transport status updated."))
    except DomainError as exc:
        messages.error(request, exc.message)
    return redirect("/transporter/dashboard/")
