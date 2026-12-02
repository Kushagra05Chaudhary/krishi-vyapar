# Master Build Prompt --- Farmer-to-Market Digital Platform

> **How to use:** Give this entire prompt to your coding agent (for
> example, a repository-aware software development agent). Also provide
> the agent with `Farmer_to_Market_SRS.md`. The SRS is the requirements
> authority. This prompt explains how to execute it safely and
> completely.

------------------------------------------------------------------------

## 1. Your role and mission

Act as a senior full-stack software architect, Django engineer, Supabase/PostgreSQL specialist, security engineer, UI/UX designer, QA lead, and deployment engineer.

Your mission is to plan, design, implement, test, document, and prepare
a complete working MVP of the **Farmer-to-Market Digital Platform**,
following the supplied `Farmer_to_Market_SRS.md`.

Do not merely produce a tutorial, mock-up, static landing page, or code
snippets. Build a coherent, runnable application in the repository, with
connected frontend screens, Django backend endpoints, Supabase PostgreSQL persistence,
authentication, role-based permissions, marketplace workflows,
notifications, tests, and deployment documentation.

The platform helps farmers discover market-price information, publish
available produce, connect with verified buyers, receive and compare
offers, negotiate transparent terms, and coordinate fulfilment. It is a
multilingual, mobile-first web application intended for users who may
have limited digital literacy and may not know English.

**The SRS is the source of truth.** Read it fully before designing or
coding. Preserve its terminology, roles, functional requirements,
exclusions, and constraints. Do not silently replace requirements with
your preferred architecture. If an implementation detail is missing,
choose the safest minimal option, document the assumption, and do not
claim it was specified or approved.

## 2. Mandatory architecture and hard constraints

Implement the following architecture:

- **Backend:** Python and Django.
- **API:** Django REST Framework.
- **Only application database:** Supabase-managed PostgreSQL.
- **Authentication:** Supabase Auth email/password authentication. The browser obtains Supabase access/refresh tokens; protected API requests send the access JWT; Django verifies JWT signature, issuer, audience, and expiry using the Supabase project JWKS or a supported verification library. Django then enforces application roles and object-level permissions.
- **Database access:** Prefer Django's PostgreSQL driver/ORM and version-controlled migrations for application data. Supabase's service-role key, if used, must remain server-side and must never be exposed to browsers. Enable RLS on exposed tables and apply least-privilege policies. Django remains the authoritative business-logic layer.
- **Notifications:** In-app notification inbox is mandatory. Browser Web Push may be implemented as an optional, standards-based enhancement only if it can be delivered without introducing a paid service; document browser support, permission, HTTPS, VAPID key handling, and delivery limitations. Do not use Firebase Cloud Messaging or paid notification services. Optional standards-based browser Web Push is permitted only as a no-cost enhancement; in-app notifications remain mandatory.
- **Frontend:** Django templates, semantic HTML, Bootstrap 5, CSS, and JavaScript. Use progressive enhancement and keep the site mobile-first.
- **Deployment target:** Vercel Hobby only for an eligible non-commercial academic/demo project, subject to current Vercel terms and runtime limitations.
- **Languages:** Punjabi, Hindi, and English as proposed initial languages. Implement proper internationalisation so more languages can be added.
- **Development/testing:** Python virtual environment, Django test suite/pytest, local PostgreSQL/Supabase CLI where useful, and browser tests.

### 2.1 Strictly prohibited in this MVP

Do not add or depend on:

- Firebase services, Firestore, Firebase Storage, Firebase Authentication, Firebase Cloud Messaging, and Firebase Cloud Functions.
- A second application database or an independently maintained database outside the Supabase PostgreSQL project.
- Supabase Storage or database-stored image/document blobs in this MVP.
- Supabase Edge Functions unless a documented requirement cannot be met in Django and the user approves the change.
- Phone OTP/SMS authentication or paid phone verification.
- Paid SMS, WhatsApp Business, paid email, paid maps, or other paid third-party APIs.
- Payment gateway, escrow, payment aggregation, or in-platform fund handling.
- Redis, Celery, or a persistent background worker.
- Persistent WebSockets or a permanently running server process.
- Image/document uploads in the MVP.
- Any requirement to add a payment card or upgrade a free plan.

Do not silently introduce a paid dependency to make a feature easier. If a feature cannot be implemented within these constraints, explain the limitation and implement the documented manual or no-cost fallback.

### 2.2 Cost and plan safety

