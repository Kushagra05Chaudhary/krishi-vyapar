# ADR-0004: Authoritative In-App Notifications and Optional Browser Web Push

- **Status:** Accepted
- **Context:** Push notifications require HTTPS, browser support, and explicit permission (`FR-071`), and delivery is best-effort (`FR-072`).
- **Decision:** Persist all notifications in `app.notifications` as the authoritative source rendered in the user's preferred language (`FR-068`), and attempt standards-based Web Push (`static/js/sw.js`) only as a non-blocking side effect whose errors are logged to `app.notification_failures`.
- **Consequences:** Core marketplace transactions never fail or roll back due to push delivery errors or denied browser permissions.
