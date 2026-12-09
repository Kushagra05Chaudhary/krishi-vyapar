"""Versioned REST API views under /api/v1/."""
from datetime import date, datetime
from decimal import Decimal
from uuid import UUID

from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts import roles
from apps.accounts import services as accounts
from apps.api.permissions import HasPerm, HasRole, IsActiveAppUser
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
from services.errors import Forbidden, NotFound
from services.pagination import parse_pagination


def _clean(obj):
    if isinstance(obj, list):
        return [_clean(x) for x in obj]
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (UUID, Decimal)):
        return str(obj)
    if isinstance(obj, (datetime, date)):
        return obj.isoformat()
    return obj


class HealthView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def get(self, request):
        db_ok = True
        try:
            db.fetch_val("SELECT 1")
        except db.DatabaseUnavailable:
            db_ok = False
        return Response({"status": "ok" if db_ok else "degraded", "database": "ok" if db_ok else "unavailable"})


# ------------------------------------------------------------------ auth
class RegisterAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        d = request.data
        user = accounts.register(
            email=d.get("email"),
            username=d.get("username"),
            password=d.get("password"),
            display_name=d.get("display_name"),
            role=d.get("role"),
            language=d.get("language", "en"),
            consent_terms=bool(d.get("consent_terms")),
            consent_privacy=bool(d.get("consent_privacy")),
        )
        return Response(_clean(accounts.public_user(user)), status=status.HTTP_201_CREATED)


class LoginAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        d = request.data
        user, sess = accounts.login(d.get("identifier", ""), d.get("password", ""), ip=get_client_ip(request))
        return Response(
            {
                "access_token": sess.access_token,
                "refresh_token": sess.refresh_token,
                "expires_at": sess.expires_at,
                "user": _clean(accounts.public_user(user)),
            }
        )


class RefreshAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        rt = request.data.get("refresh_token", "")
        if not rt:
            raise auth.AuthError("refresh_token required")
        sess = auth.provider().refresh(rt)
        return Response({"access_token": sess.access_token, "refresh_token": sess.refresh_token, "expires_at": sess.expires_at})


class PasswordResetRequestAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        accounts.request_password_reset(request.data.get("identifier", ""), ip=get_client_ip(request))
        return Response({"ok": True, "message": "If an active account matches, password reset instructions have been sent."})


class PasswordResetConfirmAPIView(APIView):
    permission_classes = [permissions.AllowAny]
    authentication_classes = []

    def post(self, request):
        accounts.complete_password_reset(
            recovery_token=request.data.get("recovery_token"),
            new_password=request.data.get("new_password"),
            confirm_password=request.data.get("confirm_password"),
            ip=get_client_ip(request),
        )
        resp = Response({"ok": True, "message": "Password updated. Please sign in with your new password."})
        resp["Cache-Control"] = "no-store"
        resp["Referrer-Policy"] = "no-referrer"
        return resp


class LogoutAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def post(self, request):
        accounts.logout(request.user, getattr(request, "access_token", None))
        return Response({"ok": True})


class MeAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request):
        return Response(_clean(accounts.public_user(request.user)))

    def patch(self, request):
        if "preferred_language" in request.data:
            accounts.set_language(request.user, request.data["preferred_language"])
        return Response(_clean(accounts.public_user(accounts.get_user(request.user["uid"]))))


# ------------------------------------------------------------------ profiles & FPO
class FarmerProfileAPIView(APIView):
    permission_classes = [IsActiveAppUser, HasRole]
    allowed_roles = (roles.FARMER,)

    def get(self, request):
        return Response(_clean({"profile": profiles.farmer_profile(request.user["uid"]), "farms": profiles.farms(request.user["uid"])}))

    def put(self, request):
        prof = profiles.save_farmer_profile(request.user, request.data)
        return Response(_clean(prof))


class BuyerProfileAPIView(APIView):
    permission_classes = [IsActiveAppUser, HasRole]
    allowed_roles = (roles.BUYER,)

    def get(self, request):
        return Response(_clean(profiles.buyer_profile(request.user["uid"]) or {}))

    def put(self, request):
        return Response(_clean(profiles.save_buyer_profile(request.user, request.data)))


