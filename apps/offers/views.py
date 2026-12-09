from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from apps.accounts import roles
from apps.accounts.decorators import login_required_app, role_required
from apps.listings import services as listings
from apps.market_prices import services as prices
from apps.offers import services as offers
from apps.orders import services as orders
from services.errors import DomainError


@role_required(roles.FARMER, roles.FPO)
def farmer_offers(request):
    if request.app_user["role"] == roles.FPO:
        my_offers = offers.list_for_fpo(request.app_user["uid"])
    else:
        my_offers = offers.list_for_farmer(request.app_user["uid"])
    return render(request, "farmer/offers.html", {"offers": my_offers})


@role_required(roles.BUYER)
def buyer_offers(request):
    my_offers = offers.list_for_buyer(request.app_user["uid"])
    return render(request, "buyer/offers.html", {"offers": my_offers})


@require_POST
@role_required(roles.BUYER)
def buyer_submit_offer(request, listing_id):
    try:
        created = offers.create_offer(
            request.app_user,
            listing_id,
            request.POST,
            idem_key=request.POST.get("idempotency_key"),
        )
        messages.success(request, _("Offer submitted."))
        return redirect(f"/buyer/offers/{created['id']}/")
    except DomainError as exc:
        messages.error(request, exc.message)
        return redirect(f"/buyer/listings/{listing_id}/")


@login_required_app
def offer_detail(request, offer_id):
    try:
        offer = offers.get_offer(request.app_user, offer_id)
    except DomainError as exc:
        raise Http404(exc.message)

    listing = listings.get(offer["listing_id"])
    ref_cmp = prices.compare_offer_to_reference(listing, offer["latest"]) if offer.get("latest") else None
    is_farmer_side = request.app_user["role"] in (roles.FARMER, roles.FPO)

    if request.method == "POST":
        action = request.POST.get("action")
        try:
            if action == "counter":
                offers.counter_offer(request.app_user, offer_id, request.POST)
                messages.success(request, _("Counter-offer sent as a new version."))
            elif action == "reject":
                offers.reject_offer(request.app_user, offer_id, request.POST.get("reason", ""))
                messages.info(request, _("Offer rejected."))
            elif action == "withdraw":
                offers.withdraw_offer(request.app_user, offer_id)
                messages.info(request, _("Offer withdrawn."))
            elif action == "accept":
                if not request.POST.get("confirm_terms"):
                    messages.error(request, _("Please confirm that you reviewed all terms and deductions."))
                    return redirect(request.path)
                order = orders.accept_offer(
                    request.app_user,
                    offer_id,
                    idem_key=request.POST.get("idempotency_key"),
                )
                messages.success(request, _("Offer accepted! Order %(ref)s created.") % {"ref": order["reference"]})
                return redirect(f"/orders/{order['id']}/")
            return redirect(request.path)
        except DomainError as exc:
            messages.error(request, exc.message)

    template = "farmer/offer_detail.html" if is_farmer_side else "buyer/offer_detail.html"
    return render(
        request,
        template,
        {
            "offer": offer,
            "listing": listing,
            "ref_cmp": ref_cmp,
            "payment_methods": offers.PAYMENT_METHODS,
            "delivery_options": offers.DELIVERY_OPTIONS,
            "can_act": (
                offer["status"] in ("pending", "countered")
                and (
                    (is_farmer_side and offer["awaiting"] == "farmer")
                    or (request.app_user["role"] == roles.BUYER and offer["awaiting"] == "buyer")
                )
            ),
        },
    )
