from django.contrib import messages
from django.http import HttpResponse
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.accounts.decorators import perm_required, role_required
from apps.audit import services as audit
from apps.catalog import services as catalog
from apps.listings import services as listings
from apps.market_prices import services as prices
from apps.notifications import services as notifications
from apps.orders import services as orders
from apps.profiles import services as profiles
from apps.staff import services as staff_svc
from apps.support import services as support
from services.errors import DomainError


@role_required(*roles.STAFF_ROLES)
def staff_home(request):
    metrics = staff_svc.dashboard_metrics(request.app_user)
    return render(request, "staff/dashboard.html", {"metrics": metrics})


@perm_required("verification.review")
def staff_verifications(request):
    if request.method == "POST":
        try:
            profiles.decide_verification(
                request.app_user,
                request.POST.get("subject_uid"),
                request.POST.get("status"),
                request.POST.get("reason", ""),
            )
            messages.success(request, _("Verification decision saved."))
            return redirect("/staff/verifications/")
        except DomainError as exc:
            messages.error(request, exc.message)
    status_filter = request.GET.get("status", "pending")
    if status_filter not in profiles.VERIFICATION_STATES:
        status_filter = "pending"
    queue = profiles.verification_queue(status=status_filter)
    return render(
        request,
        "staff/verifications.html",
        {"queue": queue, "status_filter": status_filter, "states": profiles.VERIFICATION_STATES},
    )


@perm_required("listing.moderate")
def staff_listings(request):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "moderate_listing":
                listings.transition(
                    request.app_user,
                    request.POST.get("listing_id"),
                    request.POST.get("target"),
                    request.POST.get("reason", ""),
                )
                messages.success(request, _("Listing moderation recorded."))
            elif action == "decide_report":
                listings.decide_report(
                    request.app_user,
                    request.POST.get("report_id"),
                    request.POST.get("decision"),
                    request.POST.get("note", ""),
                )
                messages.success(request, _("Report decision saved."))
            return redirect("/staff/listings/")
        except DomainError as exc:
            messages.error(request, exc.message)
    return render(
        request,
        "staff/listings.html",
        {"queue": listings.moderation_queue(), "reports": listings.open_reports()},
    )


@perm_required("price.manage")
def staff_prices(request):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "create_source":
                prices.create_source(
                    request.app_user,
                    name=request.POST.get("name"),
                    licence_notes=request.POST.get("licence_notes"),
                    retrieval_method=request.POST.get("retrieval_method"),
                    reference=request.POST.get("reference", ""),
                    is_demo=bool(request.POST.get("is_demo")),
                )
                messages.success(request, _("Price source registered."))
            elif action == "add_price":
                prices.add_price(request.app_user, request.POST)
                messages.success(request, _("Market price record added."))
            elif action == "import_csv":
                res = prices.import_csv(
                    request.app_user,
                    request.POST.get("csv_text"),
                    request.POST.get("source_id"),
                )
                messages.info(
                    request,
                    _("CSV import complete: %(ok)s added, %(bad)s failed.")
                    % {"ok": res["rows_ok"], "bad": res["rows_failed"]},
                )
            elif action == "retract":
                prices.correct_price(
                    request.app_user,
                    request.POST.get("price_id"),
                    "retracted",
                    note=request.POST.get("note", ""),
                )
                messages.warning(request, _("Price record retracted."))
            return redirect("/staff/prices/")
        except DomainError as exc:
            messages.error(request, exc.message)

    return render(
        request,
        "staff/prices.html",
        {
            "sources": prices.list_sources(),
            "recent_prices": prices.search_prices({}, limit=30),
            "import_logs": prices.import_logs(),
            "crops": catalog.crops(),
            "markets": catalog.markets(),
            "units": catalog.units(),
            "varieties": catalog.varieties(),
            "grades": catalog.grades(),
        },
    )


