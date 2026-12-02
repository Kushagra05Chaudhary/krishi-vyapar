-- Farmer-to-Market Digital Platform — schema version 1
-- Target: Supabase PostgreSQL (Free plan). Applied with `python manage.py db_migrate`.
-- All application tables live in schema `app`. Row Level Security is ENABLED on every
-- table with NO policies for the `anon` / `authenticated` roles => default deny for the
-- Supabase Data API. Django connects with a server-only role and enforces authorisation
-- in its service layer (NFR-SEC-002, NFR-SEC-006).

CREATE SCHEMA IF NOT EXISTS app;
SET search_path TO app, public;

-- ---------------------------------------------------------------- accounts
CREATE TABLE app.users (
    uid                 uuid PRIMARY KEY,               -- Supabase Auth user id
    email               text NOT NULL UNIQUE,
    username            text NOT NULL UNIQUE CHECK (username ~ '^[a-z0-9_.]{3,30}$'),
    display_name        text NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 100),
    role                text NOT NULL CHECK (role IN ('farmer','fpo_operator','buyer','transporter',
                            'facilitator','support_agent','verification_staff','listing_moderator',
                            'price_manager','dispute_officer','finance_staff','admin')),
    account_status      text NOT NULL DEFAULT 'active'
                            CHECK (account_status IN ('active','suspended','closed')),
    verification_status text NOT NULL DEFAULT 'pending'
                            CHECK (verification_status IN ('pending','approved','rejected','more_info','suspended')),
    preferred_language  text NOT NULL DEFAULT 'en' CHECK (preferred_language IN ('en','hi','pa')),
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    closed_at           timestamptz
);
CREATE INDEX users_role_idx ON app.users(role, verification_status);

