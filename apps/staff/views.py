from django.contrib import messages
from django.http import Http404, HttpResponse, HttpResponseForbidden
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
from apps.offers import services as offers
from apps.orders import services as orders
from apps.profiles import services as profiles
from apps.staff import services as staff_svc
from apps.support import services as support
from services import auth, db
from services.client_ip import get_client_ip
from services.errors import DomainError, Forbidden, NotFound
from services.pagination import clamp_pagination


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
    limit, offset = clamp_pagination(request.GET.get("limit", 25), request.GET.get("offset", 0), default_limit=25, max_limit=100)
    queue = profiles.verification_queue(status=status_filter, limit=limit, offset=offset)
    return render(
        request,
        "staff/verifications.html",
        {
            "queue": queue,
            "status_filter": status_filter,
            "states": profiles.VERIFICATION_STATES,
            "limit": limit,
            "offset": offset,
            "prev_offset": max(0, offset - limit),
            "next_offset": offset + limit if len(queue) == limit else None,
        },
    )


@perm_required("verification.review")
def staff_verification_detail(request, subject_uid):
    if request.method == "POST":
        try:
            profiles.decide_verification(
                request.app_user,
                subject_uid,
                request.POST.get("status"),
                request.POST.get("reason", ""),
            )
            messages.success(request, _("Verification decision saved."))
            return redirect(f"/staff/verifications/{subject_uid}/")
        except Forbidden:
            return HttpResponseForbidden(render(request, "errors/403.html").content)
        except DomainError as exc:
            messages.error(request, exc.message)
    try:
        detail = profiles.verification_detail(request.app_user, subject_uid)
    except NotFound as exc:
        raise Http404(exc.message)
    return render(request, "staff/verification_detail.html", detail)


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


