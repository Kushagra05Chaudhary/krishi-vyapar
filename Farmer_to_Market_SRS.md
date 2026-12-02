# Farmer-to-Market Digital Platform

# Software Requirements Specification (SRS)

**Project Name:** Farmer-to-Market Digital Platform\
**Document:** Software Requirements Specification\
**Project Type:** Multilingual agricultural marketplace and
market-linkage platform\
**Primary Framework:** Python + Django\
**Database:** Supabase-managed PostgreSQL only\
**Deployment Target:** Vercel Hobby for permitted non-commercial
academic/demo use\
**Version:** 1.4 --- Supabase architecture update\
**Date:** 1 December 2026\
**Prepared for:** Continuous Assessment / Project Development\
**Course Code:** \[To be completed\]\
**Course Name:** \[To be completed\]\
**Student Names:** \[To be completed\]\
**Student Registration Numbers:** \[To be completed\]

> **Baseline note:** This SRS reorganises the approved project
> specification v1.2 into the supplied Software Requirements
> Specification format. It preserves the Supabase Free-plan-focused MVP
> direction. Any item marked as an assumption, proposal, or decision to
> be confirmed is not represented as an already-approved external
> partnership or production capability.

------------------------------------------------------------------------

## Revision History

  ------------------------------------------------------------------------
  Version           Date              Description        Status
  ----------------- ----------------- ------------------ -----------------
  1.0               29 November 2026  Initial            Baseline
                                      Farmer-to-Market   
                                      project            
                                      specification      

  1.1               29 November 2026  Firebase + Vercel (superseded)  Superseded
                                      architecture       
                                      proposal           

  1.2               29 November 2026  Supabase PostgreSQL,         Source baseline
                                      zero-billing MVP   
                                      and Vercel Hobby   
                                      constraints        

  1.3               1 December 2026   Reorganised into   Superseded
                                      the supplied SRS   
                                      format             

  1.4               1 December 2026   Supabase PostgreSQL Current
                                      and Supabase Auth   architecture
  ------------------------------------------------------------------------

## Table of Contents

1.  Introduction\
    1.1 Purpose\
    1.2 Scope\
    1.3 Definitions, Acronyms, and Abbreviations\
    1.4 References\
    1.5 Overview\
2.  General Description\
    2.1 Product Perspective\
    2.2 Product Functions\
    2.3 User Characteristics\
    2.4 General Constraints\
    2.5 Assumptions and Dependencies\
3.  Specific Requirements\
    3.1 External Interface Requirements\
    3.1.1 User Interfaces\
    3.1.2 Hardware Interfaces\
    3.1.3 Software Interfaces\
    3.1.4 Communications Interfaces\
    3.2 Functional Requirements\
    3.2.1 Landing Page and Language Selection\
    3.2.2 Registration, Login, and Logout\
    3.2.3 User Profiles and Verification\
    3.2.4 Farmer and FPO Management\
    3.2.5 Produce Listings and Inventory\
    3.2.6 Market Price Discovery\
    3.2.7 Buyer Discovery and Matching\
    3.2.8 Offers and Negotiation\
    3.2.9 Order, Weighment, and Delivery\
    3.2.10 Payment Records and Reconciliation\
    3.2.11 Notifications and Messaging\
    3.2.12 Support, Disputes, and Administration\
    3.2.13 Audit, Consent, and Reporting\
    3.5 Non-Functional Requirements\
    3.5.1 Performance\
    3.5.2 Reliability\
    3.5.3 Availability\
    3.5.4 Security\
    3.5.5 Maintainability\
    3.5.6 Portability\
    3.7 Design Constraints\
    3.9 Other Requirements\
4.  Analysis Models\
    4.1 Data Flow Diagrams (DFD)\
    4.2 User and Transaction Flows\
    4.3 PostgreSQL Data Model\
5.  GitHub Link\
6.  Deployed Link

------------------------------------------------------------------------

# 1. Introduction

The Farmer-to-Market Digital Platform is a mobile-first, multilingual
agricultural marketplace and market-linkage system. It is intended to
help farmers discover market-price information, publish available
produce, connect with verified buyers, receive and compare offers,
negotiate terms, and coordinate fulfilment and delivery.

The platform connects farmers and Farmer Producer Organisations (FPOs)
with traders, wholesalers, retailers, processors, institutional buyers,
transporters, and platform support staff. The service acts as a digital
coordination and information layer. It does not replace regulated
mandis, government procurement systems, agricultural institutions,
formal quality inspection, or legally required contracts.

The initial implementation targets the Supabase Free plan and Vercel Hobby where permitted; all current plan limits and terms must be checked before deployment. It uses Django and
Django REST Framework for backend logic, Supabase PostgreSQL as
the only application database, Supabase Auth email/password sign-in, Browser/in-app notifications for push notifications, and Vercel
Hobby for a permitted non-commercial academic or demonstration
deployment. The MVP excludes Firebase Realtime Database (not used), Supabase Storage (excluded from MVP), Cloud
Functions, paid phone OTP, payment gateways, and paid Google Cloud
services.

## 1.1 Purpose

The purpose of this SRS is to define the functional and non-functional
requirements for the Farmer-to-Market Digital Platform in a form that
can guide software design, implementation, testing, demonstration, and
future controlled changes.

The intended audience includes:

-   Project owner, academic supervisor, and evaluators.
-   Django/Python backend developers.
-   Frontend and user-experience developers.
-   Supabase PostgreSQL and security-rules developers.
-   QA and testing personnel.
-   UI/UX designers and multilingual content reviewers.
-   Agricultural domain experts, FPO/field facilitators, and pilot
    stakeholders.
-   Deployment and security personnel.

This document is the requirements baseline for implementation. It is not
a guarantee that every external integration or legal approval already
exists. Unconfirmed assumptions and decisions are explicitly identified.

## 1.2 Scope

### 1.2.1 Product identification

**Product name:** Farmer-to-Market Digital Platform.

### 1.2.2 What the product will do

The software shall:

1.  Provide a multilingual, mobile-first web interface for farmers,
    buyers, transporters, field facilitators, and administrators.
2.  Allow users to register and sign in without paid SMS OTP.
3.  Support role-based profiles and staff-managed verification.
4.  Allow farmers and authorised FPO representatives to publish and
    manage produce listings.
5.  Display market-price information with source, market, date, unit,
    and freshness context.
6.  Allow verified buyers to discover produce and submit structured
    offers.
7.  Allow farmers to compare offers, counter, accept, or reject them.
8.  Preserve offer versions and the exact terms accepted into an order.
9.  Coordinate order status, pickup, weighment, delivery, and dispute
    handling.
10. Record payment declarations and payment status without processing
    payments through a gateway.
11. Send in-app notifications and Supabase-compatible notification approach web
    push notifications.
12. Provide staff workflows for verification, moderation, price-data
    management, support, disputes, and audit review.
13. Support Punjabi, Hindi, and English as the proposed initial
    languages, subject to pilot confirmation.
14. Operate within the Supabase Free plan and Vercel Hobby constraints for a
    non-commercial academic/demo MVP.

### 1.2.3 What the product will not do in the zero-billing MVP

The MVP will not:

-   Use Firebase services, MySQL, SQLite, MongoDB, or another application
    database.
-   Use Supabase Storage (excluded from MVP) or store image/document blobs in PostgreSQL.
-   Use Supabase Edge Functions (not required), Cloud Run, Cloud Tasks, Pub/Sub, or
    another paid Google Cloud service.
-   Use phone authentication or paid SMS OTP.
-   Verify phone ownership merely because a user enters a mobile number.
-   Connect a payment gateway, hold funds, or provide escrow.
-   Provide automatic government identity or land-record verification.
-   Claim an e-NAM, mandi, FPO, government, logistics, or other
    institutional partnership unless a documented agreement exists.
-   Guarantee that an indicative market price is the final farm-gate
    sale price.
-   Require users to install a mobile application; the initial product
    is a mobile-browser website.

### 1.2.4 Objectives and benefits

The project aims to improve farmers' access to market information and
buyers, make offer terms easier to understand, and provide a traceable
record of transactions. It should make the real economics of an offer
visible, including rate, unit, quantity, deductions, transport
responsibility, quality conditions, payment timing, and estimated net
amount.

Suggested pilot KPIs include registered and active farmers, verified
buyers, active listings, listings receiving offers, time to first offer,
completed-sale rate, offer count, price-reference comparison,
dispute/unpaid rate, repeat usage, user satisfaction, language usage,
and price-data freshness. Baseline measurements must be collected before
claiming improvement.

