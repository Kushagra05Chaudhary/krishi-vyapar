from django.contrib import messages
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _

from apps.accounts import roles
from apps.accounts.decorators import role_required
from apps.listings import services as listings
from apps.offers import services as offers
from apps.orders import services as orders
from apps.profiles import services as profiles
from services.errors import DomainError


@role_required(roles.FARMER)
def farmer_dashboard(request):
    uid = request.app_user["uid"]
    profile = profiles.farmer_profile(uid)
    my_listings = listings.for_farmer(uid, limit=10)
    my_offers = offers.list_for_farmer(uid, limit=10)
    my_orders = orders.list_for_user(request.app_user, limit=10)
    pending_auths = [a for a in profiles.authorisations_for_farmer(uid) if a["status"] == "pending"]
    return render(
        request,
        "farmer/dashboard.html",
        {
            "profile": profile,
            "listings": my_listings,
            "offers": my_offers,
            "orders": my_orders,
            "pending_auths": pending_auths,
        },
    )


@role_required(roles.FARMER)
def farmer_profile_view(request):
    uid = request.app_user["uid"]
    errors = {}
    if request.method == "POST":
        action = request.POST.get("action", "profile")
        try:
            if action == "profile":
                profiles.save_farmer_profile(request.app_user, request.POST)
                messages.success(request, _("Farmer profile saved."))
            elif action == "add_farm":
                profiles.add_farm(request.app_user, request.POST)
                messages.success(request, _("Farm added."))
            elif action == "delete_farm":
                profiles.delete_farm(request.app_user, request.POST.get("farm_id"))
                messages.info(request, _("Farm removed."))
            elif action == "respond_auth":
                profiles.farmer_respond_authorisation(
                    request.app_user,
                    request.POST.get("auth_id"),
                    request.POST.get("decision") == "approve",
                )
                messages.success(request, _("FPO authorisation updated."))
            return redirect("/farmer/profile/")
        except DomainError as exc:
            errors = exc.errors
            messages.error(request, exc.message)

    return render(
        request,
        "farmer/profile.html",
        {
            "profile": profiles.farmer_profile(uid),
            "farms": profiles.farms(uid),
            "authorisations": profiles.authorisations_for_farmer(uid),
            "verification_history": profiles.verification_history(uid),
            "errors": errors,
        },
    )


@role_required(roles.BUYER)
def buyer_dashboard(request):
    uid = request.app_user["uid"]
    profile = profiles.buyer_profile(uid)
    my_offers = offers.list_for_buyer(uid, limit=10)
    my_orders = orders.list_for_user(request.app_user, limit=10)
    return render(
        request,
        "buyer/dashboard.html",
        {"profile": profile, "offers": my_offers, "orders": my_orders},
    )


@role_required(roles.BUYER)
def buyer_profile_view(request):
    uid = request.app_user["uid"]
    errors = {}
    if request.method == "POST":
        try:
            profiles.save_buyer_profile(request.app_user, request.POST)
            messages.success(request, _("Buyer profile saved. Verification is reviewed manually by staff."))
            return redirect("/buyer/profile/")
        except DomainError as exc:
            errors = exc.errors
            messages.error(request, exc.message)
    return render(
        request,
        "buyer/profile.html",
        {
            "profile": profiles.buyer_profile(uid),
            "buyer_types": profiles.BUYER_TYPES,
            "verification_history": profiles.verification_history(uid),
            "errors": errors,
        },
    )


@role_required(roles.FPO)
def fpo_dashboard(request):
    uid = request.app_user["uid"]
    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "create_group":
                profiles.create_group(
                    request.app_user,
                    request.POST.get("name"),
                    request.POST.get("district"),
                    request.POST.get("state"),
                )
                messages.success(request, _("Farmer group created."))
            elif action == "request_auth":
                profiles.request_authorisation(
                    request.app_user,
                    request.POST.get("group_id"),
                    request.POST.get("farmer_username"),
                    request.POST.get("scope"),
                )
                messages.success(request, _("Authorisation request sent. Farmer must approve before you can act."))
            return redirect("/fpo/dashboard/")
        except DomainError as exc:
            messages.error(request, exc.message)

    auth_farmers = profiles.authorised_farmers(uid, "manage_listings")
    managed_listings = []
    for f in auth_farmers:
        managed_listings.extend(listings.for_farmer(f["uid"], limit=10))
    return render(
        request,
        "fpo/dashboard.html",
        {
            "groups": profiles.groups_for_operator(uid),
            "authorisations": profiles.authorisations_for_operator(uid),
            "authorised_farmers": auth_farmers,
            "managed_listings": managed_listings,
            "orders": orders.list_for_user(request.app_user, limit=15),
        },
    )


@role_required(roles.TRANSPORTER)
def transporter_dashboard(request):
    uid = request.app_user["uid"]
    jobs = orders.jobs_for_transporter(uid)
    profile = profiles.transporter_profile(uid)
    completeness = profiles.transporter_profile_completeness(profile)
    history = profiles.verification_history(uid)
    return render(
        request,
        "transporter/dashboard.html",
        {
            "jobs": jobs,
            "profile": profile,
            "completeness": completeness,
            "verification_history": history,
        },
    )


@role_required(roles.TRANSPORTER)
def transporter_profile_view(request):
    uid = request.app_user["uid"]
    errors = {}
    if request.method == "POST":
        try:
            profiles.save_transporter_profile(request.app_user, request.POST)
            messages.success(request, _("Transporter profile saved."))
            return redirect("/transporter/profile/")
        except DomainError as exc:
            errors = exc.errors
            messages.error(request, exc.message)
    return render(
        request,
        "transporter/profile.html",
        {"profile": profiles.transporter_profile(uid), "errors": errors},
    )


@role_required(roles.FACILITATOR)
def facilitator_dashboard(request):
    if request.method == "POST":
        try:
            profiles.record_facilitation(
                request.app_user,
                request.POST.get("farmer_username"),
                request.POST.get("action"),
                request.POST.get("permission_note"),
            )
            messages.success(request, _("Assisted action recorded in the audit log."))
            return redirect("/facilitator/dashboard/")
        except DomainError as exc:
            messages.error(request, exc.message)
    return render(
        request,
        "facilitator/dashboard.html",
        {"logs": profiles.facilitation_log(request.app_user["uid"])},
    )