@perm_required("users.view")
def staff_users(request):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "recover_email":
                accounts.staff_send_recovery_email(
                    request.app_user,
                    request.POST.get("username"),
                    request.POST.get("identity_check_note"),
                    ip=get_client_ip(request),
                )
                messages.success(request, _("Password recovery email triggered and recorded in audit log."))
            elif action == "recover":
                accounts.staff_assisted_recovery(
                    request.app_user,
                    request.POST.get("username"),
                    request.POST.get("new_password"),
                    request.POST.get("identity_check_note"),
                    ip=get_client_ip(request),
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
            else:
                messages.error(request, _("Unknown action."))
            return redirect("/staff/users/")
        except Forbidden:
            return HttpResponseForbidden(render(request, "errors/403.html").content)
        except DomainError as exc:
            messages.error(request, exc.message)
        except (auth.AuthError, auth.AuthUnavailable):
            messages.error(request, _("Password recovery is temporarily unavailable."))

    q = request.GET.get("q", "")
    users = accounts.search_users(request.app_user, q=q)
    data_reqs = (
        accounts.list_data_requests(request.app_user)
        if roles.has_perm(request.app_user, "data_requests.manage")
        else []
    )
    can_manage_roles = roles.has_perm(request.app_user, "roles.manage")
    return render(
        request,
        "staff/users.html",
        {
            "users": users,
            "q": q,
            "data_requests": data_reqs,
            "can_manage_roles": can_manage_roles,
            "all_roles": roles.ROLE_LABELS if can_manage_roles else {},
            "staff_recovery_configured": auth.staff_recovery_configured(),
        },
    )


@perm_required("audit.view")
def staff_audit(request):
    if request.method == "POST":
        return HttpResponseForbidden(render(request, "errors/403.html").content)
    limit, offset = clamp_pagination(request.GET.get("limit", 50), request.GET.get("offset", 0), default_limit=50, max_limit=100)
    filters = {k: request.GET.get(k, "") for k in ("actor", "action", "entity_type", "entity_id", "date_from", "date_to", "q")}
    events = audit.list_events(
        limit=limit,
        offset=offset,
        entity_type=filters["entity_type"],
        actor=filters["actor"],
        action=filters["action"],
        entity_id=filters["entity_id"],
        date_from=filters["date_from"],
        date_to=filters["date_to"],
        q=filters["q"],
    )
    failures = notifications.failures(limit=50)
    return render(
        request,
        "staff/audit.html",
        {
            "events": events,
            "failures": failures,
            "filters": filters,
            "limit": limit,
            "offset": offset,
            "prev_offset": max(0, offset - limit),
            "next_offset": offset + limit if len(events) == limit else None,
        },
    )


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


@perm_required("orders.view_all")
def staff_orders(request):
    limit, offset = clamp_pagination(request.GET.get("limit", 25), request.GET.get("offset", 0), default_limit=25, max_limit=100)
    filters = {k: request.GET.get(k, "") for k in ("q", "status", "crop_id", "party", "date_from", "date_to")}
    rows = orders.staff_list_orders(
        request.app_user,
        q=filters["q"],
        status=filters["status"],
        crop_id=filters["crop_id"],
        party=filters["party"],
        date_from=filters["date_from"],
        date_to=filters["date_to"],
        limit=limit,
        offset=offset,
    )
    return render(
        request,
        "staff/orders.html",
        {
            "orders": rows,
            "filters": filters,
            "crops": catalog.crops(active_only=False),
            "statuses": ("confirmed", "scheduled", "ready_for_pickup", "picked_up", "delivered", "completed", "disputed", "cancelled"),
            "limit": limit,
            "offset": offset,
            "prev_offset": max(0, offset - limit),
            "next_offset": offset + limit if len(rows) == limit else None,
        },
    )


@perm_required("orders.view_all")
def staff_order_detail(request, order_id):
    if request.method == "POST":
        return HttpResponseForbidden(render(request, "errors/403.html").content)
    try:
        order = orders.get_order(request.app_user, order_id)
    except NotFound as exc:
        raise Http404(exc.message)
    return render(request, "staff/order_detail.html", {"order": order})


@perm_required("offers.view_all")
def staff_offers(request):
    limit, offset = clamp_pagination(request.GET.get("limit", 25), request.GET.get("offset", 0), default_limit=25, max_limit=100)
    filters = {k: request.GET.get(k, "") for k in ("q", "status", "party")}
    rows = offers.staff_list_offers(
        request.app_user,
        q=filters["q"],
        status=filters["status"],
        party=filters["party"],
        limit=limit,
        offset=offset,
    )
    return render(
        request,
        "staff/offers.html",
        {
            "offers": rows,
            "filters": filters,
            "statuses": ("pending", "countered", "accepted", "rejected", "withdrawn", "expired"),
            "limit": limit,
            "offset": offset,
            "prev_offset": max(0, offset - limit),
            "next_offset": offset + limit if len(rows) == limit else None,
        },
    )


@perm_required("offers.view_all")
def staff_offer_detail(request, offer_id):
    if request.method == "POST":
        return HttpResponseForbidden(render(request, "errors/403.html").content)
    try:
        offer = offers.get_offer(request.app_user, offer_id)
    except NotFound as exc:
        raise Http404(exc.message)
    parties = db.fetch_one(
        """SELECT fu.username AS farmer_username, fu.display_name AS farmer_name,
                  bu.username AS buyer_username, bu.display_name AS buyer_name
           FROM app.offers o
           JOIN app.users fu ON fu.uid = o.farmer_uid
           JOIN app.users bu ON bu.uid = o.buyer_uid
           WHERE o.id = %s""",
        (offer_id,),
    )
    listing = listings.get(offer["listing_id"])
    return render(
        request,
        "staff/offer_detail.html",
        {"offer": offer, "parties": parties or {}, "listing": listing},
    )


@perm_required("transport.view")
def staff_transport(request):
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "reassign":
                orders.staff_reassign_transport(
                    request.app_user,
                    request.POST.get("job_id"),
                    request.POST.get("transporter_username"),
                    request.POST.get("reason", ""),
                )
                messages.success(request, _("Transport job reassigned and audited."))
            elif action == "assign":
                orders.assign_transport(request.app_user, request.POST.get("order_id"), request.POST)
                messages.success(request, _("Transport job created and audited."))
            else:
                messages.error(request, _("Unknown transport action."))
            return redirect("/staff/transport/")
        except Forbidden:
            return HttpResponseForbidden(render(request, "errors/403.html").content)
        except DomainError as exc:
            messages.error(request, exc.message)

    limit, offset = clamp_pagination(request.GET.get("limit", 25), request.GET.get("offset", 0), default_limit=25, max_limit=100)
    filters = {k: request.GET.get(k, "") for k in ("q", "status", "date_from", "date_to")}
    jobs = orders.staff_list_transport_jobs(
        request.app_user,
        q=filters["q"],
        status=filters["status"],
        date_from=filters["date_from"],
        date_to=filters["date_to"],
        limit=limit,
        offset=offset,
    )
    transporters = orders.staff_list_transporters(request.app_user)
    recent_events = audit.list_events(limit=20, entity_type="transport_job")
    return render(
        request,
        "staff/transport.html",
        {
            "jobs": jobs,
            "transporters": transporters,
            "recent_events": recent_events,
            "filters": filters,
            "can_assign": roles.has_perm(request.app_user, "transport.assign"),
            "statuses": ("assigned", "picked_up", "in_transit", "delivered", "cancelled", "delayed"),
            "limit": limit,
            "offset": offset,
            "prev_offset": max(0, offset - limit),
            "next_offset": offset + limit if len(jobs) == limit else None,
        },
    )


@perm_required("profiles.view")
def staff_profiles(request):
    limit, offset = clamp_pagination(request.GET.get("limit", 25), request.GET.get("offset", 0), default_limit=25, max_limit=100)
    filters = {k: request.GET.get(k, "") for k in ("role", "verification", "q")}
    rows = profiles.staff_list_profiles(
        request.app_user,
        role=filters["role"],
        verification=filters["verification"],
        q=filters["q"],
        limit=limit,
        offset=offset,
    )
    return render(
        request,
        "staff/profiles.html",
        {
            "profiles": rows,
            "filters": filters,
            "roles_choices": [(r, roles.ROLE_LABELS[r]) for r in roles.SELF_REGISTER_ROLES],
            "states": profiles.VERIFICATION_STATES,
            "limit": limit,
            "offset": offset,
            "prev_offset": max(0, offset - limit),
            "next_offset": offset + limit if len(rows) == limit else None,
        },
    )


@perm_required("profiles.view")
def staff_profile_detail(request, uid):
    if request.method == "POST":
        try:
            profiles.staff_correct_profile(
                request.app_user,
                uid,
                request.POST,
                request.POST.get("reason", ""),
            )
            messages.success(request, _("Profile correction saved and audited."))
            return redirect(f"/staff/profiles/{uid}/")
        except Forbidden:
            return HttpResponseForbidden(render(request, "errors/403.html").content)
        except DomainError as exc:
            messages.error(request, exc.message)

    try:
        detail = profiles.staff_profile_detail(request.app_user, uid)
    except NotFound as exc:
        raise Http404(exc.message)
    detail["can_correct"] = roles.has_perm(request.app_user, "profiles.correct")
    detail["buyer_types"] = profiles.BUYER_TYPES
    return render(request, "staff/profile_detail.html", detail)


@perm_required("consents.view")
def staff_consents(request):
    if request.method == "POST":
        if request.POST.get("action") == "data_request":
            try:
                accounts.handle_data_request(
                    request.app_user,
                    request.POST.get("request_id"),
                    request.POST.get("decision"),
                    request.POST.get("note", ""),
                )
                messages.success(request, _("Data request processed."))
                return redirect("/staff/consents/")
            except Forbidden:
                return HttpResponseForbidden(render(request, "errors/403.html").content)
            except DomainError as exc:
                messages.error(request, exc.message)
        else:
            messages.error(request, _("Unknown action."))

    limit, offset = clamp_pagination(request.GET.get("limit", 25), request.GET.get("offset", 0), default_limit=25, max_limit=100)
    filters = {k: request.GET.get(k, "") for k in ("q", "consent_type", "req_status")}
    consents = accounts.staff_list_consents(
        request.app_user,
        q=filters["q"],
        consent_type=filters["consent_type"],
        limit=limit,
        offset=offset,
    )
    data_requests = accounts.staff_list_data_requests(
        request.app_user,
        status=filters["req_status"],
        q=filters["q"],
        limit=limit,
        offset=0,
    )
    return render(
        request,
        "staff/consents.html",
        {
            "consents": consents,
            "data_requests": data_requests,
            "filters": filters,
            "can_manage_requests": roles.has_perm(request.app_user, "data_requests.manage"),
            "req_statuses": ("open", "completed", "rejected"),
            "limit": limit,
            "offset": offset,
            "prev_offset": max(0, offset - limit),
            "next_offset": offset + limit if len(consents) == limit else None,
        },
    )


@perm_required("system.health")
def staff_system_health(request):
    if request.method == "POST":
        return HttpResponseForbidden(render(request, "errors/403.html").content)
    snap = staff_svc.system_health_snapshot(request.app_user)
    return render(request, "staff/system.html", {"health": snap})
