# Farmer-to-Market Digital Platform

A multilingual, mobile-first web application built with **Python + Django + Django REST Framework**, backed solely by **Supabase PostgreSQL** and **Supabase Auth**, designed for transparent price discovery and direct farmer-to-buyer produce linkage.

> **Baseline:** Implemented against `Farmer_to_Market_SRS.md` (v1.4 — Supabase PostgreSQL + Supabase Auth architecture).
> **Hosting Notice:** Configured for **Vercel Hobby** solely for eligible non-commercial academic/demonstration use. A commercial marketplace must verify eligibility and use an appropriate commercial hosting plan.

## Key Capabilities

- **Multilingual UI (Punjabi, Hindi, English):** Cookie/profile-persisted language selector, browser-language suggestion without forcing, and translated crop/unit catalogues (Hindi/Punjabi strings are draft translations awaiting native-speaker field review).
- **Zero-Billing MVP Architecture:** No Firebase, no second database, no paid SMS OTP, no payment gateway, no file/image uploads, no Redis/Celery/WebSockets.
- **Role-Based Access & Least Privilege:** Farmer, FPO/Group Operator (with explicit per-scope farmer consent), Buyer, Transporter, Field Facilitator, and specialist Staff roles.
- **Transparent Offers & Concurrency-Safe Orders:** Structured offer terms with upfront gross, transport, commission, deductions, and estimated net proceeds; immutable offer version history; `SELECT ... FOR UPDATE` PostgreSQL transactions with idempotency keys preventing oversell.
- **Market Price Discovery:** Dated price records with source/licence attribution, freshness (`fresh` / `aging` / `stale`), manual/CSV staff entry, correction/retraction audit trail, and clear `[DEMO]` labelling for sample data.
- **Fulfilment, Weighment, External Payment Declarations & Disputes:** Immutable accepted order snapshots, append-only `order_events` and `audit_events` triggers, self-reported payment declarations (verified manually by finance staff), support tickets, and dispute handling.
- **Authoritative In-App Notifications + Optional Web Push:** Push failures never roll back database writes.

## Technology Stack

- **Backend:** Python 3.10+, Django 5.2, Django REST Framework 3.16
- **Database:** Supabase PostgreSQL (`app` schema, RLS enabled default-deny for `anon`/`authenticated`, accessed server-side via `psycopg`)
- **Authentication:** Supabase Auth email/password + JWT verification (`LocalDevAuthProvider` available for offline dev/tests only)
- **Frontend:** Django templates, semantic HTML, responsive mobile-first CSS, progressive JavaScript, Web Push service worker (`/sw.js`)
- **Local Testing:** Embedded PostgreSQL (`pgserver`) + `pytest`

## Local Setup & Run

1. **Create and activate virtual environment:**
   ```powershell
   python -m venv .venv
   .\.venv\Scripts\Activate.ps1
   pip install -r requirements-dev.txt
   ```
2. **Start local development server (embedded PostgreSQL + demo data):**
   ```powershell
   python manage.py dev_server
   ```
   This starts embedded PostgreSQL in `.pgdata/`, runs `db_migrate --dev-auth`, seeds reference data and clearly labelled `[DEMO]` sample data, compiles translations, and serves at `http://127.0.0.1:8000/`.
3. **Demo accounts (created by `seed_demo_data`, local dev only):**
   - Farmer: `demo_farmer` / `DemoFarmerPass123`
   - Buyer: `demo_buyer` / `DemoBuyerPass123`
   - Transporter: `demo_driver` / `DemoDriverPass123`
   - Admin: `demo_admin` / `DemoAdminPass123`

## Running with a Supabase Project

1. Copy `.env.example` to `.env` and fill in `DATABASE_URL`, `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_JWT_SECRET` (or JWKS), and set `AUTH_PROVIDER=supabase`.
2. Apply schema migrations and reference data:
   ```powershell
   python manage.py db_migrate
   python manage.py seed_reference_data
   python manage.py compile_translations
   ```
3. Provision the initial administrator via CLI:
   ```powershell
   python manage.py provision_admin --email admin@example.org --username platform_admin --password "ReplaceWithLongPassword" --name "Platform Admin"
   ```

## Running Tests & Linting

```powershell
.\.venv\Scripts\pytest -v
.\.venv\Scripts\ruff check .
```

See [docs/test-plan.md](docs/test-plan.md) and [requirements-traceability.md](requirements-traceability.md) for full details.
