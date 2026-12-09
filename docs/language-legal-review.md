# Krishi Vyapar — Language & Legal Review (P3.5)

## 1. Translation & Localization Inventory

Measured directly across `config/settings/base.py` and `locale/*/LC_MESSAGES/django.po`:

- **Configured Languages (`settings.LANGUAGES`):**
  - Punjabi (`pa`) — `locale/pa/LC_MESSAGES/django.po`: **75** `msgid` entries, **0** untranslated (`msgstr ""`) entries.
  - Hindi (`hi`) — `locale/hi/LC_MESSAGES/django.po`: **75** `msgid` entries, **0** untranslated (`msgstr ""`) entries.
  - English (`en`) — `locale/en/LC_MESSAGES/django.po`: **1** `msgid` entry (source/default language).
- **Marathi (`mr`) Status:** Marathi is **not** configured in `settings.LANGUAGES`, and no `locale/mr/` catalog exists. Any deployment targeting Maharashtra farmers requires adding Marathi translations and verifying agricultural/legal terminology.

### Observed Untranslated / Hard-Coded Strings (Code-Level Findings)
- **Public & Marketplace Templates:**
  - `templates/transporter/dashboard.html` and `templates/transporter/profile.html` include a small number of bare English strings/attributes (`Verification`, table headers across newer staff consoles, etc.) or newly added P3 notices (`Complete Your Transporter Profile`, `Update Profile`) that have not yet been extracted with `makemessages` and translated into `hi` and `pa`.
- **Staff Portal Templates (`templates/staff/*.html`):**
  - Newly added and existing staff tables/consoles (`orders.html`, `offers.html`, `transport.html`, `profiles.html`, `consents.html`, `audit.html`, `system.html`, `users.html`, `verification_detail.html`) contain some un-wrapped table `<th>` headers (`Ref`, `Farmer`, `Buyer`, `Username`, `Name`, `Role`, `Database`, `Failures Detected`) and status labels.
- **System / API Errors:**
  - REST API error payloads in `apps/api/errors.py` and `apps/api/views.py` return English strings (`"Invalid Authorization header."`, `"Service temporarily unavailable."`, `"Not allowed"`), whereas service-layer `DomainError` messages use `_("...")`.

---

## 2. Consent, Privacy & Terms Audit Against Implemented Behavior

| Area | Implemented Behavior | User-Facing Copy Alignment |
|---|---|---|
| **Registration Consents (`templates/auth/register.html`, `apps/accounts/services.py`)** | Mandatory checkboxes `consent_terms` and `consent_privacy`; stored append-only in `app.consents` tagged with `PRIVACY_NOTICE_VERSION = "2026-12-01-draft"`. | Accurately requires explicit opt-in and records notice version and timestamp. |
| **Privacy Notice (`templates/pages/privacy.html`)** | Draft MVP notice. No Aadhaar, PAN, land records, or produce photos are collected. Staff directories (`users`, `profiles`, verification inspector) mask emails (`mask_email`). Logout stores `session_id` + `expires_at` in `app.revoked_sessions` until expiration. | **Updated in P3.5** to accurately disclose masked staff email display and temporary logout session-ID storage until token expiration. |
| **Terms of Use (`templates/pages/terms.html`)** | States platform is a digital coordination & price-discovery tool, does not replace regulated mandis or act as a payment gateway, and records accepted offers as immutable `terms_snapshot` orders (`app.orders`). | Matches `payment_records` self-reported declaration model and immutable `order_events` / `offer_versions`. |
| **Verification Messaging (`templates/auth/account.html`, `templates/transporter/profile.html`)** | Manual staff review via `/staff/verifications/` (`pending`, `approved`, `rejected`, `more_info`, `suspended`). | Explicitly states verification is a manual staff check and **not** a government endorsement. |
| **Account Closure & Data Requests (`templates/auth/account.html`, `apps/accounts/services.py::handle_data_request`)** | Completing a `closure` request sets `app.users.account_status = 'closed'`, records `closed_at = now()`, revokes active `app.push_subscriptions`, and retains user/order/audit history for lawful transaction retention. | Matches implemented closure behavior and disclosure (`transaction records may be retained as required by law`). |
| **Web Push & In-App Notifications (`apps/notifications/services.py`, `static/js/app.js`)** | Push payloads contain only `{"title": "Krishi Vyapar", "body": "You have a new update.", "url": ...}` with zero names, prices, phones, or negotiation terms; in-app notifications render dynamically in reader's `preferred_language`. | Consistent with `templates/notifications/inbox.html` and privacy expectations. |

---

## 3. Separation: Code Changes vs External Legal Review

### Completed in Code (P3.5)
1. Updated `templates/pages/privacy.html` so disclosures match actual backend storage (`session_id` + expiry in `app.revoked_sessions` on logout, masked emails in staff tools).
2. Preserved neutral draft MVP wording with zero fabricated legal or regulatory compliance claims.

### Items Requiring Qualified External Legal & Localization Review Before Commercial Launch
1. **DPDP Act 2023 Compliance Assessment:** Formal Data Fiduciary / Consent Manager assessment under India's Digital Personal Data Protection Act, 2023 (and rules), including exact consent notice versioning (`2026-12-01-draft` -> final legal version).
2. **Data Retention & Deletion Schedules:** Legal definition of exact retention windows for closed accounts, orders, `audit_events`, `login_attempts` (currently pruned >24h), and `payment_records` vs physical deletion/anonymization requests.
3. **Grievance Redressal Officer & Contact Details:** Adding statutory Grievance Officer name/contact and SLA timelines to `/privacy/` and `/help/`.
4. **APMC / Agricultural Market Regulatory Disclaimers:** Legal review of intermediary disclaimers, Mandi price provenance licensing (`licence_notes` in `app.price_sources`), and FPO authorization consent language (`fpo-auth-v1` in `apps/profiles/services.py`).
5. **Verified Vernacular Translations & Extraction:** Run `django-admin makemessages -l hi -l pa` (and `-l mr` if Marathi is added) and obtain native legal/agricultural translation review for all P1/P2/P3 strings.