- Start with the Supabase Free plan and do not enable paid billing or add a payment card as part of implementation.
- Verify current Supabase Free plan quotas, pause/inactivity rules, backup limitations, and service availability from official documentation before deployment; do not hard-code quota values as permanent facts.
- Keep the database schema and queries efficient, and document what happens if free quotas are reached. Never promise that the service is permanently free.
- Vercel Hobby is restricted to non-commercial use under its current terms. Treat it as an academic/demo target only. Clearly warn that a commercial marketplace may need an eligible alternative hosting plan/provider.
- Vercel Functions are serverless request handlers. Do not rely on process memory, persistent local disk, long-running jobs, Redis, Celery, or long-lived WebSockets.

## 3. Start by inspecting the project

Before changing files:

1.  Inspect the entire repository, current branch, existing files,
    installed dependencies, and existing application state.
2.  Read `Farmer_to_Market_SRS.md` from beginning to end.
3.  Create a requirements traceability checklist from all functional
    requirement IDs (FR-001 through FR-085) and non-functional
    requirement IDs.
4.  Identify what already exists and what is missing.
5.  Do not overwrite user work or delete existing files without
    explaining why and obtaining approval when destructive.
6.  If the repository is empty, create the project structure below.
7.  If credentials or Supabase configuration are missing, build against
    the local PostgreSQL/Supabase CLI test configuration where possible,
    create `.env.example`, and document exactly what the owner must
    configure. Never invent real credentials.

Before coding, produce a short `docs/implementation-plan.md`
containing: - SRS interpretation and confirmed constraints. - Proposed
app modules. - PostgreSQL tables, constraints, and indexes. - Authentication/session
flow. - Security model. - Vercel deployment approach and limitations. -
Test plan. - Any assumptions and unresolved decisions.

Then proceed with implementation; do not stop after writing the plan
unless a genuinely blocking decision or missing credential prevents
progress.

## 4. Required project structure

Use a clean modular Django monolith. Adapt names if the repository
already has a consistent structure, but preserve separation of
responsibilities.

``` text
farmer_market/
├── manage.py
├── pyproject.toml
├── requirements.txt
├── vercel.json
├── .env.example
├── .gitignore
├── README.md
├── project.md
├── Farmer_to_Market_SRS.md
├── api/
│   └── index.py
├── config/
│   ├── __init__.py
│   ├── urls.py
│   ├── asgi.py
│   ├── wsgi.py
│   └── settings/
│       ├── __init__.py
│       ├── base.py
│       ├── development.py
│       ├── test.py
│       └── production.py
├── apps/
│   ├── accounts/
│   ├── profiles/
│   ├── farms/
│   ├── organisations/
│   ├── crops/
│   ├── listings/
│   ├── market_prices/
│   ├── buyers/
│   ├── offers/
│   ├── orders/
│   ├── logistics/
│   ├── payments/
│   ├── notifications/
│   ├── messaging/
│   ├── support/
│   ├── disputes/
│   ├── audit/
│   └── integrations/
├── services/
│   ├── supabase_client.py
│   ├── postgres.py
│   ├── auth.py
│   ├── web_push.py
│   ├── ids.py
│   ├── money.py
│   └── validation.py
├── templates/
│   ├── base.html
│   ├── public/
│   ├── auth/
│   ├── farmer/
│   ├── buyer/
│   ├── transporter/
│   ├── staff/
│   └── errors/
├── static/
│   ├── css/
│   ├── js/
│   ├── images/
│   └── icons/
├── locale/
│   ├── pa/
│   ├── hi/
│   └── en/
├── supabase/
│   ├── config.toml
│   └── migrations/
├── docs/
│   ├── implementation-plan.md
│   ├── architecture.md
│   ├── postgres-data-model.md
│   ├── roles-permissions.md
│   ├── api-openapi.yaml
│   ├── security.md
│   ├── notifications.md
│   ├── supabase-free-setup.md
│   ├── vercel-deployment.md
│   ├── postgres-backup-restore.md
│   ├── test-plan.md
│   ├── user-guide-farmer.md
│   ├── user-guide-buyer.md
│   └── adr/
└── tests/
```

Do not create fake Django ORM models for application data. Django
ORM/migrations may be used only if there is a clearly justified
framework-internal need and it does not become a second application
database. Prefer PostgreSQL-backed repositories and service functions for all
product data.

## 5. Authentication and account security --- implement carefully