-- Login throttling (stateless functions => persisted in DB, FR-010)
CREATE TABLE app.login_attempts (
    id           bigserial PRIMARY KEY,
    key_hash     text NOT NULL,          -- sha256 of normalised identifier / ip, never raw
    success      boolean NOT NULL,
    attempted_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX login_attempts_key_idx ON app.login_attempts(key_hash, attempted_at DESC);

-- ---------------------------------------------------------------- profiles
CREATE TABLE app.farmer_profiles (
    uid              uuid PRIMARY KEY REFERENCES app.users(uid),
    full_name        text NOT NULL,
    village          text NOT NULL,
    block            text NOT NULL DEFAULT '',
    district         text NOT NULL,
    state            text NOT NULL,
    contact_phone    text NOT NULL DEFAULT '',
    phone_verified   boolean NOT NULL DEFAULT false CHECK (phone_verified = false), -- FR-007: never verified in MVP
    market_radius_km integer CHECK (market_radius_km IS NULL OR market_radius_km BETWEEN 1 AND 1000),
    crops_grown      text NOT NULL DEFAULT '',
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX farmer_profiles_district_idx ON app.farmer_profiles(lower(district));

CREATE TABLE app.buyer_profiles (
    uid                uuid PRIMARY KEY REFERENCES app.users(uid),
    buyer_type         text NOT NULL CHECK (buyer_type IN ('trader','wholesaler','retailer','processor','institution')),
    organisation_name  text NOT NULL,
    business_address   text NOT NULL,
    district           text NOT NULL,
    state              text NOT NULL,
    operating_markets  text NOT NULL DEFAULT '',
    produce_categories text NOT NULL DEFAULT '',
    contact_person     text NOT NULL,
    contact_phone      text NOT NULL DEFAULT '',
    updated_at         timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.transporter_profiles (
    uid           uuid PRIMARY KEY REFERENCES app.users(uid),
    full_name     text NOT NULL,
    vehicle_type  text NOT NULL DEFAULT '',
    district      text NOT NULL,
    state         text NOT NULL,
    contact_phone text NOT NULL DEFAULT '',
    updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.farms (
    id               uuid PRIMARY KEY,
    farmer_uid       uuid NOT NULL REFERENCES app.users(uid),
    name             text NOT NULL,
    village          text NOT NULL,
    district         text NOT NULL,
    approx_area_acres numeric(10,2) CHECK (approx_area_acres IS NULL OR approx_area_acres > 0),
    crops            text NOT NULL DEFAULT '',
    approx_production text NOT NULL DEFAULT '',
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX farms_farmer_idx ON app.farms(farmer_uid);

-- FPO / groups and explicit farmer authorisation (FR-024)
CREATE TABLE app.farmer_groups (
    id           uuid PRIMARY KEY,
    name         text NOT NULL,
    district     text NOT NULL,
    state        text NOT NULL,
    operator_uid uuid NOT NULL REFERENCES app.users(uid),
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE app.group_authorisations (
    id                 uuid PRIMARY KEY,
    group_id           uuid NOT NULL REFERENCES app.farmer_groups(id),
    farmer_uid         uuid NOT NULL REFERENCES app.users(uid),
    scope              text NOT NULL CHECK (scope IN ('manage_listings','respond_offers')),
    status             text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','active','revoked')),
    farmer_consented_at timestamptz,
    created_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (group_id, farmer_uid, scope)
);
CREATE INDEX group_auth_farmer_idx ON app.group_authorisations(farmer_uid, status);

-- Assisted onboarding audit (FR-021)
CREATE TABLE app.facilitator_actions (
    id              bigserial PRIMARY KEY,
    facilitator_uid uuid NOT NULL REFERENCES app.users(uid),
    farmer_uid      uuid NOT NULL REFERENCES app.users(uid),
    action          text NOT NULL,
    permission_note text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.verification_cases (
    id           uuid PRIMARY KEY,
    subject_uid  uuid NOT NULL REFERENCES app.users(uid),
    status       text NOT NULL CHECK (status IN ('pending','approved','rejected','more_info','suspended')),
    reviewer_uid uuid REFERENCES app.users(uid),
    reason       text NOT NULL DEFAULT '',
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX verification_subject_idx ON app.verification_cases(subject_uid, created_at DESC);

-- ---------------------------------------------------------------- reference data
CREATE TABLE app.crops (
    id       text PRIMARY KEY CHECK (id ~ '^[a-z0-9_]{2,40}$'),
    name_en  text NOT NULL,
    name_hi  text NOT NULL DEFAULT '',
    name_pa  text NOT NULL DEFAULT '',
    synonyms text NOT NULL DEFAULT '',   -- comma separated local names / spellings (FR-027)
    active   boolean NOT NULL DEFAULT true
);
CREATE TABLE app.varieties (
    id      text PRIMARY KEY,
    crop_id text NOT NULL REFERENCES app.crops(id),
    name    text NOT NULL
);
CREATE TABLE app.units (
    id        text PRIMARY KEY,
    name_en   text NOT NULL,
    name_hi   text NOT NULL DEFAULT '',
    name_pa   text NOT NULL DEFAULT '',
    kg_factor numeric(12,4) NOT NULL CHECK (kg_factor > 0)
);
CREATE TABLE app.quality_grades (
    id          text PRIMARY KEY,
    crop_id     text REFERENCES app.crops(id),
    code        text NOT NULL,
    description text NOT NULL DEFAULT ''
);
CREATE TABLE app.markets (
    id       text PRIMARY KEY,
    name     text NOT NULL,
    district text NOT NULL,
    state    text NOT NULL
);

-- ---------------------------------------------------------------- listings
CREATE TABLE app.listings (
    id                 uuid PRIMARY KEY,
    farmer_uid         uuid NOT NULL REFERENCES app.users(uid),
    created_by_uid     uuid NOT NULL REFERENCES app.users(uid),
    on_behalf_group_id uuid REFERENCES app.farmer_groups(id),
    crop_id            text NOT NULL REFERENCES app.crops(id),
    variety_id         text REFERENCES app.varieties(id),
    grade_id           text REFERENCES app.quality_grades(id),
    quantity           numeric(14,3) NOT NULL CHECK (quantity > 0),
    available_quantity numeric(14,3) NOT NULL CHECK (available_quantity >= 0),
    unit_id            text NOT NULL REFERENCES app.units(id),
    village            text NOT NULL,
    district           text NOT NULL,
    state              text NOT NULL,
    available_from     date NOT NULL,
    pickup_terms       text NOT NULL CHECK (pickup_terms IN ('buyer_picks_up','farmer_delivers','negotiable')),
    notes              text NOT NULL DEFAULT '' CHECK (char_length(notes) <= 1000),
    status             text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','pending_review','active','paused',
                            'partially_reserved','sold','closed','rejected','expired','withdrawn')),
    version            integer NOT NULL DEFAULT 1,
    expires_at         timestamptz,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    CHECK (available_quantity <= quantity)
);
CREATE INDEX listings_farmer_idx   ON app.listings(farmer_uid, created_at DESC);
CREATE INDEX listings_crop_idx     ON app.listings(crop_id, status);
CREATE INDEX listings_district_idx ON app.listings(lower(district), status);
CREATE INDEX listings_status_idx   ON app.listings(status, created_at DESC);

CREATE TABLE app.listing_versions (
    id         bigserial PRIMARY KEY,
    listing_id uuid NOT NULL REFERENCES app.listings(id),
    version    integer NOT NULL,
    snapshot   jsonb NOT NULL,
    changed_by uuid NOT NULL REFERENCES app.users(uid),
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (listing_id, version)
);

CREATE TABLE app.listing_reports (
    id           uuid PRIMARY KEY,
    listing_id   uuid NOT NULL REFERENCES app.listings(id),
    reporter_uid uuid NOT NULL REFERENCES app.users(uid),
    reason       text NOT NULL,
    status       text NOT NULL DEFAULT 'open' CHECK (status IN ('open','actioned','dismissed')),
    decision     text NOT NULL DEFAULT '',
    decided_by   uuid REFERENCES app.users(uid),
    created_at   timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------- market prices
CREATE TABLE app.price_sources (
    id               uuid PRIMARY KEY,
    name             text NOT NULL,
    licence_notes    text NOT NULL,
    retrieval_method text NOT NULL,
    reference        text NOT NULL DEFAULT '',
    is_demo          boolean NOT NULL DEFAULT false,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE app.market_prices (
    id            uuid PRIMARY KEY,
    crop_id       text NOT NULL REFERENCES app.crops(id),
    variety_id    text REFERENCES app.varieties(id),
    grade_id      text REFERENCES app.quality_grades(id),
    market_id     text NOT NULL REFERENCES app.markets(id),
    observed_on   date NOT NULL,
    min_paise     bigint CHECK (min_paise IS NULL OR min_paise > 0),
    modal_paise   bigint CHECK (modal_paise IS NULL OR modal_paise > 0),
    max_paise     bigint CHECK (max_paise IS NULL OR max_paise > 0),
    unit_id       text NOT NULL REFERENCES app.units(id),
    currency      text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    source_id     uuid NOT NULL REFERENCES app.price_sources(id),
    status        text NOT NULL DEFAULT 'active' CHECK (status IN ('active','corrected','retracted')),
    correction_of uuid REFERENCES app.market_prices(id),
    note          text NOT NULL DEFAULT '',
    imported_by   uuid NOT NULL REFERENCES app.users(uid),
    imported_at   timestamptz NOT NULL DEFAULT now(),
    CHECK (coalesce(min_paise, modal_paise, max_paise) IS NOT NULL),
    CHECK (min_paise IS NULL OR max_paise IS NULL OR min_paise <= max_paise)
);
CREATE INDEX market_prices_search_idx ON app.market_prices(crop_id, market_id, observed_on DESC) WHERE status = 'active';
CREATE TABLE app.price_import_logs (
    id         bigserial PRIMARY KEY,
    staff_uid  uuid NOT NULL REFERENCES app.users(uid),
    rows_ok    integer NOT NULL,
    rows_failed integer NOT NULL,
    details    jsonb NOT NULL DEFAULT '[]',
    created_at timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------- offers
CREATE TABLE app.offers (
    id              uuid PRIMARY KEY,
    listing_id      uuid NOT NULL REFERENCES app.listings(id),
    buyer_uid       uuid NOT NULL REFERENCES app.users(uid),
    farmer_uid      uuid NOT NULL REFERENCES app.users(uid),
    status          text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending','countered','accepted','rejected','withdrawn','expired')),
    current_version integer NOT NULL DEFAULT 1,
    awaiting        text NOT NULL DEFAULT 'farmer' CHECK (awaiting IN ('farmer','buyer','none')),
    idempotency_key text NOT NULL UNIQUE,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX offers_listing_idx ON app.offers(listing_id, created_at DESC);
CREATE INDEX offers_buyer_idx   ON app.offers(buyer_uid, created_at DESC);
CREATE INDEX offers_farmer_idx  ON app.offers(farmer_uid, created_at DESC);

CREATE TABLE app.offer_versions (
    id                      bigserial PRIMARY KEY,
    offer_id                uuid NOT NULL REFERENCES app.offers(id),
    version                 integer NOT NULL,
    proposed_by_uid         uuid NOT NULL REFERENCES app.users(uid),
    proposed_by_side        text NOT NULL CHECK (proposed_by_side IN ('buyer','farmer')),
    quantity                numeric(14,3) NOT NULL CHECK (quantity > 0),
    rate_paise              bigint NOT NULL CHECK (rate_paise > 0),
    currency                text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    rate_unit_id            text NOT NULL REFERENCES app.units(id),
    quality_requirements    text NOT NULL DEFAULT '',
    delivery_responsibility text NOT NULL CHECK (delivery_responsibility IN ('buyer_picks_up','farmer_delivers')),
    destination             text NOT NULL DEFAULT '',
    transport_payer         text NOT NULL CHECK (transport_payer IN ('buyer','farmer')),
    transport_cost_paise    bigint NOT NULL DEFAULT 0 CHECK (transport_cost_paise >= 0),
    commission_paise        bigint NOT NULL DEFAULT 0 CHECK (commission_paise >= 0),
    other_deductions_paise  bigint NOT NULL DEFAULT 0 CHECK (other_deductions_paise >= 0),
    deduction_notes         text NOT NULL DEFAULT '',
    quality_adjustment_terms text NOT NULL DEFAULT '',
    payment_method          text NOT NULL CHECK (payment_method IN ('cash','bank_transfer','upi','cheque')),
    payment_due_days        integer NOT NULL CHECK (payment_due_days BETWEEN 0 AND 90),
    expires_at              timestamptz NOT NULL,
    notes                   text NOT NULL DEFAULT '' CHECK (char_length(notes) <= 1000),
    created_at              timestamptz NOT NULL DEFAULT now(),
    UNIQUE (offer_id, version)
);

-- ---------------------------------------------------------------- orders
CREATE TABLE app.orders (
    id              uuid PRIMARY KEY,
    reference       text NOT NULL UNIQUE,
    offer_id        uuid NOT NULL UNIQUE REFERENCES app.offers(id),
    listing_id      uuid NOT NULL REFERENCES app.listings(id),
    farmer_uid      uuid NOT NULL REFERENCES app.users(uid),
    buyer_uid       uuid NOT NULL REFERENCES app.users(uid),
    quantity        numeric(14,3) NOT NULL CHECK (quantity > 0),
    terms_snapshot  jsonb NOT NULL,
    status          text NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed','scheduled','ready_for_pickup',
                        'picked_up','in_transit','delivered','completed','cancelled','disputed')),
    payment_status  text NOT NULL DEFAULT 'unpaid' CHECK (payment_status IN ('unpaid','self_reported','verified','disputed')),
    pickup_scheduled_for timestamptz,
    idempotency_key text NOT NULL UNIQUE,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX orders_farmer_idx ON app.orders(farmer_uid, created_at DESC);
CREATE INDEX orders_buyer_idx  ON app.orders(buyer_uid, created_at DESC);

-- Immutable accepted terms (FR-052, NFR-REL-006)
CREATE FUNCTION app.forbid_snapshot_change() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF NEW.terms_snapshot IS DISTINCT FROM OLD.terms_snapshot OR NEW.quantity <> OLD.quantity
     OR NEW.offer_id <> OLD.offer_id OR NEW.reference <> OLD.reference THEN
    RAISE EXCEPTION 'accepted order terms are immutable';
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER orders_immutable_terms BEFORE UPDATE ON app.orders
  FOR EACH ROW EXECUTE FUNCTION app.forbid_snapshot_change();

CREATE FUNCTION app.forbid_mutation() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  RAISE EXCEPTION '% is append-only', TG_TABLE_NAME;
END $$;

CREATE TABLE app.order_events (
    id          bigserial PRIMARY KEY,
    order_id    uuid NOT NULL REFERENCES app.orders(id),
    event_type  text NOT NULL,
    from_status text,
    to_status   text,
    actor_uid   uuid REFERENCES app.users(uid),
    note        text NOT NULL DEFAULT '',
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX order_events_order_idx ON app.order_events(order_id, id);
CREATE TRIGGER order_events_append_only BEFORE UPDATE OR DELETE ON app.order_events
  FOR EACH ROW EXECUTE FUNCTION app.forbid_mutation();

CREATE TABLE app.weighments (
    id                     uuid PRIMARY KEY,
    order_id               uuid NOT NULL REFERENCES app.orders(id),
    measured_quantity      numeric(14,3) NOT NULL CHECK (measured_quantity > 0),
    unit_id                text NOT NULL REFERENCES app.units(id),
    quality_observation    text NOT NULL DEFAULT '',
    agreed_deductions_paise bigint NOT NULL DEFAULT 0 CHECK (agreed_deductions_paise >= 0),
    recorded_by            uuid NOT NULL REFERENCES app.users(uid),
    farmer_ack_at          timestamptz,
    buyer_ack_at           timestamptz,
    created_at             timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX weighments_order_idx ON app.weighments(order_id);

CREATE TABLE app.transport_jobs (
    id               uuid PRIMARY KEY,
    order_id         uuid NOT NULL REFERENCES app.orders(id),
    transporter_uid  uuid REFERENCES app.users(uid),
    pickup_location  text NOT NULL,
    destination      text NOT NULL,
    scheduled_for    timestamptz,
    vehicle_details  text NOT NULL DEFAULT '',
    status           text NOT NULL DEFAULT 'assigned' CHECK (status IN ('assigned','picked_up','in_transit','delivered','cancelled')),
    created_by       uuid NOT NULL REFERENCES app.users(uid),
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX transport_jobs_transporter_idx ON app.transport_jobs(transporter_uid, created_at DESC);
CREATE INDEX transport_jobs_order_idx ON app.transport_jobs(order_id);

-- Manual payment declarations only (FR-059..064). No card/UPI PIN/bank credential columns exist.
CREATE TABLE app.payment_records (
    id             uuid PRIMARY KEY,
    order_id       uuid NOT NULL REFERENCES app.orders(id),
    submitted_by   uuid NOT NULL REFERENCES app.users(uid),
    amount_paise   bigint NOT NULL CHECK (amount_paise > 0),
    currency       text NOT NULL DEFAULT 'INR' CHECK (currency = 'INR'),
    paid_on        date NOT NULL,
    method         text NOT NULL CHECK (method IN ('cash','bank_transfer','upi','cheque')),
    reference_note text NOT NULL DEFAULT '' CHECK (char_length(reference_note) <= 200),
    status         text NOT NULL DEFAULT 'self_reported' CHECK (status IN ('self_reported','verified','rejected')),
    verified_by    uuid REFERENCES app.users(uid),
    verified_at    timestamptz,
    created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX payment_records_order_idx ON app.payment_records(order_id);

-- ---------------------------------------------------------------- notifications
CREATE TABLE app.notifications (
    id         uuid PRIMARY KEY,
    uid        uuid NOT NULL REFERENCES app.users(uid),
    kind       text NOT NULL,
    params     jsonb NOT NULL DEFAULT '{}',
    link       text NOT NULL DEFAULT '',
    read_at    timestamptz,
    created_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX notifications_uid_idx ON app.notifications(uid, created_at DESC);

CREATE TABLE app.push_subscriptions (
    id         uuid PRIMARY KEY,
    uid        uuid NOT NULL REFERENCES app.users(uid),
    endpoint   text NOT NULL UNIQUE,
    p256dh     text NOT NULL,
    auth       text NOT NULL,
    user_agent text NOT NULL DEFAULT '',
    created_at timestamptz NOT NULL DEFAULT now(),
    revoked_at timestamptz,
    last_error text NOT NULL DEFAULT ''
);
CREATE INDEX push_subscriptions_uid_idx ON app.push_subscriptions(uid) WHERE revoked_at IS NULL;

CREATE TABLE app.notification_failures (
    id         bigserial PRIMARY KEY,
    uid        uuid,
    channel    text NOT NULL,
    error      text NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now()
);

-- ---------------------------------------------------------------- support, disputes, consent, audit
CREATE TABLE app.support_tickets (
    id          uuid PRIMARY KEY,
    uid         uuid NOT NULL REFERENCES app.users(uid),
    category    text NOT NULL CHECK (category IN ('account','listing','offer','order','payment','other')),
    subject     text NOT NULL CHECK (char_length(subject) BETWEEN 3 AND 150),
    body        text NOT NULL CHECK (char_length(body) BETWEEN 3 AND 3000),
    status      text NOT NULL DEFAULT 'open' CHECK (status IN ('open','in_progress','resolved','closed')),
    assigned_to uuid REFERENCES app.users(uid),
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX support_tickets_uid_idx ON app.support_tickets(uid, created_at DESC);
CREATE INDEX support_tickets_status_idx ON app.support_tickets(status, created_at DESC);
CREATE TABLE app.ticket_replies (
    id         bigserial PRIMARY KEY,
    ticket_id  uuid NOT NULL REFERENCES app.support_tickets(id),
    author_uid uuid NOT NULL REFERENCES app.users(uid),
    body       text NOT NULL CHECK (char_length(body) BETWEEN 1 AND 3000),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.disputes (
    id          uuid PRIMARY KEY,
    order_id    uuid NOT NULL REFERENCES app.orders(id),
    raised_by   uuid NOT NULL REFERENCES app.users(uid),
    category    text NOT NULL CHECK (category IN ('weight','quality','delivery','cancellation','payment','other')),
    description text NOT NULL CHECK (char_length(description) BETWEEN 3 AND 3000),
    status      text NOT NULL DEFAULT 'open' CHECK (status IN ('open','under_review','resolved','rejected')),
    resolution  text NOT NULL DEFAULT '',
    resolved_by uuid REFERENCES app.users(uid),
    order_status_before text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now(),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX disputes_status_idx ON app.disputes(status, created_at DESC);
CREATE TABLE app.dispute_notes (
    id         bigserial PRIMARY KEY,
    dispute_id uuid NOT NULL REFERENCES app.disputes(id),
    author_uid uuid NOT NULL REFERENCES app.users(uid),
    body       text NOT NULL CHECK (char_length(body) BETWEEN 1 AND 3000),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.data_requests (
    id         uuid PRIMARY KEY,
    uid        uuid NOT NULL REFERENCES app.users(uid),
    kind       text NOT NULL CHECK (kind IN ('correction','closure','recovery')),
    details    text NOT NULL CHECK (char_length(details) <= 2000),
    status     text NOT NULL DEFAULT 'open' CHECK (status IN ('open','completed','rejected')),
    handled_by uuid REFERENCES app.users(uid),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.consents (
    id             bigserial PRIMARY KEY,
    uid            uuid NOT NULL REFERENCES app.users(uid),
    consent_type   text NOT NULL,
    notice_version text NOT NULL,
    granted        boolean NOT NULL,
    source         text NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX consents_uid_idx ON app.consents(uid, created_at DESC);

CREATE TABLE app.audit_events (
    id           bigserial PRIMARY KEY,
    actor_uid    uuid,
    action       text NOT NULL,
    entity_type  text NOT NULL,
    entity_id    text NOT NULL DEFAULT '',
    on_behalf_of uuid,
    details      jsonb NOT NULL DEFAULT '{}',
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX audit_events_created_idx ON app.audit_events(created_at DESC);
CREATE INDEX audit_events_entity_idx ON app.audit_events(entity_type, entity_id);
CREATE TRIGGER audit_events_append_only BEFORE UPDATE OR DELETE ON app.audit_events
  FOR EACH ROW EXECUTE FUNCTION app.forbid_mutation();

-- ---------------------------------------------------------------- RLS: default deny for client roles
DO $$
DECLARE t record;
BEGIN
  FOR t IN SELECT tablename FROM pg_tables WHERE schemaname = 'app' LOOP
    EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY', t.tablename);
  END LOOP;
END $$;
-- Client roles get no grants at all on schema app.
DO $$
BEGIN
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'anon') THEN
    EXECUTE 'REVOKE ALL ON SCHEMA app FROM anon';
    EXECUTE 'REVOKE ALL ON ALL TABLES IN SCHEMA app FROM anon';
  END IF;
  IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'authenticated') THEN
    EXECUTE 'REVOKE ALL ON SCHEMA app FROM authenticated';
    EXECUTE 'REVOKE ALL ON ALL TABLES IN SCHEMA app FROM authenticated';
  END IF;
END $$;
