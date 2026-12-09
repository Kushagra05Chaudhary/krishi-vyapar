from django.urls import path

from apps.api import views

urlpatterns = [
    path("health/", views.HealthView.as_view(), name="api_health"),
    path("auth/register/", views.RegisterAPIView.as_view(), name="api_register"),
    path("auth/login/", views.LoginAPIView.as_view(), name="api_login"),
    path("auth/recover/", views.PasswordResetRequestAPIView.as_view(), name="api_recover"),
    path("auth/reset-password/", views.PasswordResetConfirmAPIView.as_view(), name="api_reset_password"),
    path("auth/refresh/", views.RefreshAPIView.as_view(), name="api_refresh"),
    path("auth/logout/", views.LogoutAPIView.as_view(), name="api_logout"),
    path("auth/me/", views.MeAPIView.as_view(), name="api_me"),

    path("profiles/farmer/", views.FarmerProfileAPIView.as_view(), name="api_farmer_profile"),
    path("profiles/buyer/", views.BuyerProfileAPIView.as_view(), name="api_buyer_profile"),
    path("profiles/transporter/", views.TransporterProfileAPIView.as_view(), name="api_transporter_profile"),
    path("fpo/authorisations/", views.FPOAuthAPIView.as_view(), name="api_fpo_auth"),

    path("catalog/", views.CatalogAPIView.as_view(), name="api_catalog"),
    path("market-prices/", views.MarketPriceListCreateAPIView.as_view(), name="api_market_prices"),

    path("listings/", views.ListingsAPIView.as_view(), name="api_listings"),
    path("listings/<uuid:listing_id>/", views.ListingDetailAPIView.as_view(), name="api_listing_detail"),

    path("offers/", views.OffersAPIView.as_view(), name="api_offers"),
    path("offers/<uuid:offer_id>/", views.OfferDetailAPIView.as_view(), name="api_offer_detail"),
    path("offers/<uuid:offer_id>/<str:action>/", views.OfferActionAPIView.as_view(), name="api_offer_action"),

    path("orders/", views.OrdersAPIView.as_view(), name="api_orders"),
    path("orders/<uuid:order_id>/", views.OrderDetailAPIView.as_view(), name="api_order_detail"),
    path("orders/<uuid:order_id>/transition/", views.OrderTransitionAPIView.as_view(), name="api_order_transition"),
    path("orders/<uuid:order_id>/weighments/", views.OrderWeighmentAPIView.as_view(), name="api_order_weighments"),
    path("orders/<uuid:order_id>/payments/", views.OrderPaymentAPIView.as_view(), name="api_order_payments"),
    path("transporter/jobs/", views.TransporterJobsAPIView.as_view(), name="api_transporter_jobs"),
    path("transporter/jobs/<uuid:job_id>/status/", views.TransporterJobStatusAPIView.as_view(), name="api_transporter_job_status"),

    path("notifications/", views.NotificationsAPIView.as_view(), name="api_notifications"),
    path("notifications/devices/", views.PushDeviceAPIView.as_view(), name="api_push_devices"),

    path("support/tickets/", views.SupportTicketsAPIView.as_view(), name="api_support_tickets"),
    path("disputes/", views.DisputesAPIView.as_view(), name="api_disputes"),

    path("staff/verifications/", views.StaffVerificationAPIView.as_view(), name="api_staff_verifications"),
    path("staff/payments/<uuid:payment_id>/verify/", views.StaffPaymentVerifyAPIView.as_view(), name="api_staff_pay_verify"),
    path("staff/audit/", views.StaffAuditAPIView.as_view(), name="api_staff_audit"),
    path("staff/reports/<str:dataset>/", views.StaffReportExportAPIView.as_view(), name="api_staff_report"),
]