Use Supabase Auth for email/password authentication. The application profile table stores role, display name, verification state, and other marketplace-specific attributes; Supabase Auth owns credentials and password recovery.

Implement this flow:

1. User registers/signs in using the Supabase Auth email/password flow over HTTPS.
2. Supabase Auth creates the authenticated identity and returns access and refresh tokens.
3. The browser sends the access JWT in the Authorization header for protected Django API requests.
4. Django verifies the JWT signature against the Supabase project's published JWKS and validates issuer, audience, expiry, and subject. Never trust a user ID supplied in request JSON for ownership.
5. Django loads the corresponding application profile and checks account status, role, verification state, lockout/rate limits, and object-level permissions.
6. Logout signs out through the Supabase client, clears application-managed state/cookies, and redirects to the selected-language landing page.

Security requirements:

- Supabase Auth alone manages password storage and password reset; do not store password hashes in application tables.
- Never return access tokens, refresh tokens, private profile fields, or internal account fields from unrelated APIs.
- Apply login throttling and progressive delays at the application boundary where feasible.
- Use non-revealing errors where account enumeration is a concern.
- Protect against brute force, credential stuffing, CSRF, XSS, SQL injection, IDOR, mass assignment, replay, and privilege escalation.
- Use secure, HttpOnly, SameSite cookies for server-managed session material where applicable; do not place privileged tokens in localStorage as a shortcut.
- Never put the Supabase service-role key or database password in browser code or Git. The anon/publishable key may be used in browser configuration only with RLS correctly enabled.
- Service-role access bypasses PostgreSQL RLS. Therefore every privileged operation must be authorised by Django service-layer logic.
- Enable RLS on exposed tables and configure restrictive policies as defence in depth. Test policies with representative user roles.
- Do not claim a phone number is verified merely because it was typed. No SMS OTP or phone-auth flow.
- Do not make staff/admin accounts publicly self-registerable. Provision the first administrator through a documented secure management command or Supabase dashboard process.
- Add tests for unauthenticated access, expired/invalid JWTs, role escalation, ownership violations, suspended accounts, lockout, and logout.

If Supabase Auth configuration, redirect URLs, or JWT verification settings require dashboard setup, document and test them. Do not substitute a home-made JWT system.

## 6. Supabase PostgreSQL data architecture

Supabase PostgreSQL is the only application data store. Use Django's PostgreSQL integration and migrations for the relational schema unless a documented technical reason requires Supabase's SQL migration workflow. Keep database access behind repository/service functions so views do not contain business logic.

Create relational tables for profiles, farmer/buyer profiles, organisations, memberships, farms, groups, crops and translations, varieties, units, quality grades, listings, markets, market prices and sources, offers and offer versions, orders and order events, weighments, transport jobs, payment records, notifications, push subscriptions (only if Web Push is implemented), conversations, messages, consents, verification cases, support tickets, disputes, reviews, and audit events.

Data modelling rules:

- Use UUID primary keys and foreign keys, including a profile reference to `auth.users.id`.
- Use check constraints for status values, positive quantities, non-negative prices, and valid date ranges.
- Use integer minor currency units (paise) plus currency code; never binary floating point for money.
- Use `numeric` for quantities/prices where fractional values are required, with explicit units.
- Store timestamps as UTC `timestamptz`.
- Add indexes for common farmer, buyer, crop, district, status, and date filters; use composite indexes based on measured query patterns.
- Paginate large result sets and avoid unbounded queries.
- Enable RLS on exposed tables and write explicit least-privilege policies.
- Keep service-role credentials and direct database credentials server-side only.
- Do not use Supabase Storage or store file blobs in PostgreSQL in this MVP.
- Keep accepted order snapshots and event history immutable from normal user operations.
- Use version-controlled migrations and seed scripts; test clean install and upgrade paths.

### 6.1 Critical offer acceptance transaction

Implement offer acceptance as one server-side PostgreSQL transaction:

1. Verify the Supabase JWT and farmer ownership.
2. Begin a transaction and lock the listing/inventory row with `SELECT ... FOR UPDATE`.
3. Validate listing status, offer status/expiry, quantity, unit, and available inventory.
4. Reserve quantity using a conditional update that cannot make availability negative.
5. Enforce idempotency with a unique idempotency key.
6. Create the order with an immutable snapshot of accepted terms.
7. Record order and audit events in the same transaction.
8. Commit; then attempt best-effort notification delivery.
9. If notification delivery fails, do not roll back the accepted order; retain the in-app notification and log the failure.
10. Test concurrent attempts to reserve the final available quantity.

