# Krishi Vyapar — P2 Staff Administration & FPO Completion Report

## 1. Completed Modules, Routes & Permissions

| Module | Route(s) | Required Permission(s) | Primary Tables Used | Workflows & Controls |
|---|---|---|---|---|
| **P2.1** Verification Inspector | `/staff/verifications/`, `/staff/verifications/<uuid:subject_uid>/` | `verification.review` (`verification_staff`, `admin`) | `app.users`, `app.farmer_profiles`, `app.buyer_profiles`, `app.transporter_profiles`, `app.farms`, `app.farmer_groups`, `app.group_authorisations`, `app.verification_cases`, `app.audit_events` | Paginated verification queue + full applicant dossier with masked email, role profile/farms/groups, previous decisions & reviewer notes, safe audit trail, and guard preventing verification of staff accounts. |
| **P2.2** Staff Orders & Offers Console | `/staff/orders/`, `/staff/orders/<uuid:order_id>/`, `/staff/offers/`, `/staff/offers/<uuid:offer_id>/` | `orders.view_all` (`support_agent`, `dispute_officer`, `finance_staff`, `admin`); `offers.view_all` (`support_agent`, `dispute_officer`, `admin`) | `app.orders`, `app.order_events`, `app.weighments`, `app.transport_jobs`, `app.payment_records`, `app.disputes`, `app.offers`, `app.offer_versions`, `app.listings`, `app.crops`, `app.users`, `app.buyer_profiles` | Read-only searchable/filterable consoles (order ref/ID, status, party, crop, date range) and immutable detail views (`POST` rejected with HTTP 403). |
| **P2.3** Transport & Delivery Console | `/staff/transport/` | `transport.view` (`support_agent`, `dispute_officer`, `admin`); `transport.assign` (`support_agent`, `admin`) for assignments/reassignments | `app.transport_jobs`, `app.transporter_profiles`, `app.orders`, `app.order_events`, `app.weighments`, `app.users`, `app.audit_events`, `app.notifications` | Filterable job list (including delayed filter `scheduled_for < now()`), registered transporter verification overview, audited reassignment with mandatory intervention reason, and conflict guard blocking reassignment of delivered/cancelled jobs. |
| **P2.4** Profile Directory & Controlled Corrections | `/staff/profiles/`, `/staff/profiles/<uuid:uid>/` | `profiles.view` (`support_agent`, `verification_staff`, `dispute_officer`, `admin`); `profiles.correct` (`support_agent`, `admin`) | `app.users`, `app.farmer_profiles`, `app.buyer_profiles`, `app.transporter_profiles`, `app.farms`, `app.farmer_groups`, `app.group_authorisations`, `app.verification_cases`, `app.listings`, `app.orders`, `app.audit_events` | Searchable directory with masked emails; detail view; strictly allowlisted role-profile corrections requiring reason (>= 5 chars), recording `before`/`after` values in `app.audit_events`, and never altering `role`, `verification_status`, or `account_status`. |
| **P2.5** Consent & Data-Request Console | `/staff/consents/` | `consents.view` (`support_agent`, `dispute_officer`, `admin`); `data_requests.manage` (`support_agent`, `admin`) for processing decisions | `app.consents`, `app.data_requests`, `app.users`, `app.audit_events` | Searchable consent ledger and data-request queue; separates read-only review from completion/rejection decisions; requires handling reason when rejecting; preserves lawful transaction retention on closure. |
| **P2.6** Enhanced Audit Log Explorer | `/staff/audit/` | `audit.view` (`admin` only) | `app.audit_events`, `app.notification_failures`, `app.users` | Server-side filtering by actor, action, entity type, entity ID, date range, and metadata search with pagination; defensive secret/token stripping on write & read; read-only (`POST` returns 403, DB trigger enforces append-only). |
| **P2.7** Read-Only System Health & Schema Dashboard | `/staff/system/` | `system.health` (`admin` only) | `pg_class`, `pg_namespace`, `information_schema.role_table_grants`, `pg_stat_user_tables`, `app.schema_migrations`, `app.data_requests`, `app.notification_failures`, `app.revoked_sessions` | Fixed read-only SQL checks under `3000ms` `statement_timeout`: connectivity, PG version, pending/applied SQL migrations, missing tables, RLS enforcement, zero `anon`/`authenticated` grants, table stats, warnings vs failures (`POST` returns 403, zero secrets/DSN exposed). |
| **P2.8** FPO Functional Follow-Up | `/api/v1/offers/`, `/farmer/offers/`, `/fpo/dashboard/`, `/orders/<id>/` | Active `group_authorisations` with `scope='respond_offers'` (or `'manage_listings'` for `authorised_farmers`) | `app.group_authorisations`, `app.farmer_groups`, `app.offers`, `app.orders`, `app.weighments`, `app.order_events`, `app.notifications`, `app.audit_events` | 1. `profiles.authorised_farmers` deduplicates across groups (`SELECT DISTINCT`).<br>2. Added `offers.list_for_fpo` enforcing active `respond_offers` scope (`EXISTS` semi-join) on both API and web.<br>3. Added `orders._party_side` so FPO order actions mark `farmer_ack_at`, notify the buyer, and preserve `actor_uid=fpo.uid` + `on_behalf_of=farmer.uid` in audit logs. |

---

## 2. Verification Results
Executed sequentially after the final P2 edit:
- `.\.venv\Scripts\pytest -v tests/test_p2_staff_and_fpo.py`: **4 passed** (`exit 0`).
- `.\.venv\Scripts\pytest -v tests/test_p2_admin_consoles.py`: **4 passed** (`exit 0`).
- `.\.venv\Scripts\pytest -v`: **47 passed** in `112.33s` (`test_atomicity.py`: 4, `test_auth_security.py`: 17, `test_marketplace_e2e.py`: 5, `test_p1_hardening.py`: 7, `test_p2_admin_consoles.py`: 4, `test_p2_staff_and_fpo.py`: 4, `test_unit.py`: 6; `exit 0`).
- `.\.venv\Scripts\ruff check .`: **All checks passed!** (`exit 0`).
- `.\.venv\Scripts\python manage.py check`: **System check identified no issues (0 silenced).** (`exit 0`).
- `git diff --check`: **clean** (`exit 0`).

---

## 3. Known Limitations & Items Carried to P3
- Controlled profile corrections (`P2.4`) apply to `farmer_profile`, `buyer_profile`, and `transporter_profile`; `fpo_operator` farmer groups and individual `farms` remain managed/audited separately.
- Transporter availability/capacity flags do not exist in the current `app.transporter_profiles` schema; `P3.2` will complete transporter onboarding/profile completeness within the existing schema without fabricating unsupported fields.
- Staff-assisted password recovery (`P3.3`), SSRF-safe Web Push validation (`P3.4`), and translation/legal review (`P3.5`) remain next in Part 6.