class TransporterProfileAPIView(APIView):
    permission_classes = [IsActiveAppUser, HasRole]
    allowed_roles = (roles.TRANSPORTER,)

    def get(self, request):
        prof = profiles.transporter_profile(request.user["uid"])
        return Response(
            _clean(
                {
                    "profile": prof,
                    "completeness": profiles.transporter_profile_completeness(prof),
                    "verification_status": request.user["verification_status"],
                }
            )
        )

    def put(self, request):
        prof = profiles.save_transporter_profile(request.user, request.data)
        return Response(
            _clean(
                {
                    "profile": prof,
                    "completeness": profiles.transporter_profile_completeness(prof),
                    "verification_status": request.user["verification_status"],
                }
            )
        )


class FPOAuthAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request):
        if request.user["role"] == roles.FARMER:
            return Response(_clean(profiles.authorisations_for_farmer(request.user["uid"])))
        if request.user["role"] == roles.FPO:
            return Response(_clean(profiles.authorisations_for_operator(request.user["uid"])))
        return Response([])

    def post(self, request):
        if request.user["role"] == roles.FPO:
            profiles.request_authorisation(
                request.user,
                request.data.get("group_id"),
                request.data.get("farmer_username"),
                request.data.get("scope"),
            )
            return Response({"ok": True}, status=status.HTTP_201_CREATED)
        if request.user["role"] == roles.FARMER:
            profiles.farmer_respond_authorisation(
                request.user,
                request.data.get("auth_id"),
                bool(request.data.get("approve")),
            )
            return Response({"ok": True})
        return Response({"error": {"code": "forbidden", "message": "Not allowed"}}, status=403)


# ------------------------------------------------------------------ catalog & prices
class CatalogAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return Response(
            _clean(
                {
                    "crops": catalog.crops(),
                    "varieties": catalog.varieties(request.GET.get("crop_id")),
                    "units": catalog.units(),
                    "grades": catalog.grades(),
                    "markets": catalog.markets(),
                }
            )
        )


class MarketPriceListCreateAPIView(APIView):
    def get_permissions(self):
        if self.request.method == "POST":
            return [IsActiveAppUser(), HasPerm()]
        return [permissions.AllowAny()]

    required_perm = "price.manage"

    def get(self, request):
        filters = {k: request.GET.get(k, "") for k in ("q", "crop_id", "market_id", "variety_id", "grade_id", "date_from", "date_to")}
        limit, offset = parse_pagination(request.GET, default_limit=40, max_limit=100)
        rows = prices.search_prices(filters, limit=limit, offset=offset)
        return Response({"results": _clean(rows)})

    def post(self, request):
        rec = prices.add_price(request.user, request.data)
        return Response(_clean(rec), status=status.HTTP_201_CREATED)


# ------------------------------------------------------------------ listings
class ListingsAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request):
        if request.GET.get("mine") == "1":
            limit, offset = parse_pagination(request.GET, default_limit=50, max_limit=100)
            rows = listings.for_farmer(request.user["uid"], limit=limit, offset=offset)
            return Response({"results": _clean(rows)})
        filters = {k: request.GET.get(k, "") for k in ("q", "crop_id", "variety_id", "grade_id", "district", "min_quantity", "available_by")}
        limit, offset = parse_pagination(request.GET, default_limit=20, max_limit=50)
        rows = listings.search(filters, limit=limit, offset=offset)
        return Response({"results": _clean(rows)})

    def post(self, request):
        created = listings.create(
            request.user,
            request.data,
            farmer_uid=request.data.get("farmer_uid"),
            publish=bool(request.data.get("publish", False)),
        )
        return Response(_clean(created), status=status.HTTP_201_CREATED)


class ListingDetailAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request, listing_id):
        try:
            row = listings.get_for_manage(request.user, listing_id)
            return Response(_clean(row))
        except (Forbidden, NotFound):
            pub = listings.public_view(listing_id)
            if not pub:
                return Response({"error": {"code": "not_found", "message": "Listing not found."}}, status=404)
            return Response(_clean(pub))

    def patch(self, request, listing_id):
        if "transition" in request.data:
            row = listings.transition(request.user, listing_id, request.data["transition"], request.data.get("reason", ""))
            return Response(_clean(row))
        row = listings.update(request.user, listing_id, request.data)
        return Response(_clean(row))


# ------------------------------------------------------------------ offers
class OffersAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request):
        limit, offset = parse_pagination(request.GET, default_limit=50, max_limit=100)
        if request.user["role"] == roles.BUYER:
            rows = offers.list_for_buyer(request.user["uid"], limit=limit, offset=offset)
        elif request.user["role"] == roles.FARMER:
            rows = offers.list_for_farmer(request.user["uid"], limit=limit, offset=offset)
        elif request.user["role"] == roles.FPO:
            rows = offers.list_for_fpo(request.user["uid"], limit=limit, offset=offset)
        elif roles.has_perm(request.user, "offers.view_all") and request.GET.get("listing_id"):
            rows = offers.list_for_listing(request.user, request.GET["listing_id"], limit=limit)
        else:
            rows = []
        return Response({"results": _clean(rows)})

    def post(self, request):
        ikey = request.headers.get("Idempotency-Key") or request.data.get("idempotency_key")
        created = offers.create_offer(request.user, request.data.get("listing_id"), request.data, idem_key=ikey)
        return Response(_clean(created), status=status.HTTP_201_CREATED)


class OfferDetailAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request, offer_id):
        return Response(_clean(offers.get_offer(request.user, offer_id)))


class OfferActionAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def post(self, request, offer_id, action):
        if action == "counter":
            return Response(_clean(offers.counter_offer(request.user, offer_id, request.data)))
        if action == "reject":
            return Response(_clean(offers.reject_offer(request.user, offer_id, request.data.get("reason", ""))))
        if action == "withdraw":
            return Response(_clean(offers.withdraw_offer(request.user, offer_id)))
        if action == "accept":
            ikey = request.headers.get("Idempotency-Key") or request.data.get("idempotency_key")
            order = orders.accept_offer(request.user, offer_id, idem_key=ikey)
            return Response(_clean(order), status=status.HTTP_201_CREATED)
        return Response({"error": {"code": "not_found", "message": "Unknown action."}}, status=404)


# ------------------------------------------------------------------ orders, weighment, transport, payments
class OrdersAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request):
        limit, offset = parse_pagination(request.GET, default_limit=40, max_limit=100)
        return Response({"results": _clean(orders.list_for_user(request.user, limit=limit, offset=offset))})


class OrderDetailAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request, order_id):
        return Response(_clean(orders.get_order(request.user, order_id)))


class OrderTransitionAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def post(self, request, order_id):
        updated = orders.transition_order(
            request.user,
            order_id,
            request.data.get("status"),
            note=request.data.get("note", ""),
            scheduled_for=request.data.get("scheduled_for"),
        )
        return Response(_clean(updated))


class OrderWeighmentAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def post(self, request, order_id):
        if request.data.get("ack_weighment_id"):
            orders.acknowledge_weighment(request.user, order_id, request.data["ack_weighment_id"])
            return Response({"ok": True})
        wid = orders.record_weighment(request.user, order_id, request.data)
        return Response({"id": str(wid)}, status=status.HTTP_201_CREATED)


class OrderPaymentAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def post(self, request, order_id):
        pid = orders.declare_payment(request.user, order_id, request.data)
        return Response({"id": str(pid), "status": "self_reported"}, status=status.HTTP_201_CREATED)


class TransporterJobsAPIView(APIView):
    permission_classes = [IsActiveAppUser, HasRole]
    allowed_roles = (roles.TRANSPORTER,)

    def get(self, request):
        limit, _offset = parse_pagination(request.GET, default_limit=50, max_limit=100)
        return Response({"results": _clean(orders.jobs_for_transporter(request.user["uid"], limit=limit))})