All critical database state changes must be atomic within PostgreSQL. Do not claim external notification delivery is part of the database transaction.

## 7. User roles and permission model

Implement these roles:

-   Farmer.
-   FPO/Group Operator.
-   Buyer.
-   Transporter.
-   Field Facilitator.
-   Support Agent.
-   Verification Staff.
-   Listing Moderator.
-   Price Data Manager.
-   Dispute Officer.
-   Finance/Reconciliation Staff.
-   Administrator/Security Auditor.

Create a role-permission matrix in `docs/roles-permissions.md`. Enforce
permissions on the server for every endpoint and action. Hiding a button
in the UI is not authorisation.

Key rules:

-   Farmers manage only their own profiles and listings.
-   FPO operators act for a farmer only with recorded authorisation and
    within its scope.
-   Buyers see only listings permitted by platform visibility rules.
-   Buyers cannot see another buyer's confidential offer.
-   Transporters see only assigned job details.
-   Facilitators cannot impersonate a farmer or accept an offer without
    explicit authorisation.
-   Staff have least privilege based on job function.
-   Only authorised staff can approve verification, moderate listings,
    manage price data, resolve disputes, or inspect audit events.
-   Only designated administrators can manage roles and system
    configuration.
-   All staff decisions must be auditable.

## 8. Complete user journeys to implement

Implement the entire journey from opening the website to logout, with
real backend persistence.

### 8.1 Public landing and language

-   Mobile-first landing page.
-   Project identity and plain-language explanation.
-   Punjabi, Hindi, English selector.
-   Farmer, Buyer, Transporter, Login and Help routes.
-   Persist language selection.
-   Suggest browser language without overriding user choice.
-   Use approved translations, not machine-translated placeholder text
    in production.

### 8.2 Registration and onboarding

Farmer: - Create account with email/password. - Choose Farmer role. -
Select preferred language. - Enter name, village, district, state, and
minimum contact information. - Optional farm/crop details. - Display
verification state and help route. - Explain that phone entry is not
phone verification. - No mandatory Aadhaar, land record, bank document,
or file upload.

Buyer: - Create account and buyer profile. - Select buyer category
(trader, wholesaler, retailer, processor, institution). - Enter
organisation/business details and operating markets. - Submit for staff
review. - Restrict offer creation until verification approval, according
to policy.

FPO: - Create group/organisation record. - Invite or associate farmers
only through explicit authorisation. - Record membership scope, status,
and audit trail.

### 8.3 Farmer dashboard

Show: - Welcome and preferred language. - Verification status. - Sell
Produce / Create Listing. - My Active Listings. - Market Prices. - New
Offers. - Counter-offers. - My Orders. - Notifications. - Help and
Support. - Profile and Logout.

### 8.4 Listing creation

Fields: - Crop. - Variety, if known. - Quality/grade, if known. -
Quantity and unit. - Village/district and approximate pickup location. -
Available/harvest date. - Preferred pickup or delivery arrangement. -
Optional text notes. - No photo upload.

Validate fields and show a translated preview before publishing. Support
draft, active, paused, partially reserved, sold/closed, rejected,
expired, and withdrawn states.

### 8.5 Price discovery

-   Search crop and market.
-   Select date or range.
-   Display only real records stored in PostgreSQL.
-   Show source, market, observation date, unit, price type
    (minimum/modal/maximum where supplied), grade context, and
    freshness.
-   If no authorised data source is configured, clearly label data as
    sample/demo data or show "No verified price data available." Never
    fabricate live prices.
-   Explain that market reference prices are not guaranteed farm-gate
    prices.
-   Compare buyer offer only when units and relevant context are
    compatible.

### 8.6 Buyer discovery and offers

-   Buyer search with crop, variety, grade, quantity, district,
    availability, and listing status filters.
-   Show only permitted farmer/listing information.
-   Structured offer form with quantity, rate, currency, unit, quality
    requirements, pickup/delivery, transport responsibility/cost,
    deductions, payment method, payment timing, expiry, and notes.
-   Validate buyer verification, listing state, quantity, and units.
-   Maintain offer version history.

### 8.7 Farmer offer comparison and negotiation

Display: - Offered rate and unit. - Quantity. - Estimated gross
amount. - All known deductions. - Transport payer and cost. - Quality
and weight adjustment conditions. - Payment method and deadline. -
Delivery responsibility. - Offer expiry. - Estimated net amount and
calculation explanation.