## 1.3 Definitions, Acronyms, and Abbreviations

  -----------------------------------------------------------------------
  Term                                Definition
  ----------------------------------- -----------------------------------
  API                                 Application Programming Interface

  APMC                                Agricultural Produce Market
                                      Committee

  Buyer                               Trader, wholesaler, retailer,
                                      processor, or institutional
                                      purchaser

  Django                              Python web framework used for
                                      backend application logic

  DRF                                 Django REST Framework

  browser push notifications                                 Browser/in-app notifications

  FPO                                 Farmer Producer Organisation

  JWT access token                            Supabase Auth token
                                      representing an authenticated user

  MVP                                 Minimum Viable Product

  OTP                                 One-Time Password

  PostgreSQL                                Supabase PostgreSQL

  SRS                                 Software Requirements Specification

  UID                                 Unique Supabase Auth user identifier

  Free plan                           Supabase no-cost plan, subject to
                                      its current quotas and product
                                      restrictions

  Vercel Hobby                        Vercel's free plan, subject to its
                                      current terms and
                                      non-commercial-use restrictions

  Listing                             A farmer's offer of a specified
                                      crop/produce quantity for sale

  Offer                               A buyer's structured proposed
                                      purchase terms

  Counter-offer                       A new version of an offer proposed
                                      during negotiation

  Order                               A record created from the exact
                                      terms accepted by the parties

  Market price                        A dated price reference from a
                                      stated market/source; not
                                      necessarily a guaranteed farm-gate
                                      price

  Weighment                           Recording the actual measured
                                      quantity of produce

  Verification                        A staff-reviewed status; it is not
                                      automatically a government
                                      endorsement

  Field facilitator                   An authorised person who assists
                                      farmers with onboarding and
                                      platform use
  -----------------------------------------------------------------------

## 1.4 References

The following references are identified in the source project
specification. Their current terms, quotas, and documentation must be
rechecked before implementation and deployment.

  --------------------------------------------------------------------------------------------------------------------------
  Reference               Purpose                 Source
  ----------------------- ----------------------- --------------------------------------------------------------------------
  Supabase pricing plans  Free plan and product  https://supabase.com/pricing
                          billing constraints     

  Realtime Database usage PostgreSQL quotas and billing https://supabase.com/docs/guides/platform/manage-your-usage
  and billing             behaviour               

  Supabase Auth Authentication methods  https://supabase.com/docs/guides/auth
  FAQ                     and                     
                          phone-authentication    
                          billing                 

  Supabase Auth Authentication quotas   https://supabase.com/docs/guides/platform/going-into-prod
  limits                  and limits              

  Browser Push           Push notification       https://developer.mozilla.org/en-US/docs/Web/API/Push_API
  Messaging               service                 

  Supabase Auth          JWT authentication and verification  https://supabase.com/docs/guides/auth/jwts
  authentication          from trusted server     
                          code                    

  PostgreSQL Security Rules     Securing access to the  https://supabase.com/docs/guides/database/postgres/row-level-security
                          PostgreSQL relational database          

  PostgreSQL test DB      Local database testing  https://supabase.com/docs/guides/local-development
  Suite                                           

  Vercel Hobby plan       Free-plan limits and    https://vercel.com/docs/plans/hobby
                          use restrictions        

  Vercel Terms of Service Terms governing Hobby   https://vercel.com/legal/terms
                          use                     

  Vercel Python Runtime   Django/Python Function  https://vercel.com/docs/functions/runtimes/python
                          deployment guidance     
  --------------------------------------------------------------------------------------------------------------------------

The supplied project screenshot is the source of the project theme:
"Strengthening market linkages and price discovery for farmers." The
screenshot does not establish the implementation technology, pilot
geography, partnerships, or business model.

## 1.5 Overview

Section 2 describes the product context, users, functions, constraints,
and assumptions. Section 3 contains the detailed interface, functional,
non-functional, design, and other requirements. Section 4 describes the
analysis models and data-flow concepts. Sections 5 and 6 reserve space
for the GitHub repository and deployed application links once they
exist.

------------------------------------------------------------------------

# 2. General Description

This section explains the factors that affect the product and its
requirements. It provides context and does not replace the testable
requirements in Section 3.

## 2.1 Product Perspective

The platform is a new web-based marketplace and information layer. It is
not intended to replace existing agricultural market institutions or
regulated procurement processes.

The system has the following high-level architecture:

-   **User interface:** Responsive Django-rendered web pages with
    Bootstrap 5 and JavaScript.
-   **Backend:** Python, Django, and Django REST Framework.
-   **Authentication:** Supabase Auth manages email/password sign-in and issues access/refresh JWTs. Django verifies access JWTs and enforces application roles and permissions.
-   **Database:** Supabase PostgreSQL is the only application
    database.
-   **Push notifications:** Browser/in-app notifications.
-   **Deployment:** Vercel Hobby for an eligible non-commercial
    academic/demo deployment.
-   **Local development/testing:** Python virtual environment and
    local PostgreSQL/test database.

Django remains responsible for validation, authorisation, offer
acceptance, order state transitions, price calculations, audit events,
and trusted PostgreSQL writes. The browser must not be trusted to authorise
important transactions.

The platform is initially designed as a modular Django monolith rather
than microservices. PostgreSQL is a relational database. Model application data with normalised tables, foreign keys, constraints, indexes, bounded queries, and transaction-aware service functions.

## 2.2 Product Functions

At a high level, the system provides:

1.  Public landing page and language selection.
2.  User registration, login, logout, and account recovery.
3.  Farmer, buyer, FPO, transporter, facilitator, and staff profiles.
4.  Manual verification and moderation workflows.
5.  Crop, variety, unit, quality-grade, market, and translation
    reference data.
6.  Produce listings and availability management.
7.  Market-price records, history, source attribution, and freshness
    status.
8.  Buyer search, filters, and listing discovery.
9.  Structured offers, counter-offers, and offer comparison.
10. Order creation, status tracking, weighment, transport, and delivery
    coordination.
11. Manual payment declarations and reconciliation records.
12. In-app notifications and browser push notifications web push.
13. Messaging, support tickets, complaints, and disputes.
14. Staff dashboards, audit history, and operational reports.
15. Consent, privacy, access control, and security functions.

## 2.3 User Characteristics

### 2.3.1 Farmer

Farmers may have limited experience with English-language software,
limited digital literacy, low-cost Android devices, and inconsistent
network connectivity. The interface must use simple language, large
touch targets, local-language crop names, clear steps, and optional
audio assistance.

### 2.3.2 Farmer group / FPO operator

An FPO operator may manage listings or transactions for farmers only
when the farmer has explicitly authorised the group. The platform must
record who acted, on whose behalf, and under what authority.

### 2.3.3 Buyer

Buyers may include traders, wholesalers, retailers, processors, and
institutional purchasers. They need structured search, listing details,
clear quantities and units, offer terms, and transaction history.

### 2.3.4 Transporter / logistics partner

Transporters need only the pickup, destination, schedule, and contact
details necessary to perform an assigned job. They must not see
unrelated farmer or buyer records.

### 2.3.5 Field facilitator / support agent

Facilitators help with onboarding and listing creation with the farmer's
permission. Assisted actions must be auditable. Facilitators must not
impersonate farmers or accept offers without explicit authorisation.

### 2.3.6 Administrator and specialist staff

Staff roles must be separated for verification, listing moderation,
price-data management, dispute resolution, support,
finance/reconciliation, configuration, and audit/security review. Staff
must not all receive superuser-level access.

## 2.4 General Constraints

1.  Django and Django REST Framework are mandatory for backend logic and
    API handling.
2.  Supabase PostgreSQL is the only application database in the MVP.
3.  Supabase Free plan must be used without linking a billing account or
    payment card.
4.  Firebase services, Supabase Storage, unapproved Supabase Edge Functions, and other paid third-party services are excluded.
5.  Phone authentication and SMS OTP are excluded from the MVP.
6.  Supabase Auth email/password authentication is used; Django verifies JWTs and enforces application permissions.
7.  In-app notifications are mandatory. Standards-based browser Web Push is optional and subject to browser support and user permission.
8.  Vercel Hobby is suitable only for use permitted by its current
    non-commercial terms; it must not be assumed suitable for a
    commercial marketplace.
9.  Vercel Functions are serverless request handlers. Persistent
    workers, Redis servers, and long-lived WebSocket processes must not
    run inside them.
