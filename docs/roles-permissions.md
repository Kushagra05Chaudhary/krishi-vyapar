# Roles & Permissions Matrix

Defined in `apps/accounts/roles.py` and enforced server-side on every web view, API endpoint, and service function.

| Role | Self-Register? | Key Capabilities & Least-Privilege Boundaries |
|---|---|---|
| `farmer` | Yes | Manage own profile/farms, approve/revoke FPO authorisations, create/edit/pause/close own listings, compare/counter/reject/accept offers on own listings, manage order fulfilment/weighment/payment declarations, raise disputes/tickets. |
| `fpo_operator` | Yes | Create farmer groups, request farmer authorisation (`manage_listings`, `respond_offers`), manage listings/offers **only** for farmers with active consented authorisation. |
| `buyer` | Yes | Create buyer profile (triggers pending verification), search active listings (permitted fields only), submit structured offers once `verification_status = approved`, counter/withdraw own offers (cannot view other buyers' offers), participate in order fulfilment/payment declarations/disputes. |
| `transporter` | Yes | Maintain transporter profile, view **only** assigned `transport_jobs`, update assigned job status (`picked_up`, `in_transit`, `delivered`). |
| `facilitator` | Admin-provisioned | Record assisted onboarding actions with mandatory farmer permission note; cannot impersonate farmers or accept offers. |
| `support_agent` | Admin-provisioned | Support ticket queue, account recovery (`account.recover`), privacy data requests (`data_requests.manage`), read-only order/offer inspection (`orders.view_all`, `offers.view_all`), notification failures (`notifications.failures`), view/assign transport (`transport.view`, `transport.assign`), view/correct profiles (`profiles.view`, `profiles.correct`). Cannot mutate order status/weighments (`orders.manage`), approve verification, or view audit logs. |
| `verification_staff` | Admin-provisioned | Review verification queue (`verification.review`) and record `approved`/`rejected`/`more_info`/`suspended` with reason; view marketplace profiles (`profiles.view`). |
| `listing_moderator` | Admin-provisioned | Review listing reports & moderate listings (`listing.moderate`), maintain reference data (`reference.manage`). |
| `price_manager` | Admin-provisioned | Create price sources, enter/CSV-import/correct/retract market prices (`price.manage`), maintain reference data (`reference.manage`). |
| `dispute_officer` | Admin-provisioned | Review order disputes, add notes, resolve/reject disputes and set post-dispute order status (`dispute.manage`); read-only visibility into orders/offers/transport/profiles/consents (`orders.view_all`, `offers.view_all`, `transport.view`, `profiles.view`, `consents.view`). Cannot directly mutate orders/weighments outside dispute resolution (`orders.manage`). |
| `finance_staff` | Admin-provisioned | Verify or reject self-reported payment records (`payment.verify`), export operational reports (`reports.export`), read-only order inspection (`orders.view_all`). Cannot directly mutate order status or weighments (`orders.manage`). |
| `admin` | CLI (`provision_admin`) | All staff permissions including `orders.manage` (operational order status/weighment intervention), `audit.view`, `users.view`, `roles.manage`, `system.health`, and user account status management. |
