# Krishi Vyapar — Production Baseline Schema Verification Plan (`0001_init.sql`)

> **Read-Only Review Boundary:** Prepared strictly by inspecting [0001_init.sql](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/supabase/migrations/0001_init.sql) (535 lines), [0002_revoked_sessions.sql](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/supabase/migrations/0002_revoked_sessions.sql), and [db_migrate.py](file:///c:/Users/kushc/OneDrive/Desktop/Farmer%20to%20market/apps/core/management/commands/db_migrate.py). **No** hosted Supabase connection was opened, **no** SQL or migrations were executed, **no** existing source files or migrations were modified, **no** adoption script was generated, and **no** secrets or credentials are printed. Live Production has **not** been verified (`[Not verified against live services]`).

---

## 1. Expected Baseline Object Inventory (`supabase/migrations/0001_init.sql`)

A database is a candidate match for `supabase/migrations/0001_init.sql` **only** if every expected catalog object below matches **and** all mandatory manual verification gates pass with zero unexpected schema drift:

| Category | Exact Expected Count | Summary / Verified Scope |
|---|---|---|
| **Schema** | `1` | `app` |
| **Ordinary Tables (`relkind = 'r'`, `relispartition = false`, `relpersistence = 'p'`)** | `38` | `users`, `login_attempts`, `farmer_profiles`, `buyer_profiles`, `transporter_profiles`, `farms`, `farmer_groups`, `group_authorisations`, `facilitator_actions`, `verification_cases`, `crops`, `varieties`, `units`, `quality_grades`, `markets`, `listings`, `listing_versions`, `listing_reports`, `price_sources`, `market_prices`, `price_import_logs`, `offers`, `offer_versions`, `orders`, `order_events`, `weighments`, `transport_jobs`, `payment_records`, `notifications`, `push_subscriptions`, `notification_failures`, `support_tickets`, `ticket_replies`, `disputes`, `dispute_notes`, `data_requests`, `consents`, `audit_events` *(plus optionally `schema_migrations` in State B; `0` partitioned tables, `0` partition children, `0` views, `0` materialized views, `0` foreign tables, `0` composite types, `0` unlogged tables)* |
| **Columns** | `325` | Verified per `(table_name, column_name, data_type, not_null, has_default, normalized_default_expr, attgenerated = '', attidentity = '')` |
| **Primary Keys (`contype = 'p'`)** | `38` | One validated, non-deferrable, non-deferred, local PK per table (`uid` on `users`, `farmer_profiles`, `buyer_profiles`, `transporter_profiles`; `id` on the other 34 tables) |
| **Unique Constraints (`contype = 'u'`)** | `10` | Validated, non-deferrable, non-deferred, local `UNIQUE` constraints (`users(email)`, `users(username)`, `group_authorisations(group_id, farmer_uid, scope)`, `listing_versions(listing_id, version)`, `offers(idempotency_key)`, `offer_versions(offer_id, version)`, `orders(reference)`, `orders(offer_id)`, `orders(idempotency_key)`, `push_subscriptions(endpoint)`) |
| **Foreign Keys (`contype = 'f'`)** | `69` | All `REFERENCES app.<table>(<col>)` (verified target schema `rn.nspname = 'app'`), validated (`convalidated = true`), non-deferrable (`condeferrable = false`, `condeferred = false`), local (`conislocal = true`), `ON UPDATE NO ACTION ON DELETE NO ACTION` (`'a'`/`'a'`), `MATCH SIMPLE` (`'s'`) |
| **Check Constraints (`contype = 'c'`)** | `66` | All `66` validated local `CHECK` constraints (`63` column-level + `3` table-level) checked via heuristic normalized predicate comparison **plus mandatory manual review** of every raw `pg_get_constraintdef(oid, true)` definition *(normalization alone does not establish parity)* |
| **Trigger Functions** | `2` | `app.forbid_snapshot_change()` and `app.forbid_mutation()` (`prokind = 'f'`, `plpgsql`, `RETURNS trigger`, `SECURITY INVOKER`, `VOLATILE`, `PARALLEL UNSAFE`, non-strict, non-setof, `proconfig IS NULL`, exact normalized `prosrc`) |
| **Triggers** | `3` | `orders_immutable_terms` (`orders`), `order_events_append_only` (`order_events`), `audit_events_append_only` (`audit_events`); verified by full normalized `pg_get_triggerdef(t.oid)`, `tgenabled = 'O'`, non-deferrable, `tgnargs = 0`, empty `tgattr`, `tgqual IS NULL` |
| **Constraint-Backed Indexes** | `48` | B-tree unique valid/ready/live indexes backing the `38` PKs + `10` `UNIQUE` constraints (`reloptions IS NULL`) |
| **Secondary Indexes (`CREATE INDEX`)** | `29` | Explicitly created B-tree non-unique valid/ready/live indexes (`27` regular/expression + `2` partial indexes with `WHERE` predicates, `reloptions IS NULL`); verified via normalized `pg_get_indexdef` prefix + `indpred` *(see Section 5 for unverified physical/collation properties)* |
| **Sequences (`bigserial`)** | `11` | `bigint`, permanent (`relpersistence = 'p'`), `start = 1`, `min = 1`, `max = 9223372036854775807`, `increment = 1`, `cache = 1`, `cycle = false`, owned (`pg_depend.deptype = 'a'`) by `app.<table>.id` *(runtime `last_value` unverified; see Section 5)* |
| **RLS Enabled** | `38 / 38` | `relrowsecurity = true` on all `38` baseline ordinary tables (`relforcerowsecurity` reported transparently) |
| **Client Policies (`pg_policies`)** | `0` | Zero permissive/restrictive RLS policies in schema `app` (default deny for `anon`/`authenticated`) |
| **Client & `PUBLIC` Privileges** | `0` schema/table/seq/non-trigger | Effective `anon` & `authenticated` privileges + explicit `PUBLIC` / `pg_auth_members` ACL inspection (`schema`, `tables`, `sequences`, `functions`); missing client roles or inherited/direct/extra grants force `FAIL`; vanilla `0001_init.sql` default `PUBLIC=EXECUTE` on the 2 `RETURNS trigger` functions yields `MANUAL_SECURITY_HOLD` until Stage-2 sign-off |
| **Default ACLs (`pg_default_acl`)** | `0` leaks | `aclexplode(defaclacl)` in `app` and `<global>` checked for `PUBLIC`, `anon`, `authenticated`, and role memberships (distinguishing automatic inheritance vs `SET ROLE`-only memberships across `PG 15` / `PG 16+`) |

---

## 2. Read-Only Verification SQL (PostgreSQL / Supabase SQL Editor)

> **Usage Rules:** Execute **V0a** first (never run **V0b** if **V0a** reports `schema_migrations_exists = false`). Then execute **V1 through V9**, **V2-Defaults-Dump** (when needed), and **V3b-Manual-Dump** in order inside Supabase SQL Editor. All statements below are strictly read-only `SELECT` queries.

### Check V0 — Safe State Classification (`V0a` + Conditional `V0b`)

#### V0a — Safe Catalog Triage (Works in States A, B, C, and D; Never References `app.schema_migrations` in `FROM`)

Because PostgreSQL resolves relation names in `FROM` at parse time before evaluating `CASE` branches, V0a queries only `pg_catalog` (`pg_class`, `pg_namespace`, `pg_attribute`) so it executes safely even when `app.schema_migrations` (or schema `app`) does not exist.

```sql
WITH mig_tbl AS (
  SELECT c.oid, c.relkind, c.relispartition, c.relpersistence, c.relrowsecurity
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'app' AND c.relname = 'schema_migrations'
),
mig_cols AS (
  SELECT a.attname, pg_catalog.format_type(a.atttypid, a.atttypmod) AS typ, a.attnotnull
  FROM pg_attribute a
  JOIN mig_tbl m ON m.oid = a.attrelid
  WHERE a.attnum > 0 AND NOT a.attisdropped
),
app_rel_counts AS (
  SELECT
    count(*) FILTER (
      WHERE c.relkind = 'r' AND NOT c.relispartition AND c.relname <> 'schema_migrations'
    ) AS ordinary_tables_excluding_mig,
    count(*) FILTER (
      WHERE c.relname <> 'schema_migrations'
        AND (c.relkind IN ('p', 'v', 'm', 'f', 'c') OR (c.relkind = 'r' AND c.relispartition))
    ) AS unexpected_rel_kinds
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'app'
)
SELECT
  (to_regnamespace('app') IS NOT NULL) AS app_schema_exists,
  (SELECT count(*) = 1 FROM mig_tbl WHERE relkind = 'r' AND NOT relispartition) AS schema_migrations_exists,
  (SELECT relkind::text FROM mig_tbl LIMIT 1) AS schema_migrations_relkind,
  (SELECT relrowsecurity FROM mig_tbl LIMIT 1) AS schema_migrations_rls_enabled,
  (
    (SELECT count(*) FROM mig_cols) = 2
    AND (
      SELECT count(*)
      FROM mig_cols
      WHERE (attname = 'version' AND typ = 'text' AND attnotnull)
         OR (attname = 'applied_at' AND typ = 'timestamp with time zone' AND attnotnull)
    ) = 2
  ) AS schema_migrations_shape_ok,
  (SELECT ordinary_tables_excluding_mig FROM app_rel_counts) AS baseline_table_count,
  (SELECT unexpected_rel_kinds FROM app_rel_counts) AS unexpected_rel_kind_count,
  CASE
    WHEN to_regnamespace('app') IS NULL THEN 'STATE_A_NO_APP_SCHEMA'
    WHEN (SELECT count(*) FROM mig_tbl) = 0
     AND (SELECT ordinary_tables_excluding_mig FROM app_rel_counts) = 0
     AND (SELECT unexpected_rel_kinds FROM app_rel_counts) = 0 THEN 'STATE_A_EMPTY_APP_SCHEMA'
    WHEN (SELECT count(*) FROM mig_tbl) = 0 THEN 'CANDIDATE_STATE_C_NO_MIGRATION_TABLE'
    WHEN (SELECT count(*) FROM mig_tbl WHERE relkind = 'r' AND NOT relispartition) = 1 THEN 'RUN_V0B_TO_CLASSIFY_STATE_B_OR_D'
    ELSE 'STATE_D_UNEXPECTED_SCHEMA_MIGRATIONS_RELATION_TYPE'
  END AS triage_classification;
```

#### V0b — Migration History Query (Execute ONLY When V0a Returns `schema_migrations_exists = true`)

> **Precondition:** Do **NOT** run V0b when V0a reports `schema_migrations_exists = false` (States A or C). Running V0b against a database without `app.schema_migrations` fails at parse time (`relation "app.schema_migrations" does not exist`).

```sql
SELECT version, applied_at
FROM app.schema_migrations
ORDER BY applied_at, version;
```

---

### Check V1 — Schema, All 38 Ordinary Tables, Unexpected Partitioned/Other Relations & Persistence

Detects missing baseline tables, unexpected extra tables, `UNLOGGED` tables (`relpersistence <> 'p'`), and any unexpected partitioned tables (`'p'`), partition children (`relispartition = true`), views (`'v'`), materialized views (`'m'`), foreign tables (`'f'`), or composite types (`'c'`) in schema `app`.

```sql
WITH expected_tables(table_name) AS (
  VALUES
    ('users'), ('login_attempts'), ('farmer_profiles'), ('buyer_profiles'),
    ('transporter_profiles'), ('farms'), ('farmer_groups'), ('group_authorisations'),
    ('facilitator_actions'), ('verification_cases'), ('crops'), ('varieties'),
    ('units'), ('quality_grades'), ('markets'), ('listings'),
    ('listing_versions'), ('listing_reports'), ('price_sources'), ('market_prices'),
    ('price_import_logs'), ('offers'), ('offer_versions'), ('orders'),
    ('order_events'), ('weighments'), ('transport_jobs'), ('payment_records'),
    ('notifications'), ('push_subscriptions'), ('notification_failures'),
    ('support_tickets'), ('ticket_replies'), ('disputes'), ('dispute_notes'),
    ('data_requests'), ('consents'), ('audit_events')
),
actual_ordinary_tables AS (
  SELECT c.relname AS table_name, c.relpersistence
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'app'
    AND c.relkind = 'r'
    AND NOT c.relispartition
    AND c.relname <> 'schema_migrations'
),
unexpected_other_relations AS (
  SELECT
    c.relname || '(relkind=' || c.relkind::text || ',is_partition=' || c.relispartition::text || ')' AS detail
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'app'
    AND c.relname <> 'schema_migrations'
    AND (
      c.relkind IN ('p', 'v', 'm', 'f', 'c')
      OR (c.relkind = 'r' AND c.relispartition)
    )
),
non_permanent_tables AS (
  SELECT table_name || '(relpersistence=' || relpersistence::text || ')' AS detail
  FROM actual_ordinary_tables
  WHERE relpersistence <> 'p'
),
missing AS (
  SELECT e.table_name FROM expected_tables e
  LEFT JOIN actual_ordinary_tables a ON a.table_name = e.table_name
  WHERE a.table_name IS NULL
),
unexpected AS (
  SELECT a.table_name FROM actual_ordinary_tables a
  LEFT JOIN expected_tables e ON e.table_name = a.table_name
  WHERE e.table_name IS NULL
)
SELECT
  CASE
    WHEN to_regnamespace('app') IS NOT NULL
     AND (SELECT count(*) FROM actual_ordinary_tables) = 38
     AND (SELECT count(*) FROM missing) = 0
     AND (SELECT count(*) FROM unexpected) = 0
     AND (SELECT count(*) FROM unexpected_other_relations) = 0
     AND (SELECT count(*) FROM non_permanent_tables) = 0
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (to_regnamespace('app') IS NOT NULL) AS app_schema_exists,
  (SELECT count(*) FROM actual_ordinary_tables) AS actual_ordinary_table_count,
  (SELECT coalesce(array_agg(table_name ORDER BY table_name), '{}') FROM missing) AS missing_tables,
  (SELECT coalesce(array_agg(table_name ORDER BY table_name), '{}') FROM unexpected) AS unexpected_tables,
  (SELECT coalesce(array_agg(detail ORDER BY detail), '{}') FROM unexpected_other_relations) AS unexpected_other_relations,
  (SELECT coalesce(array_agg(detail ORDER BY detail), '{}') FROM non_permanent_tables) AS non_permanent_tables;
```

---

### Check V2 — Exhaustive 325-Column Parity (Types, Nullability, Normalized Defaults, Generated/Identity & Relation Kinds)

**Documented Default-Expression Normalization Strategy:**
Because PostgreSQL formats `pg_get_expr(ad.adbin, ad.adrelid)` with type suffixes and `search_path`-dependent sequence names, V2 applies this exact 4-step normalization before comparing against `0001_init.sql`:
1. Strip trailing `::text` or `::jsonb` cast on scalar text/jsonb literals (`'active'::text` -> `'active'`, `'[]'::jsonb` -> `'[]'`).
2. Strip `(N)::bigint` / `(N)::integer` wrapper (`(0)::bigint` -> `0`).
3. Strip `'N'::bigint` / `'N'::integer` string-number form (`'0'::bigint` -> `0`).
4. Strip optional `app.` schema prefix and `::regclass` on `bigserial` sequences (`nextval('app.login_attempts_id_seq'::regclass)` -> `nextval('login_attempts_id_seq')`).
- `DEFAULT now()` remains `'now()'` (substituting `CURRENT_TIMESTAMP` or `clock_timestamp()` fails), booleans remain `'true'`/`'false'`, and `has_default` (`true`/`false`) is also verified independently so `DEFAULT ''` (`''`) is never confused with no default (`NULL`).
- Columns on any partitioned table (`relkind = 'p'`), partition child (`relispartition = true`), view (`'v'`), materialized view (`'m'`), or foreign table (`'f'`) in schema `app` are also included in `actual_cols` so they trigger `FAIL` even if V2 runs standalone.

```sql
WITH expected_cols(table_name, column_name, data_type, not_null, has_default, expected_default) AS (
  VALUES
    ('users','uid','uuid',true,false,NULL),
    ('users','email','text',true,false,NULL),
    ('users','username','text',true,false,NULL),
    ('users','display_name','text',true,false,NULL),
    ('users','role','text',true,false,NULL),
    ('users','account_status','text',true,true,'''active'''),
    ('users','verification_status','text',true,true,'''pending'''),
    ('users','preferred_language','text',true,true,'''en'''),
    ('users','created_at','timestamp with time zone',true,true,'now()'),
    ('users','updated_at','timestamp with time zone',true,true,'now()'),
    ('users','closed_at','timestamp with time zone',false,false,NULL),
    ('login_attempts','id','bigint',true,true,'nextval(''login_attempts_id_seq'')'),
    ('login_attempts','key_hash','text',true,false,NULL),
    ('login_attempts','success','boolean',true,false,NULL),
    ('login_attempts','attempted_at','timestamp with time zone',true,true,'now()'),
    ('farmer_profiles','uid','uuid',true,false,NULL),
    ('farmer_profiles','full_name','text',true,false,NULL),
    ('farmer_profiles','village','text',true,false,NULL),
    ('farmer_profiles','block','text',true,true,''''''),
    ('farmer_profiles','district','text',true,false,NULL),
    ('farmer_profiles','state','text',true,false,NULL),
    ('farmer_profiles','contact_phone','text',true,true,''''''),
    ('farmer_profiles','phone_verified','boolean',true,true,'false'),
    ('farmer_profiles','market_radius_km','integer',false,false,NULL),
    ('farmer_profiles','crops_grown','text',true,true,''''''),
    ('farmer_profiles','updated_at','timestamp with time zone',true,true,'now()'),
    ('buyer_profiles','uid','uuid',true,false,NULL),
    ('buyer_profiles','buyer_type','text',true,false,NULL),
    ('buyer_profiles','organisation_name','text',true,false,NULL),
    ('buyer_profiles','business_address','text',true,false,NULL),
    ('buyer_profiles','district','text',true,false,NULL),
    ('buyer_profiles','state','text',true,false,NULL),
    ('buyer_profiles','operating_markets','text',true,true,''''''),
    ('buyer_profiles','produce_categories','text',true,true,''''''),
    ('buyer_profiles','contact_person','text',true,false,NULL),
    ('buyer_profiles','contact_phone','text',true,true,''''''),
    ('buyer_profiles','updated_at','timestamp with time zone',true,true,'now()'),
    ('transporter_profiles','uid','uuid',true,false,NULL),
    ('transporter_profiles','full_name','text',true,false,NULL),
    ('transporter_profiles','vehicle_type','text',true,true,''''''),
    ('transporter_profiles','district','text',true,false,NULL),
    ('transporter_profiles','state','text',true,false,NULL),
    ('transporter_profiles','contact_phone','text',true,true,''''''),
    ('transporter_profiles','updated_at','timestamp with time zone',true,true,'now()'),
    ('farms','id','uuid',true,false,NULL),
    ('farms','farmer_uid','uuid',true,false,NULL),
    ('farms','name','text',true,false,NULL),
    ('farms','village','text',true,false,NULL),
    ('farms','district','text',true,false,NULL),
    ('farms','approx_area_acres','numeric(10,2)',false,false,NULL),
    ('farms','crops','text',true,true,''''''),
    ('farms','approx_production','text',true,true,''''''),
    ('farms','created_at','timestamp with time zone',true,true,'now()'),
    ('farmer_groups','id','uuid',true,false,NULL),
    ('farmer_groups','name','text',true,false,NULL),
    ('farmer_groups','district','text',true,false,NULL),
    ('farmer_groups','state','text',true,false,NULL),
    ('farmer_groups','operator_uid','uuid',true,false,NULL),
    ('farmer_groups','created_at','timestamp with time zone',true,true,'now()'),
    ('group_authorisations','id','uuid',true,false,NULL),
    ('group_authorisations','group_id','uuid',true,false,NULL),
    ('group_authorisations','farmer_uid','uuid',true,false,NULL),
    ('group_authorisations','scope','text',true,false,NULL),
    ('group_authorisations','status','text',true,true,'''pending'''),
    ('group_authorisations','farmer_consented_at','timestamp with time zone',false,false,NULL),
    ('group_authorisations','created_at','timestamp with time zone',true,true,'now()'),
    ('facilitator_actions','id','bigint',true,true,'nextval(''facilitator_actions_id_seq'')'),
    ('facilitator_actions','facilitator_uid','uuid',true,false,NULL),
    ('facilitator_actions','farmer_uid','uuid',true,false,NULL),
    ('facilitator_actions','action','text',true,false,NULL),
    ('facilitator_actions','permission_note','text',true,false,NULL),
    ('facilitator_actions','created_at','timestamp with time zone',true,true,'now()'),
    ('verification_cases','id','uuid',true,false,NULL),
    ('verification_cases','subject_uid','uuid',true,false,NULL),
    ('verification_cases','status','text',true,false,NULL),
    ('verification_cases','reviewer_uid','uuid',false,false,NULL),
    ('verification_cases','reason','text',true,true,''''''),
    ('verification_cases','created_at','timestamp with time zone',true,true,'now()'),
    ('crops','id','text',true,false,NULL),
    ('crops','name_en','text',true,false,NULL),
    ('crops','name_hi','text',true,true,''''''),
    ('crops','name_pa','text',true,true,''''''),
    ('crops','synonyms','text',true,true,''''''),
    ('crops','active','boolean',true,true,'true'),
    ('varieties','id','text',true,false,NULL),
    ('varieties','crop_id','text',true,false,NULL),
    ('varieties','name','text',true,false,NULL),
    ('units','id','text',true,false,NULL),
    ('units','name_en','text',true,false,NULL),
    ('units','name_hi','text',true,true,''''''),
    ('units','name_pa','text',true,true,''''''),
    ('units','kg_factor','numeric(12,4)',true,false,NULL),
    ('quality_grades','id','text',true,false,NULL),
    ('quality_grades','crop_id','text',false,false,NULL),
    ('quality_grades','code','text',true,false,NULL),
    ('quality_grades','description','text',true,true,''''''),
    ('markets','id','text',true,false,NULL),
    ('markets','name','text',true,false,NULL),
    ('markets','district','text',true,false,NULL),
    ('markets','state','text',true,false,NULL),
    ('listings','id','uuid',true,false,NULL),
    ('listings','farmer_uid','uuid',true,false,NULL),
    ('listings','created_by_uid','uuid',true,false,NULL),
    ('listings','on_behalf_group_id','uuid',false,false,NULL),
    ('listings','crop_id','text',true,false,NULL),
    ('listings','variety_id','text',false,false,NULL),
    ('listings','grade_id','text',false,false,NULL),
    ('listings','quantity','numeric(14,3)',true,false,NULL),
    ('listings','available_quantity','numeric(14,3)',true,false,NULL),
    ('listings','unit_id','text',true,false,NULL),
    ('listings','village','text',true,false,NULL),
    ('listings','district','text',true,false,NULL),
    ('listings','state','text',true,false,NULL),
    ('listings','available_from','date',true,false,NULL),
    ('listings','pickup_terms','text',true,false,NULL),
    ('listings','notes','text',true,true,''''''),
    ('listings','status','text',true,true,'''draft'''),
    ('listings','version','integer',true,true,'1'),
    ('listings','expires_at','timestamp with time zone',false,false,NULL),
    ('listings','created_at','timestamp with time zone',true,true,'now()'),
    ('listings','updated_at','timestamp with time zone',true,true,'now()'),
    ('listing_versions','id','bigint',true,true,'nextval(''listing_versions_id_seq'')'),
    ('listing_versions','listing_id','uuid',true,false,NULL),
    ('listing_versions','version','integer',true,false,NULL),
    ('listing_versions','snapshot','jsonb',true,false,NULL),
    ('listing_versions','changed_by','uuid',true,false,NULL),
    ('listing_versions','created_at','timestamp with time zone',true,true,'now()'),
    ('listing_reports','id','uuid',true,false,NULL),
    ('listing_reports','listing_id','uuid',true,false,NULL),
    ('listing_reports','reporter_uid','uuid',true,false,NULL),
    ('listing_reports','reason','text',true,false,NULL),
    ('listing_reports','status','text',true,true,'''open'''),
    ('listing_reports','decision','text',true,true,''''''),
    ('listing_reports','decided_by','uuid',false,false,NULL),
    ('listing_reports','created_at','timestamp with time zone',true,true,'now()'),
    ('price_sources','id','uuid',true,false,NULL),
    ('price_sources','name','text',true,false,NULL),
    ('price_sources','licence_notes','text',true,false,NULL),
    ('price_sources','retrieval_method','text',true,false,NULL),
    ('price_sources','reference','text',true,true,''''''),
    ('price_sources','is_demo','boolean',true,true,'false'),
    ('price_sources','created_at','timestamp with time zone',true,true,'now()'),
    ('market_prices','id','uuid',true,false,NULL),
    ('market_prices','crop_id','text',true,false,NULL),
    ('market_prices','variety_id','text',false,false,NULL),
    ('market_prices','grade_id','text',false,false,NULL),
    ('market_prices','market_id','text',true,false,NULL),
    ('market_prices','observed_on','date',true,false,NULL),
    ('market_prices','min_paise','bigint',false,false,NULL),
    ('market_prices','modal_paise','bigint',false,false,NULL),
    ('market_prices','max_paise','bigint',false,false,NULL),
    ('market_prices','unit_id','text',true,false,NULL),
    ('market_prices','currency','text',true,true,'''INR'''),
    ('market_prices','source_id','uuid',true,false,NULL),
    ('market_prices','status','text',true,true,'''active'''),
    ('market_prices','correction_of','uuid',false,false,NULL),
    ('market_prices','note','text',true,true,''''''),
    ('market_prices','imported_by','uuid',true,false,NULL),
    ('market_prices','imported_at','timestamp with time zone',true,true,'now()'),
    ('price_import_logs','id','bigint',true,true,'nextval(''price_import_logs_id_seq'')'),
    ('price_import_logs','staff_uid','uuid',true,false,NULL),
    ('price_import_logs','rows_ok','integer',true,false,NULL),
    ('price_import_logs','rows_failed','integer',true,false,NULL),
    ('price_import_logs','details','jsonb',true,true,'''[]'''),
    ('price_import_logs','created_at','timestamp with time zone',true,true,'now()'),
    ('offers','id','uuid',true,false,NULL),
    ('offers','listing_id','uuid',true,false,NULL),
    ('offers','buyer_uid','uuid',true,false,NULL),
    ('offers','farmer_uid','uuid',true,false,NULL),
    ('offers','status','text',true,true,'''pending'''),
    ('offers','current_version','integer',true,true,'1'),
    ('offers','awaiting','text',true,true,'''farmer'''),
    ('offers','idempotency_key','text',true,false,NULL),
    ('offers','created_at','timestamp with time zone',true,true,'now()'),
    ('offers','updated_at','timestamp with time zone',true,true,'now()'),
    ('offer_versions','id','bigint',true,true,'nextval(''offer_versions_id_seq'')'),
    ('offer_versions','offer_id','uuid',true,false,NULL),
    ('offer_versions','version','integer',true,false,NULL),
    ('offer_versions','proposed_by_uid','uuid',true,false,NULL),
    ('offer_versions','proposed_by_side','text',true,false,NULL),
    ('offer_versions','quantity','numeric(14,3)',true,false,NULL),
    ('offer_versions','rate_paise','bigint',true,false,NULL),
    ('offer_versions','currency','text',true,true,'''INR'''),
    ('offer_versions','rate_unit_id','text',true,false,NULL),
    ('offer_versions','quality_requirements','text',true,true,''''''),
    ('offer_versions','delivery_responsibility','text',true,false,NULL),
    ('offer_versions','destination','text',true,true,''''''),
    ('offer_versions','transport_payer','text',true,false,NULL),
    ('offer_versions','transport_cost_paise','bigint',true,true,'0'),
    ('offer_versions','commission_paise','bigint',true,true,'0'),
    ('offer_versions','other_deductions_paise','bigint',true,true,'0'),
    ('offer_versions','deduction_notes','text',true,true,''''''),
    ('offer_versions','quality_adjustment_terms','text',true,true,''''''),
    ('offer_versions','payment_method','text',true,false,NULL),
    ('offer_versions','payment_due_days','integer',true,false,NULL),
    ('offer_versions','expires_at','timestamp with time zone',true,false,NULL),
    ('offer_versions','notes','text',true,true,''''''),
    ('offer_versions','created_at','timestamp with time zone',true,true,'now()'),
    ('orders','id','uuid',true,false,NULL),
    ('orders','reference','text',true,false,NULL),
    ('orders','offer_id','uuid',true,false,NULL),
    ('orders','listing_id','uuid',true,false,NULL),
    ('orders','farmer_uid','uuid',true,false,NULL),
    ('orders','buyer_uid','uuid',true,false,NULL),
    ('orders','quantity','numeric(14,3)',true,false,NULL),
    ('orders','terms_snapshot','jsonb',true,false,NULL),
    ('orders','status','text',true,true,'''confirmed'''),
    ('orders','payment_status','text',true,true,'''unpaid'''),
    ('orders','pickup_scheduled_for','timestamp with time zone',false,false,NULL),
    ('orders','idempotency_key','text',true,false,NULL),
    ('orders','created_at','timestamp with time zone',true,true,'now()'),
    ('orders','updated_at','timestamp with time zone',true,true,'now()'),
    ('order_events','id','bigint',true,true,'nextval(''order_events_id_seq'')'),
    ('order_events','order_id','uuid',true,false,NULL),
    ('order_events','event_type','text',true,false,NULL),
    ('order_events','from_status','text',false,false,NULL),
    ('order_events','to_status','text',false,false,NULL),
    ('order_events','actor_uid','uuid',false,false,NULL),
    ('order_events','note','text',true,true,''''''),
    ('order_events','created_at','timestamp with time zone',true,true,'now()'),
    ('weighments','id','uuid',true,false,NULL),
    ('weighments','order_id','uuid',true,false,NULL),
    ('weighments','measured_quantity','numeric(14,3)',true,false,NULL),
    ('weighments','unit_id','text',true,false,NULL),
    ('weighments','quality_observation','text',true,true,''''''),
    ('weighments','agreed_deductions_paise','bigint',true,true,'0'),
    ('weighments','recorded_by','uuid',true,false,NULL),
    ('weighments','farmer_ack_at','timestamp with time zone',false,false,NULL),
    ('weighments','buyer_ack_at','timestamp with time zone',false,false,NULL),
    ('weighments','created_at','timestamp with time zone',true,true,'now()'),
    ('transport_jobs','id','uuid',true,false,NULL),
    ('transport_jobs','order_id','uuid',true,false,NULL),
    ('transport_jobs','transporter_uid','uuid',false,false,NULL),
    ('transport_jobs','pickup_location','text',true,false,NULL),
    ('transport_jobs','destination','text',true,false,NULL),
    ('transport_jobs','scheduled_for','timestamp with time zone',false,false,NULL),
    ('transport_jobs','vehicle_details','text',true,true,''''''),
    ('transport_jobs','status','text',true,true,'''assigned'''),
    ('transport_jobs','created_by','uuid',true,false,NULL),
    ('transport_jobs','created_at','timestamp with time zone',true,true,'now()'),
    ('payment_records','id','uuid',true,false,NULL),
    ('payment_records','order_id','uuid',true,false,NULL),
    ('payment_records','submitted_by','uuid',true,false,NULL),
    ('payment_records','amount_paise','bigint',true,false,NULL),
    ('payment_records','currency','text',true,true,'''INR'''),
    ('payment_records','paid_on','date',true,false,NULL),
    ('payment_records','method','text',true,false,NULL),
    ('payment_records','reference_note','text',true,true,''''''),
    ('payment_records','status','text',true,true,'''self_reported'''),
    ('payment_records','verified_by','uuid',false,false,NULL),
    ('payment_records','verified_at','timestamp with time zone',false,false,NULL),
    ('payment_records','created_at','timestamp with time zone',true,true,'now()'),
    ('notifications','id','uuid',true,false,NULL),
    ('notifications','uid','uuid',true,false,NULL),
    ('notifications','kind','text',true,false,NULL),
    ('notifications','params','jsonb',true,true,'''{}'''),
    ('notifications','link','text',true,true,''''''),
    ('notifications','read_at','timestamp with time zone',false,false,NULL),
    ('notifications','created_at','timestamp with time zone',true,true,'now()'),
    ('push_subscriptions','id','uuid',true,false,NULL),
    ('push_subscriptions','uid','uuid',true,false,NULL),
    ('push_subscriptions','endpoint','text',true,false,NULL),
    ('push_subscriptions','p256dh','text',true,false,NULL),
    ('push_subscriptions','auth','text',true,false,NULL),
    ('push_subscriptions','user_agent','text',true,true,''''''),
    ('push_subscriptions','created_at','timestamp with time zone',true,true,'now()'),
    ('push_subscriptions','revoked_at','timestamp with time zone',false,false,NULL),
    ('push_subscriptions','last_error','text',true,true,''''''),
    ('notification_failures','id','bigint',true,true,'nextval(''notification_failures_id_seq'')'),
    ('notification_failures','uid','uuid',false,false,NULL),
    ('notification_failures','channel','text',true,false,NULL),
    ('notification_failures','error','text',true,false,NULL),
    ('notification_failures','created_at','timestamp with time zone',true,true,'now()'),
    ('support_tickets','id','uuid',true,false,NULL),
    ('support_tickets','uid','uuid',true,false,NULL),
    ('support_tickets','category','text',true,false,NULL),
    ('support_tickets','subject','text',true,false,NULL),
    ('support_tickets','body','text',true,false,NULL),
    ('support_tickets','status','text',true,true,'''open'''),
    ('support_tickets','assigned_to','uuid',false,false,NULL),
    ('support_tickets','created_at','timestamp with time zone',true,true,'now()'),
    ('support_tickets','updated_at','timestamp with time zone',true,true,'now()'),
    ('ticket_replies','id','bigint',true,true,'nextval(''ticket_replies_id_seq'')'),
    ('ticket_replies','ticket_id','uuid',true,false,NULL),
    ('ticket_replies','author_uid','uuid',true,false,NULL),
    ('ticket_replies','body','text',true,false,NULL),
    ('ticket_replies','created_at','timestamp with time zone',true,true,'now()'),
    ('disputes','id','uuid',true,false,NULL),
    ('disputes','order_id','uuid',true,false,NULL),
    ('disputes','raised_by','uuid',true,false,NULL),
    ('disputes','category','text',true,false,NULL),
    ('disputes','description','text',true,false,NULL),
    ('disputes','status','text',true,true,'''open'''),
    ('disputes','resolution','text',true,true,''''''),
    ('disputes','resolved_by','uuid',false,false,NULL),
    ('disputes','order_status_before','text',true,false,NULL),
    ('disputes','created_at','timestamp with time zone',true,true,'now()'),
    ('disputes','updated_at','timestamp with time zone',true,true,'now()'),
    ('dispute_notes','id','bigint',true,true,'nextval(''dispute_notes_id_seq'')'),
    ('dispute_notes','dispute_id','uuid',true,false,NULL),
    ('dispute_notes','author_uid','uuid',true,false,NULL),
    ('dispute_notes','body','text',true,false,NULL),
    ('dispute_notes','created_at','timestamp with time zone',true,true,'now()'),
    ('data_requests','id','uuid',true,false,NULL),
    ('data_requests','uid','uuid',true,false,NULL),
    ('data_requests','kind','text',true,false,NULL),
    ('data_requests','details','text',true,false,NULL),
    ('data_requests','status','text',true,true,'''open'''),
    ('data_requests','handled_by','uuid',false,false,NULL),
    ('data_requests','created_at','timestamp with time zone',true,true,'now()'),
    ('consents','id','bigint',true,true,'nextval(''consents_id_seq'')'),
    ('consents','uid','uuid',true,false,NULL),
    ('consents','consent_type','text',true,false,NULL),
    ('consents','notice_version','text',true,false,NULL),
    ('consents','granted','boolean',true,false,NULL),
    ('consents','source','text',true,false,NULL),
    ('consents','created_at','timestamp with time zone',true,true,'now()'),
    ('audit_events','id','bigint',true,true,'nextval(''audit_events_id_seq'')'),
    ('audit_events','actor_uid','uuid',false,false,NULL),
    ('audit_events','action','text',true,false,NULL),
    ('audit_events','entity_type','text',true,false,NULL),
    ('audit_events','entity_id','text',true,true,''''''),
    ('audit_events','on_behalf_of','uuid',false,false,NULL),
    ('audit_events','details','jsonb',true,true,'''{}'''),
    ('audit_events','created_at','timestamp with time zone',true,true,'now()')
),
actual_cols AS (
  SELECT
    c.relname AS table_name,
    c.relkind::text AS relkind,
    c.relispartition,
    a.attname AS column_name,
    pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type,
    a.attnotnull AS not_null,
    a.atthasdef AS has_default,
    (a.attgenerated = '') AS not_generated,
    (a.attidentity = '') AS not_identity,
    pg_get_expr(ad.adbin, ad.adrelid) AS raw_default,
    CASE
      WHEN NOT a.atthasdef THEN NULL
      ELSE regexp_replace(
        regexp_replace(
          regexp_replace(
            regexp_replace(
              pg_get_expr(ad.adbin, ad.adrelid),
              '::(text|jsonb)$', ''
            ),
            '^\(([-0-9]+)\)::(bigint|integer)$', '\1'
          ),
          '^''([-0-9]+)''::(bigint|integer)$', '\1'
        ),
        '^nextval\(''(?:app\.)?([a-z0-9_]+)''::regclass\)$', 'nextval(''\1'')'
      )
    END AS norm_default
  FROM pg_attribute a
  JOIN pg_class c ON c.oid = a.attrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace
  LEFT JOIN pg_attrdef ad ON ad.adrelid = a.attrelid AND ad.adnum = a.attnum
  WHERE n.nspname = 'app'
    AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
    AND c.relname <> 'schema_migrations'
    AND a.attnum > 0
    AND NOT a.attisdropped
),
diffs AS (
  SELECT
    coalesce(e.table_name, a.table_name) AS table_name,
    coalesce(e.column_name, a.column_name) AS column_name,
    CASE
      WHEN a.column_name IS NULL THEN 'missing_column'
      WHEN e.column_name IS NULL THEN 'unexpected_column(relkind=' || a.relkind || ',is_part=' || a.relispartition::text || ')'
      WHEN a.relkind <> 'r' OR a.relispartition THEN 'unexpected_relation_kind:' || a.relkind || ',is_part=' || a.relispartition::text
      WHEN a.data_type <> e.data_type THEN 'type_mismatch:' || a.data_type || '<>' || e.data_type
      WHEN a.not_null <> e.not_null THEN 'nullability_mismatch'
      WHEN a.has_default <> e.has_default THEN 'default_presence_mismatch'
      WHEN e.has_default AND a.norm_default IS DISTINCT FROM e.expected_default
        THEN 'default_expr_mismatch:' || coalesce(a.raw_default, '<null>') || '<>' || e.expected_default
      WHEN NOT a.not_generated THEN 'unexpected_generated_column'
      WHEN NOT a.not_identity THEN 'unexpected_identity_column'
    END AS issue
  FROM expected_cols e
  FULL OUTER JOIN actual_cols a
    ON a.table_name = e.table_name AND a.column_name = e.column_name
)
SELECT
  CASE
    WHEN count(*) FILTER (WHERE issue IS NOT NULL) = 0
     AND (SELECT count(*) FROM actual_cols) = 325
     AND count(*) = 325
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (SELECT count(*) FROM actual_cols) AS actual_column_count,
  count(*) FILTER (WHERE issue IS NOT NULL) AS mismatch_count,
  coalesce(
    array_agg(table_name || '.' || column_name || ':' || issue ORDER BY table_name, column_name)
    FILTER (WHERE issue IS NOT NULL),
    '{}'
  ) AS mismatches
FROM diffs;
```

#### V2-Defaults-Dump (Companion Inspection Query for PostgreSQL Cross-Version Visual Review)

```sql
SELECT
  c.relname AS table_name,
  a.attname AS column_name,
  pg_catalog.format_type(a.atttypid, a.atttypmod) AS data_type,
  pg_get_expr(ad.adbin, ad.adrelid) AS raw_default
FROM pg_attrdef ad
JOIN pg_class c ON c.oid = ad.adrelid
JOIN pg_namespace n ON n.oid = c.relnamespace
JOIN pg_attribute a ON a.attrelid = ad.adrelid AND a.attnum = ad.adnum
WHERE n.nspname = 'app'
  AND c.relname <> 'schema_migrations'
  AND NOT a.attisdropped
ORDER BY c.relname, a.attnum;
```

---

### Check V3 — Constraints Parity

#### V3a — Primary Keys (38), Unique Constraints (10), Foreign Keys (69), Validation, Deferrability & FK Match/Actions

Verifies exact `(table_name, contype, cols, ref_table, ref_cols)` parity **plus** `convalidated = true` (`NOT VALID` fails), `condeferrable = false`, `condeferred = false`, `conislocal = true`, and for FKs `confupdtype = 'a'`, `confdeltype = 'a'`, `confmatchtype = 's'`.

```sql
WITH expected_pk_uq_fk(table_name, contype, cols, ref_table, ref_cols) AS (
  VALUES
    -- 38 Primary Keys
    ('users','p','uid','',''), ('login_attempts','p','id','',''), ('farmer_profiles','p','uid','',''),
    ('buyer_profiles','p','uid','',''), ('transporter_profiles','p','uid','',''), ('farms','p','id','',''),
    ('farmer_groups','p','id','',''), ('group_authorisations','p','id','',''), ('facilitator_actions','p','id','',''),
    ('verification_cases','p','id','',''), ('crops','p','id','',''), ('varieties','p','id','',''),
    ('units','p','id','',''), ('quality_grades','p','id','',''), ('markets','p','id','',''),
    ('listings','p','id','',''), ('listing_versions','p','id','',''), ('listing_reports','p','id','',''),
    ('price_sources','p','id','',''), ('market_prices','p','id','',''), ('price_import_logs','p','id','',''),
    ('offers','p','id','',''), ('offer_versions','p','id','',''), ('orders','p','id','',''),
    ('order_events','p','id','',''), ('weighments','p','id','',''), ('transport_jobs','p','id','',''),
    ('payment_records','p','id','',''), ('notifications','p','id','',''), ('push_subscriptions','p','id','',''),
    ('notification_failures','p','id','',''), ('support_tickets','p','id','',''), ('ticket_replies','p','id','',''),
    ('disputes','p','id','',''), ('dispute_notes','p','id','',''), ('data_requests','p','id','',''),
    ('consents','p','id','',''), ('audit_events','p','id','',''),
    -- 10 Unique Constraints
    ('users','u','email','',''), ('users','u','username','',''),
    ('group_authorisations','u','group_id,farmer_uid,scope','',''),
    ('listing_versions','u','listing_id,version','',''),
    ('offers','u','idempotency_key','',''), ('offer_versions','u','offer_id,version','',''),
    ('orders','u','reference','',''), ('orders','u','offer_id','',''), ('orders','u','idempotency_key','',''),
    ('push_subscriptions','u','endpoint','',''),
    -- 69 Foreign Keys
    ('farmer_profiles','f','uid','users','uid'), ('buyer_profiles','f','uid','users','uid'),
    ('transporter_profiles','f','uid','users','uid'), ('farms','f','farmer_uid','users','uid'),
    ('farmer_groups','f','operator_uid','users','uid'),
    ('group_authorisations','f','group_id','farmer_groups','id'),
    ('group_authorisations','f','farmer_uid','users','uid'),
    ('facilitator_actions','f','facilitator_uid','users','uid'),
    ('facilitator_actions','f','farmer_uid','users','uid'),
    ('verification_cases','f','subject_uid','users','uid'),
    ('verification_cases','f','reviewer_uid','users','uid'),
    ('varieties','f','crop_id','crops','id'), ('quality_grades','f','crop_id','crops','id'),
    ('listings','f','farmer_uid','users','uid'), ('listings','f','created_by_uid','users','uid'),
    ('listings','f','on_behalf_group_id','farmer_groups','id'),
    ('listings','f','crop_id','crops','id'), ('listings','f','variety_id','varieties','id'),
    ('listings','f','grade_id','quality_grades','id'), ('listings','f','unit_id','units','id'),
    ('listing_versions','f','listing_id','listings','id'), ('listing_versions','f','changed_by','users','uid'),
    ('listing_reports','f','listing_id','listings','id'), ('listing_reports','f','reporter_uid','users','uid'),
    ('listing_reports','f','decided_by','users','uid'),
    ('market_prices','f','crop_id','crops','id'), ('market_prices','f','variety_id','varieties','id'),
    ('market_prices','f','grade_id','quality_grades','id'), ('market_prices','f','market_id','markets','id'),
    ('market_prices','f','unit_id','units','id'), ('market_prices','f','source_id','price_sources','id'),
    ('market_prices','f','correction_of','market_prices','id'), ('market_prices','f','imported_by','users','uid'),
    ('price_import_logs','f','staff_uid','users','uid'),
    ('offers','f','listing_id','listings','id'), ('offers','f','buyer_uid','users','uid'), ('offers','f','farmer_uid','users','uid'),
    ('offer_versions','f','offer_id','offers','id'), ('offer_versions','f','proposed_by_uid','users','uid'),
    ('offer_versions','f','rate_unit_id','units','id'),
    ('orders','f','offer_id','offers','id'), ('orders','f','listing_id','listings','id'),
    ('orders','f','farmer_uid','users','uid'), ('orders','f','buyer_uid','users','uid'),
    ('order_events','f','order_id','orders','id'), ('order_events','f','actor_uid','users','uid'),
    ('weighments','f','order_id','orders','id'), ('weighments','f','unit_id','units','id'),
    ('weighments','f','recorded_by','users','uid'),
    ('transport_jobs','f','order_id','orders','id'), ('transport_jobs','f','transporter_uid','users','uid'),
    ('transport_jobs','f','created_by','users','uid'),
    ('payment_records','f','order_id','orders','id'), ('payment_records','f','submitted_by','users','uid'),
    ('payment_records','f','verified_by','users','uid'),
    ('notifications','f','uid','users','uid'), ('push_subscriptions','f','uid','users','uid'),
    ('support_tickets','f','uid','users','uid'), ('support_tickets','f','assigned_to','users','uid'),
    ('ticket_replies','f','ticket_id','support_tickets','id'), ('ticket_replies','f','author_uid','users','uid'),
    ('disputes','f','order_id','orders','id'), ('disputes','f','raised_by','users','uid'),
    ('disputes','f','resolved_by','users','uid'),
    ('dispute_notes','f','dispute_id','disputes','id'), ('dispute_notes','f','author_uid','users','uid'),
    ('data_requests','f','uid','users','uid'), ('data_requests','f','handled_by','users','uid'),
    ('consents','f','uid','users','uid')
),
actual_pk_uq_fk AS (
  SELECT
    cls.relname AS table_name,
    con.contype::text AS contype,
    (
      SELECT string_agg(a.attname, ',' ORDER BY k.ord)
      FROM unnest(con.conkey) WITH ORDINALITY AS k(attnum, ord)
      JOIN pg_attribute a ON a.attrelid = con.conrelid AND a.attnum = k.attnum
    ) AS cols,
    coalesce(rn.nspname, '') AS ref_schema,
    coalesce(rcls.relname, '') AS ref_table,
    coalesce((
      SELECT string_agg(ra.attname, ',' ORDER BY rk.ord)
      FROM unnest(con.confkey) WITH ORDINALITY AS rk(attnum, ord)
      JOIN pg_attribute ra ON ra.attrelid = con.confrelid AND ra.attnum = rk.attnum
    ), '') AS ref_cols,
    con.convalidated,
    con.condeferrable,
    con.condeferred,
    con.conislocal,
    con.confupdtype::text AS up_act,
    con.confdeltype::text AS del_act,
    con.confmatchtype::text AS match_type
  FROM pg_constraint con
  JOIN pg_class cls ON cls.oid = con.conrelid
  JOIN pg_namespace n ON n.oid = cls.relnamespace
  LEFT JOIN pg_class rcls ON rcls.oid = con.confrelid
  LEFT JOIN pg_namespace rn ON rn.oid = rcls.relnamespace
  WHERE n.nspname = 'app'
    AND cls.relname <> 'schema_migrations'
    AND con.contype IN ('p', 'u', 'f')
),
missing_or_mismatched AS (
  SELECT
    e.table_name || ':' || e.contype || ':' || e.cols || ':' ||
    CASE
      WHEN a.table_name IS NULL THEN 'missing'
      WHEN e.contype = 'f' AND a.ref_schema <> 'app'
        THEN 'wrong_ref_schema:' || coalesce(NULLIF(a.ref_schema, ''), '<null>') || '.' || a.ref_table
      WHEN NOT a.convalidated THEN 'not_validated'
      WHEN a.condeferrable OR a.condeferred THEN 'deferrable_or_initially_deferred'
      WHEN NOT a.conislocal THEN 'not_local'
      WHEN e.contype = 'f' AND (a.up_act <> 'a' OR a.del_act <> 'a' OR a.match_type <> 's')
        THEN 'fk_action_or_match_mismatch(' || a.up_act || '/' || a.del_act || '/' || a.match_type || ')'
    END AS issue
  FROM expected_pk_uq_fk e
  LEFT JOIN actual_pk_uq_fk a
    ON (a.table_name, a.contype, a.cols, a.ref_table, a.ref_cols)
     = (e.table_name, e.contype, e.cols, e.ref_table, e.ref_cols)
  WHERE a.table_name IS NULL
     OR NOT a.convalidated
     OR a.condeferrable
     OR a.condeferred
     OR NOT a.conislocal
     OR (e.contype = 'f' AND (a.ref_schema <> 'app' OR a.up_act <> 'a' OR a.del_act <> 'a' OR a.match_type <> 's'))
),
unexpected AS (
  SELECT
    a.table_name || ':' || a.contype || ':' || a.cols
    || CASE WHEN a.contype = 'f' THEN '->' || a.ref_schema || '.' || a.ref_table ELSE '' END AS item
  FROM actual_pk_uq_fk a
  LEFT JOIN expected_pk_uq_fk e
    ON (a.table_name, a.contype, a.cols, a.ref_table, a.ref_cols)
     = (e.table_name, e.contype, e.cols, e.ref_table, e.ref_cols)
  WHERE e.table_name IS NULL
)
SELECT
  CASE
    WHEN (SELECT count(*) FROM missing_or_mismatched) = 0
     AND (SELECT count(*) FROM unexpected) = 0
     AND (SELECT count(*) FROM actual_pk_uq_fk) = 117
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (SELECT count(*) FROM actual_pk_uq_fk WHERE contype = 'p') AS pk_count,
  (SELECT count(*) FROM actual_pk_uq_fk WHERE contype = 'u') AS uq_count,
  (SELECT count(*) FROM actual_pk_uq_fk WHERE contype = 'f') AS fk_count,
  (SELECT coalesce(array_agg(issue ORDER BY issue), '{}') FROM missing_or_mismatched) AS missing_or_mismatched,
  (SELECT coalesce(array_agg(item ORDER BY item), '{}') FROM unexpected) AS unexpected_constraints;
```

#### V3b — All 66 `CHECK` Constraints (Normalized Heuristic Filter, Validation & Local Scope) + Mandatory Manual Dump

Checks `66` `CHECK` constraints (`convalidated = true`, `conislocal = true`, multiplicity = `1` each) using a normalized predicate comparison instead of broad `LIKE` substrings.

> **Important Normalization Limitation & Mandatory Manual Gate:**
> - **Removing parentheses (`(` / `)`) is NOT a proof of semantic equivalence.** Two logically different Boolean predicates that differ only in grouping (for example, `(A OR B) AND C` vs. `A OR (B AND C)`) collapse identically when parentheses are stripped, and PostgreSQL major/minor versions can also format `pg_get_constraintdef()` differently.
> - **Normalized comparison in V3b NEVER establishes parity on its own.** Automated `status = 'PASS'` in V3b is only a pre-screen; the operator **must execute `V3b-Manual-Dump` and manually verify every single one of the 66 raw `pg_get_constraintdef(con.oid, true)` definitions against Appendix A** before Stage 2 can be marked complete.

```sql
WITH expected_checks(table_name, norm_expr) AS (
  VALUES
    ('users','username~''^[a-z0-9_.]{3,30}$'''),
    ('users','char_lengthdisplay_name>=1ANDchar_lengthdisplay_name<=100'),
    ('users','role=ANYARRAY[''farmer'',''fpo_operator'',''buyer'',''transporter'',''facilitator'',''support_agent'',''verification_staff'',''listing_moderator'',''price_manager'',''dispute_officer'',''finance_staff'',''admin'']'),
    ('users','account_status=ANYARRAY[''active'',''suspended'',''closed'']'),
    ('users','verification_status=ANYARRAY[''pending'',''approved'',''rejected'',''more_info'',''suspended'']'),
    ('users','preferred_language=ANYARRAY[''en'',''hi'',''pa'']'),
    ('farmer_profiles','phone_verified=false'),
    ('farmer_profiles','market_radius_kmISNULLORmarket_radius_km>=1ANDmarket_radius_km<=1000'),
    ('buyer_profiles','buyer_type=ANYARRAY[''trader'',''wholesaler'',''retailer'',''processor'',''institution'']'),
    ('farms','approx_area_acresISNULLORapprox_area_acres>0'),
    ('group_authorisations','scope=ANYARRAY[''manage_listings'',''respond_offers'']'),
    ('group_authorisations','status=ANYARRAY[''pending'',''active'',''revoked'']'),
    ('verification_cases','status=ANYARRAY[''pending'',''approved'',''rejected'',''more_info'',''suspended'']'),
    ('crops','id~''^[a-z0-9_]{2,40}$'''),
    ('units','kg_factor>0'),
    ('listings','quantity>0'),
    ('listings','available_quantity>=0'),
    ('listings','pickup_terms=ANYARRAY[''buyer_picks_up'',''farmer_delivers'',''negotiable'']'),
    ('listings','char_lengthnotes<=1000'),
    ('listings','status=ANYARRAY[''draft'',''pending_review'',''active'',''paused'',''partially_reserved'',''sold'',''closed'',''rejected'',''expired'',''withdrawn'']'),
    ('listings','available_quantity<=quantity'),
    ('listing_reports','status=ANYARRAY[''open'',''actioned'',''dismissed'']'),
    ('market_prices','min_paiseISNULLORmin_paise>0'),
    ('market_prices','modal_paiseISNULLORmodal_paise>0'),
    ('market_prices','max_paiseISNULLORmax_paise>0'),
    ('market_prices','currency=''INR'''),
    ('market_prices','status=ANYARRAY[''active'',''corrected'',''retracted'']'),
    ('market_prices','COALESCEmin_paise,modal_paise,max_paiseISNOTNULL'),
    ('market_prices','min_paiseISNULLORmax_paiseISNULLORmin_paise<=max_paise'),
    ('offers','status=ANYARRAY[''pending'',''countered'',''accepted'',''rejected'',''withdrawn'',''expired'']'),
    ('offers','awaiting=ANYARRAY[''farmer'',''buyer'',''none'']'),
    ('offer_versions','proposed_by_side=ANYARRAY[''buyer'',''farmer'']'),
    ('offer_versions','quantity>0'),
    ('offer_versions','rate_paise>0'),
    ('offer_versions','currency=''INR'''),
    ('offer_versions','delivery_responsibility=ANYARRAY[''buyer_picks_up'',''farmer_delivers'']'),
    ('offer_versions','transport_payer=ANYARRAY[''buyer'',''farmer'']'),
    ('offer_versions','transport_cost_paise>=0'),
    ('offer_versions','commission_paise>=0'),
    ('offer_versions','other_deductions_paise>=0'),
    ('offer_versions','payment_method=ANYARRAY[''cash'',''bank_transfer'',''upi'',''cheque'']'),
    ('offer_versions','payment_due_days>=0ANDpayment_due_days<=90'),
    ('offer_versions','char_lengthnotes<=1000'),
    ('orders','quantity>0'),
    ('orders','status=ANYARRAY[''confirmed'',''scheduled'',''ready_for_pickup'',''picked_up'',''in_transit'',''delivered'',''completed'',''cancelled'',''disputed'']'),
    ('orders','payment_status=ANYARRAY[''unpaid'',''self_reported'',''verified'',''disputed'']'),
    ('weighments','measured_quantity>0'),
    ('weighments','agreed_deductions_paise>=0'),
    ('transport_jobs','status=ANYARRAY[''assigned'',''picked_up'',''in_transit'',''delivered'',''cancelled'']'),
    ('payment_records','amount_paise>0'),
    ('payment_records','currency=''INR'''),
    ('payment_records','method=ANYARRAY[''cash'',''bank_transfer'',''upi'',''cheque'']'),
    ('payment_records','char_lengthreference_note<=200'),
    ('payment_records','status=ANYARRAY[''self_reported'',''verified'',''rejected'']'),
    ('support_tickets','category=ANYARRAY[''account'',''listing'',''offer'',''order'',''payment'',''other'']'),
    ('support_tickets','char_lengthsubject>=3ANDchar_lengthsubject<=150'),
    ('support_tickets','char_lengthbody>=3ANDchar_lengthbody<=3000'),
    ('support_tickets','status=ANYARRAY[''open'',''in_progress'',''resolved'',''closed'']'),
    ('ticket_replies','char_lengthbody>=1ANDchar_lengthbody<=3000'),
    ('disputes','category=ANYARRAY[''weight'',''quality'',''delivery'',''cancellation'',''payment'',''other'']'),
    ('disputes','char_lengthdescription>=3ANDchar_lengthdescription<=3000'),
    ('disputes','status=ANYARRAY[''open'',''under_review'',''resolved'',''rejected'']'),
    ('dispute_notes','char_lengthbody>=1ANDchar_lengthbody<=3000'),
    ('data_requests','kind=ANYARRAY[''correction'',''closure'',''recovery'']'),
    ('data_requests','char_lengthdetails<=2000'),
    ('data_requests','status=ANYARRAY[''open'',''completed'',''rejected'']')
),
actual_checks AS (
  SELECT
    cls.relname AS table_name,
    con.conname,
    con.convalidated,
    con.conislocal,
    pg_get_constraintdef(con.oid, true) AS raw_def,
    regexp_replace(
      replace(
        replace(
          replace(
            replace(
              replace(
                replace(
                  regexp_replace(pg_get_constraintdef(con.oid, true), '^CHECK\s+', ''),
                  '::text', ''
                ),
                '::numeric', ''
              ),
              '::bigint', ''
            ),
            '::integer', ''
          ),
          '(', ''
        ),
        ')', ''
      ),
      '\s+', '', 'g'
    ) AS norm_expr
  FROM pg_constraint con
  JOIN pg_class cls ON cls.oid = con.conrelid
  JOIN pg_namespace n ON n.oid = cls.relnamespace
  WHERE n.nspname = 'app'
    AND cls.relname <> 'schema_migrations'
    AND con.contype = 'c'
),
expected_agg AS (
  SELECT table_name, norm_expr, count(*) AS exp_cnt
  FROM expected_checks
  GROUP BY table_name, norm_expr
),
actual_agg AS (
  SELECT
    table_name,
    norm_expr,
    count(*) AS act_cnt,
    bool_and(convalidated AND conislocal) AS all_valid_local,
    min(raw_def) AS sample_raw
  FROM actual_checks
  GROUP BY table_name, norm_expr
),
diffs AS (
  SELECT
    coalesce(e.table_name, a.table_name) || ':' || coalesce(a.sample_raw, e.norm_expr) AS item,
    CASE
      WHEN a.norm_expr IS NULL THEN 'missing_check'
      WHEN e.norm_expr IS NULL THEN 'unexpected_check'
      WHEN NOT a.all_valid_local THEN 'not_validated_or_inherited'
      WHEN a.act_cnt <> e.exp_cnt THEN 'duplicate_count:' || a.act_cnt || '<>' || e.exp_cnt
    END AS issue
  FROM expected_agg e
  FULL OUTER JOIN actual_agg a
    ON a.table_name = e.table_name AND a.norm_expr = e.norm_expr
)
SELECT
  CASE
    WHEN (SELECT count(*) FROM actual_checks) = 66
     AND (SELECT count(*) FROM diffs WHERE issue IS NOT NULL) = 0
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (SELECT count(*) FROM actual_checks) AS total_check_constraints,
  (SELECT count(*) FROM actual_checks WHERE NOT convalidated) AS unvalidated_count,
  (SELECT coalesce(array_agg(issue || ':' || item ORDER BY item), '{}') FROM diffs WHERE issue IS NOT NULL) AS check_issues;
```

#### V3b-Manual-Dump — Mandatory Manual Inspection of All 66 `CHECK` Definitions (Stage-2 Gate)

```sql
SELECT
  cls.relname AS table_name,
  con.conname AS constraint_name,
  con.convalidated,
  con.conislocal,
  pg_get_constraintdef(con.oid, true) AS actual_check_def
FROM pg_constraint con
JOIN pg_class cls ON cls.oid = con.conrelid
JOIN pg_namespace n ON n.oid = cls.relnamespace
WHERE n.nspname = 'app'
  AND cls.relname <> 'schema_migrations'
  AND con.contype = 'c'
ORDER BY cls.relname, actual_check_def, con.conname;
```

---

### Check V4 — Trigger Functions (2) & Triggers (3): Complete Definitions, Column Filters, `WHEN` Clauses & `pg_proc` Properties

Verifies:
- **Trigger functions (`pg_proc`):** `args = ''`, `ret_type = 'trigger'`, `lang = 'plpgsql'`, `prokind = 'f'`, `prosecdef = false` (`SECURITY INVOKER`), `provolatile = 'v'`, `proparallel = 'u'`, `proisstrict = false`, `proretset = false`, `proconfig IS NULL`, exact normalized `prosrc`, living in schema `app`.
- **Triggers (`pg_trigger`):** exact `table_name`, `fn_schema = 'app'`, `tgtype`, `tgenabled = 'O'`, `NOT tgdeferrable`, `NOT tginitdeferred`, `tgnargs = 0`, `tgattr::text = ''` (rejects column-scoped `BEFORE UPDATE OF ...`), `tgqual IS NULL` (rejects `WHEN (...)` bypass clauses), and exact normalized full `pg_get_triggerdef(t.oid)`.

```sql
WITH expected_fns(proname, norm_body) AS (
  VALUES
    (
      'forbid_snapshot_change',
      'BEGIN IF NEW.terms_snapshot IS DISTINCT FROM OLD.terms_snapshot OR NEW.quantity <> OLD.quantity OR NEW.offer_id <> OLD.offer_id OR NEW.reference <> OLD.reference THEN RAISE EXCEPTION ''accepted order terms are immutable''; END IF; RETURN NEW; END'
    ),
    (
      'forbid_mutation',
      'BEGIN RAISE EXCEPTION ''% is append-only'', TG_TABLE_NAME; END'
    )
),
actual_fns AS (
  SELECT
    p.proname,
    pg_get_function_identity_arguments(p.oid) AS args,
    pg_catalog.format_type(p.prorettype, NULL) AS ret_type,
    l.lanname AS lang,
    p.prokind::text AS prokind,
    p.prosecdef AS sec_definer,
    p.provolatile::text AS provolatile,
    p.proparallel::text AS proparallel,
    p.proisstrict AS is_strict,
    p.proretset AS ret_set,
    p.proconfig,
    regexp_replace(trim(both E' \t\r\n' from p.prosrc), '\s+', ' ', 'g') AS norm_src
  FROM pg_proc p
  JOIN pg_namespace n ON n.oid = p.pronamespace
  JOIN pg_language l ON l.oid = p.prolang
  WHERE n.nspname = 'app'
),
fn_diffs AS (
  SELECT
    coalesce(e.proname, a.proname) AS fn_name,
    CASE
      WHEN a.proname IS NULL THEN 'missing_function'
      WHEN e.proname IS NULL THEN 'unexpected_function'
      WHEN a.args <> ''
        OR a.ret_type <> 'trigger'
        OR a.lang <> 'plpgsql'
        OR a.prokind <> 'f'
        OR a.sec_definer
        OR a.provolatile <> 'v'
        OR a.proparallel <> 'u'
        OR a.is_strict
        OR a.ret_set
        OR a.proconfig IS NOT NULL
        THEN 'fn_property_mismatch(kind=' || a.prokind || ',secdef=' || a.sec_definer::text ||
             ',vol=' || a.provolatile || ',par=' || a.proparallel || ',strict=' || a.is_strict::text ||
             ',set=' || a.ret_set::text || ',cfg=' || coalesce(array_to_string(a.proconfig, ','), 'NULL') || ')'
      WHEN a.norm_src <> e.norm_body THEN 'body_mismatch:' || a.norm_src
    END AS issue
  FROM expected_fns e
  FULL OUTER JOIN actual_fns a ON a.proname = e.proname
),
expected_trgs(table_name, tgname, expected_tgtype, fn_name, expected_norm_def) AS (
  VALUES
    (
      'orders', 'orders_immutable_terms', 19, 'forbid_snapshot_change',
      'CREATE TRIGGER orders_immutable_terms BEFORE UPDATE ON orders FOR EACH ROW EXECUTE FUNCTION forbid_snapshot_change()'
    ),
    (
      'order_events', 'order_events_append_only', 27, 'forbid_mutation',
      'CREATE TRIGGER order_events_append_only BEFORE DELETE OR UPDATE ON order_events FOR EACH ROW EXECUTE FUNCTION forbid_mutation()'
    ),
    (
      'audit_events', 'audit_events_append_only', 27, 'forbid_mutation',
      'CREATE TRIGGER audit_events_append_only BEFORE DELETE OR UPDATE ON audit_events FOR EACH ROW EXECUTE FUNCTION forbid_mutation()'
    )
),
actual_trgs AS (
  SELECT
    c.relname AS table_name,
    t.tgname,
    t.tgtype,
    t.tgenabled::text AS enabled_mode,
    t.tgdeferrable,
    t.tginitdeferred,
    t.tgnargs,
    t.tgattr::text AS tgattr_cols,
    t.tgqual,
    fn.nspname AS fn_schema,
    p.proname AS fn_name,
    pg_get_triggerdef(t.oid) AS raw_trg_def,
    regexp_replace(
      regexp_replace(
        regexp_replace(pg_get_triggerdef(t.oid), '\s+', ' ', 'g'),
        ' ON app\.', ' ON '
      ),
      ' FUNCTION app\.', ' FUNCTION '
    ) AS norm_trg_def
  FROM pg_trigger t
  JOIN pg_class c ON c.oid = t.tgrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace
  JOIN pg_proc p ON p.oid = t.tgfoid
  JOIN pg_namespace fn ON fn.oid = p.pronamespace
  WHERE n.nspname = 'app'
    AND NOT t.tgisinternal
),
trg_diffs AS (
  SELECT
    coalesce(e.tgname, a.tgname) AS tgname,
    CASE
      WHEN a.tgname IS NULL THEN 'missing_trigger'
      WHEN e.tgname IS NULL THEN 'unexpected_trigger:' || a.raw_trg_def
      WHEN a.fn_schema <> 'app' THEN 'wrong_fn_schema:' || a.fn_schema
      WHEN a.table_name <> e.table_name
        OR a.tgtype <> e.expected_tgtype
        OR a.fn_name <> e.fn_name
        OR a.tgdeferrable
        OR a.tginitdeferred
        OR a.tgnargs <> 0
        OR a.tgattr_cols <> ''
        OR a.tgqual IS NOT NULL
        THEN 'trigger_metadata_mismatch:' || a.raw_trg_def
      WHEN a.enabled_mode <> 'O' THEN 'trigger_not_origin_enabled:' || a.enabled_mode
      WHEN a.norm_trg_def <> e.expected_norm_def THEN 'trigger_def_mismatch:' || a.raw_trg_def
    END AS issue
  FROM expected_trgs e
  FULL OUTER JOIN actual_trgs a ON a.tgname = e.tgname
)
SELECT
  CASE
    WHEN (SELECT count(*) FROM fn_diffs WHERE issue IS NOT NULL) = 0
     AND (SELECT count(*) FROM actual_fns) = 2
     AND (SELECT count(*) FROM trg_diffs WHERE issue IS NOT NULL) = 0
     AND (SELECT count(*) FROM actual_trgs) = 3
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (SELECT coalesce(array_agg(fn_name || ':' || issue), '{}') FROM fn_diffs WHERE issue IS NOT NULL) AS function_issues,
  (SELECT coalesce(array_agg(tgname || ':' || issue), '{}') FROM trg_diffs WHERE issue IS NOT NULL) AS trigger_issues;
```

---

### Check V5 — Constraint-Backed Indexes (48) & Secondary Indexes (29)

Verifies `48` constraint-backed indexes (`amname = 'btree'`, `indisvalid`, `indisready`, `indislive`, `indisunique`, `NOT indisexclusion`, `reloptions IS NULL`) and `29` explicit secondary indexes (`amname = 'btree'`, `indisvalid`, `indisready`, `indislive`, `NOT indisunique`, `NOT indisexclusion`, `reloptions IS NULL`, normalized full `pg_get_indexdef` prefix up to `WHERE`, and normalized `indpred`).

*(Unverified index properties explicitly excluded from parity claims — see Section 5: tablespace placement, `indisclustered`, default implicit opclasses/collations and OS locale collation-version health, B-tree page structural health requiring `amcheck`, and index bloat/statistics.)*

```sql
WITH expected_secondary_indexes(table_name, index_name, key_spec, where_norm) AS (
  VALUES
    ('users', 'users_role_idx', 'role, verification_status', ''),
    ('login_attempts', 'login_attempts_key_idx', 'key_hash, attempted_at DESC', ''),
    ('farmer_profiles', 'farmer_profiles_district_idx', 'lower(district)', ''),
    ('farms', 'farms_farmer_idx', 'farmer_uid', ''),
    ('group_authorisations', 'group_auth_farmer_idx', 'farmer_uid, status', ''),
    ('verification_cases', 'verification_subject_idx', 'subject_uid, created_at DESC', ''),
    ('listings', 'listings_farmer_idx', 'farmer_uid, created_at DESC', ''),
    ('listings', 'listings_crop_idx', 'crop_id, status', ''),
    ('listings', 'listings_district_idx', 'lower(district), status', ''),
    ('listings', 'listings_status_idx', 'status, created_at DESC', ''),
    ('market_prices', 'market_prices_search_idx', 'crop_id, market_id, observed_on DESC', 'status=''active'''),
    ('offers', 'offers_listing_idx', 'listing_id, created_at DESC', ''),
    ('offers', 'offers_buyer_idx', 'buyer_uid, created_at DESC', ''),
    ('offers', 'offers_farmer_idx', 'farmer_uid, created_at DESC', ''),
    ('orders', 'orders_farmer_idx', 'farmer_uid, created_at DESC', ''),
    ('orders', 'orders_buyer_idx', 'buyer_uid, created_at DESC', ''),
    ('order_events', 'order_events_order_idx', 'order_id, id', ''),
    ('weighments', 'weighments_order_idx', 'order_id', ''),
    ('transport_jobs', 'transport_jobs_transporter_idx', 'transporter_uid, created_at DESC', ''),
    ('transport_jobs', 'transport_jobs_order_idx', 'order_id', ''),
    ('payment_records', 'payment_records_order_idx', 'order_id', ''),
    ('notifications', 'notifications_uid_idx', 'uid, created_at DESC', ''),
    ('push_subscriptions', 'push_subscriptions_uid_idx', 'uid', 'revoked_atISNULL'),
    ('support_tickets', 'support_tickets_uid_idx', 'uid, created_at DESC', ''),
    ('support_tickets', 'support_tickets_status_idx', 'status, created_at DESC', ''),
    ('disputes', 'disputes_status_idx', 'status, created_at DESC', ''),
    ('consents', 'consents_uid_idx', 'uid, created_at DESC', ''),
    ('audit_events', 'audit_events_created_idx', 'created_at DESC', ''),
    ('audit_events', 'audit_events_entity_idx', 'entity_type, entity_id', '')
),
all_app_indexes AS (
  SELECT
    t.relname AS table_name,
    ic.relname AS index_name,
    am.amname,
    ix.indisvalid,
    ix.indisready,
    ix.indislive,
    ix.indisunique,
    ix.indisexclusion,
    ic.reloptions,
    EXISTS (SELECT 1 FROM pg_constraint con WHERE con.conindid = ix.indexrelid) AS is_constraint_backed,
    pg_get_indexdef(ix.indexrelid) AS raw_index_def,
    split_part(
      regexp_replace(regexp_replace(pg_get_indexdef(ix.indexrelid), '\s+', ' ', 'g'), ' ON app\.', ' ON '),
      ' WHERE ',
      1
    ) AS norm_def_no_where,
    coalesce(
      regexp_replace(
        replace(
          replace(
            replace(coalesce(pg_get_expr(ix.indpred, ix.indrelid), ''), '::text', ''),
            '(', ''
          ),
          ')', ''
        ),
        '\s+', '', 'g'
      ),
      ''
    ) AS norm_pred
  FROM pg_index ix
  JOIN pg_class t ON t.oid = ix.indrelid
  JOIN pg_class ic ON ic.oid = ix.indexrelid
  JOIN pg_namespace n ON n.oid = t.relnamespace
  JOIN pg_am am ON am.oid = ic.relam
  WHERE n.nspname = 'app'
    AND t.relname <> 'schema_migrations'
),
bad_constraint_indexes AS (
  SELECT index_name || ':' || amname || ',valid=' || indisvalid::text || ',ready=' || indisready::text || ',live=' || indislive::text AS issue
  FROM all_app_indexes
  WHERE is_constraint_backed
    AND (amname <> 'btree' OR NOT indisvalid OR NOT indisready OR NOT indislive OR NOT indisunique OR indisexclusion OR reloptions IS NOT NULL)
),
actual_secondary AS (
  SELECT * FROM all_app_indexes WHERE NOT is_constraint_backed
),
sec_diffs AS (
  SELECT
    coalesce(e.index_name, a.index_name) AS index_name,
    CASE
      WHEN a.index_name IS NULL THEN 'missing_secondary_index'
      WHEN e.index_name IS NULL THEN 'unexpected_secondary_index:' || a.raw_index_def
      WHEN NOT a.indisvalid OR NOT a.indisready OR NOT a.indislive THEN 'invalid_or_unready_index'
      WHEN a.amname <> 'btree' OR a.indisunique OR a.indisexclusion OR a.reloptions IS NOT NULL THEN 'index_property_mismatch:' || a.raw_index_def
      WHEN a.table_name <> e.table_name THEN 'wrong_table:' || a.table_name
      WHEN a.norm_pred <> e.where_norm THEN 'predicate_mismatch:' || a.raw_index_def
      WHEN a.norm_def_no_where <> ('CREATE INDEX ' || e.index_name || ' ON ' || e.table_name || ' USING btree (' || e.key_spec || ')')
        THEN 'index_def_mismatch:' || a.raw_index_def
    END AS issue
  FROM expected_secondary_indexes e
  FULL OUTER JOIN actual_secondary a ON a.index_name = e.index_name
)
SELECT
  CASE
    WHEN (SELECT count(*) FROM all_app_indexes WHERE is_constraint_backed) = 48
     AND (SELECT count(*) FROM bad_constraint_indexes) = 0
     AND (SELECT count(*) FROM actual_secondary) = 29
     AND (SELECT count(*) FROM sec_diffs WHERE issue IS NOT NULL) = 0
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (SELECT count(*) FROM all_app_indexes WHERE is_constraint_backed) AS constraint_backed_index_count,
  (SELECT coalesce(array_agg(issue ORDER BY issue), '{}') FROM bad_constraint_indexes) AS constraint_index_issues,
  (SELECT count(*) FROM actual_secondary) AS secondary_index_count,
  (SELECT coalesce(array_agg(index_name || ':' || issue ORDER BY index_name), '{}') FROM sec_diffs WHERE issue IS NOT NULL) AS secondary_index_issues;
```

---

### Check V6 — All 11 `bigserial` Sequences, Ownership & Definition Metadata

Verifies `seq_name`, `bigint`, `relpersistence = 'p'`, `seqstart = 1`, `seqmin = 1`, `seqmax = 9223372036854775807`, `seqincrement = 1`, `seqcache = 1`, `seqcycle = false`, and `pg_depend` (`deptype = 'a'`) ownership to `app.<table>.id`.

*(Unverified sequence properties explicitly excluded from parity claims — see Section 5: runtime `last_value` / `is_called` vs `COALESCE(MAX(id), 0)` on each owning table, and tablespaces.)*

```sql
WITH expected_seqs(seq_name, owned_table, owned_column) AS (
  VALUES
    ('login_attempts_id_seq', 'login_attempts', 'id'),
    ('facilitator_actions_id_seq', 'facilitator_actions', 'id'),
    ('listing_versions_id_seq', 'listing_versions', 'id'),
    ('price_import_logs_id_seq', 'price_import_logs', 'id'),
    ('offer_versions_id_seq', 'offer_versions', 'id'),
    ('order_events_id_seq', 'order_events', 'id'),
    ('notification_failures_id_seq', 'notification_failures', 'id'),
    ('ticket_replies_id_seq', 'ticket_replies', 'id'),
    ('dispute_notes_id_seq', 'dispute_notes', 'id'),
    ('consents_id_seq', 'consents', 'id'),
    ('audit_events_id_seq', 'audit_events', 'id')
),
actual_seqs AS (
  SELECT
    sc.relname AS seq_name,
    sc.relpersistence::text AS relpersistence,
    pg_catalog.format_type(s.seqtypid, NULL) AS seq_type,
    s.seqstart,
    s.seqmin,
    s.seqmax,
    s.seqincrement,
    s.seqcache,
    s.seqcycle,
    tc.relname AS owned_table,
    ta.attname AS owned_column
  FROM pg_class sc
  JOIN pg_namespace n ON n.oid = sc.relnamespace
  JOIN pg_sequence s ON s.seqrelid = sc.oid
  LEFT JOIN pg_depend d ON d.objid = sc.oid AND d.classid = 'pg_class'::regclass
                        AND d.refclassid = 'pg_class'::regclass AND d.deptype = 'a'
  LEFT JOIN pg_class tc ON tc.oid = d.refobjid
  LEFT JOIN pg_attribute ta ON ta.attrelid = d.refobjid AND ta.attnum = d.refobjsubid
  WHERE n.nspname = 'app' AND sc.relkind = 'S'
),
seq_diffs AS (
  SELECT
    coalesce(e.seq_name, a.seq_name) AS seq_name,
    CASE
      WHEN a.seq_name IS NULL THEN 'missing_sequence'
      WHEN e.seq_name IS NULL THEN 'unexpected_sequence'
      WHEN a.seq_type <> 'bigint'
        OR a.relpersistence <> 'p'
        OR a.seqstart <> 1
        OR a.seqmin <> 1
        OR a.seqmax <> 9223372036854775807
        OR a.seqincrement <> 1
        OR a.seqcache <> 1
        OR a.seqcycle
        THEN 'seq_definition_mismatch'
      WHEN coalesce(a.owned_table, '') <> e.owned_table OR coalesce(a.owned_column, '') <> e.owned_column
        THEN 'ownership_mismatch'
    END AS issue
  FROM expected_seqs e
  FULL OUTER JOIN actual_seqs a ON a.seq_name = e.seq_name
)
SELECT
  CASE
    WHEN (SELECT count(*) FROM actual_seqs) = 11
     AND (SELECT count(*) FROM seq_diffs WHERE issue IS NOT NULL) = 0
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (SELECT count(*) FROM actual_seqs) AS actual_sequence_count,
  (SELECT coalesce(array_agg(seq_name || ':' || issue ORDER BY seq_name), '{}') FROM seq_diffs WHERE issue IS NOT NULL) AS sequence_issues;
```

---

### Check V7 — Row Level Security Enabled on All 38 Baseline Tables, `app.schema_migrations` (When Present) & Zero Client Policies

Uses only PostgreSQL catalog tables/views (`pg_class`, `pg_namespace`, `pg_policy`, `pg_policies`) with zero direct `FROM app.schema_migrations` reference so it runs safely even when schema `app` or `app.schema_migrations` does not exist.
- Verifies all `38` baseline ordinary tables have `relrowsecurity IS TRUE` and zero policies.
- Uses `pg_policy` (uniquely keyed by `(polrelid, polname)`) as the authoritative single source of truth for policy counting, `LEFT JOIN`ing `pg_policies` by policy identity `(schema, table, policyname)` solely for readable role details — ensuring each actual policy is counted **exactly once** without `UNION` duplication.
- If `app.schema_migrations` does not exist (`mig_tbl` empty), reports `schema_migrations_rls_status = 'NOT_APPLICABLE'` (not a failure).
- If `app.schema_migrations` exists, verifies it is an unpartitioned ordinary table (`relkind = 'r'`, `NOT relispartition`), `relrowsecurity IS TRUE`, and has zero policies in `pg_policy`; any disabled/unknown (`NULL`) RLS state, unexpected relation kind, or existing policy sets both `schema_migrations_rls_status = 'FAIL'` and overall `status = 'FAIL'`.

```sql
WITH baseline_rls AS (
  SELECT
    c.oid AS relid,
    c.relname AS table_name,
    c.relrowsecurity AS rls_enabled,
    c.relforcerowsecurity AS force_rls
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'app'
    AND c.relkind = 'r'
    AND NOT c.relispartition
    AND c.relname <> 'schema_migrations'
),
unexpected_baseline_policies AS (
  SELECT
    p.polrelid,
    p.polname,
    c.relname || '.' || p.polname
    || coalesce(' (' || array_to_string(vp.roles, ',') || ')', ' (roles_unknown_in_pg_policies)') AS pol
  FROM pg_policy p
  JOIN pg_class c ON c.oid = p.polrelid
  JOIN pg_namespace n ON n.oid = c.relnamespace
  LEFT JOIN pg_policies vp
    ON vp.schemaname = n.nspname
   AND vp.tablename = c.relname
   AND vp.policyname = p.polname
  WHERE n.nspname = 'app'
    AND c.relname <> 'schema_migrations'
),
mig_tbl AS (
  SELECT
    c.oid AS relid,
    c.relkind,
    c.relispartition,
    c.relrowsecurity AS rls_enabled,
    c.relforcerowsecurity AS force_rls
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  WHERE n.nspname = 'app'
    AND c.relname = 'schema_migrations'
),
mig_policies AS (
  SELECT
    p.polrelid,
    p.polname,
    p.polname
    || coalesce(' (' || array_to_string(vp.roles, ',') || ')', ' (roles_unknown_in_pg_policies)') AS pol
  FROM pg_policy p
  JOIN mig_tbl m ON m.relid = p.polrelid
  LEFT JOIN pg_policies vp
    ON vp.schemaname = 'app'
   AND vp.tablename = 'schema_migrations'
   AND vp.policyname = p.polname
),
mig_summary AS (
  SELECT
    (SELECT count(*) FROM mig_tbl) > 0 AS exists_flag,
    (SELECT relrowsecurity FROM mig_tbl LIMIT 1) AS rls_enabled,
    (SELECT count(*) FROM mig_policies) AS policy_count,
    CASE
      WHEN (SELECT count(*) FROM mig_tbl) = 0 THEN 'NOT_APPLICABLE'
      WHEN (SELECT count(*) FROM mig_tbl WHERE relkind = 'r' AND NOT relispartition AND rls_enabled IS TRUE) = 1
       AND (SELECT count(*) FROM mig_policies) = 0
      THEN 'PASS'
      ELSE 'FAIL'
    END AS mig_status
)
SELECT
  CASE
    WHEN (SELECT count(*) FROM baseline_rls) = 38
     AND (SELECT count(*) FROM baseline_rls WHERE rls_enabled IS NOT TRUE) = 0
     AND (SELECT count(*) FROM unexpected_baseline_policies) = 0
     AND (SELECT mig_status IN ('PASS', 'NOT_APPLICABLE') FROM mig_summary)
    THEN 'PASS'
    ELSE 'FAIL'
  END AS status,
  (SELECT count(*) FROM baseline_rls WHERE rls_enabled IS TRUE) AS rls_enabled_count,
  (SELECT count(*) FROM baseline_rls WHERE force_rls IS TRUE) AS force_rls_count,
  (SELECT coalesce(array_agg(table_name ORDER BY table_name), '{}') FROM baseline_rls WHERE rls_enabled IS NOT TRUE) AS rls_disabled_tables,
  (SELECT coalesce(array_agg(pol ORDER BY pol), '{}') FROM unexpected_baseline_policies) AS unexpected_baseline_policies,
  (SELECT exists_flag FROM mig_summary) AS schema_migrations_exists,
  (SELECT mig_status FROM mig_summary) AS schema_migrations_rls_status,
  (SELECT rls_enabled FROM mig_summary) AS schema_migrations_rls_enabled,
  (SELECT CASE WHEN exists_flag THEN policy_count ELSE NULL END FROM mig_summary) AS schema_migrations_policy_count,
  (SELECT coalesce(array_agg(pol ORDER BY pol), '{}') FROM mig_policies) AS schema_migrations_policies;
```

---

### Check V8 — Exhaustive Privilege Audit (`anon`, `authenticated`, Inherited Roles & `PUBLIC`)

**Key Safeguards & Policy in V8:**
- **Never passes `'public'` to `has_*_privilege`:** PostgreSQL treats `'public'` as an ordinary nonexistent role name (`ERROR: role "public" does not exist`) when passed to `has_*_privilege`.
- **Evaluates effective privileges of `anon` and `authenticated`:** `has_schema_privilege(role_oid, ...)`, `has_table_privilege(role_oid, ...)`, `has_sequence_privilege(role_oid, ...)`, and `has_function_privilege(role_oid, ...)` evaluate direct grants, `PUBLIC`, and inherited role memberships automatically.
- **Explicitly distinguishes trigger-function default `PUBLIC=EXECUTE` from direct, inherited, and extra-role grants:**
  - `0001_init.sql` revokes schema/table access from `anon` and `authenticated` without revoking `PUBLIC` `EXECUTE` on functions, so PostgreSQL's `acldefault('f', owner)` leaves `PUBLIC=EXECUTE` (`acl.grantee = 0`) on `forbid_snapshot_change` and `forbid_mutation`.
  - V8 inspects **every** ACL entry on every function in `app` via `aclexplode(coalesce(p.proacl, acldefault('f', p.proowner)))` and classifies them strictly:
    - **HARD `FAIL`:** missing `anon` or `authenticated`; missing/unexpected baseline trigger function count (`<> 2`); any `schema`, `table`, or `sequence` privilege leak; any non-trigger function grant (`PUBLIC` or `anon`/`authenticated`/inherited); any **direct** `anon`/`authenticated` ACL grant on the trigger functions; any **inherited** role (`pg_has_role(..., 'USAGE')`) or **`SET ROLE`-capable** role (`pg_has_role(..., 'MEMBER')`) ACL grant on the trigger functions; or any **unexpected non-owner role** grant on the trigger functions (`acl.grantee <> p.proowner`).
    - **`MANUAL_SECURITY_HOLD` (Not a `PASS`):** zero hard leaks above, AND the two `RETURNS trigger` functions carry PostgreSQL's default `PUBLIC=EXECUTE` (`grantee = 0`) with zero other non-owner ACLs (meaning `has_function_privilege` returns `true` solely because of `PUBLIC`). Because the catalog shows effective `EXECUTE` via `PUBLIC` rather than strict zero-privilege isolation, V8 refuses to return `'PASS'` and emits `'MANUAL_SECURITY_HOLD'` so Stage 2 must explicitly verify zero `USAGE` on schema `app` and approve or remediate `PUBLIC` function `EXECUTE`.
    - **`PASS`:** zero hard leaks **and** zero `PUBLIC`/`anon`/`authenticated` function `EXECUTE` (i.e., `PUBLIC=EXECUTE` was also revoked).

```sql
WITH expected_client_roles(role_name) AS (
  VALUES ('anon'), ('authenticated')
),
existing_client_roles AS (
  SELECT e.role_name, r.oid AS role_oid
  FROM expected_client_roles e
  JOIN pg_roles r ON r.rolname = e.role_name
),
missing_client_roles AS (
  SELECT e.role_name
  FROM expected_client_roles e
  LEFT JOIN pg_roles r ON r.rolname = e.role_name
  WHERE r.oid IS NULL
),
client_reachable_roles AS (
  SELECT
    r.oid AS target_role_oid,
    r.rolname::text AS target_role_name,
    bool_or(pg_has_role(cr.role_oid, r.oid, 'USAGE')) AS via_inherit,
    bool_or(pg_has_role(cr.role_oid, r.oid, 'MEMBER') AND NOT pg_has_role(cr.role_oid, r.oid, 'USAGE')) AS via_set_role_only,
    string_agg(DISTINCT cr.role_name, ',' ORDER BY cr.role_name) AS client_roles
  FROM existing_client_roles cr
  JOIN pg_roles r ON pg_has_role(cr.role_oid, r.oid, 'MEMBER')
  GROUP BY r.oid, r.rolname
),
schema_leaks AS (
  SELECT cr.role_name || ':schema_app:' || p.priv AS leak
  FROM existing_client_roles cr
  CROSS JOIN (VALUES ('USAGE'), ('CREATE')) AS p(priv)
  WHERE has_schema_privilege(cr.role_oid, 'app', p.priv)
  UNION
  SELECT 'PUBLIC:schema_app:' || acl.privilege_type AS leak
  FROM pg_namespace n
  CROSS JOIN LATERAL aclexplode(coalesce(n.nspacl, acldefault('n', n.nspowner))) AS acl
  WHERE n.nspname = 'app' AND acl.grantee = 0
),
table_leaks AS (
  SELECT cr.role_name || ':' || c.relname || ':' || p.priv AS leak
  FROM existing_client_roles cr
  CROSS JOIN pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  CROSS JOIN (VALUES ('SELECT'), ('INSERT'), ('UPDATE'), ('DELETE'), ('TRUNCATE'), ('REFERENCES'), ('TRIGGER')) AS p(priv)
  WHERE n.nspname = 'app'
    AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
    AND has_table_privilege(cr.role_oid, c.oid, p.priv)
  UNION
  SELECT 'PUBLIC:' || c.relname || ':' || acl.privilege_type AS leak
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  CROSS JOIN LATERAL aclexplode(coalesce(c.relacl, acldefault('r', c.relowner))) AS acl
  WHERE n.nspname = 'app'
    AND c.relkind IN ('r', 'p', 'v', 'm', 'f')
    AND acl.grantee = 0
),
seq_leaks AS (
  SELECT cr.role_name || ':' || c.relname || ':' || p.priv AS leak
  FROM existing_client_roles cr
  CROSS JOIN pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  CROSS JOIN (VALUES ('USAGE'), ('SELECT'), ('UPDATE')) AS p(priv)
  WHERE n.nspname = 'app'
    AND c.relkind = 'S'
    AND has_sequence_privilege(cr.role_oid, c.oid, p.priv)
  UNION
  SELECT 'PUBLIC:' || c.relname || ':' || acl.privilege_type AS leak
  FROM pg_class c
  JOIN pg_namespace n ON n.oid = c.relnamespace
  CROSS JOIN LATERAL aclexplode(coalesce(c.relacl, acldefault('S', c.relowner))) AS acl
  WHERE n.nspname = 'app'
    AND c.relkind = 'S'
    AND acl.grantee = 0
),
app_functions AS (
  SELECT
    p.oid AS fn_oid,
    p.proname,
    p.proowner,
    pg_catalog.format_type(p.prorettype, NULL) AS ret_type,
    (p.proname IN ('forbid_snapshot_change', 'forbid_mutation')
     AND pg_catalog.format_type(p.prorettype, NULL) = 'trigger') AS is_expected_trigger_fn,
    p.proacl
  FROM pg_proc p
  JOIN pg_namespace n ON n.oid = p.pronamespace
  WHERE n.nspname = 'app'
),
fn_acl_classified AS (
  SELECT
    f.proname,
    f.ret_type,
    f.is_expected_trigger_fn,
    acl.grantee,
    acl.privilege_type,
    CASE
      WHEN acl.grantee = 0 THEN 'PUBLIC'
      WHEN acl.grantee = f.proowner AND crr.target_role_oid IS NULL THEN 'OWNER_SELF'
      WHEN acl.grantee IN (SELECT role_oid FROM existing_client_roles) THEN 'DIRECT_CLIENT'
      WHEN crr.via_inherit THEN 'INHERITED_BY_CLIENT(' || crr.client_roles || '<-' || crr.target_role_name || ')'
      WHEN crr.via_set_role_only THEN 'SET_ROLE_BY_CLIENT(' || crr.client_roles || '<-' || crr.target_role_name || ')'
      ELSE 'EXTRA_NON_OWNER_ROLE(' || coalesce(pg_get_userbyid(acl.grantee), acl.grantee::text) || ')'
    END AS grant_kind
  FROM app_functions f
  CROSS JOIN LATERAL aclexplode(coalesce(f.proacl, acldefault('f', f.proowner))) AS acl
  LEFT JOIN client_reachable_roles crr ON crr.target_role_oid = acl.grantee
),
fn_effective_checks AS (
  SELECT
    f.proname,
    f.ret_type,
    f.is_expected_trigger_fn,
    cr.role_name
  FROM app_functions f
  CROSS JOIN existing_client_roles cr
  WHERE has_function_privilege(cr.role_oid, f.fn_oid, 'EXECUTE')
),
hard_fn_leaks AS (
  -- Any non-trigger / unexpected function accessible to PUBLIC or clients
  SELECT proname || '(' || ret_type || '):effective:' || role_name || ':EXECUTE' AS leak
  FROM fn_effective_checks
  WHERE NOT is_expected_trigger_fn
  UNION
  SELECT proname || '(' || ret_type || '):acl:' || grant_kind || ':' || privilege_type AS leak
  FROM fn_acl_classified
  WHERE NOT is_expected_trigger_fn AND grant_kind <> 'OWNER_SELF'
  UNION
  -- Any direct, inherited, SET-ROLE-reachable, or unexpected non-owner grant even on the 2 trigger functions
  SELECT proname || '(' || ret_type || '):acl:' || grant_kind || ':' || privilege_type AS leak
  FROM fn_acl_classified
  WHERE is_expected_trigger_fn
    AND grant_kind NOT IN ('OWNER_SELF', 'PUBLIC')
),
trigger_fn_default_public_entries AS (
  SELECT proname || ':acl:PUBLIC:' || privilege_type AS info
  FROM fn_acl_classified
  WHERE is_expected_trigger_fn AND grant_kind = 'PUBLIC'
  UNION
  SELECT proname || ':effective:' || role_name || ':EXECUTE(via_PUBLIC_unless_revoked)' AS info
  FROM fn_effective_checks
  WHERE is_expected_trigger_fn
),
unexpected_effective_fn_ambiguity AS (
  -- Fail/hold if effective EXECUTE exists on a trigger fn while PUBLIC=EXECUTE is NOT present in proacl
  SELECT ec.proname || ':effective_' || ec.role_name || '_without_PUBLIC_acl' AS info
  FROM fn_effective_checks ec
  WHERE ec.is_expected_trigger_fn
    AND NOT EXISTS (
      SELECT 1 FROM fn_acl_classified fc
      WHERE fc.proname = ec.proname AND fc.grant_kind = 'PUBLIC' AND fc.privilege_type = 'EXECUTE'
    )
)
SELECT
  CASE
    WHEN (SELECT count(*) FROM missing_client_roles) > 0
      OR (SELECT count(*) FROM app_functions WHERE is_expected_trigger_fn) <> 2
      OR (SELECT count(*) FROM schema_leaks) > 0
      OR (SELECT count(*) FROM table_leaks) > 0
      OR (SELECT count(*) FROM seq_leaks) > 0
      OR (SELECT count(*) FROM hard_fn_leaks) > 0
      OR (SELECT count(*) FROM unexpected_effective_fn_ambiguity) > 0
    THEN 'FAIL'
    WHEN (SELECT count(*) FROM trigger_fn_default_public_entries) > 0
    THEN 'MANUAL_SECURITY_HOLD'
    ELSE 'PASS'
  END AS status,
  (SELECT coalesce(array_agg(role_name ORDER BY role_name), '{}') FROM missing_client_roles) AS missing_client_roles,
  (SELECT coalesce(array_agg(leak ORDER BY leak), '{}') FROM schema_leaks) AS schema_privilege_leaks,
  (SELECT coalesce(array_agg(leak ORDER BY leak), '{}') FROM table_leaks) AS table_privilege_leaks,
  (SELECT coalesce(array_agg(leak ORDER BY leak), '{}') FROM seq_leaks) AS sequence_privilege_leaks,
  (SELECT coalesce(array_agg(leak ORDER BY leak), '{}') FROM hard_fn_leaks) AS hard_fn_privilege_leaks,
  (SELECT coalesce(array_agg(info ORDER BY info), '{}') FROM unexpected_effective_fn_ambiguity) AS effective_fn_ambiguity,
  (SELECT coalesce(array_agg(info ORDER BY info), '{}') FROM trigger_fn_default_public_entries) AS trigger_fn_default_public_entries;
```

---

### Check V9 — `pg_default_acl` Expanded ACL Audit (`PUBLIC`, `anon`, `authenticated` & Membership Inheritance)

Expands `pg_default_acl.defaclacl` via `aclexplode` across schema (`'n'`), table (`'r'`), sequence (`'S'`), and function (`'f'`) default ACLs scoped to `app` or `<global>` (`defaclnamespace = 0`), distinguishing **automatic privilege inheritance** (`INHERIT`) from **`SET ROLE`-only memberships**:
- **PostgreSQL Version-Compatibility Assumption:**
  - In **PostgreSQL 16+**, role inheritance is per-grant in `pg_auth_members.inherit_option` and `SET ROLE` permission is tracked in `pg_auth_members.set_option` (`ALTER ROLE ... [NO]INHERIT` affects only future grants). Referencing `m.inherit_option` directly on **PostgreSQL 15 or earlier** errors (`column m.inherit_option does not exist`), because PG <= 15 determines inheritance from `pg_roles.rolinherit` instead.
  - Therefore, the primary V9 query uses PostgreSQL's built-in **`pg_has_role(client_oid, target_oid, privilege)`** resolver, which works identically on **PostgreSQL 12–17+**:
    - `pg_has_role(cr, r, 'USAGE')` is `true` **only** when `cr` automatically inherits `r`'s privileges (`rolinherit` on PG <= 15; `inherit_option = true` on PG 16+). Hits produce `status = 'FAIL'`.
    - `pg_has_role(cr, r, 'MEMBER') AND NOT pg_has_role(cr, r, 'USAGE')` is `true` when `cr` is a member of `r` that **only** permits `SET ROLE` (without automatic inheritance). Hits produce `status = 'MANUAL_SECURITY_HOLD'` (or `'FAIL'` if `effective_or_public_offending` is also non-empty) and list the affected entries in `set_role_only_entries`.
  - If your cluster is confirmed **PostgreSQL 16+**, also run the companion **V9-PG16-Membership-Inspect** query to inspect `pg_auth_members.inherit_option` and `pg_auth_members.set_option` directly.

```sql
WITH expected_client_roles(role_name) AS (
  VALUES ('anon'), ('authenticated')
),
existing_client_roles AS (
  SELECT e.role_name, r.oid AS role_oid
  FROM expected_client_roles e
  JOIN pg_roles r ON r.rolname = e.role_name
),
missing_client_roles AS (
  SELECT e.role_name
  FROM expected_client_roles e
  LEFT JOIN pg_roles r ON r.rolname = e.role_name
  WHERE r.oid IS NULL
),
client_membership_classification AS (
  SELECT
    r.oid AS target_oid,
    r.rolname::text AS target_name,
    bool_or(pg_has_role(cr.role_oid, r.oid, 'USAGE')) AS effectively_inherited,
    bool_or(pg_has_role(cr.role_oid, r.oid, 'MEMBER') AND NOT pg_has_role(cr.role_oid, r.oid, 'USAGE')) AS set_role_only,
    string_agg(DISTINCT cr.role_name, ',' ORDER BY cr.role_name) AS via_clients
  FROM existing_client_roles cr
  JOIN pg_roles r ON pg_has_role(cr.role_oid, r.oid, 'MEMBER')
  GROUP BY r.oid, r.rolname
),
expanded_default_acls AS (
  SELECT
    owner_r.rolname
    || ':' || coalesce(ns.nspname, '<global>')
    || ':' || CASE d.defaclobjtype
                WHEN 'r' THEN 'table'
                WHEN 'S' THEN 'sequence'
                WHEN 'f' THEN 'function'
                WHEN 'n' THEN 'schema'
                ELSE d.defaclobjtype::text
              END
    || ':' || CASE
                WHEN acl.grantee = 0 THEN 'PUBLIC'
                ELSE coalesce(grantee_r.rolname, acl.grantee::text)
                     || coalesce('[via=' || cmc.via_clients || ']', '')
              END
    || ':' || acl.privilege_type AS entry,
    (acl.grantee = 0 OR coalesce(cmc.effectively_inherited, false)) AS is_effective_or_public,
    (acl.grantee <> 0 AND NOT coalesce(cmc.effectively_inherited, false) AND coalesce(cmc.set_role_only, false)) AS is_set_role_only
  FROM pg_default_acl d
  JOIN pg_roles owner_r ON owner_r.oid = d.defaclrole
  LEFT JOIN pg_namespace ns ON ns.oid = d.defaclnamespace
  CROSS JOIN LATERAL aclexplode(d.defaclacl) AS acl
  LEFT JOIN pg_roles grantee_r ON grantee_r.oid = acl.grantee
  LEFT JOIN client_membership_classification cmc ON cmc.target_oid = acl.grantee
  WHERE (ns.nspname = 'app' OR d.defaclnamespace = 0)
    AND d.defaclobjtype IN ('n', 'r', 'S', 'f')
    AND (acl.grantee = 0 OR cmc.target_oid IS NOT NULL)
)
SELECT
  CASE
    WHEN (SELECT count(*) FROM missing_client_roles) > 0
      OR (SELECT count(*) FROM expanded_default_acls WHERE is_effective_or_public) > 0
    THEN 'FAIL'
    WHEN (SELECT count(*) FROM expanded_default_acls WHERE is_set_role_only) > 0
    THEN 'MANUAL_SECURITY_HOLD'
    ELSE 'PASS'
  END AS status,
  (SELECT coalesce(array_agg(role_name ORDER BY role_name), '{}') FROM missing_client_roles) AS missing_client_roles,
  (SELECT coalesce(array_agg(entry ORDER BY entry), '{}') FROM expanded_default_acls WHERE is_effective_or_public) AS effective_or_public_offending_entries,
  (SELECT coalesce(array_agg(entry ORDER BY entry), '{}') FROM expanded_default_acls WHERE is_set_role_only) AS set_role_only_entries;
```

#### V9-PG16-Membership-Inspect (PostgreSQL 16+ Only — Direct `inherit_option` & `set_option` Inspection)

> **Version Restriction:** Run **only** on PostgreSQL 16+ (`SELECT current_setting('server_version_num')::int >= 160000;`). On PostgreSQL 15 or earlier, `pg_auth_members.inherit_option` and `set_option` do not exist; use V9 above and inspect `pg_roles.rolinherit` directly.

```sql
SELECT
  member_r.rolname AS member_role,
  member_r.rolinherit AS member_rolinherit_default,
  parent_r.rolname AS granted_parent_role,
  m.inherit_option,
  m.set_option,
  m.admin_option
FROM pg_auth_members m
JOIN pg_roles member_r ON member_r.oid = m.member
JOIN pg_roles parent_r ON parent_r.oid = m.roleid
WHERE member_r.rolname IN ('anon', 'authenticated')
ORDER BY member_r.rolname, parent_r.rolname;
```

---

## 3. Expected Results & Strict PASS / FAIL Criteria

| Check | Exact Expected Output | Strict Gate Criterion | Any Failure / Anomaly |
|---|---|---|---|
| **V0a** | Identifies `app` schema, `schema_migrations_exists`, `schema_migrations_rls_enabled`, `schema_migrations_shape_ok`, baseline/unexpected relation counts | Informational triage (only run **V0b** if `schema_migrations_exists = true`) | `unexpected_rel_kind_count > 0` or invalid `schema_migrations` shape -> **State D (STOP)** |
| **V0b** | Lists applied versions (only when `schema_migrations_exists = true`) | Confirms `'0001_init.sql'` / `'0002_revoked_sessions.sql'` state | Unexpected/partial version history -> **STOP & inspect** |
| **V1** | `status = 'PASS'`, `actual_ordinary_table_count = 38`, all four anomaly arrays `{}` | `status = 'PASS'` | Missing/extra/unlogged/partitioned/view/foreign relation -> **State D (STOP)** |
| **V2** | `status = 'PASS'`, `actual_column_count = 325`, `mismatch_count = 0`, `mismatches = {}` | `status = 'PASS'` (plus **V2-Defaults-Dump** check if any version formatting doubt exists) | Any column, type, nullability, default presence/expr, generated/identity, or relation kind mismatch -> **State D (STOP)** |
| **V3a** | `status = 'PASS'`, `pk_count = 38`, `uq_count = 10`, `fk_count = 69`, empty mismatch/unexpected arrays | `status = 'PASS'` (includes `ref_schema = 'app'` on all 69 FKs, validation, non-deferrable, local, FK actions/match) | Missing/extra, wrong `ref_schema`, `NOT VALID`, `DEFERRABLE`, `INITIALLY DEFERRED`, inherited, or altered FK action/match -> **State D (STOP)** |
| **V3b** | `status = 'PASS'`, `total_check_constraints = 66`, `unvalidated_count = 0`, `check_issues = {}` | Automated `PASS` is **pre-screen only**; **MUST** complete manual **V3b-Manual-Dump** comparison of all 66 raw expressions against Appendix A | Any count, validation, normalized expression, or manual expression discrepancy -> **State D (STOP)** |
| **V4** | `status = 'PASS'`, empty `function_issues` & `trigger_issues` | `status = 'PASS'` | Altered `pg_proc` metadata/body, disabled trigger (`<> 'O'`), `UPDATE OF col`, `WHEN (...)`, deferrable, or altered `pg_get_triggerdef` -> **State D (STOP)** |
| **V5** | `status = 'PASS'`, `constraint_backed_index_count = 48`, `secondary_index_count = 29`, empty issue arrays | `status = 'PASS'` *(does not prove exact parity for unverified physical/collation properties in Section 5)* | Missing, invalid, unready, unlive, wrong AM, `reloptions`, `INCLUDE`, or predicate mismatch -> **State D (STOP)** |
| **V6** | `status = 'PASS'`, `actual_sequence_count = 11`, empty `sequence_issues` | `status = 'PASS'` *(does not verify runtime `last_value` / `is_called` vs `MAX(id)` — see Section 5)* | Missing/extra sequence, wrong metadata, `UNLOGGED`, or detached `OWNED BY` -> **State D (STOP)** |
| **V7** | `status = 'PASS'`, `rls_enabled_count = 38`, empty `rls_disabled_tables`, `unexpected_baseline_policies`, and `schema_migrations_policies`; `schema_migrations_rls_status` is `'PASS'` (State B) or `'NOT_APPLICABLE'` (State C) | `status = 'PASS'` **AND** `schema_migrations_rls_status IN ('PASS', 'NOT_APPLICABLE')` | Disabled/unknown RLS or any policy on any of the 38 baseline tables **or** on `app.schema_migrations` (`schema_migrations_rls_status = 'FAIL'`) -> **Security Hold (STOP)** |
| **V8** | `status = 'PASS'` (strict) or `status = 'MANUAL_SECURITY_HOLD'` (only vanilla `PUBLIC=EXECUTE` on the 2 trigger functions); empty `missing_client_roles`, `schema_privilege_leaks`, `table_privilege_leaks`, `sequence_privilege_leaks`, `hard_fn_privilege_leaks`, `effective_fn_ambiguity` | `PASS` or `MANUAL_SECURITY_HOLD` resolved by explicit Stage-2 security review (confirming zero `USAGE` on `app` and zero direct/inherited/extra-role grants) | Missing `anon`/`authenticated`, wrong trigger-fn count, ambiguous effective grant, or any `schema`/`table`/`seq`/`non-trigger`/`direct`/`inherited`/`extra-role` grant (`status = 'FAIL'`) -> **Security Hold (STOP)** |
| **V9** | `status = 'PASS'`, empty `missing_client_roles`, `effective_or_public_offending_entries`, and `set_role_only_entries` | `status = 'PASS'` (or Stage-2 security review if `MANUAL_SECURITY_HOLD` from `set_role_only_entries`) + **V9-PG16-Membership-Inspect** on PG 16+ | Any `PUBLIC` or automatically inherited client default ACL on `app` or `<global>` (`status = 'FAIL'`), or missing client roles -> **Security Hold (STOP)** |

---

## 4. Adoption Policy & Verification Gate Hierarchy

This plan **strictly separates** automated SQL execution from final adoption sign-off. **Neither State B nor State C may be adopted into `app.schema_migrations`, nor may `0002_revoked_sessions.sql` or `manage.py db_migrate` be applied, while any security-critical property or schema definition remains unverified or fails.** No adoption SQL script is generated or embedded in this document.

### Three-Stage Verification Model

1. **Stage 1 — Automated Checks Passed**
   - `V0a` classifies the database as State B (with `V0b` confirming `'0001_init.sql'` absent and no conflicting migration history) or Candidate State C (`schema_migrations_exists = false`).
   - Checks **`V1`, `V2`, `V3a`, `V3b`, `V4`, `V5`, `V6`, `V7` return `status = 'PASS'`**, and **`V8` / `V9` return zero `'FAIL'` results** (either `'PASS'`, or `'MANUAL_SECURITY_HOLD'` strictly due to documented Stage-2 review items: vanilla `PUBLIC=EXECUTE` on the 2 `RETURNS trigger` functions in V8 or `SET ROLE`-only memberships in V9).
   - *Passing Stage 1 never establishes baseline parity on its own.*

2. **Stage 2 — Manual Checks Completed (Mandatory Before Parity Sign-Off)**
   - **All 66 `CHECK` Definitions Verified (`V3b-Manual-Dump`):** Operator inspects every row returned by `V3b-Manual-Dump` and manually confirms 1:1 semantic parity against all 66 definitions in **Appendix A** (mandatory because parenthesis stripping in V3b is heuristic and cannot prove boolean operator precedence or cross-version deparse equivalence).
   - **V8 Trigger Function `MANUAL_SECURITY_HOLD` Resolution:** Whenever V8 returns `'MANUAL_SECURITY_HOLD'` (or before accepting vanilla `0001_init.sql` function ACLs), operator manually confirms:
     - `V8.schema_privilege_leaks = {}` (zero `USAGE` on schema `app` for `anon`/`authenticated`/`PUBLIC`),
     - `V8.hard_fn_privilege_leaks = {}` and `V8.effective_fn_ambiguity = {}` (only `forbid_snapshot_change` and `forbid_mutation` exist, zero direct `anon`/`authenticated` grants, zero inherited-role grants, zero `SET ROLE` grants, and zero unexpected non-owner role grants),
     - `V8.trigger_fn_default_public_entries` reflects **only** PostgreSQL's default `PUBLIC=EXECUTE` on those two `RETURNS trigger` functions, and
     - whether organizational policy permits proceeding or requires revoking `PUBLIC` `EXECUTE` in a separate audited security step first.
   - **V9 Membership & `SET ROLE` Resolution (`V9-PG16-Membership-Inspect` on PG 16+):** If V9 returns `'MANUAL_SECURITY_HOLD'` (`set_role_only_entries` non-empty) or on PostgreSQL 16+ clusters, inspect `V9-PG16-Membership-Inspect` (or `pg_roles.rolinherit` on PG 15) and confirm zero unintended role memberships or escalation paths exist for `anon` / `authenticated`.
   - **Default Expression Review (`V2-Defaults-Dump`), Index/Sequence Limitations & Backup Confirmation:** Confirm a healthy Supabase backup / PITR snapshot exists prior to any maintenance window; inspect `V2-Defaults-Dump` if any default formatting question arises; confirm in State B that `app.schema_migrations` has `V0a.schema_migrations_shape_ok = true`, `V7.schema_migrations_rls_status = 'PASS'` (`schema_migrations_rls_enabled = true`, `schema_migrations_policy_count = 0`), and zero grants in `V8` (or `V7.schema_migrations_rls_status = 'NOT_APPLICABLE'` in State C); and explicitly acknowledge Section 5's unverified runtime/physical properties.

3. **Stage 3 — Baseline Parity Established**
   - Declared **only** when **both Stage 1 (Automated Checks Passed) AND Stage 2 (Manual Checks Completed)** have been completed and recorded with zero unresolved discrepancies or open `MANUAL_SECURITY_HOLD` conditions.
   - **Hard Stop (`State D`):** If any Stage-1 check returns `'FAIL'`, any `MANUAL_SECURITY_HOLD` cannot be verified/accepted, any Stage-2 manual check finds a discrepancy, or any security-critical property or schema definition remains unverified -> **STOP IMMEDIATELY**. Do **not** adopt `'0001_init.sql'` in `app.schema_migrations`, do **not** run `0001_init.sql`, and do **not** run `manage.py db_migrate` (which has no `--fake` flag). Design and test a targeted forward repair plan against a backup first.

---

## 5. Known Limitations & Unverified Properties

1. **Parenthesis-Stripping Normalization Is Not Semantic Proof (`V3b` CHECK Constraints):** Stripping `(` and `)` in V3b normalizes PostgreSQL version-specific parenthesization around simple predicates, but cannot prove boolean operator precedence or semantic equivalence (`(A OR B) AND C` vs. `A OR (B AND C)`). Normalized V3b `PASS` alone never proves parity; manual review of all 66 rows in `V3b-Manual-Dump` against Appendix A is mandatory in Stage 2.
2. **Unverified Index Properties (V5):** V5 checks access method (`btree`), validity/readiness/liveness (`indisvalid`, `indisready`, `indislive`), uniqueness/exclusion flags, `reloptions IS NULL`, key-column/expression specification, `ASC`/`DESC`/`NULLS` clauses emitted by `pg_get_indexdef`, and partial `WHERE` predicates. It does **not** verify or claim parity for:
   - Tablespace assignment (`reltablespace`), `indisclustered`, or `pg_stat_user_indexes` usage/bloat.
   - Implicit default operator classes or implicit database collations omitted from `pg_get_indexdef`, nor OS glibc/ICU collation-version consistency (which requires checking `pg_collation` / `REINDEX`).
   - Physical B-tree page structural integrity (requires `amcheck`, outside read-only catalog inspection).
3. **Unverified Sequence Properties (V6):** V6 checks sequence data type (`bigint`), `relpersistence = 'p'`, `start`/`min`/`max`/`increment`/`cache`/`cycle` parameters, and `OWNED BY` linkage (`pg_depend`). It does **not** verify or claim parity for:
   - Runtime sequence state (`last_value`, `is_called`) relative to `COALESCE(MAX(id), 0)` on the 11 owning tables (must be verified before accepting application inserts after restore/import).
   - Tablespace assignment.
4. **PostgreSQL `pg_attrdef` Default Formatting Edge Cases (V2):** V2 relies on the documented 4-step normalization over `pg_get_expr(ad.adbin, ad.adrelid)`. If a PostgreSQL release emits unexpected wrapper casts, V2 fails conservatively and `V2-Defaults-Dump` must be inspected.
5. **Default `PUBLIC` `EXECUTE` Privilege on Trigger Functions (V8):** `0001_init.sql` revokes `USAGE` and `CREATE` on schema `app` from `anon` and `authenticated` and revokes table privileges, but does not revoke `EXECUTE` on functions from `PUBLIC`. Consequently, `has_function_privilege('anon'/'authenticated', fn, 'EXECUTE')` returns `true` via `PUBLIC`, causing V8 to return `MANUAL_SECURITY_HOLD` (not `PASS`) until manually verified in Stage 2.
6. **PostgreSQL Version Assumptions for Role Inheritance (V9):** `pg_auth_members.inherit_option` and `set_option` were added in PostgreSQL 16 (and in PG 16+, `ALTER ROLE ... NOINHERIT` does not alter existing memberships). V9 uses `pg_has_role(..., 'USAGE')` and `pg_has_role(..., 'MEMBER')` for cross-version portability across PG 12–17+, with `V9-PG16-Membership-Inspect` gated strictly to PostgreSQL 16+.
7. **Non-DDL / Cross-Schema Items Outside `0001_init.sql`:**
   - Seed reference data (`crops`, `units`, `varieties`, `quality_grades`, `markets`) and bootstrap admin rows (`provision_admin`).
   - Cross-schema alignment between Supabase `auth.users` and `app.users(uid)`, Supabase Auth redirect URLs, or JWT configuration.
   - Non-`app` schemas (`public`, `auth`, `storage`) and server-role operational privileges.
8. **Live Environment Not Queried:** None of `V0a`–`V9` have been executed against hosted Production Supabase (`[Not verified against live services]`).

---

## Appendix A — Exhaustive Reference List of All 66 `CHECK` Constraints (`0001_init.sql`)

Used in **Stage 2 (`V3b-Manual-Dump`)** to manually confirm exact parity for every single `CHECK` constraint:

| # | Table | Expected Definition in `0001_init.sql` |
|---|---|---|
| 1 | `users` | `CHECK (username ~ '^[a-z0-9_.]{3,30}$')` |
| 2 | `users` | `CHECK (char_length(display_name) BETWEEN 1 AND 100)` |
| 3 | `users` | `CHECK (role IN ('farmer','fpo_operator','buyer','transporter', 'facilitator','support_agent','verification_staff','listing_moderator', 'price_manager','dispute_officer','finance_staff','admin'))` |
| 4 | `users` | `CHECK (account_status IN ('active','suspended','closed'))` |
| 5 | `users` | `CHECK (verification_status IN ('pending','approved','rejected','more_info','suspended'))` |
| 6 | `users` | `CHECK (preferred_language IN ('en','hi','pa'))` |
| 7 | `farmer_profiles` | `CHECK (phone_verified = false)` |
| 8 | `farmer_profiles` | `CHECK (market_radius_km IS NULL OR market_radius_km BETWEEN 1 AND 1000)` |
| 9 | `buyer_profiles` | `CHECK (buyer_type IN ('trader','wholesaler','retailer','processor','institution'))` |
| 10 | `farms` | `CHECK (approx_area_acres IS NULL OR approx_area_acres > 0)` |
| 11 | `group_authorisations` | `CHECK (scope IN ('manage_listings','respond_offers'))` |
| 12 | `group_authorisations` | `CHECK (status IN ('pending','active','revoked'))` |
| 13 | `verification_cases` | `CHECK (status IN ('pending','approved','rejected','more_info','suspended'))` |
| 14 | `crops` | `CHECK (id ~ '^[a-z0-9_]{2,40}$')` |
| 15 | `units` | `CHECK (kg_factor > 0)` |
| 16 | `listings` | `CHECK (quantity > 0)` |
| 17 | `listings` | `CHECK (available_quantity >= 0)` |
| 18 | `listings` | `CHECK (pickup_terms IN ('buyer_picks_up','farmer_delivers','negotiable'))` |
| 19 | `listings` | `CHECK (char_length(notes) <= 1000)` |
| 20 | `listings` | `CHECK (status IN ('draft','pending_review','active','paused', 'partially_reserved','sold','closed','rejected','expired','withdrawn'))` |
| 21 | `listings` | `CHECK (available_quantity <= quantity)` |
| 22 | `listing_reports` | `CHECK (status IN ('open','actioned','dismissed'))` |
| 23 | `market_prices` | `CHECK (min_paise IS NULL OR min_paise > 0)` |
| 24 | `market_prices` | `CHECK (modal_paise IS NULL OR modal_paise > 0)` |
| 25 | `market_prices` | `CHECK (max_paise IS NULL OR max_paise > 0)` |
| 26 | `market_prices` | `CHECK (currency = 'INR')` |
| 27 | `market_prices` | `CHECK (status IN ('active','corrected','retracted'))` |
| 28 | `market_prices` | `CHECK (coalesce(min_paise, modal_paise, max_paise) IS NOT NULL)` |
| 29 | `market_prices` | `CHECK (min_paise IS NULL OR max_paise IS NULL OR min_paise <= max_paise)` |
| 30 | `offers` | `CHECK (status IN ('pending','countered','accepted','rejected','withdrawn','expired'))` |
| 31 | `offers` | `CHECK (awaiting IN ('farmer','buyer','none'))` |
| 32 | `offer_versions` | `CHECK (proposed_by_side IN ('buyer','farmer'))` |
| 33 | `offer_versions` | `CHECK (quantity > 0)` |
| 34 | `offer_versions` | `CHECK (rate_paise > 0)` |
| 35 | `offer_versions` | `CHECK (currency = 'INR')` |
| 36 | `offer_versions` | `CHECK (delivery_responsibility IN ('buyer_picks_up','farmer_delivers'))` |
| 37 | `offer_versions` | `CHECK (transport_payer IN ('buyer','farmer'))` |
| 38 | `offer_versions` | `CHECK (transport_cost_paise >= 0)` |
| 39 | `offer_versions` | `CHECK (commission_paise >= 0)` |
| 40 | `offer_versions` | `CHECK (other_deductions_paise >= 0)` |
| 41 | `offer_versions` | `CHECK (payment_method IN ('cash','bank_transfer','upi','cheque'))` |
| 42 | `offer_versions` | `CHECK (payment_due_days BETWEEN 0 AND 90)` |
| 43 | `offer_versions` | `CHECK (char_length(notes) <= 1000)` |
| 44 | `orders` | `CHECK (quantity > 0)` |
| 45 | `orders` | `CHECK (status IN ('confirmed','scheduled','ready_for_pickup', 'picked_up','in_transit','delivered','completed','cancelled','disputed'))` |
| 46 | `orders` | `CHECK (payment_status IN ('unpaid','self_reported','verified','disputed'))` |
| 47 | `weighments` | `CHECK (measured_quantity > 0)` |
| 48 | `weighments` | `CHECK (agreed_deductions_paise >= 0)` |
| 49 | `transport_jobs` | `CHECK (status IN ('assigned','picked_up','in_transit','delivered','cancelled'))` |
| 50 | `payment_records` | `CHECK (amount_paise > 0)` |
| 51 | `payment_records` | `CHECK (currency = 'INR')` |
| 52 | `payment_records` | `CHECK (method IN ('cash','bank_transfer','upi','cheque'))` |
| 53 | `payment_records` | `CHECK (char_length(reference_note) <= 200)` |
| 54 | `payment_records` | `CHECK (status IN ('self_reported','verified','rejected'))` |
| 55 | `support_tickets` | `CHECK (category IN ('account','listing','offer','order','payment','other'))` |
| 56 | `support_tickets` | `CHECK (char_length(subject) BETWEEN 3 AND 150)` |
| 57 | `support_tickets` | `CHECK (char_length(body) BETWEEN 3 AND 3000)` |
| 58 | `support_tickets` | `CHECK (status IN ('open','in_progress','resolved','closed'))` |
| 59 | `ticket_replies` | `CHECK (char_length(body) BETWEEN 1 AND 3000)` |
| 60 | `disputes` | `CHECK (category IN ('weight','quality','delivery','cancellation','payment','other'))` |
| 61 | `disputes` | `CHECK (char_length(description) BETWEEN 3 AND 3000)` |
| 62 | `disputes` | `CHECK (status IN ('open','under_review','resolved','rejected'))` |
| 63 | `dispute_notes` | `CHECK (char_length(body) BETWEEN 1 AND 3000)` |
| 64 | `data_requests` | `CHECK (kind IN ('correction','closure','recovery'))` |
| 65 | `data_requests` | `CHECK (char_length(details) <= 2000)` |
| 66 | `data_requests` | `CHECK (status IN ('open','completed','rejected'))` |