10. User file uploads are disabled. Images/documents must not be stored
    as base64 blobs in PostgreSQL.
11. The MVP has no payment gateway. Payments are settled outside the
    platform and recorded as self-reported unless independently
    verified.
12. The initial language proposal is Punjabi, Hindi, and English; pilot
    confirmation is required.
13. Exact farm locations and private contact details must not be public
    by default.
14. External market-data or institutional integrations require
    authorised access and appropriate terms.

## 2.5 Assumptions and Dependencies

-   India is the initial operating context; Punjab is a proposed pilot
    region, not a confirmed requirement.
-   Pilot districts, mandis, crop varieties, buyer categories, and
    market radius remain to be confirmed.
-   Supabase Free plan quotas and product availability may change; current
    official documentation must be checked before launch.
-   Vercel runtime status, limits, and Hobby terms may change; current
    documentation must be checked before deployment.
-   Browser push notifications require HTTPS, service-worker
    configuration, compatible browsers, and user permission.
-   Market-price availability depends on authorised data sources, data
    quality, licensing, and update frequency.
-   Manual farmer and buyer verification depends on trained staff and a
    documented checklist.
-   Legal requirements depend on the operating state, platform business
    model, and transaction structure; qualified Indian legal/compliance
    advice is required.
-   Any future file storage, SMS, payment, map, or logistics service
    requires separate review of cost, card requirements, licensing,
    privacy, and operational feasibility.
-   The project sponsor must confirm who owns the platform, data, source
    code, and dispute-resolution responsibilities.

------------------------------------------------------------------------

# 3. Specific Requirements

Requirements in this section are uniquely identified and should be
testable. Priority is indicated as **Must**, **Should**, or **Could**. A
requirement is not considered complete until its acceptance test passes.

## 3.1 External Interface Requirements

### 3.1.1 User Interfaces

The system shall provide:

-   A public landing page with service explanation, language selection,
    and Farmer, Buyer, Transporter, and Login actions.
-   Role-appropriate dashboards after login.
-   A farmer dashboard with prominent actions: Sell Produce, Check
    Market Prices, My Offers, My Orders, and Get Help.
-   Buyer search and listing-detail pages.
-   Structured offer and counter-offer screens.
-   Offer comparison screens showing gross and estimated net amounts and
    all known deductions.
-   Order, pickup, weighment, delivery, payment-status, support, and
    dispute screens.
-   A staff dashboard for verification, moderation, price-data
    management, support, disputes, notifications, audit, and reporting.
-   Language-aware validation messages, consent notices, notifications,
    and help content.
-   Responsive layouts for low-cost Android devices and desktop
    browsers.

Interface usability requirements:

-   Large tap targets, readable typography, high contrast, and short
    screens.
-   One primary action per screen where practical.
-   Status must not be conveyed by colour alone.
-   Forms should save/resume where technically practical.
-   Search should accept local crop names and common spelling
    variations.
-   Optional audio guidance should be available for important farmer
    journeys.
-   The user may change language without losing entered form data where
    technically practical.

### 3.1.2 Hardware Interfaces

The source specification does not require a dedicated hardware
interface.

The MVP is intended to run through a mobile or desktop web browser. It
may use device capabilities available through standard browser APIs,
such as notification permission, but it shall not require a dedicated
scanner, weighing machine, GPS device, or other special hardware.

Actual weighing and quality inspection are recorded by authorised users
as transaction data. Any future direct integration with weighing
equipment requires a separately approved interface specification.

### 3.1.3 Software Interfaces

  -----------------------------------------------------------------------
  Interface                           Requirement
  ----------------------------------- -----------------------------------
  Django                              Backend web framework and business
                                      logic

  Django REST Framework               Versioned API endpoints and
                                      request/response validation

  Supabase Auth             Email/password authentication and JWT access/refresh token issuance

  Supabase server-side client                  Server-side database access where required; never expose service-role credentials

  Supabase PostgreSQL                       Only application database; stores
                                      users, profiles, listings, prices,
                                      offers, orders, events,
                                      notifications, and indexes

  Browser/in-app notifications            Browser push notifications

  Local PostgreSQL/test database       Local schema, migration, RLS, and integration testing

  Vercel Python Functions             Serverless deployment target for
                                      Django API

  Supabase JavaScript client                Supabase Auth sign-in, session management, and optional Web Push registration

  GitHub Actions / GitHub             Source control and automated
                                      testing/deployment workflow
  -----------------------------------------------------------------------

The MVP shall use Supabase PostgreSQL as its only application database. Supabase Storage, Supabase Edge Functions, phone OTP, payment gateways, and paid third-party services are excluded.

### 3.1.4 Communications Interfaces

-   Browser-to-site communication shall use HTTPS.
-   Protected API requests shall include a Supabase access token (JWT).
-   Django shall verify the token before performing protected actions.
-   Optional browser Web Push shall use a standards-based service worker and explicit browser notification permission.
-   Notification payloads shall not expose identity documents, bank
    details, private phone numbers, or sensitive negotiation details.
-   The system shall provide an in-app notification inbox because push
    delivery is best-effort.
-   The application shall handle slow, intermittent, and interrupted
    mobile connectivity with clear retry guidance.
-   No paid SMS, WhatsApp Business, or voice notification service is
    part of the zero-billing MVP.

## 3.2 Functional Requirements

### 3.2.1 Landing Page and Language Selection

**FR-001 --- Public landing page (Must)**\
The system shall display the service name, short purpose statement,
language selection, and clear navigation for Farmer, Buyer, Transporter,
and Login.

**FR-002 --- Language selection (Must)**\
The system shall allow a visitor to choose a language before
registration or login.

**FR-003 --- Language persistence (Must)**\
The system shall retain the selected language in a cookie for anonymous
users and in the user's profile after login.

**FR-004 --- Browser-language suggestion (Should)**\
The system may suggest a language based on browser settings but shall
not silently force the user into that language.

**Inputs:** Browser request and user-selected language.\
**Processing:** Validate language against supported languages and
persist the selection.\
**Outputs:** Landing page and navigation in the selected language.\
**Error handling:** If a translation is unavailable, show the approved
fallback language and make the current language visible.

### 3.2.2 Registration, Login, and Logout

**FR-005 --- User registration (Must)**\
The system shall allow a user to create an account by providing the
minimum required registration information, selecting a role, choosing a
email address, display username, and password.

**FR-006 --- Password security (Must)**\
Supabase Auth shall manage password hashing and credential storage. The application shall never store plaintext passwords or duplicate password hashes in its own tables.

**FR-007 --- No paid SMS OTP (Must)**\
The MVP shall not send phone-authentication SMS OTP. A mobile number may be used as a contact field but
shall not be treated as verified solely because it was entered.

**FR-008 --- Supabase Auth sign-in (Must)**\
The system shall authenticate users through Supabase Auth email/password sign-in. Supabase Auth shall issue access and refresh tokens; Django shall verify access JWTs on protected API requests.

**FR-009 --- Protected API authentication (Must)**\
Django shall verify the Supabase access token (JWT) on every protected API request
and derive the authenticated UID from the verified token rather than
from client-supplied identity fields.

**FR-010 --- Login throttling (Must)**\
The system shall apply rate limits, progressive delays, and temporary
lockout controls for repeated failed login attempts.

**FR-011 --- Non-revealing login errors (Must)**\
The system shall use non-revealing login errors that reduce account enumeration risk.

**FR-012 --- Logout (Must)**\
The browser shall sign out from Supabase Auth, clear
app-managed authentication state and session cookies, and redirect the
user to the public landing page in the selected language.

**FR-013 --- Session expiry (Must)**\
Expired or invalid sessions shall be rejected by protected APIs and the
user shall be returned to login with a translated explanation.

**FR-014 --- Account recovery (Should)**\
The system shall provide a staff-assisted account recovery process for
users without a verified email. Staff actions shall be logged and shall
follow an approved identity-check procedure.

**Inputs:** Email and password.\
**Processing:** Supabase Auth sign-in, account-status check, rate limiting, and JWT verification.\
**Outputs:** Authenticated Supabase session and role-appropriate dashboard.\
**Error handling:** Invalid credentials, suspended account, expired token, unavailable Supabase service, and rate-limit events shall produce safe translated messages.

### 3.2.3 User Profiles and Verification

**FR-015 --- Role-based profiles (Must)**\
The system shall support Farmer, FPO/Group Operator, Buyer, Transporter,
Field Facilitator, Support Agent, and specialist Staff roles.

