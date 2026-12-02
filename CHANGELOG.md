# Changelog

## 0.1.0 — 2026-12-01
- Initial complete MVP implementation aligned with `Farmer_to_Market_SRS.md` v1.4 (Supabase PostgreSQL + Supabase Auth + Django + DRF).
- Added versioned PostgreSQL schema (`supabase/migrations/0001_init.sql`) with default-deny RLS and immutability triggers (`orders.terms_snapshot`, `order_events`, `audit_events`).
- Implemented modular service layer (`services/`, `apps/*/services.py`), web UI views/templates, `/api/v1/` REST API, custom staff portal, and management commands (`db_migrate`, `seed_reference_data`, `seed_demo_data`, `provision_admin`, `backup_restore`, `compile_translations`, `dev_server`).
- Added Punjabi (`pa`), Hindi (`hi`), and English (`en`) translation catalogs (draft translations pending native-speaker field review).
- Added unit, security/RLS/immutability, and concurrent end-to-end tests in `tests/`.
