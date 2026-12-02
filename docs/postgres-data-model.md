# PostgreSQL Data Model (`app` schema)

Schema defined in [`supabase/migrations/0001_init.sql`](../supabase/migrations/0001_init.sql).

## Core Table Groups
- **Identity & Throttling:** `app.users`, `app.login_attempts` (stores SHA-256 `key_hash` only).
- **Profiles & Authority:** `app.farmer_profiles` (`phone_verified` constrained `false`), `app.buyer_profiles`, `app.transporter_profiles`, `app.farms`, `app.farmer_groups`, `app.group_authorisations`, `app.facilitator_actions`, `app.verification_cases`.
- **Reference Catalogue:** `app.crops` (English/Hindi/Punjabi + synonyms), `app.varieties`, `app.units` (`kg_factor`), `app.quality_grades`, `app.markets`.
- **Marketplace:** `app.listings`, `app.listing_versions`, `app.listing_reports`, `app.offers`, `app.offer_versions`.
- **Market Intelligence:** `app.price_sources` (`is_demo` flag), `app.market_prices` (`min_paise`, `modal_paise`, `max_paise`, `correction_of`), `app.price_import_logs`.
- **Orders & Fulfilment:** `app.orders` (trigger `orders_immutable_terms`), `app.order_events` (trigger `order_events_append_only`), `app.weighments`, `app.transport_jobs`, `app.payment_records` (self-reported external settlements; no card/PIN columns).
- **Notifications & Governance:** `app.notifications`, `app.push_subscriptions`, `app.notification_failures`, `app.support_tickets`, `app.ticket_replies`, `app.disputes`, `app.dispute_notes`, `app.data_requests`, `app.consents`, `app.audit_events` (trigger `audit_events_append_only`).

## Money, Quantity & Timestamp Conventions
- **Money:** Integer minor units (`bigint` paise) + `currency = 'INR'`. No binary floats.
- **Quantities:** `numeric(14,3)` > 0 paired with `unit_id`.
- **Timestamps:** `timestamptz` stored in UTC.