**FR-016 --- Profile data minimisation (Must)**\
The system shall collect only information necessary for the stated
platform purpose.

**FR-017 --- Manual verification (Must)**\
The system shall allow authorised staff to record pending, approved,
rejected, or more-information-needed verification status with reviewer,
date, and reason.

**FR-018 --- Verification transparency (Must)**\
The system shall display verification status without representing it as
a government endorsement.

**FR-019 --- Private verification records (Must)**\
Private verification metadata shall be accessible only to authorised
staff and the relevant user as permitted by policy.

**FR-020 --- No mandatory sensitive documents in MVP (Must)**\
The MVP shall not require Aadhaar, land records, bank details, or other
sensitive documents by default. Document upload is disabled.

**FR-021 --- Assisted onboarding audit (Must)**\
When a facilitator assists a user, the system shall record the
facilitator, time, user's permission, and the action performed.

### 3.2.4 Farmer and FPO Management

**FR-022 --- Farmer profile (Must)**\
A farmer shall be able to maintain name, preferred language, village,
district, state, contact details, and optional farm/production details.

**FR-023 --- Farm and crop details (Should)**\
A farmer may add farms, crops grown, approximate production, and
preferred market radius.

**FR-024 --- FPO authorisation (Must)**\
An FPO/group operator shall act on behalf of a farmer only when the
farmer has explicitly authorised the group. The system shall record the
represented farmer, operator, scope, and consent/authorisation.

**FR-025 --- Farmer privacy (Must)**\
A farmer's private contact and identity information shall not be visible
to unrelated users.

### 3.2.5 Produce Listings and Inventory

**FR-026 --- Create listing (Must)**\
A farmer or authorised FPO operator shall be able to create a listing
containing crop, variety where known, grade/quality, quantity, unit,
location, availability/harvest date, and preferred pickup/delivery
terms.

**FR-027 --- Controlled crop catalogue (Must)**\
The system shall use a controlled crop catalogue with local-language
names and synonyms.

**FR-028 --- Listing validation (Must)**\
The system shall validate positive quantities, supported units, required
fields, dates, and location information before publication.

**FR-029 --- Listing preview (Must)**\
The system shall show the listing in the user's selected language before
final publication.

**FR-030 --- Listing status (Must)**\
The system shall support draft, pending review, active, paused,
reserved/partially sold, sold/closed, rejected, expired, and withdrawn
states as applicable.

**FR-031 --- Listing ownership (Must)**\
Only the listing owner or an explicitly authorised representative may
edit, pause, or close a listing.

**FR-032 --- Listing change history (Must)**\
Changes made after offers have been submitted shall be versioned and
relevant buyers shall be notified. Accepted order terms shall not be
silently changed.

**FR-033 --- No file uploads in MVP (Must)**\
The MVP shall use text-first listings. It shall not upload farm photos,
produce photos, identity documents, or delivery evidence to PostgreSQL.

### 3.2.6 Market Price Discovery

**FR-034 --- Price search (Must)**\
A user shall be able to search market prices by crop, market/mandi, and
date range, with variety or grade filters where data exists.

**FR-035 --- Price provenance (Must)**\
Every price record shall retain and display source, market, observed
date/time, unit, currency, and freshness status. Grade/quality context
shall be displayed where known.

**FR-036 --- Price measure integrity (Must)**\
The system shall display minimum, modal/typical, and maximum prices only
when the source actually provides those measures.

**FR-037 --- Stale or missing data (Must)**\
If price data is missing or stale, the system shall clearly identify
this and shall not invent a current price or silently substitute another
market.

**FR-038 --- Indicative-price explanation (Must)**\
The system shall explain that mandi/reference prices are not guaranteed
farm-gate prices and that transport, commission, loading, quality,
moisture, taxes/fees where applicable, and other deductions may affect
net proceeds.

**FR-039 --- Price comparison (Should)**\
The system should allow comparison of a buyer offer with a reference
price using compatible crop, grade, unit, market, and date context.

### 3.2.7 Buyer Discovery and Matching

**FR-040 --- Buyer organisation profile (Must)**\
A buyer shall be able to create an individual or organisation profile
with buyer type, business address, operating markets, produce
categories, and contact person.

**FR-041 --- Listing search (Must)**\
A verified buyer shall be able to search active listings by crop,
variety, quantity, location/district, availability date, quality, and
status.

**FR-042 --- Listing visibility (Must)**\
Search results shall display only the farmer and listing information
permitted by consent and access policy.

**FR-043 --- Matching criteria (Must)**\
Initial matching shall use explainable filters: crop/variety, grade,
quantity, geographic serviceability, availability date, and
buyer/listing eligibility.

**FR-044 --- No opaque exclusion (Must)**\
The system shall not silently exclude small farmers or manipulate
displayed prices through an unexplained matching algorithm.

### 3.2.8 Offers and Negotiation

**FR-045 --- Structured buyer offer (Must)**\
A verified buyer shall be able to submit an offer with quantity, rate,
currency, rate unit, grade/quality requirements, pickup/delivery
responsibility, destination, transport cost, deductions, payment method,
payment deadline, expiry, and notes.

**FR-046 --- Offer validation (Must)**\
The system shall reject an offer if its quantity exceeds available
listing quantity or if the listing is not eligible.

**FR-047 --- Farmer offer actions (Must)**\
A farmer shall be able to accept, reject, or counter an eligible offer.

**FR-048 --- Immutable offer versions (Must)**\
A counter-offer shall create a new offer version. It shall not overwrite
the original offer terms.

**FR-049 --- Offer comparison (Must)**\
The system shall show offered rate and unit, quantity, estimated gross
amount, transport payer/cost, commission and deductions, quality/weight
adjustment rules, payment timing/method, delivery responsibility,
expiry, and estimated net amount.

**FR-050 --- No hidden charges (Must)**\
The system shall display known fees and deductions before acceptance. A
farmer shall not need to accept an offer to discover its stated costs.

**FR-051 --- Offer confidentiality (Must)**\
One buyer's confidential offer shall not be exposed to another buyer
without permission.

### 3.2.9 Order, Weighment, and Delivery

**FR-052 --- Order creation (Must)**\
When a farmer accepts an offer, the system shall create an order with a
unique reference and an immutable snapshot of the accepted offer terms.

**FR-053 --- Inventory reservation (Must)**\
The system shall reserve or reduce available quantity in a
concurrency-safe manner so that two buyers cannot purchase the same
remaining quantity.

**FR-054 --- Order state management (Must)**\
The system shall support accepted/confirmed, scheduled, ready for
pickup, picked up, in transit, delivered, completed, cancelled, and
disputed states as applicable.

**FR-055 --- Fulfilment records (Must)**\
The system shall record pickup schedule, authorised transport details,
actual weighment, grade/quality observations, agreed deductions,
delivery status, and acknowledgements.

**FR-056 --- Evidence restriction (Must)**\
The MVP shall support timestamped in-app acknowledgements and written
notes. File/photo evidence uploads are disabled.

**FR-057 --- Order event history (Must)**\
The system shall preserve an auditable event history. Completed order
records shall not be silently edited.

**FR-058 --- Dispute initiation (Must)**\
Authorised parties shall be able to raise a dispute when weight,
quality, delivery, cancellation, or other agreed terms are contested.

### 3.2.10 Payment Records and Reconciliation

**FR-059 --- No payment gateway (Must)**\
The MVP shall not connect a payment gateway or hold/route customer
funds.

**FR-060 --- External settlement (Must)**\
The buyer and farmer shall settle payment outside the platform using
their agreed method, such as cash, bank transfer, or UPI.

**FR-061 --- Payment declaration (Must)**\
A party may record a payment declaration containing amount, date,
method, and optional reference note.

**FR-062 --- Self-reported status (Must)**\
A user-submitted payment declaration shall be labelled self-reported
unless an authorised staff member independently verifies it.

**FR-063 --- Sensitive payment data exclusion (Must)**\
The system shall never store card details, UPI PINs, banking passwords,
or payment credentials.

**FR-064 --- Payment audit (Must)**\
The system shall retain who submitted or verified a payment status and
when. A user tapping "Paid" shall not automatically make the order's
payment status verified.

### 3.2.11 Notifications and Messaging

**FR-065 --- In-app notification inbox (Must)**\
The system shall maintain an in-app notification history for each user.

**FR-066 --- Browser Web Push (Should)**\
If implemented, the system shall send standards-based browser push notifications when the user has granted permission and the browser supports Web Push. In-app notifications shall remain the reliable fallback.

