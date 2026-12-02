# Test Plan

## Automated Suites (`tests/`)
Executed via `.\.venv\Scripts\pytest -v` against an isolated embedded PostgreSQL 16 instance (`pgserver`):

1. **Unit Tests (`tests/test_unit.py`):**
   - Money parsing/formatting (`paise`, Indian grouping, negative/3-decimal rejection)
   - Quantity validation
   - Offer net-proceeds calculation (`offer_economics`)
   - Listing & order state machine transitions
   - Price freshness (`fresh` / `aging` / `stale`)
   - Notification parameter sanitisation & multilingual rendering (`hi`, `pa`)
2. **Authentication, RLS & Security Tests (`tests/test_auth_security.py`):**
   - Staff role self-registration blocked
   - Login throttling, lockout, and non-revealing errors
   - Missing/invalid/logged-out JWT rejection
   - Suspended account rejection
   - Ownership violations (Farmer B editing Farmer A's listing), offer confidentiality (Buyer B reading Buyer A's offer), staff least privilege
   - Staff-assisted recovery & account closure
   - PostgreSQL RLS default-deny check (`SET LOCAL ROLE anon` / `authenticated`)
   - Immutability triggers (`orders.terms_snapshot`, `order_events`, `audit_events`)
   - Absence of prohibited dependencies
3. **End-to-End & Concurrency Tests (`tests/test_marketplace_e2e.py`):**
   - Landing page & `en` / `pa` / `hi` language switching
   - Full marketplace lifecycle (farmer/buyer onboarding, verification, FPO consent, CSV price import & comparison, listing edit notifications, multi-version counter-offers, idempotent order creation, weighment & ack, transporter job isolation, credential-checked self-reported payments + finance verification, dispute open/resolve)
   - Multi-threaded concurrent `accept_offer` preventing oversell on last remaining quantity
   - Notification push failure isolation & backup/restore roundtrip

## Manual Acceptance Checklist
- Verify Punjabi (Gurmukhi) and Hindi (Devanagari) rendering on low-cost Android mobile viewports.
- Verify browser Web Push permission grant/deny flows over HTTPS with VAPID keys configured.
- Verify Supabase Auth + RLS on a live Free-plan Supabase project and preview Vercel deployment before pilot use.