Allow accept, reject, or counter. Require an explicit confirmation
screen in the farmer's language. Never hide fees or terms. A counter
creates a new version rather than overwriting history.

### 8.8 Order fulfilment

After acceptance: - Create immutable order snapshot. - Reserve inventory
safely. - Notify both parties. - Track accepted, scheduled, ready for
pickup, picked up, in transit, delivered, completed, cancelled, and
disputed statuses. - Record actual weighment, quality observations,
deductions, transport, delivery acknowledgement, and event history. -
Allow dispute initiation. - No uploaded photos or documents in MVP.

### 8.9 Payment records

-   No gateway or escrow.
-   Record external payment declarations only.
-   Store amount, date, method, and optional non-sensitive reference
    note.
-   Label user-submitted records as self-reported until staff
    verification.
-   Never store card numbers, UPI PINs, bank passwords, or payment
    credentials.

### 8.10 Notifications

-   In-app notification centre is authoritative.
-   browser Web Push web push is optional and permission-based.
-   Ask permission only after explaining the benefit.
-   Support foreground/background notification handling and service
    worker.
-   Register, refresh, and revoke device tokens.
-   Keep payloads minimal and non-sensitive.
-   Test unsupported browser, denied permission, expired token,
    duplicate token, logout, and browser Web Push failure.
-   Core functionality must work without push permission.

### 8.11 Logout

-   Sign out of Supabase client SDK.
-   Clear application session/cookies and local transient state.
-   Revoke/remove the current device token association where
    appropriate.
-   Redirect to public landing page.
-   Ensure protected API requests fail after logout/session expiry.

## 9. UI/UX and visual design requirements

Design for real farmers and buyers, not just a developer demo.

-   Mobile-first and responsive.
-   Simple, calm, trustworthy agricultural marketplace identity.
-   Clear visual hierarchy and large touch controls.
-   High contrast and readable font sizes.
-   Avoid dense tables on mobile; use cards and simple summaries.
-   Use icons with text labels, never icons alone for important actions.
-   Provide clear empty states, loading states, validation errors,
    success states, and offline/network failure messages.
-   Use familiar local crop names and units.
-   Keep critical forms short and split into understandable steps.
-   Explain technical/market terms in plain language.
-   Show the current language in navigation.
-   Do not use colour alone to indicate order/verification status.
-   Keep destructive actions behind confirmation.
-   Provide a clear back/cancel route.
-   Do not use fake testimonials, fake market prices, fake buyer names,
    fake partnerships, or fake activity counters.
-   Seed only clearly labelled demo data for development and
    demonstrations.
-   Ensure keyboard accessibility and semantic HTML.

Create a consistent design system: spacing scale, typography, buttons,
form controls, cards, status chips, alerts, navigation, modals, and
responsive breakpoints.

## 10. Multilingual implementation

Use Django internationalisation/localisation correctly.

-   Configure `LANGUAGES` for Punjabi (`pa`), Hindi (`hi`), and English
    (`en`).
-   Use gettext translation keys in templates, forms, validation, and
    server messages.
-   Keep translations in locale files and maintain a glossary for crops,
    varieties, grades, units, market terms, and transaction terms.
-   Persist language in cookie/session for anonymous users and profile
    for authenticated users.
-   Do not hard-code visible English strings in templates or JavaScript.
-   Translate emails/messages/notifications if any no-cost local
    mechanism is used; do not add paid messaging APIs.
-   Use Unicode-safe fonts and test Punjabi/Hindi rendering on Android.
-   Test language switching mid-form and ensure entered data is not lost
    where practical.
-   Mark translations as pending review until a fluent Punjabi/Hindi
    reviewer approves them.
-   Do not claim machine-generated translations are field-validated.

## 11. Market-price data integrity

Do not invent or scrape unauthorised market data.

-   Build an admin interface for manual price entry/import.
-   Add source registry with source name, permission/licence notes,
    retrieval method, and contact/reference.
-   Every record must have crop, market, observed date, price measure,
    amount, unit, currency, source, import timestamp, and grade/variety
    context where known.
-   Validate unit consistency and plausible numeric values.
-   Mark sample/demo data conspicuously.
-   Support correction/retraction with audit history.
-   Show stale/missing status.
-   Do not present an indicative market price as a guaranteed sale
    price.
-   Do not imply official data integration until a permitted integration
    has been configured and tested.