@perm_required("reference.manage")
def staff_reference(request):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "crop":
                catalog.upsert_crop(
                    request.app_user,
                    id=request.POST.get("id"),
                    name_en=request.POST.get("name_en"),
                    name_hi=request.POST.get("name_hi", ""),
                    name_pa=request.POST.get("name_pa", ""),
                    synonyms=request.POST.get("synonyms", ""),
                )
            elif action == "market":
                catalog.upsert_market(
                    request.app_user,
                    id=request.POST.get("id"),
                    name=request.POST.get("name"),
                    district=request.POST.get("district"),
                    state=request.POST.get("state"),
                )
            elif action == "unit":
                catalog.upsert_unit(
                    request.app_user,
                    id=request.POST.get("id"),
                    name_en=request.POST.get("name_en"),
                    kg_factor=request.POST.get("kg_factor"),
                    name_hi=request.POST.get("name_hi", ""),
                    name_pa=request.POST.get("name_pa", ""),
                )
            messages.success(request, _("Reference data updated."))
            return redirect("/staff/reference/")
        except DomainError as exc:
            messages.error(request, exc.message)
    return render(
        request,
        "staff/reference.html",
        {"crops": catalog.crops(active_only=False), "markets": catalog.markets(), "units": catalog.units()},
    )


@perm_required("support.manage")
def staff_support(request):
    if request.method == "POST":
        try:
            support.update_ticket_status(
                request.app_user,
                request.POST.get("ticket_id"),
                request.POST.get("status"),
            )
            messages.success(request, _("Ticket status updated."))
            return redirect("/staff/support/")
        except DomainError as exc:
            messages.error(request, exc.message)
    return render(
        request,
        "staff/support.html",
        {"tickets": support.list_tickets(request.app_user), "statuses": support.TICKET_STATUSES},
    )


@perm_required("dispute.manage")
def staff_disputes(request):
    if request.method == "POST":
        try:
            support.resolve_dispute(
                request.app_user,
                request.POST.get("dispute_id"),
                request.POST.get("status"),
                request.POST.get("resolution", ""),
                final_order_status=request.POST.get("final_order_status") or None,
            )
            messages.success(request, _("Dispute updated."))
            return redirect("/staff/disputes/")
        except DomainError as exc:
            messages.error(request, exc.message)
    return render(
        request,
        "staff/disputes.html",
        {"disputes": support.list_disputes(request.app_user)},
    )


@perm_required("payment.verify")
def staff_payments(request):
    if request.method == "POST":
        try:
            orders.verify_payment(
                request.app_user,
                request.POST.get("payment_id"),
                request.POST.get("decision"),
                request.POST.get("note", ""),
            )
            messages.success(request, _("Payment verification saved."))
            return redirect("/staff/payments/")
        except DomainError as exc:
            messages.error(request, exc.message)
    return render(request, "staff/payments.html", {"payments": orders.pending_payments()})


@role_required(*roles.STAFF_ROLES)
def staff_users(request):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "recover":
                accounts.staff_assisted_recovery(
                    request.app_user,
                    request.POST.get("username"),
                    request.POST.get("new_password"),
                    request.POST.get("identity_check_note"),
                )
                messages.success(request, _("Password reset recorded in audit log."))
            elif action == "role":
                accounts.change_role(request.app_user, request.POST.get("uid"), request.POST.get("role"))
                messages.success(request, _("User role updated."))
            elif action == "account_status":
                accounts.set_account_status(
                    request.app_user,
                    request.POST.get("uid"),
                    request.POST.get("status"),
                    request.POST.get("reason", ""),
                )
                messages.success(request, _("Account status updated."))
            elif action == "data_request":
                accounts.handle_data_request(
                    request.app_user,
                    request.POST.get("request_id"),
                    request.POST.get("decision"),
                    request.POST.get("note", ""),
                )
                messages.success(request, _("Data request processed."))
            return redirect("/staff/users/")
        except DomainError as exc:
            messages.error(request, exc.message)

    q = request.GET.get("q", "")
    users = accounts.search_users(q=q)
    data_reqs = accounts.list_data_requests() if roles.has_perm(request.app_user, "data_requests.manage") else []
    return render(
        request,
        "staff/users.html",
        {
            "users": users,
            "q": q,
            "data_requests": data_reqs,
            "all_roles": roles.ROLE_LABELS,
        },
    )


@perm_required("audit.view")
def staff_audit(request):
    events = audit.list_events(limit=100)
    failures = notifications.failures(limit=50)
    return render(request, "staff/audit.html", {"events": events, "failures": failures})


@require_POST
@perm_required("reports.export")
def staff_export(request):
    try:
        filename, content = staff_svc.export_csv(request.app_user, request.POST.get("dataset", ""))
        resp = HttpResponse(content, content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp
    except DomainError as exc:
        messages.error(request, exc.message)
        return redirect("/staff/")