**FR-067 --- Notification events (Must)**\
Notifications shall be available for new offers, expiring offers,
counter-offers, order acceptance, pickup, delivery, payment
declarations/status changes, and dispute updates.

**FR-068 --- Notification language (Must)**\
Notification text shall use the user's preferred language where an
approved translation exists.

**FR-069 --- Token lifecycle (Must)**\
The system shall support browser push notifications token registration, refresh, multiple
devices, logout/revocation, and invalid-token cleanup.

**FR-070 --- Minimal notification payload (Must)**\
Push payloads shall not contain sensitive identity, bank, phone, or
confidential negotiation information.

**FR-071 --- Permission is optional (Must)**\
The system shall explain the benefit before requesting notification
permission. A user who declines shall still be able to use core platform
functions and the in-app inbox.

**FR-072 --- Push is not transaction authority (Must)**\
Push delivery shall be treated as best-effort. The authoritative order
and notification state shall remain in PostgreSQL.

### 3.2.12 Support, Disputes, and Administration

**FR-073 --- Support tickets (Must)**\
Users shall be able to raise support requests and view their status.

**FR-074 --- Dispute management (Must)**\
Authorised staff shall be able to review disputes, evidence notes, order
history, and resolution status.

**FR-075 --- Verification queue (Must)**\
Staff shall be able to search users and review verification status and
decisions.

**FR-076 --- Listing moderation (Must)**\
Staff shall be able to review reported or suspicious listings and record
moderation decisions.

**FR-077 --- Reference data management (Must)**\
Authorised staff shall be able to maintain crop, variety, unit,
quality-grade, market, and translation reference data.

**FR-078 --- Price import and validation (Must)**\
Staff shall be able to enter/import price records manually with
validation, source attribution, and import logs.

**FR-079 --- Operational dashboard (Must)**\
Staff shall be able to review offers, order histories, support queues,
disputes, notification failures, and audit events according to their
permissions.

**FR-080 --- Custom staff dashboard (Must)**\
The application shall provide a custom Django staff dashboard backed by
PostgreSQL service functions. The built-in Django Admin and Django ORM records
shall not be used for application data in this Supabase PostgreSQL MVP.

### 3.2.13 Audit, Consent, and Reporting

**FR-081 --- Consent records (Must)**\
The system shall record relevant consent choices, notice version,
timestamp, and source.

**FR-082 --- Audit events (Must)**\
The system shall record important actions including verification,
listing changes, offers, order transitions, payment declarations,
permissions, and administrative changes.

**FR-083 --- Reports (Should)**\
Authorised staff should be able to export operational reports with
access logging.

**FR-084 --- Account closure (Should)**\
The system should provide a process for account closure, subject to
lawful retention requirements.

**FR-085 --- Data correction (Should)**\
The system should provide a process for users to request correction of
profile information and related personal data.

## 3.5 Non-Functional Requirements

The source specification does not provide measured numeric performance
or availability targets. These shall be established during pilot testing
rather than invented. The following requirements are testable through
agreed test plans and operational evidence.

### 3.5.1 Performance

-   **NFR-PER-001:** Common pages shall remain usable on low-cost
    Android phones and slow mobile connections.
-   **NFR-PER-002:** Listing, offer, and order queries shall be bounded
    and paginated; the application shall not download entire PostgreSQL parent
    trees for normal user journeys.
-   **NFR-PER-003:** PostgreSQL query paths and indexes shall be designed
    around documented user search patterns.
-   **NFR-PER-004:** The project team shall define measurable
    response-time targets after baseline performance tests on
    representative devices and networks.
-   **NFR-PER-005:** Price-history charts shall be displayed only when
    sufficient reliable data exists.

### 3.5.2 Reliability

-   **NFR-REL-001:** Critical offer acceptance and inventory reservation
    shall use PostgreSQL transactions and idempotency keys.
-   **NFR-REL-002:** Duplicate submissions and network retries shall not
    create duplicate orders.
-   **NFR-REL-003:** Notification failure shall not undo an
    authoritative order write.
-   **NFR-REL-004:** The application shall provide a safe fallback when
    Supabase, optional browser push, Vercel, or an external data provider is unavailable.
-   **NFR-REL-005:** Manual PostgreSQL export/backup and restoration
    procedures shall be documented and tested.
-   **NFR-REL-006:** The system shall preserve accepted offer terms and
    append-only order event history.

### 3.5.3 Availability

-   **NFR-AVL-001:** The application shall display a clear
    service-unavailable message when Supabase or hosting services cannot
    be reached.
-   **NFR-AVL-002:** The application shall not silently switch to a paid
    Supabase plan limits are reached; the system shall fail safely and document upgrade or migration choices without enabling billing automatically.
-   **NFR-AVL-003:** Numeric availability targets shall be defined after
    the pilot's operational budget and hosting constraints are
    confirmed.
-   **NFR-AVL-004:** Core user actions shall not depend solely on push
    notifications; users shall be able to view authoritative status in
    the application.

### 3.5.4 Security

-   **NFR-SEC-001:** All production web traffic shall use HTTPS.
-   **NFR-SEC-002:** PostgreSQL Security Rules shall deny access by default
    and grant only minimum required permissions.
-   **NFR-SEC-003:** Django shall verify Supabase access tokens (JWTs) and enforce
    role, ownership, account-status, and object-level permissions on
    protected requests.
-   **NFR-SEC-004:** Passwords shall be stored only as strong salted
    hashes; plaintext passwords shall never be stored or logged.
-   **NFR-SEC-005:** Supabase service-role credentials and other
    secrets shall not be committed to source control or exposed to
    browser code.
-   **NFR-SEC-006:** service-role operations shall be authorised by Django
    because Admin SDK access bypasses PostgreSQL Security Rules.
-   **NFR-SEC-007:** The system shall use CSRF protection, correct CORS
    policy, output escaping, input validation, rate limiting, and secure
    cookie settings.
-   **NFR-SEC-008:** Staff shall use least-privilege roles and
    multi-factor authentication where a supported no-cost method is
    configured.
-   **NFR-SEC-009:** Private contact details and authentication secrets,
    verification metadata shall not be exposed to unrelated users.
-   **NFR-SEC-010:** Logs shall not contain passwords, password hashes,
    authentication tokens, or unnecessary personal data.
-   **NFR-SEC-011:** The system shall maintain audit records for
    security-sensitive and commercial actions.
-   **NFR-SEC-012:** PostgreSQL Security Rules shall be tested using the
    local PostgreSQL/test database before release.

### 3.5.5 Maintainability

-   **NFR-MNT-001:** The Django application shall be organised into
    modular apps and service-layer functions.
-   **NFR-MNT-002:** PostgreSQL access shall be isolated behind reusable
    service functions.
-   **NFR-MNT-003:** PostgreSQL relational schemas shall use explicit schema
    versions and documented migration scripts.
-   **NFR-MNT-004:** API endpoints shall be versioned and documented
    using an OpenAPI specification.
-   **NFR-MNT-005:** Code changes shall be reviewed and tested before
    merge.
-   **NFR-MNT-006:** Architecture decisions and significant requirement
    changes shall be recorded in version-controlled documents/ADRs.
-   **NFR-MNT-007:** Supported languages, crop names, units, and quality
    terminology shall use a maintained translation glossary.

### 3.5.6 Portability

-   **NFR-PORT-001:** Hosting and PostgreSQL configuration shall be documented
    so that the application can be reassessed for another hosting
    provider if Vercel Hobby constraints become unsuitable.
-   **NFR-PORT-002:** Business rules shall not be embedded in
    browser-only code.
-   **NFR-PORT-003:** External price, mapping, logistics, and
    payment-related integrations shall be isolated behind adapters.
-   **NFR-PORT-004:** The system shall not depend on persistent local
    filesystem storage in Vercel Functions.
-   **NFR-PORT-005:** The website shall work in supported mobile and
    desktop browsers without requiring installation of a native
    application.

## 3.7 Design Constraints

### 3.7.1 Required technology constraints

-   Backend: Python + Django.
-   API: Django REST Framework.
-   Database: Supabase PostgreSQL only.
-   Authentication: Supabase Auth email/password authentication and Django JWT verification.
-   Push notifications: Browser/in-app notifications.
-   Deployment: Vercel Hobby only for permitted non-commercial
    academic/demo use.
-   Frontend: Django templates, Bootstrap 5, and JavaScript as the
    baseline proposal.

### 3.7.2 Explicitly excluded services in the zero-billing MVP