## 12. API design

Create a versioned API under `/api/v1/`. Use DRF serializers, permission
classes, throttles, pagination, consistent error responses, and OpenAPI
documentation.

At minimum, design endpoints for:

-   Authentication: register, login, logout, current user, profile,
    password recovery/help.
-   Language preference.
-   Farmer profiles, farms, groups, memberships, and authorisations.
-   Buyer profiles and verification status.
-   Crop, variety, unit, grade, and market reference data.
-   Listings: create, update, publish, pause, close, list, detail,
    search.
-   Market prices: search, history, staff create/import/correct.
-   Offers: create, list, detail, counter, accept, reject,
    withdraw/expire.
-   Orders: list, detail, status transition, event history.
-   Weighment and transport jobs.
-   Payment declarations and staff reconciliation.
-   Notifications: inbox, read/unread, device token
    registration/removal.
-   Conversations/messages if included in MVP scope.
-   Support tickets and disputes.
-   Staff verification, moderation, audit, and reporting.

For each endpoint document: - Method and path. - Authentication
requirement. - Allowed roles. - Input schema. - Validation rules. -
Response schema. - Error codes. - Idempotency behaviour for critical
writes. - Relevant SRS requirement IDs.

Do not expose internal PostgreSQL paths or privileged fields in API responses.

## 13. Business rules and state machines

Implement explicit, tested state transitions.

### Listing states

Draft → Pending Review (if review is required) → Active → Paused /
Partially Reserved / Sold / Closed / Expired / Withdrawn / Rejected.

### Offer states

Pending → Countered / Accepted / Rejected / Withdrawn / Expired. Each
counter creates a new version and records actor, timestamp, and terms.

### Order states

Accepted/Confirmed → Scheduled → Ready for Pickup → Picked Up → In
Transit → Delivered → Completed. Cancellation and Disputed are
controlled transitions with actor, reason, and audit record.

### Verification states

Pending → Approved / Rejected / More Information Needed / Suspended /
Appeal (if supported).

Validate all transitions in Django service functions. Do not trust
frontend status values.

## 14. Security, privacy, and legal readiness

-   Build a threat model.
-   Enforce default-deny PostgreSQL rules.
-   Test rules with PostgreSQL integration test environment.
-   Keep service credentials server-only.
-   Apply least privilege.
-   Validate every input server-side.
-   Escape output.
-   Protect CSRF and configure CORS precisely.
-   Rate-limit authentication and sensitive actions.
-   Avoid IDOR and mass-assignment vulnerabilities.
-   Record staff actions.
-   Minimise personal data.
-   Keep exact farm coordinates and contact details private by default.
-   Provide privacy notice, terms, consent records, data correction and
    account closure workflows as approved.
-   Do not require sensitive documents in the MVP.
-   Add retention/deletion handling subject to approved legal policy.
-   Document legal review required for Indian data protection, state
    APMC/agricultural marketing, e-commerce, consumer protection,
    weights/measures, tax, payment, and dispute obligations.
-   Do not represent this implementation prompt as legal advice.

## 15. Staff and admin portal

Build a protected custom staff dashboard with least-privilege role
access.

Required staff functions: - Review farmer/buyer verification. -
Approve/reject/request more information with reason. - Review and
moderate listings. - Manage crop, variety, unit, grade, market, and
translation reference data. - Enter/import/correct price records with
provenance. - View offers and order history within authorised scope. -
Review support tickets and disputes. - View browser Web Push delivery error metadata
without exposing secrets. - Review audit events. - Produce basic
operational reports.

Do not expose the built-in Django Admin as the main product data
interface if it depends on Django ORM for application data. A custom
staff portal must use the PostgreSQL repository/service layer.

## 16. Testing requirements

Create automated tests throughout development, not only at the end.

### Unit tests

-   Password hashing and verification.
-   Token verification helper.
-   Role and object permissions.
-   Quantity and unit validation.
-   Money and net-proceeds calculations.
-   Listing and offer state transitions.
-   Offer expiry.
-   Order transition rules.
-   Translation fallback.
-   Notification payload sanitisation.

### API tests

-   Every endpoint's happy path.
-   Missing/invalid/expired JWT access token.
-   Wrong role.
-   Wrong owner.
-   Suspended/pending account.
-   Invalid fields and malformed payloads.
-   Rate limiting.
-   Pagination and filtering.
-   Duplicate requests/idempotency.
-   No data leakage in response.

