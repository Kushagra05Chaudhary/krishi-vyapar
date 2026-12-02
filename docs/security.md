# Security Architecture & Threat Model

## Authentication & Token Flow
- **Production (`AUTH_PROVIDER=supabase`):** Users register and sign in via Supabase Auth email/password (`services/auth.py`). Django never stores password hashes in `app.users`.
- **Browser Sessions:** Access and refresh JWTs are stored inside Django's signed `HttpOnly`, `SameSite=Lax` (`Secure` in production) session cookie and verified on requests by `SupabaseSessionMiddleware`.
- **API Requests:** `/api/v1/*` protected endpoints require `Authorization: Bearer <access_token>` verified by `SupabaseJWTAuthentication` (`apps/api/authentication.py`). The UID is always derived from verified JWT claims (`sub`), never from request JSON.
- **Throttling & Non-Revealing Errors:** `app.login_attempts` records hashed identifier/IP failures; after 5 failures in 15 minutes, attempts are locked out for 15 minutes with progressive delays and uniform error strings.

## Threat Model Mitigations
- **IDOR / Broken Object Access:** Every listing, offer, order, ticket, and dispute query checks ownership or active FPO authorisation. Buyer A cannot read Buyer B's offer (`FR-051`).
- **Mass Assignment & Privilege Escalation:** Self-registration rejects staff roles (`SELF_REGISTER_ROLES`); status/role fields are never blindly bound from request payloads.
- **Oversell / Race Conditions:** `accept_offer` uses `SELECT ... FOR UPDATE` on `app.offers` and `app.listings` plus unique `idempotency_key`.
- **Tampering with History:** PostgreSQL triggers block updates to accepted order terms (`orders_immutable_terms`) and block update/delete on `order_events` and `audit_events`.
- **Sensitive Credential Exclusion:** `declare_payment` rejects reference notes matching 12-19 digit card patterns or PIN/CVV/password keywords (`FR-063`).
- **XSS / CSRF / SQL Injection:** Django template auto-escaping, `CsrfViewMiddleware`, `XFrameOptionsMiddleware` (`DENY`), and strictly parameterised `psycopg` SQL queries.