class TransporterJobStatusAPIView(APIView):
    permission_classes = [IsActiveAppUser, HasRole]
    allowed_roles = (roles.TRANSPORTER,)

    def post(self, request, job_id):
        orders.update_transport_status(request.user, job_id, request.data.get("status"))
        return Response({"ok": True})


# ------------------------------------------------------------------ notifications, support, disputes
class NotificationsAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request):
        limit, offset = parse_pagination(request.GET, default_limit=30, max_limit=100)
        items = notifications.inbox(
            request.user["uid"],
            limit=limit,
            offset=offset,
            unread_only=request.GET.get("unread") == "1",
        )
        for it in items:
            it["message"] = notifications.render(it, request.user.get("preferred_language"))
        return Response({"results": _clean(items), "unread": notifications.unread_count(request.user["uid"])})

    def post(self, request):
        notifications.mark_read(request.user["uid"], request.data.get("notification_id"))
        return Response({"ok": True})


class PushDeviceAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def post(self, request):
        keys = request.data.get("keys") or {}
        notifications.register_subscription(
            request.user["uid"],
            request.data.get("endpoint"),
            keys.get("p256dh"),
            keys.get("auth"),
            request.META.get("HTTP_USER_AGENT", ""),
        )
        return Response({"ok": True})

    def delete(self, request):
        notifications.revoke_subscription(request.user["uid"], request.data.get("endpoint", ""))
        return Response({"ok": True})


class SupportTicketsAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request):
        limit, _offset = parse_pagination(request.GET, default_limit=50, max_limit=100)
        return Response({"results": _clean(support.list_tickets(request.user, limit=limit))})

    def post(self, request):
        t = support.create_ticket(
            request.user,
            request.data.get("category"),
            request.data.get("subject"),
            request.data.get("body"),
        )
        return Response(_clean(t), status=status.HTTP_201_CREATED)


class DisputesAPIView(APIView):
    permission_classes = [IsActiveAppUser]

    def get(self, request):
        limit, _offset = parse_pagination(request.GET, default_limit=50, max_limit=100)
        return Response({"results": _clean(support.list_disputes(request.user, limit=limit))})

    def post(self, request):
        d = support.open_dispute(
            request.user,
            request.data.get("order_id"),
            request.data.get("category"),
            request.data.get("description"),
        )
        return Response(_clean(d), status=status.HTTP_201_CREATED)


# ------------------------------------------------------------------ staff endpoints
class StaffVerificationAPIView(APIView):
    permission_classes = [IsActiveAppUser, HasPerm]
    required_perm = "verification.review"

    def get(self, request):
        limit, offset = parse_pagination(request.GET, default_limit=50, max_limit=100)
        return Response(
            {"results": _clean(profiles.verification_queue(request.GET.get("status", "pending"), limit=limit, offset=offset))}
        )

    def post(self, request):
        profiles.decide_verification(
            request.user,
            request.data.get("subject_uid"),
            request.data.get("status"),
            request.data.get("reason", ""),
        )
        return Response({"ok": True})


class StaffPaymentVerifyAPIView(APIView):
    permission_classes = [IsActiveAppUser, HasPerm]
    required_perm = "payment.verify"

    def post(self, request, payment_id):
        orders.verify_payment(
            request.user,
            payment_id,
            request.data.get("decision"),
            request.data.get("note", ""),
        )
        return Response({"ok": True})


class StaffAuditAPIView(APIView):
    permission_classes = [IsActiveAppUser, HasPerm]
    required_perm = "audit.view"

    def get(self, request):
        limit, offset = parse_pagination(request.GET, default_limit=50, max_limit=100)
        return Response({"results": _clean(audit.list_events(limit=limit, offset=offset))})


class StaffReportExportAPIView(APIView):
    permission_classes = [IsActiveAppUser, HasPerm]
    required_perm = "reports.export"

    def get(self, request, dataset):
        filename, content = staff_svc.export_csv(request.user, dataset)
        from django.http import HttpResponse
        resp = HttpResponse(content, content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="{filename}"'
        return resp