### PostgreSQL integration/security tests

-   Least-privilege RLS policies.
-   Users cannot read password hashes or private records.
-   Users cannot write privileged status fields directly.
-   Farmer cannot edit another farmer's listing.
-   Buyer cannot read another buyer's confidential offer.
-   Transporter can see only assigned job data.
-   Admin-only operations are protected.
-   Indexes exist for required queries.
-   Transaction concurrency test for last available quantity.
-   Integration tests for RLS policy behaviour.

### End-to-end browser tests

-   Public landing page.
-   Change language.
-   Register farmer.
-   Login.
-   Complete farmer profile.
-   Create listing.
-   Buyer registration and staff approval.
-   Buyer search.
-   Submit offer.
-   Farmer counter/accept/reject.
-   Order creation.
-   Fulfilment status updates.
-   Payment declaration.
-   In-app notification.
-   browser Web Push permission granted/denied paths.
-   Support/dispute.
-   Logout and protected-page rejection.

### Quality gates

-   Linting and formatting pass.
-   Tests pass.
-   No secrets in repository.
-   No prohibited service/dependency added.
-   No broken navigation or dead buttons.
-   All visible forms have real validation and persistence.
-   Every implemented requirement maps to at least one test or
    documented manual acceptance test.

## 17. Vercel deployment implementation

-   Read current official Vercel Python Functions/Django documentation
    before configuring deployment.
-   Create and test `api/index.py` and `vercel.json` for the current
    runtime.
-   Keep Django request handlers stateless.
-   Use environment variables for secrets and Supabase configuration.
-   Do not rely on local filesystem persistence.
-   Do not run background workers or long-running imports in a request
    function.
-   Use preview deployments for validation.
-   Provide a deployment checklist and rollback instructions.
-   Document Vercel Hobby non-commercial restrictions prominently.
-   Do not claim production deployment has succeeded unless the actual
    deployment URL and smoke tests are verified.
-   If the current Vercel runtime cannot support a required Django
    feature within constraints, document the blocker and propose a
    compatible implementation that preserves Django and the PostgreSQL-only
    database. Do not secretly switch hosts or architecture.

## 18. Required documentation

Create and maintain:

1.  `README.md` --- project overview, features, stack, setup, run,
    tests.
2.  `docs/implementation-plan.md` --- build phases and assumptions.
3.  `docs/architecture.md` --- components and data flow.
4.  `docs/postgres-data-model.md` --- every path, schema, ownership,
    indexes, read/write rules.
5.  `docs/roles-permissions.md` --- full role matrix.
6.  `docs/api-openapi.yaml` --- API contract.
7.  `docs/security.md` --- authentication, threat model, rules, secrets,
    privacy.
8.  `docs/notifications.md` --- service worker, VAPID, tokens,
    events, failure cases.
9.  `docs/supabase-free-setup.md` --- Supabase Free plan setup without
    card/billing.
10. `docs/vercel-deployment.md` --- Vercel setup, runtime limits, Hobby
    caveat.
11. `docs/postgres-backup-restore.md` --- PostgreSQL export/restore process.
12. `docs/test-plan.md` --- automated and manual tests.
13. Farmer and buyer user guides.
14. `CHANGELOG.md`.
15. Architecture Decision Records for material decisions.

Update the root README whenever setup or architecture changes. Keep
`.env.example` limited to variable names and safe placeholder values.

## 19. Environment configuration

Create `.env.example` with clear placeholders and comments. Expected
variables may include:

``` env
DJANGO_SECRET_KEY=replace-me
DJANGO_SETTINGS_MODULE=config.settings.development
DJANGO_DEBUG=True
DJANGO_ALLOWED_HOSTS=localhost,127.0.0.1
DJANGO_CSRF_TRUSTED_ORIGINS=
SUPABASE_URL=https://your-project.supabase.co
SUPABASE_ANON_KEY=replace-me
SUPABASE_SERVICE_ROLE_KEY=server-only-replace-me
DATABASE_URL=postgresql://user:password@host:5432/postgres
WEB_PUSH_VAPID_PUBLIC_KEY=optional
WEB_PUSH_VAPID_PRIVATE_KEY=server-only-optional
APP_BASE_URL=http://127.0.0.1:8000
```

Adjust variables to the chosen SDK setup. Never put service-account
private key values in frontend configuration. Supabase web config values
that are designed to be public are not equivalent to Admin SDK
credentials; document this distinction.