-   Supabase services (not used).
-   Supabase Storage (excluded from MVP).
-   Supabase Edge Functions (not required).
-   Cloud Run, Cloud Tasks, Pub/Sub, and other paid Google Cloud
    services.
-   Supabase phone authentication / SMS OTP.
-   Paid phone verification.
-   Payment gateway or escrow.
-   Paid maps/geocoding, paid SMS, paid WhatsApp, and paid email APIs.

### 3.7.3 PostgreSQL design constraints

-   Use relational tables, foreign keys, check constraints, and normalised data structures.
-   Create indexes for frequently queried and filtered columns.
-   Avoid unbounded table scans; paginate large result sets.
-   Money shall be stored as integer minor units and currency code, not
    binary floating-point.
-   Quantities shall use validated decimal strings and explicit units.
-   Timestamps shall use UTC epoch milliseconds or a consistent ISO 8601
    representation.
-   Large files shall not be stored in PostgreSQL.
-   Offer acceptance and inventory reservation shall use PostgreSQL
    transaction patterns and idempotency keys.

### 3.7.4 Supabase Free plan cost constraints

The project shall start on the Supabase Free plan. Do not hard-code quota values in this SRS because plan limits, inactivity rules, backup availability, and pricing can change. Verify current official Supabase limits before deployment. Do not enable paid billing or add a payment method as part of the MVP setup.

### 3.7.5 Vercel constraints

Vercel Functions are serverless request handlers, not persistent Django
servers. The application shall be stateless between invocations and
shall not rely on persistent local disk, in-process state, persistent
workers, Redis, or long-lived WebSockets. Long-running imports and bulk
jobs shall be performed manually in the MVP or separately approved
later.

Vercel Hobby is restricted by its current non-commercial terms. A
commercial marketplace shall not assume that Vercel Hobby is an eligible
production host.

## 3.9 Other Requirements

### 3.9.1 Legal and regulatory review

Before production launch, obtain qualified Indian legal/compliance
advice on applicability of:

-   Digital Personal Data Protection Act, 2023 and rules/notifications
    in force at launch.
-   Information Technology Act and applicable rules.
-   Consumer protection and e-commerce requirements, where applicable.
-   State agricultural marketing/APMC rules.
-   e-NAM and market-data terms, if integrated.
-   Legal Metrology requirements for weights/measures, where applicable.
-   GST and invoicing treatment for the actual business model.
-   Payment aggregation/settlement rules if funds flow through the
    platform.
-   Telecom/communication and notification requirements.
-   Contract, cancellation, liability, grievance, and dispute rules.
-   Accessibility and record-retention requirements.

This is a review checklist, not a legal opinion.

### 3.9.2 Background research and documents required before coding

**Product and field research** - Problem statement and project
objectives. - Farmer interviews across farm sizes and age groups. -
Buyer interviews with traders, wholesalers, processors, and retailers. -
FPO/mandi/market stakeholder interviews. - Current sale journey and
pain-point maps. - Pilot geography and crop calendar. - Existing
alternatives and competitor/service analysis. - User personas and
accessibility needs. - Baseline metrics and evaluation method.

**Business and operational documents** - Product Requirements Document
(PRD). - Scope and out-of-scope statement. - Stakeholder register and
responsibility matrix. - Business model and fee policy. - Buyer
onboarding and verification policy. - Farmer/FPO authorisation
process. - Listing and moderation policy. - Offer and cancellation
policy. - Order fulfilment SOP. - Weighment and quality-dispute SOP. -
Payment and reconciliation SOP. - Transport and delivery SOP. - Support
and grievance SOP. - Incident and business-continuity plan.

**Design and technical documents** - User-flow diagrams and
wireframes. - Design system and component library. - System architecture
diagram. - PostgreSQL relational data dictionary. - API specification
(OpenAPI). - Role-permission matrix. - State-transition diagrams. -
Threat model and security checklist. - Data-flow diagram and privacy
data inventory. - Deployment and environment plan. - Backup/restore and
disaster-recovery plan. - Test plan and acceptance cases. - Architecture
Decision Records (ADRs).

**Legal and partner documents** - Terms of service. - Privacy notice and
consent language. - Data retention and deletion policy. - Grievance and
dispute policy. - Buyer/farmer/platform agreement, as applicable. -
FPO/field-agent authorisation format. - Partner data-sharing and
processor agreements. - Price-data licences/permissions and attribution
rules. - State-specific agricultural market legal review. - Legal review
of commission, tax, payment, and e-commerce model.

**Content and language documents** - Approved English source strings. -
Punjabi and Hindi translation glossary. - Crop and variety dictionary
with local names. - Unit conversion table approved by domain experts. -
Quality/grade definitions by crop. - Audio scripts and pronunciation
review. - Help centre and farmer training guide. - Push notification
templates. - Low-literacy usability test scripts.

### 3.9.3 Technical skills required

  -----------------------------------------------------------------------
  Skill                               Required knowledge
  ----------------------------------- -----------------------------------
  Python                              Functions, classes, exceptions,
                                      typing, packages, virtual
                                      environments

  Django                              Apps, views, templates, forms,
                                      middleware, custom authentication,
                                      settings, service-layer design

  Django REST Framework               Serializers, viewsets, permissions,
                                      authentication, pagination,
                                      throttling

  Supabase PostgreSQL                       relational modelling, constraints, indexes,
                                      security rules, transactions,
                                      denormalisation, pagination

  Supabase server-side client                  Server-side database operations; privileged keys remain secret

  HTML/CSS                            Semantic HTML, responsive layouts,
                                      forms, accessibility

  JavaScript                          Form behaviour, asynchronous
                                      requests, validation, progressive
                                      enhancement, Supabase JavaScript client

  Git/GitHub                          Branching, pull requests, code
                                      review, issue tracking

  Testing                             pytest or Django tests, API tests,
                                      browser automation

  Security                            Authentication, authorisation,
                                      CSRF, XSS, injection, secrets,
                                      privacy

  Vercel                              Python Functions, environment
                                      variables, preview deployments,
                                      function limits, logs

  Internationalisation                Django gettext, translation files,
                                      multilingual content review

  Operations                          Monitoring, logging,
                                      backup/restore, incident response

  Agricultural domain                 Crop/grade terminology, mandi
                                      operations, FPO and buyer workflows
  -----------------------------------------------------------------------

Suggested team responsibilities include product owner/domain lead,
Django backend developer, frontend/full-stack developer, UI/UX designer,
QA engineer, deployment/security support, Punjabi/Hindi reviewers,
agricultural market/FPO field expert, and legal/compliance advisor.

### 3.9.4 Development workflow

1.  Confirm pilot geography, crops, users, and business model.
2.  Conduct farmer/buyer field research and validate assumptions.
3.  Approve PRD, user flows, permissions, and legal workstream.
4.  Create Git repository and project structure.
5.  Set up Python, Django, Supabase PostgreSQL, Vercel, linting, and tests.
6.  Define PostgreSQL account schema and Supabase Auth JWT authentication flow; do
    not create a Django ORM user model for application data.
7.  Implement authentication, roles, consent, and audit foundations.
8.  Implement crop, unit, market, and translation reference data.
9.  Implement farmer profiles and produce listings.
10. Implement price data with provenance and freshness controls.
11. Implement buyer discovery, offers, and offer versioning.
12. Implement order state machine and concurrency-safe acceptance.
13. Implement fulfilment, weighment, transport, and payment records.
14. Implement notifications, support, and disputes.
15. Build staff workflows and operational dashboards.
16. Complete translations and accessibility testing.
17. Run security, performance, and end-to-end tests.
18. Pilot with a limited group of farmers and buyers.
19. Measure results, fix issues, and approve controlled expansion.
20. Maintain release notes, PostgreSQL schema migration scripts, backups, and
    ADRs.

### 3.9.5 Suggested delivery phases

  -----------------------------------------------------------------------
  Phase                               Scope
  ----------------------------------- -----------------------------------
  Phase 0 --- Discovery and           Research, requirements, field
  validation                          interviews, legal review,
                                      wireframes, data-source feasibility

  Phase 1 --- Foundation              Django project, Supabase Auth integration,
                                      PostgreSQL schema/migrations/RLS,
                                      database access layer, Vercel preview, language
                                      selection, roles, consent, audit,
                                      CI/CD

  Phase 2 --- Marketplace MVP         Farmer/buyer onboarding, crop
                                      catalogue, listings, search,
                                      offers, counter-offers, offer
                                      comparison

  Phase 3 --- Market intelligence     Authorised price sources, price
                                      history, provenance/freshness
                                      display, market comparison, admin
                                      import

  Phase 4 --- Transaction operations  Orders, inventory reservation,
                                      weighment, delivery, transport
                                      coordination, payment records,
                                      disputes

  Phase 5 --- Field-ready experience  Punjabi/Hindi review, audio
                                      assistance, low-bandwidth
                                      improvements, facilitator
                                      workflows, PWA enhancements, field
                                      testing

  Phase 6 --- Scale and integrations  Authorised institutional data
                                      connections, more states/languages,
                                      analytics, advanced matching,
                                      partner APIs, operational scaling
  -----------------------------------------------------------------------

