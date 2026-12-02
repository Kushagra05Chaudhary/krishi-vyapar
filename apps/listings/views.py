from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.accounts import roles
from apps.accounts.decorators import login_required_app, role_required
from apps.catalog import services as catalog
from apps.listings import services as listings
from apps.offers import services as offers
from apps.profiles import services as profiles
from services.errors import DomainError


def _catalog_ctx():
    return {
        "crops": catalog.crops(),
        "varieties": catalog.varieties(),
        "grades": catalog.grades(),
        "units": catalog.units(),
        "pickup_terms": listings.PICKUP_TERMS,
    }


@role_required(roles.FARMER, roles.FPO)
def listing_create(request):
    user = request.app_user
    auth_farmers = profiles.authorised_farmers(user["uid"], "manage_listings") if user["role"] == roles.FPO else []
    farmer_prof = profiles.farmer_profile(user["uid"]) if user["role"] == roles.FARMER else None
    form_data = dict(request.POST) if request.method == "POST" else {}
    # Flatten QueryDict values for template rendering
    flat = {k: (v[0] if isinstance(v, list) else v) for k, v in form_data.items()}
    if not flat and farmer_prof:
        flat = {
            "village": farmer_prof["village"],
            "district": farmer_prof["district"],
            "state": farmer_prof["state"],
        }
    preview = None
    errors = {}
    if request.method == "POST":
        step = request.POST.get("step", "preview")
        target_farmer = request.POST.get("farmer_uid") if user["role"] == roles.FPO else user["uid"]
        try:
            if step == "preview":
                clean = listings.validate(request.POST)
                preview = {
                    **clean,
                    "crop": catalog.crop(clean["crop_id"]),
                    "unit": catalog.unit(clean["unit_id"]),
                }
            else:
                publish = step == "publish"
                created = listings.create(user, request.POST, farmer_uid=target_farmer, publish=publish)
                messages.success(
                    request,
                    _("Listing published.") if publish else _("Listing saved as draft."),
                )
                return redirect(f"/farmer/listings/{created['id']}/")
        except DomainError as exc:
            errors = exc.errors
            messages.error(request, exc.message)

    return render(
        request,
        "farmer/listing_form.html",
        {
            **_catalog_ctx(),
            "form_data": flat,
            "preview": preview,
            "errors": errors,
            "auth_farmers": auth_farmers,
            "is_edit": False,
        },
    )


@role_required(roles.FARMER, roles.FPO)
def listing_detail_manage(request, listing_id):
    try:
        lst = listings.get_for_manage(request.app_user, listing_id)
    except DomainError as exc:
        raise Http404(exc.message)
    listing_offers = offers.list_for_listing(request.app_user, listing_id)
    versions = listings.versions(listing_id)
    return render(
        request,
        "farmer/listing_detail.html",
        {"listing": lst, "offers": listing_offers, "versions": versions},
    )


@role_required(roles.FARMER, roles.FPO)
def listing_edit(request, listing_id):
    try:
        lst = listings.get_for_manage(request.app_user, listing_id)
    except DomainError as exc:
        raise Http404(exc.message)
    flat = {k: lst[k] for k in lst}
    if flat.get("available_from") and hasattr(flat["available_from"], "isoformat"):
        flat["available_from"] = flat["available_from"].isoformat()
    errors = {}
    if request.method == "POST":
        flat = {k: request.POST.get(k) for k in request.POST}
        try:
            listings.update(request.app_user, listing_id, request.POST)
            messages.success(request, _("Listing updated."))
            return redirect(f"/farmer/listings/{listing_id}/")
        except DomainError as exc:
            errors = exc.errors
            messages.error(request, exc.message)
    return render(
        request,
        "farmer/listing_form.html",
        {**_catalog_ctx(), "form_data": flat, "listing": lst, "errors": errors, "is_edit": True},
    )


@require_POST
@role_required(roles.FARMER, roles.FPO)
def listing_transition(request, listing_id):
    try:
        listings.transition(request.app_user, listing_id, request.POST.get("target"))
        messages.success(request, _("Listing status updated."))
    except DomainError as exc:
        messages.error(request, exc.message)
    return redirect(f"/farmer/listings/{listing_id}/")


@login_required_app
def buyer_search(request):
    filters = {k: request.GET.get(k, "") for k in ("q", "crop_id", "variety_id", "grade_id", "district", "min_quantity", "available_by")}
    results = listings.search(filters, limit=25)
    return render(
        request,
        "buyer/search.html",
        {**_catalog_ctx(), "filters": filters, "results": results},
    )


@login_required_app
def buyer_listing_detail(request, listing_id):
    lst = listings.public_view(listing_id)
    if not lst:
        raise Http404(_("Listing not found or no longer active."))
    if request.method == "POST" and request.POST.get("action") == "report":
        try:
            listings.report(request.app_user, listing_id, request.POST.get("reason"))
            messages.success(request, _("Listing reported for moderator review."))
            return redirect(f"/buyer/listings/{listing_id}/")
        except DomainError as exc:
            messages.error(request, exc.message)
    return render(
        request,
        "buyer/listing_detail.html",
        {
            "listing": lst,
            "payment_methods": offers.PAYMENT_METHODS,
            "delivery_options": offers.DELIVERY_OPTIONS,
        },
    )