## 20. Implementation order and execution discipline

Build in dependency order:

**Phase A --- Foundation** - Repository inspection and implementation
plan. - Django project and settings. - PostgreSQL Admin SDK service wrapper. -
Supabase Auth email/password integration and JWT verification. - Login
throttling, roles, permissions, audit foundations. - Language framework
and responsive base layout. - PostgreSQL rules and emulator tests. -
CI/lint/test configuration.

**Phase B --- Core marketplace** - Farmer and buyer profiles. - Staff
verification. - Crop/unit/grade reference data. - Listings and
indexes. - Buyer search. - Offer creation, versions, counter-offers,
acceptance. - Inventory transaction and order snapshot.

**Phase C --- Operations** - Market-price records and admin data
entry. - Order workflow. - Weighment and delivery. - Manual payment
declarations. - Support and disputes. - Audit and basic reporting.

**Phase D --- Notifications and field readiness** - In-app inbox. - browser Web Push
web push. - Punjabi/Hindi translation review. - Accessibility and
low-bandwidth improvements. - Browser/mobile tests.

**Phase E --- Release readiness** - Full regression/security tests. -
PostgreSQL backup/restore test. - Vercel preview deployment. - Deployment
documentation. - Demo seed data clearly labelled as demo. - Acceptance
checklist and known-limitations list.

At the end of each phase: - Run tests and report actual results. -
Update requirements traceability. - Update docs and changelog. - List
completed, incomplete, blocked, and deferred items. - Do not mark a
feature complete if it is only a static UI or mock response.

## 21. Acceptance criteria

The MVP is acceptable only when all applicable items below are
demonstrated:

1.  Public landing page works on mobile and desktop.
2.  Punjabi, Hindi, and English language switching works across major
    screens.
3.  Farmer and buyer can register and sign in without SMS OTP.
4.  Supabase Auth sign-in and protected API token verification
    work.
5.  Roles and object-level permissions are enforced server-side.
6.  Staff can manually verify farmers and buyers.
7.  Farmer can create, edit, pause, and close a produce listing.
8.  Buyer can search active listings with filters.
9.  Market-price records show source, date, market, unit, and freshness.
10. Missing price data is handled honestly without invented live prices.
11. Buyer can submit structured offer terms.
12. Farmer can compare, counter, reject, and accept offers.
13. Offer versions are preserved.
14. Concurrent acceptance cannot oversell available quantity.
15. Accepted order contains immutable terms and event history.
16. Fulfilment, weighment, delivery, payment declaration, and dispute
    workflows work.
17. In-app notifications work.
18. browser Web Push web push works when supported and permitted; app still works
    when denied.
19. Logout invalidates the application session and protected APIs reject
    unauthenticated requests.
20. PostgreSQL rules and security tests pass.
21. No Firebase services, Supabase Storage, unapproved Supabase Edge Functions, SMS OTP, payment gateway, or paid service has been added; Supabase PostgreSQL is the sole application database.
22. Tests, setup instructions, deployment instructions, and known
    limitations are documented.
23. Vercel Hobby eligibility and non-commercial restriction are clearly
    disclosed.
24. No fake market data, fake partnerships, fake testimonials, or
    unverified deployment claims appear.

## 22. Final instructions to the coding agent

-   Work directly in the repository and create real files.
-   Prefer complete, maintainable implementation over large monolithic
    files.
-   Do not ask the user to repeat requirements already in the SRS.
-   Ask a question only when a decision is genuinely blocking or has
    legal/cost/security consequences.
-   Do not invent Supabase credentials, market-data feeds, partnerships,
    or deployment URLs.
-   Do not claim tests passed unless you ran them and can report the
    result.
-   Do not claim a deployment is live unless it was deployed and
    verified.
-   Never add a paid service or enable billing to work around a
    limitation.
-   Keep the project runnable locally with clear setup steps.
-   Use demo data only when clearly labelled.
-   Keep a `requirements-traceability.md` mapping each FR/NFR to
    implementation files and tests.
-   Keep `KNOWN_LIMITATIONS.md` with anything not implemented,
    unavailable, or dependent on external approval.
-   If the SRS contains a conflict or an unsafe requirement, stop that
    specific implementation, explain the issue, and propose the smallest
    safe resolution without silently changing the baseline.

**Begin now:** inspect the repository and the complete SRS, write the
implementation plan, then build the application phase by phase until the
acceptance criteria are met or every remaining blocker is clearly
documented.