Payment escrow, automatic government identity verification, live e-NAM
integration, AI price prediction, paid SMS verification, file uploads,
and automated logistics shall not be Phase 1 dependencies.

### 3.9.6 Edge cases and failure handling

The project shall define a user-facing message, safe system state,
retry/fallback, staff escalation, audit record, and test case for each
applicable case.

**Accounts and access** - Phone number already registered. -
Lost/recycled SIM or changed phone number. - Forgotten email or username
password. - Password reset without verified email. - Brute-force
attempts or suspected account takeover. - Supabase access/refresh token expires
or is rejected. - Shared family phone and multiple users. - User cannot
read or enter a long code. - Account pending, rejected, suspended, or
under appeal. - User requests correction or account closure. - Field
agent loses authorisation.

**Listings and inventory** - Farmer does not know exact quantity. -
Harvest date changes. - Crop quality differs from expected grade. -
Incorrect unit or conversion. - Same produce listed by farmer and FPO. -
Partial quantity sold to multiple buyers. - Two buyers attempt to
reserve the last quantity simultaneously. - Listing expires or is
withdrawn. - Duplicate or fraudulent listing.

**Prices and market data** - No price for selected crop/market/date. -
Price feed is stale, delayed, or unavailable. - Source changes field
definitions. - Unit differs between sources. - Variety or grade is not
comparable. - Market is closed or has no reported trades. - Price is an
outlier or data-entry error. - Source permission expires. - Imported
record is corrected later.

**Offers and orders** - Offer exceeds available quantity. - Offer
expires while farmer is viewing it. - Farmer accepts after listing is
reserved elsewhere. - Buyer withdraws or changes terms. - Farmer
counters while buyer submits another version. - Price or quantity
changes after acceptance. - Quality or weight is disputed. - Buyer or
farmer cancels. - Transporter does not arrive. - Goods are damaged,
rejected, or delayed. - Delivery acknowledgement is missing or
contested.

**Payments** - Manual payment declaration is disputed or inaccurate. -
Duplicate or out-of-order payment event. - Payment is initiated but not
settled. - Wrong amount or reference. - Refund or chargeback arises
outside the platform. - Payment is made outside the platform. - Bank
details are changed fraudulently. - Payment is delayed beyond agreed
terms.

**Platform and connectivity** - Mobile network drops during
submission. - User taps submit repeatedly. - Server restarts during an
order transaction. - Supabase Auth, PostgreSQL, browser push notifications, or an external
provider is unavailable. - PostgreSQL transaction retries or contention
occurs. - PostgreSQL query lacks required PostgreSQL indexes rule or exceeds intended
bounds. - PostgreSQL Security Rules or service-account permissions are
misconfigured. - browser push notifications token expires, rotates, or is invalid. - Vercel
Function times out, cold-starts, or reaches a runtime limit. - Database
export/backup or restore is required. - Browser closes with unsaved
changes. - User changes language mid-form. - Device has low storage or
an old browser. - Clock/timezone differs from server time.

### 3.9.7 Repository deliverables

The repository should contain:

``` text
README.md
project.md
CONTRIBUTING.md
CHANGELOG.md
LICENSE                         # after ownership/licensing is decided
SECURITY.md
.env.example                    # variable names only; no secrets
pyproject.toml
requirements.txt
vercel.json
api/index.py
supabase/
    database.rules.json
supabase/config.toml
docs/
    product-requirements.md
    user-journeys.md
    roles-permissions.md
    architecture.md
    postgres-data-model.md
    data-dictionary.md
    api-openapi.yaml
    integrations.md
    privacy-data-inventory.md
    threat-model.md
    deployment-runbook.md
    backup-restore.md
    postgres-rls-policies.md
    vercel-deployment.md
    notifications.md
    zero-billing-setup.md
    support-and-disputes.md
    translations-glossary.md
    test-plan.md
    adr/
```

Additional deliverables include working Django source code, PostgreSQL
schema/version migration scripts, automated tests, seed/reference data
with provenance, translation files and review records, wireframes,
operational SOPs, staff training materials, staging/demo environment,
and release checklist.

------------------------------------------------------------------------

# 4. Analysis Models

This section describes the analysis models used to understand the
requirements. The models are logical representations of the system, not
final UI or implementation diagrams. Each model is traceable to
requirements in Section 3.

## 4.1 Data Flow Diagrams (DFD)

### 4.1.1 Context-level DFD

**External entities** - Farmer / FPO operator. - Buyer / buyer
organisation. - Transporter. - Field facilitator / support agent. -
Administrator / specialist staff. - Supabase Auth. - Optional standards-based browser Web Push. - Authorised market-price data source, if available.

**Central process:** Farmer-to-Market Digital Platform (Django
application).

**Data stores:** Supabase PostgreSQL only.

``` text
Farmer / FPO -------- registration, profile, listing,
     |                offer decision, order acknowledgement
     v
+------------------------------------------------------+
|          Farmer-to-Market Digital Platform           |
|             Django + Django REST Framework           |
|                                                      |
|  Authentication | Listings | Prices | Offers         |
|  Orders | Notifications | Support | Staff Dashboard  |
+------------------------------------------------------+
     ^                 |                  |
     |                 |                  |
 Buyer / Buyer         v                  v
 Organisation     Supabase PostgreSQL      Optional browser Web Push
     |             (only database)    (best-effort delivery)
     |
     +--- search, offer, negotiation, order updates

Transporter <------ assigned job/status ------> Platform
Staff        <------ verification/moderation --> Platform
Price source ------ authorised price records --> Platform
Supabase Auth <---- access/refresh JWTs ----> Browser
```

**Narrative:** Users interact with the Django application through a
browser. Django validates credentials and requests, checks roles and
ownership, applies marketplace rules, and reads/writes application
records in PostgreSQL using trusted server-side access. browser push notifications is used to deliver
best-effort push notifications. The authoritative listing, offer, order,
and notification records remain in PostgreSQL.

**Traceability:** FR-005 to FR-014, FR-026 to FR-072, FR-073 to FR-085,
NFR-SEC-001 to NFR-SEC-012.

### 4.1.2 Farmer listing and buyer offer DFD

``` text
Farmer
  |
  | crop, quantity, unit, quality, location, availability
  v
Django validates listing
  |
  v
PostgreSQL: listings + farmer/crop/district indexes
  |
  v
Buyer searches eligible listings
  |
  | selected listing + proposed terms
  v
Django validates buyer, listing, quantity and terms
  |
  v
PostgreSQL: offers + offer version + buyer/farmer indexes
  |
  v
browser push notifications + in-app notification to farmer
  |
  v
Farmer compares / rejects / counters / accepts
  |
  v
Django validates action and current state
  |
  v
PostgreSQL transaction: reserve inventory and create order snapshot
  |
  v
Order event + in-app notifications + browser push notifications
```

**Narrative:** The farmer publishes structured produce data. The buyer
searches only listings they are authorised to view. The buyer submits an
offer, which is validated and stored with its version history. The
farmer receives an in-app notification and optional push. Acceptance
triggers a server-side transaction that protects inventory and creates
an order snapshot.

**Traceability:** FR-026 to FR-033, FR-040 to FR-054, NFR-REL-001 to
NFR-REL-006.

### 4.1.3 Market-price data DFD

``` text
Authorised source / authorised staff
              |
              | source, market, crop, observed date,
              | price, unit, grade/context
              v
       Django validation
              |
              v
     PostgreSQL: marketPrices
              |
              v
       Farmer price search
              |
              v
 Price result with source/date/unit/freshness
```

**Narrative:** Market-price information may be entered by authorised
staff or imported from an authorised source. Each record retains
provenance and freshness. The user interface must clearly distinguish
indicative/reference information from a guaranteed transaction price.

**Traceability:** FR-034 to FR-039, FR-078.

