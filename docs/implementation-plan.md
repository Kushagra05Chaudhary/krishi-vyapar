# Implementation Plan — Farmer-to-Market Digital Platform

## 1. Confirmed Baseline & Constraints
- **SRS Authority:** `Farmer_to_Market_SRS.md` (v1.4 — Supabase PostgreSQL + Supabase Auth).
- **Mandatory Stack:** Python 3.10+, Django 5.2, Django REST Framework 3.16, Supabase PostgreSQL (`app` schema only, no Django ORM application tables), Supabase Auth email/password JWTs, in-app notifications + optional browser Web Push, Django templates + responsive CSS + progressive JS.
- **Excluded Services:** Firebase, SQLite/second DB, Supabase Storage, Edge Functions, SMS OTP, payment gateways, Redis/Celery/WebSockets, file/image uploads.
- **Hosting Target:** Vercel Hobby (non-commercial academic/demo use only).

## 2. Modular Architecture
- `services/`: `db.py` (psycopg connection & transactions), `auth.py` (SupabaseAuthProvider + dev/test-only LocalDevAuthProvider + login throttling), `money.py` (integer paise & Decimal quantities), `ids.py`, `errors.py`.
- `apps/`: `core`, `accounts`, `profiles`, `catalog`, `listings`, `market_prices`, `offers`, `orders`, `notifications`, `support`, `staff`, `audit`, `api`.
- `supabase/migrations/0001_init.sql`: normalised tables, constraints, indexes, triggers (`orders_immutable_terms`, `order_events_append_only`, `audit_events_append_only`), and default-deny RLS.

## 3. Phases & Verification
- **Phase A (Foundation):** Schema, `db.py`, `auth.py`, roles/permissions, i18n middleware, base layout.
- **Phase B (Core Marketplace):** Profiles, verification, crop catalogue, listings, buyer search, offers & counter-offer versions, concurrency-safe acceptance (`SELECT ... FOR UPDATE`).
- **Phase C (Operations):** Market prices + CSV import/corrections, order fulfilment, weighments, transporter jobs, manual payment declarations, disputes, support, custom staff portal.
- **Phase D (Field Readiness):** In-app inbox, optional Web Push + `/sw.js`, Punjabi/Hindi draft catalogs, `speechSynthesis` audio helper, form draft persistence across language switches.
- **Phase E (Tests & Docs):** Embedded PostgreSQL (`pgserver`) unit/security/RLS/concurrency/E2E suite, backup/restore CLI, Vercel config, and complete documentation.
