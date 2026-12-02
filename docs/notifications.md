# Notifications & Optional Web Push

- **Authoritative Channel (`FR-065`, `FR-072`):** Every notification event (`offer.new`, `offer.countered`, `offer.accepted`, `offer.rejected`, `offer.withdrawn`, `order.created`, `order.status`, `order.weighment`, `transport.assigned`, `payment.declared`, `payment.status`, `dispute.opened`, `dispute.updated`, `verification.updated`, `listing.changed`, `listing.moderated`, `support.reply`) writes a row to `app.notifications` containing a `kind`, a safe `link`, and whitelisted non-sensitive `params` (`crop`, `ref`, `status`).
- **Multilingual Rendering (`FR-068`):** Notification text is rendered at read time using the user's preferred language (`en`, `hi`, `pa`).
- **Optional Browser Web Push (`FR-066`, `FR-069`–`FR-071`):**
  - Service worker served at `/sw.js` with `Service-Worker-Allowed: /`.
  - Permission is requested only when the user clicks "Enable Browser Push Notifications" after viewing an explanation.
  - Push payloads contain only a generic title/body and link — no personal names, phone numbers, prices, or negotiation terms (`FR-070`).
  - HTTP 404/410 responses automatically revoke stale subscriptions in `app.push_subscriptions`.
  - Any push failure is caught, logged to `app.notification_failures`, and **never** rolls back the authoritative order or listing write (`NFR-REL-003`).