### 4.1.4 Authentication DFD

``` text
User enters email + password
              |
              v
       Supabase Auth email/password sign-in
              |
              v
 Supabase access/refresh tokens (JWT)
              |
              v
 Django verifies JWT and loads application profile
              |
              v
 Supabase access/refresh tokens (JWT)
              |
              v
 Protected Django API verifies JWT access token
              |
              v
 Role/ownership checks + authorised operation
```

**Narrative:** Supabase Auth validates the user credentials and issues access/refresh tokens. Protected API calls carry an access JWT that Django verifies before loading the application profile and performing role and ownership checks.

**Traceability:** FR-005 to FR-014, NFR-SEC-003 to NFR-SEC-006.

## 4.2 User and Transaction Flows

### 4.2.1 First visit to logout

1.  User opens the site over HTTPS.
2.  Landing page displays language selection and role-specific entry
    points.
3.  User selects Punjabi, Hindi, or English (subject to launch
    confirmation).
4.  User registers or logs in.
5.  Django validates credentials and account status.
6.  Supabase Auth JWT sign-in creates the authenticated browser
    session.
7.  User is redirected to the appropriate dashboard.
8.  Farmer/buyer onboarding and manual verification are completed as
    required.
9.  User performs listing, search, offer, order, or support actions.
10. User opens the account menu and logs out.
11. Supabase Auth sign-out and app-managed session cleanup occur.
12. User is redirected to the public landing page in the selected
    language.

### 4.2.2 Farmer onboarding

1.  Farmer selects village, block/tehsil, district, and state.
2.  Farmer may add farm location, crops grown, approximate production,
    and preferred market radius.
3.  Sensitive documents are not mandatory in the MVP.
4.  Optional guided walkthrough and call-for-help route are shown.
5.  Farmer reaches a dashboard with Sell Produce, Check Market Prices,
    My Offers, My Orders, and Get Help.

### 4.2.3 Buyer onboarding

1.  Buyer selects buyer type.
2.  Buyer creates an individual or organisation profile.
3.  Buyer enters business address, operating markets, produce
    categories, and contact person.
4.  Staff reviews the submission manually.
5.  Staff records approved, rejected, or more-information-needed status
    with reason.
6.  Buyer sees the verification status and applicable restrictions.

### 4.2.4 Offer acceptance and order creation

1.  Farmer opens an offer and reviews all commercial terms.
2.  System displays rate, unit, quantity, deductions, transport
    responsibility, quality terms, payment timing, expiry, and estimated
    net amount.
3.  Farmer confirms acceptance in their selected language.
4.  Django validates offer and listing state.
5.  PostgreSQL transaction reserves quantity and creates the order snapshot
    and event records.
6.  In-app notifications are created and browser push notifications push is attempted.
7.  If push fails, the order remains valid and visible in the
    application.

### 4.2.5 PostgreSQL data model

Supabase PostgreSQL is the only application database. The
proposed logical tree is:

``` text
/
├── users/{uid}
│   ├── username
│   ├── password_hash          # server-only; denied to clients
│   ├── role
│   ├── account_status
│   ├── preferred_language
│   └── created_at
├── publicProfiles/{uid}
├── farmerProfiles/{uid}
├── buyerProfiles/{uid}
├── organisations/{organisationId}
├── organisationMembers/{membershipId}
├── farms/{farmId}
├── farmerGroups/{groupId}
├── groupMemberships/{membershipId}
├── crops/{cropId}
├── cropTranslations/{cropId}/{language}
├── varieties/{varietyId}
├── units/{unitId}
├── qualityGrades/{gradeId}
├── listings/{listingId}
├── listingsByFarmer/{uid}/{listingId}
├── activeListingsByCrop/{cropId}/{listingId}
├── activeListingsByDistrict/{districtKey}/{listingId}
├── markets/{marketId}
├── marketPrices/{priceId}
├── priceSources/{sourceId}
├── offers/{offerId}
├── offersByListing/{listingId}/{offerId}
├── offersByBuyer/{buyerUid}/{offerId}
├── offersByFarmer/{farmerUid}/{offerId}
├── offerVersions/{offerId}/{versionId}
├── orders/{orderId}
├── ordersByFarmer/{farmerUid}/{orderId}
├── ordersByBuyer/{buyerUid}/{orderId}
├── orderEvents/{orderId}/{eventId}
├── weighments/{orderId}/{weighmentId}
├── transportJobs/{jobId}
├── paymentRecords/{paymentId}
├── notifications/{uid}/{notificationId}
├── deviceTokens/{uid}/{deviceId}
├── conversations/{conversationId}
├── messages/{conversationId}/{messageId}
├── consents/{uid}/{consentId}
├── verificationCases/{caseId}
├── supportTickets/{ticketId}
├── disputes/{disputeId}
├── reviews/{reviewId}
├── auditEvents/{eventId}
└── schemaVersion/{pathKey}
```

**Data-model rules** - Use stable Supabase Auth user IDs for account ownership. -
Use UUID primary keys for domain records. - Add relational indexes for frequently queried fields. - Use foreign keys and constraints for integrity. - Supabase Auth manages password hashes; do not duplicate credentials in application tables. - Protect private verification metadata with RLS and Django permissions. - Store money as
integer minor units and currency code. - Store quantity as validated
decimal string and explicit unit. - Store timestamps in UTC epoch
milliseconds or consistent ISO 8601. - Preserve accepted offer terms in
an immutable order snapshot. - Use explicit status enums and validate
state transitions in Django. - Use PostgreSQL transactions for inventory
reservation and offer acceptance. - Use idempotency keys for retryable
operations. - Do not store images, PDFs, identity documents, or other
large files in PostgreSQL. - Keep within current Supabase Free plan quotas and
monitor usage. - Use schema-version fields and migration scripts because
PostgreSQL has no Django ORM migrations.

### 4.2.6 PostgreSQL transaction plan for offer acceptance

1.  Django verifies the farmer's Supabase access token (JWT) and listing
    ownership.
2.  Django reads listing, offer, and availability using the Admin SDK.
3.  Django starts a transaction on the smallest shared
    inventory/availability node.
4.  The transaction checks that the offer is current, unexpired, and
    within available quantity.
5.  The system reserves quantity and records the accepted offer/order
    snapshot and audit/event records using a validated atomic strategy.
6.  Retries use the same idempotency key to avoid duplicate orders.
7.  Django sends an browser push notifications notification after the authoritative write.
8.  If notification delivery fails, the order remains valid and the
    in-app notification remains available.
9.  Concurrent buyers attempting to reserve the final quantity shall be
    tested before production.

------------------------------------------------------------------------

# 5. GitHub Link

**GitHub Repository:** \[To be added after repository creation\]

No GitHub repository URL was supplied in the source project
specification. This section shall be updated when the project repository
is created and made accessible to the intended reviewers.

# 6. Deployed Link

**Deployed Application:** \[To be added after successful deployment\]

No deployed application URL was supplied in the source project
specification. The first deployment target is Vercel Hobby for a
permitted non-commercial academic/demo environment, subject to current
Vercel terms and runtime constraints.

------------------------------------------------------------------------

## Final Project Baseline

The first release shall use Django and Django REST Framework for backend
logic, Supabase PostgreSQL as the only application database,
Supabase Auth email/password authentication, in-app notifications, and optional browser Web Push, and Vercel Hobby only for permitted non-commercial
academic/demo deployment.

The free-plan-focused MVP shall not use Firebase services, Supabase Storage, unapproved Edge Functions, paid SMS verification, or a payment gateway. It shall begin with Supabase Auth email/password sign-in, manual farmer and buyer verification,
text-first produce listings, buyer discovery, transparent offers, and
market-price references.

The project's differentiator is transparent price discovery and a
trustworthy, understandable route from a farmer's available produce to a
real buyer. The system must never hide the economics of an offer: rate,
unit, quantity, deductions, transport responsibility, quality
conditions, payment timing, and estimated net amount must be visible
before acceptance.

## Baseline Change-Control Rule

This SRS is the baseline for planning and implementation. It shall be
version-controlled. Every approved change shall record its reason,
owner, date, impact, and affected requirements. Major architecture
decisions shall be recorded in numbered ADRs. PostgreSQL schema changes shall
include versioning and migration scripts. API compatibility shall be
maintained where practical. Scope changes shall require product-owner
approval and regression tests. Transaction and audit history shall be
preserved.

A stable foundation comes from explicit decisions, modular design,
documentation, tests, and controlled change---not from refusing all
future changes.
