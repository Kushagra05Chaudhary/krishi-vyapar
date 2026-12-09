from django.urls import include, path

from apps.accounts import views as acc_views
from apps.core import views as core_views
from apps.listings import views as listing_views
from apps.market_prices import views as price_views
from apps.notifications import views as notif_views
from apps.offers import views as offer_views
from apps.orders import views as order_views
from apps.profiles import views as profile_views
from apps.staff import views as staff_views
from apps.support import views as support_views

urlpatterns = [
    # Public & i18n
    path("", core_views.landing, name="landing"),
    path("language/", core_views.set_language, name="set_language"),
    path("help/", core_views.help_page, name="help"),
    path("privacy/", core_views.privacy_page, name="privacy"),
    path("terms/", core_views.terms_page, name="terms"),
    path("sw.js", core_views.service_worker, name="service_worker"),
    path("dashboard/", core_views.dashboard_redirect, name="dashboard"),

    # Auth & account
    path("auth/register/", acc_views.register_view, name="register"),
    path("auth/login/", acc_views.login_view, name="login"),
    path("auth/recover/", acc_views.recover_view, name="recover"),
    path("auth/reset-password/", acc_views.reset_password_view, name="reset_password"),
    path("auth/logout/", acc_views.logout_view, name="logout"),
    path("account/", acc_views.account_view, name="account"),

    # Farmer
    path("farmer/dashboard/", profile_views.farmer_dashboard, name="farmer_dashboard"),
    path("farmer/profile/", profile_views.farmer_profile_view, name="farmer_profile"),
    path("farmer/listings/new/", listing_views.listing_create, name="listing_create"),
    path("farmer/listings/<uuid:listing_id>/", listing_views.listing_detail_manage, name="listing_detail_manage"),
    path("farmer/listings/<uuid:listing_id>/edit/", listing_views.listing_edit, name="listing_edit"),
    path("farmer/listings/<uuid:listing_id>/transition/", listing_views.listing_transition, name="listing_transition"),
    path("farmer/offers/", offer_views.farmer_offers, name="farmer_offers"),
    path("farmer/offers/<uuid:offer_id>/", offer_views.offer_detail, name="farmer_offer_detail"),

    # Buyer
    path("buyer/dashboard/", profile_views.buyer_dashboard, name="buyer_dashboard"),
    path("buyer/profile/", profile_views.buyer_profile_view, name="buyer_profile"),
    path("buyer/search/", listing_views.buyer_search, name="buyer_search"),
    path("buyer/listings/<uuid:listing_id>/", listing_views.buyer_listing_detail, name="buyer_listing_detail"),
    path("buyer/listings/<uuid:listing_id>/offer/", offer_views.buyer_submit_offer, name="buyer_submit_offer"),
    path("buyer/offers/", offer_views.buyer_offers, name="buyer_offers"),
    path("buyer/offers/<uuid:offer_id>/", offer_views.offer_detail, name="buyer_offer_detail"),

    # FPO, Transporter, Facilitator
    path("fpo/dashboard/", profile_views.fpo_dashboard, name="fpo_dashboard"),
    path("transporter/dashboard/", profile_views.transporter_dashboard, name="transporter_dashboard"),
    path("transporter/profile/", profile_views.transporter_profile_view, name="transporter_profile"),
    path("transporter/jobs/<uuid:job_id>/status/", order_views.transporter_job_status, name="transporter_job_status"),
    path("facilitator/dashboard/", profile_views.facilitator_dashboard, name="facilitator_dashboard"),

    # Market prices
    path("prices/", price_views.price_search, name="price_search"),

    # Orders
    path("orders/", order_list := order_views.order_list, name="order_list"),
    path("orders/<uuid:order_id>/", order_views.order_detail, name="order_detail"),
    path("orders/<uuid:order_id>/dispute/", support_views.open_dispute_view, name="open_dispute"),

    # Notifications
    path("notifications/", notif_views.inbox_view, name="notifications"),
    path("notifications/read/", notif_views.mark_read_view, name="notifications_read"),
    path("notifications/push/subscribe/", notif_views.push_subscribe_view, name="push_subscribe"),
    path("notifications/push/unsubscribe/", notif_views.push_unsubscribe_view, name="push_unsubscribe"),

    # Support & Disputes
    path("support/", support_views.support_list, name="support"),
    path("support/<uuid:ticket_id>/", support_views.ticket_detail, name="ticket_detail"),
    path("disputes/<uuid:dispute_id>/", support_views.dispute_detail, name="dispute_detail"),

    # Custom Staff Portal (PostgreSQL service-backed, no Django Admin)
    path("staff/", staff_views.staff_home, name="staff_home"),
    path("staff/verifications/", staff_views.staff_verifications, name="staff_verifications"),
    path("staff/verifications/<uuid:subject_uid>/", staff_views.staff_verification_detail, name="staff_verification_detail"),
    path("staff/listings/", staff_views.staff_listings, name="staff_listings"),
    path("staff/prices/", staff_views.staff_prices, name="staff_prices"),
    path("staff/reference/", staff_views.staff_reference, name="staff_reference"),
    path("staff/orders/", staff_views.staff_orders, name="staff_orders"),
    path("staff/orders/<uuid:order_id>/", staff_views.staff_order_detail, name="staff_order_detail"),
    path("staff/offers/", staff_views.staff_offers, name="staff_offers"),
    path("staff/offers/<uuid:offer_id>/", staff_views.staff_offer_detail, name="staff_offer_detail"),
    path("staff/transport/", staff_views.staff_transport, name="staff_transport"),
    path("staff/profiles/", staff_views.staff_profiles, name="staff_profiles"),
    path("staff/profiles/<uuid:uid>/", staff_views.staff_profile_detail, name="staff_profile_detail"),
    path("staff/consents/", staff_views.staff_consents, name="staff_consents"),
    path("staff/support/", staff_views.staff_support, name="staff_support"),
    path("staff/disputes/", staff_views.staff_disputes, name="staff_disputes"),
    path("staff/payments/", staff_views.staff_payments, name="staff_payments"),
    path("staff/users/", staff_views.staff_users, name="staff_users"),
    path("staff/audit/", staff_views.staff_audit, name="staff_audit"),
    path("staff/system/", staff_views.staff_system_health, name="staff_system_health"),
    path("staff/export/", staff_views.staff_export, name="staff_export"),

    # Versioned REST API
    path("api/v1/", include("apps.api.urls")),
]
