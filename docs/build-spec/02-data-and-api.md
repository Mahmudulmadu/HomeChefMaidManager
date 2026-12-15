# Part 02 — Data and API
Part of the HomeChef demo build spec — binding for the competition build. Owner: Md. Mahmudul Hasan.
Date: 2026-12-08

This part owns the data model, the PostgreSQL DDL, attendance, the staff-pay rules, the REST/SSE API, the background jobs and the demo seed for the three demo flows: (a) meal plan from the fridge, (b) Sathi, (c) morning brief and staff pay. The decisions it applies are in [00 — overview and plan](00-overview-and-plan.md); AI routes, prompts, tools and screens are in [03 — AI and UX](03-ai-and-ux.md); Azure services, auth, security and spend caps are in [01 — platform and delivery](01-platform-and-delivery.md).

Assumes: 01 §3 puts the backend in a Python 3.13+ FastAPI package named `homechef` with SQLAlchemy 2 + psycopg 3, Alembic migrations and Procrastinate, on Azure Database for PostgreSQL Flexible Server 17 in `southeastasia`.

**Rules used everywhere in this part**

| Rule | Meaning |
|---|---|
| Money | Integer minor units of an ISO 4217 currency: columns `<name>_minor bigint` plus one `currency char(3)` per money row, copied from `household.currency`. The exponent comes from `app.currency` (never assume 2). On the wire: `{"amount_minor": 85667, "currency": "SGD"}`. Platform costs (LLM) are `cost_usd numeric`. |
| Time | Instants are `timestamptz` in UTC. Local calendar facts (`work_date`, `plan_date`, `for_date`, `expires_on`, `local_date`) are `date` in `household.timezone`. Wall-clock values (`visit_start`, `brief_time`) are `time`. Local → UTC conversion happens in Python with `zoneinfo` (nonexistent time → move forward, ambiguous → first occurrence). |
| IDs | UUIDv7 from Python (`uuid.uuid7()` on 3.14, or the `uuid6` package on 3.13); `app.uuidv7()` is the SQL default. Reference rows and seed rows use deterministic `uuid5` IDs (§7). |
| Tenancy | Every tenant row has `household_id`; row-level security (RLS) on every tenant table; the app binds the household per request (§2.1). |
| Language | English only. Hooks only: `household.locale`, `user_account.ui_locale`, `staff_member.preferred_language`, `house_note.source_locale`, `staff_briefing.locale` — all default `'en'`; the service accepts only `'en'` for now. |
| Enumerations | `text` + named `CHECK` (no PostgreSQL `ENUM`), mirrored by Python `StrEnum` and the OpenAPI schema. |
| LLM never computes | No column holds an LLM-made number. Pay, quantities, dates and money come from code; the LLM may explain them. |

## 1. Domain model

The demo keeps only what the three flows need. Names follow 04 and canon P2; every deviation is listed at the end of this section.

```mermaid
erDiagram
  currency ||--o{ household : "money in"
  country_pack ||--o{ household : "rules from"
  country_pack ||--|| labour_guidance : has
  household ||--|| household_state : version
  household ||--o{ membership : has
  user_account ||--o{ membership : holds
  household ||--o{ member_profile : "family members"
  household ||--o{ staff_member : employs
  household ||--o{ inventory_item : stocks
  ingredient ||--o{ inventory_item : "is a"
  recipe ||--o{ recipe_ingredient : uses
  ingredient ||--o{ recipe_ingredient : "used in"
  household ||--o{ meal_plan : plans
  meal_plan ||--o{ meal_plan_entry : contains
  recipe ||--o{ meal_plan_entry : cooks
  staff_member ||--o{ meal_plan_entry : "cooks (assignee)"
  meal_plan ||--o{ grocery_list : "gaps go to"
  grocery_list ||--o{ grocery_item : contains
  household ||--o{ proposal : "approval cards"
  staff_member ||--o{ routine : "daily duties"
  routine ||--o{ task : materializes
  meal_plan_entry ||--o| task : "cooking task"
  staff_member ||--o{ task : "assigned"
  household ||--o{ house_note : writes
  staff_member ||--o{ staff_access_link : "Sathi Link"
  staff_member ||--o{ staff_briefing : "Day Sheet"
  staff_member ||--o{ attendance_record : "days"
  staff_member ||--o{ pay_agreement : "pay rule versions"
  staff_member ||--o{ staff_ledger_entry : "advances, extras, payments"
  staff_member ||--o{ pay_period : "pay runs"
  pay_period ||--o| payslip : issues
  household ||--o{ nudge : "brief and inbox"
  household ||--o{ conversation : chats
  staff_member ||--o{ conversation : "Ask Sathi"
  conversation ||--o{ message : contains
  conversation ||--o{ agent_run : turns
  agent_run ||--o{ llm_call : "LLM usage"
  household ||--o{ audit_event : "who did what"
```

| Entity (table) | Purpose | Key columns | Flow |
|---|---|---|---|
| `currency` | ISO 4217 codes in use and their exponent | `code`, `exponent` | all |
| `country_pack` | Pack metadata; the demo uses only `XX` (generic) | `pack_code`, `version`, `price_provider`, `default_worker_language` | all |
| `labour_guidance` | Labour defaults of a pack (XX: ILO C189 principles) | `min_work_age`, `deduction_cap_pct_default`, `net_round_up_increment_minor` | c |
| `unit` | Metric and count units | `code`, `dimension`, `base_unit`, `to_base_factor` | a |
| `ingredient` | Global English ingredient catalogue with allergen groups | `code`, `name`, `allergen_groups[]`, `store_section`, `default_shelf_life_days` | a, b |
| `recipe`, `recipe_ingredient` | 20–30 English recipes with numbered steps | `code`, `title`, `meal_slots[]`, `servings_base`, `steps`, `allergen_groups[]` (computed by the loader) | a, b |
| `user_account` | A person who signs in (owner, adult, judge, admin) | `email`, `display_name`, `ui_locale='en'`, `is_platform_admin` | all |
| `auth_session` | Server-side session (mechanism owned by 01 §5) | `token_hash`, `expires_at` | all |
| `household` | Tenant root and settings | `pack_code='XX'`, `country_code` (nullable), `currency`, `city`, `timezone`, `locale='en'`, `brief_time`, `is_demo` | all |
| `household_state` | Version counter for stale-proposal detection (ADR-007) | `version` | a, c |
| `membership` | Account ↔ household with a role | `role` (`owner`, `adult`), `status` | all |
| `member_profile` | Family member (adult or child), allergies and diet | `display_name`, `age_band`, `is_child`, `allergen_groups[]`, `diet_flags[]` | a, b |
| `staff_member` | The household's worker | `nickname`, `role`, `age_band`, `preferred_language='en'`, `visit_start/end`, `visit_days[]`, `sathi_enabled`, `ask_sathi_enabled` | b, c |
| `inventory_item` | Kitchen stock with quantity, unit and expiry | `ingredient_id`, `display_name`, `location`, `qty_value`, `unit_code`, `state`, `expires_on`, `expiry_source` | a, c |
| `meal_plan`, `meal_plan_entry` | A day or week plan; one row per dish per slot | `start_date`, `end_date`, `status`; entry: `plan_date`, `slot`, `recipe_id`, `servings`, `uses_inventory_item_ids[]`, `assignee_staff_member_id` | a, b |
| `grocery_list`, `grocery_item` | Shopping list drafted from plan gaps | list: `status` (`draft` → `active` → `done`), `meal_plan_id`; item: `qty_value`, `unit_code`, `reason`, `store_section`, `est_price_minor`, `currency` | a |
| `proposal` | Approval card (grocery list, meal plan, pay run) | `kind`, `risk_tier`, `payload`, `payload_sha256`, `summary_params`, `status`, `expires_at`, `base_state_version` | a, c |
| `routine`, `task` | Worker's recurring duties and the dated tasks made from them (plus cooking tasks) | routine: `weekdays[]`, `start_time`; task: `due_on`, `start_time`, `assignee_staff_member_id`, `staff_status` | b |
| `house_note` | Employer-written notes; only `staff_visible` ones reach the worker | `title`, `body`, `staff_visible`, `safety_checked_at` | b |
| `staff_access_link` | Sathi Link: a hashed token that opens the worker's view without an account | `token_hash`, `scopes[]`, `expires_at`, `revoked_at`, `notice_ack_at` | b |
| `staff_briefing` | Day Sheet snapshot (deterministic, no LLM) | `for_date`, `version`, `content` (schema 1), `rendered_text`, `locale='en'` | b |
| `attendance_record` | One current row per worker per day; corrections keep the old row | `work_date`, `presence`, `supersedes_id`, `superseded_at`, `note` | c |
| `pay_agreement` | The employer's pay rule, versioned and effective-dated | `rule_type='monthly_fixed'`, `base_amount_minor`, `weekly_off_days[]`, `deduction_basis`, `unapproved_absence_deduction`, `deduction_cap_pct`, `net_round_up_increment_minor` | c |
| `staff_ledger_entry` | Advances, instalments, agreed deductions, bonuses, extra work, payments (recorded only) | `kind`, `amount_minor`, `currency`, `entry_date`, `recovery_per_period_minor` | c |
| `pay_period` | A pay run: one month's calculation for one worker | `period_start`, `period_end`, `status` (`draft` → `awaiting_approval` → `approved` → `paid`), `settlement`, `gross_minor`, `deductions_minor`, `net_minor`, `inputs_sha256` | c |
| `payslip` | The statement issued when a pay run is approved | `serial`, `content`, `rendered_text`, `locale='en'` | c |
| `nudge` | In-app notification; the morning brief is a `nudge` of type `morning_brief` | `type`, `local_date`, `dedupe_key`, `status`, `params` (code-built brief), `llm_line` (the one AI tip) | c |
| `conversation`, `message` | Chat threads (household chat and Ask Sathi; each side sees only its own) | `agent`, `staff_member_id`, `route`, `local_date`; message: `seq`, `role`, `kind`, `content`, `cards` | a, b |
| `agent_run` | One agent turn or job run, for tracing and evals | `agent`, `trigger`, `status`, `rounds`, `tool_calls`, `trace_id` | all |
| `llm_call` | One LLM request: route, deployment, tokens, cost, latency | `route`, `provider`, `deployment`, `model`, `input_tokens`, `cached_input_tokens`, `output_tokens`, `reasoning_tokens`, `cost_usd`, `latency_ms`, `safety_outcome` | all |
| `local_job_run` | "Already ran today" marks for local-time jobs | `job`, `local_date`, `subject_key` | jobs |
| `audit_event` | Append-only record of consequential actions | `actor_type`, `action`, `entity_type`, `entity_id`, `details` | all |

**Deviations from 04 / canon P2 for the demo** (the full architecture documents adopt or reject them before the semi-final):

| Area | Canon | Demo build | Why |
|---|---|---|---|
| Country | `household.country_code NOT NULL` → `country.pack_code` | `household.pack_code` (default `'XX'`) + nullable `country_code` | The demo household is global (decision 5); no `country`, `city`, `emergency_number`, `locale_pack` tables yet |
| Sensitive fields | `*_enc` envelope encryption (allergies, names, messages) | Plain columns; demo data is synthetic; Azure storage encryption at rest only | One developer, four weeks; return in R1.0 |
| Leave | Separate `leave_record` | Leave is a `presence` value of `attendance_record` (`paid_leave`, `unpaid_leave`) | One screen, one row per day |
| Inventory | `storage_location` table, `est_expiry timestamptz`, `inventory_event` ledger | `location` text, `expires_on date`, changes recorded in `audit_event` | Fewer tables |
| Tasks | RRULE series + 14-day materialization | `routine.weekdays[]` + `start_time`; tasks materialized per day by `sathi.day_prepare` | No RRULE parser needed |
| Plan Ledger | `resource_claim` | Not built; `household_state.version` kept for stale checks | Cut line |
| Outbox | `domain_event` + `events.dispatch` | Side effects run in the same transaction; no outbox | Single process, few events |
| Agent runs | No table (reconstructed from messages) | `agent_run` table | Easy tracing and eval replay |
| LLM metering | `llm_call` partitioned, old-provider columns | Plain table, provider-neutral columns | Decision 1 |
| Pay approval | T3 proposal with app-PIN step-up | T3 proposal, approve with a confirm dialog (PIN deferred to R1.1) | Cut line |
| Model policy | `model_policy` table | Route → deployment mapping in configuration (owned by 03 §1 and 01 §4) | One environment |

## 2. PostgreSQL 17 DDL

The blocks below run top to bottom as the first Alembic migration (`0001_demo_schema`), as the migration role (owner of every object). They were executed in PostgreSQL 17 (see the validator note at the end of this section). Extensions on Azure must first be allow-listed in the server parameter `azure.extensions` (`PGCRYPTO,PG_TRGM,CITEXT,BTREE_GIST`; Assumes: 01 §8 sets it in the IaC).

### 2.1 Tenancy model (read this first)

- Two database roles matter: the **migration role** owns all objects; **`hc_app`** (NOLOGIN group role, no `BYPASSRLS`) holds the grants. The API and worker managed identities log in and are members of `hc_app` (Assumes: 01 §5 maps the Entra identities to PostgreSQL roles).
- Per transaction the app binds four settings with `set_config(name, value, true)` in a SQLAlchemy `after_begin` hook. They vanish at commit, so a pooled connection never leaks a household.

```text
SELECT set_config('app.household_id',   $1, true),   -- uuid text, or '' when unbound
       set_config('app.member_role',    $2, true),   -- owner | adult | helper_link | job
       set_config('app.staff_member_id', $3, true),  -- set only for helper_link (Sathi Link)
       set_config('app.user_id',        $4, true);   -- account id; '' for helper_link and job
```

| Who | `app.household_id` | `app.member_role` | `app.staff_member_id` | `app.user_id` |
|---|---|---|---|---|
| Signed-in owner or adult on `/v1/households/{hid}/…` | `{hid}` after the membership check | membership role | — | account id |
| Sathi Link request `/v1/sathi/{token}/…` | from `app.resolve_sathi_link()` | `helper_link` | from the link | — |
| Job (per household) or demo reset | the household being processed | `job` | — | — |
| `/v1/me`, `/v1/households` (list) | — | — | — | account id |

- Policy **tenant_isolation** (permissive): `household_id = app.current_household_id()`. An unbound session sees nothing.
- Policy **worker_scope** (restrictive, AND-ed): worker sessions (`helper_link`) are denied, except on the tables listed in §2.8 with a narrow predicate. No tool or endpoint takes `household_id` or `staff_member_id` from the client or the model.

### 2.2 Bootstrap: extensions, role, helpers

```sql
CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS citext;
CREATE EXTENSION IF NOT EXISTS btree_gist;

DO $$
BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'hc_app') THEN
    CREATE ROLE hc_app NOLOGIN NOBYPASSRLS;
  END IF;
END $$;

CREATE SCHEMA IF NOT EXISTS app;
GRANT USAGE ON SCHEMA app TO hc_app;

-- UUIDv7 default for seeds and ad-hoc inserts (the app normally sends its own UUIDv7).
CREATE FUNCTION app.uuidv7() RETURNS uuid
LANGUAGE sql VOLATILE PARALLEL SAFE AS $$
  SELECT encode(
           set_bit(set_bit(
             overlay(uuid_send(gen_random_uuid())
                     PLACING substring(int8send(floor(extract(epoch FROM clock_timestamp()) * 1000)::bigint) FROM 3)
                     FROM 1 FOR 6),
           52, 1), 53, 1),
         'hex')::uuid
$$;

CREATE FUNCTION app.touch_updated_at() RETURNS trigger
LANGUAGE plpgsql AS $$ BEGIN NEW.updated_at := now(); RETURN NEW; END $$;

CREATE FUNCTION app.current_household_id() RETURNS uuid
LANGUAGE sql STABLE PARALLEL SAFE AS
$$ SELECT NULLIF(current_setting('app.household_id', true), '')::uuid $$;

CREATE FUNCTION app.current_member_role() RETURNS text
LANGUAGE sql STABLE PARALLEL SAFE AS
$$ SELECT NULLIF(current_setting('app.member_role', true), '') $$;

CREATE FUNCTION app.current_staff_member_id() RETURNS uuid
LANGUAGE sql STABLE PARALLEL SAFE AS
$$ SELECT NULLIF(current_setting('app.staff_member_id', true), '')::uuid $$;

CREATE FUNCTION app.current_user_id() RETURNS uuid
LANGUAGE sql STABLE PARALLEL SAFE AS
$$ SELECT NULLIF(current_setting('app.user_id', true), '')::uuid $$;

CREATE FUNCTION app.is_worker_session() RETURNS boolean
LANGUAGE sql STABLE PARALLEL SAFE AS
$$ SELECT coalesce(app.current_member_role() = 'helper_link', false) $$;

-- Adds RLS + the two standard policies to a tenant table.
-- p_worker_using / p_worker_check: what a worker (helper_link) session may see / write; 'false' = nothing.
CREATE FUNCTION app.enable_tenant_rls(p_table text, p_worker_using text DEFAULT 'false', p_worker_check text DEFAULT NULL)
RETURNS void LANGUAGE plpgsql AS $$
BEGIN
  EXECUTE format('ALTER TABLE app.%I ENABLE ROW LEVEL SECURITY', p_table);
  EXECUTE format('ALTER TABLE app.%I FORCE ROW LEVEL SECURITY', p_table);
  EXECUTE format('CREATE POLICY tenant_isolation ON app.%I AS PERMISSIVE FOR ALL TO hc_app '
                 || 'USING (household_id = (SELECT app.current_household_id())) '
                 || 'WITH CHECK (household_id = (SELECT app.current_household_id()))', p_table);
  EXECUTE format('CREATE POLICY worker_scope ON app.%I AS RESTRICTIVE FOR ALL TO hc_app '
                 || 'USING (NOT (SELECT app.is_worker_session()) OR (%s)) '
                 || 'WITH CHECK (NOT (SELECT app.is_worker_session()) OR (%s))',
                 p_table, p_worker_using, coalesce(p_worker_check, p_worker_using));
END $$;
REVOKE ALL ON FUNCTION app.enable_tenant_rls(text, text, text) FROM PUBLIC;

-- Closed list of allergen groups (EU 14 + common extras); used by ingredients, recipes and people.
CREATE DOMAIN app.allergen_list AS text[]
  CHECK (VALUE <@ ARRAY['peanut','tree_nut','milk','egg','fish','crustacean','mollusc','wheat_gluten',
                        'soy','sesame','mustard','celery','lupin','sulphites']::text[]);
```

### 2.3 Reference data (global, no RLS, read-only for `hc_app`)

```sql
CREATE TABLE app.currency (                           -- ISO 4217 subset; loaded from reference data
  code         char(3) PRIMARY KEY CONSTRAINT ck_currency_code CHECK (code ~ '^[A-Z]{3}$'),
  exponent     smallint NOT NULL CONSTRAINT ck_currency_exponent CHECK (exponent BETWEEN 0 AND 4),   -- USD 2, JPY 0, KWD 3
  ref_version  text NOT NULL
);

CREATE TABLE app.country_pack (                       -- demo: only 'XX' (generic)
  pack_code                char(2) PRIMARY KEY CONSTRAINT ck_country_pack_code CHECK (pack_code ~ '^[A-Z]{2}$'),
  version                  text NOT NULL CONSTRAINT ck_country_pack_version CHECK (version ~ '^[0-9]{4}\.[0-9]{2}\.[0-9]+$'),
  level                    text NOT NULL CONSTRAINT ck_country_pack_level CHECK (level IN ('full','generic')),
  default_worker_language  text NOT NULL DEFAULT 'en',
  price_provider           text NOT NULL DEFAULT 'household_history',   -- XX: no public price feed
  unit_packs               text[] NOT NULL DEFAULT ARRAY['core','metric'],
  features                 text[] NOT NULL DEFAULT '{}',
  thresholds               jsonb NOT NULL DEFAULT '{}'::jsonb,
  loaded_at                timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.labour_guidance (                    -- XX = ILO C189 principles, generic defaults
  pack_code                     char(2) PRIMARY KEY REFERENCES app.country_pack(pack_code),
  version                       text NOT NULL,
  principles_source             text NOT NULL CONSTRAINT ck_labour_source CHECK (principles_source IN ('bd_dwpwp_2015','ilo_c189')),
  min_work_age                  smallint NOT NULL CONSTRAINT ck_labour_min_age CHECK (min_work_age BETWEEN 12 AND 18),   -- XX 15
  pay_by_day_default            smallint CONSTRAINT ck_labour_pay_by CHECK (pay_by_day_default BETWEEN 1 AND 28),     -- XX NULL: employer sets
  notice_terms_default          text NOT NULL DEFAULT 'as_agreed',
  deduction_cap_pct_default     smallint NOT NULL DEFAULT 25 CONSTRAINT ck_labour_cap CHECK (deduction_cap_pct_default BETWEEN 0 AND 100),
  net_round_up_increment_minor  integer NOT NULL DEFAULT 1 CONSTRAINT ck_labour_round CHECK (net_round_up_increment_minor > 0),  -- XX 1 = no rounding
  weekly_rest_days_min          smallint,
  rights_help_card_key          text NOT NULL,        -- 'rights_help.ilo_c189' (English text in the i18n catalogue)
  loaded_at                     timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.unit (
  code            text PRIMARY KEY CONSTRAINT ck_unit_code CHECK (code ~ '^[a-z0-9_]+$'),   -- g, kg, ml, l, piece, pack, dozen, bunch, can, bottle, tbsp, tsp, cup
  name            text NOT NULL,
  dimension       text NOT NULL CONSTRAINT ck_unit_dimension CHECK (dimension IN ('mass','volume','count','package')),
  base_unit       text CONSTRAINT ck_unit_base CHECK (base_unit IN ('g','ml','piece')),
  to_base_factor  numeric(12,4),                       -- NULL when it depends on the ingredient (pack, bunch)
  ref_version     text NOT NULL
);

CREATE TABLE app.ingredient (
  id                       uuid PRIMARY KEY,           -- uuid5(HOMECHEF_NS, 'ingredient:' || code)
  code                     text NOT NULL UNIQUE CONSTRAINT ck_ingredient_code CHECK (code ~ '^[a-z0-9_]+$'),
  name                     text NOT NULL CHECK (char_length(name) <= 60),   -- English
  category                 text NOT NULL,              -- vegetable, fruit, dairy, egg, meat, poultry, fish, grain, legume, spice, oil, condiment, bakery
  store_section            text NOT NULL CONSTRAINT ck_ingredient_store_section
                             CHECK (store_section IN ('produce','fish_meat','dairy_eggs','bakery','frozen','dry_goods','supermarket','pharmacy')),
  base_unit                text NOT NULL CONSTRAINT ck_ingredient_base_unit CHECK (base_unit IN ('g','ml','piece')),
  default_unit_code        text NOT NULL REFERENCES app.unit(code),
  piece_weight_g           numeric(8,2),
  allergen_groups          app.allergen_list NOT NULL DEFAULT '{}',
  diet_tags                text[] NOT NULL DEFAULT '{}',   -- meat, pork, beef, animal (for vegetarian / no_pork checks)
  default_shelf_life_days  smallint CHECK (default_shelf_life_days > 0),   -- suggestion when the user gives no date (expiry_source = 'rule')
  active                   boolean NOT NULL DEFAULT true,
  ref_version              text NOT NULL
);
CREATE INDEX ix_ingredient_name_trgm ON app.ingredient USING gin (name gin_trgm_ops);

CREATE TABLE app.recipe (
  id               uuid PRIMARY KEY,                   -- uuid5(HOMECHEF_NS, 'recipe:' || code)
  code             text NOT NULL UNIQUE CONSTRAINT ck_recipe_code CHECK (code ~ '^[a-z0-9_]+$'),
  locale           text NOT NULL DEFAULT 'en',          -- hook; only 'en' rows exist
  title            text NOT NULL CHECK (char_length(title) <= 80),
  description      text CHECK (char_length(description) <= 280),
  cuisine          text NOT NULL,                      -- international, mediterranean, south_asian, east_asian, latin, middle_eastern
  meal_slots       text[] NOT NULL CONSTRAINT ck_recipe_slots CHECK (meal_slots <@ ARRAY['breakfast','lunch','snack','dinner']),
  servings_base    smallint NOT NULL CHECK (servings_base BETWEEN 1 AND 30),
  prep_min         smallint NOT NULL CHECK (prep_min >= 0),
  cook_min         smallint NOT NULL CHECK (cook_min >= 0),
  difficulty       text NOT NULL DEFAULT 'easy' CHECK (difficulty IN ('easy','medium','hard')),
  diet_flags       text[] NOT NULL DEFAULT '{}',       -- vegetarian, vegan, no_pork, no_beef
  allergen_groups  app.allergen_list NOT NULL DEFAULT '{}',   -- union of its ingredients' groups; computed by the loader
  steps            jsonb NOT NULL CONSTRAINT ck_recipe_steps
                     CHECK (jsonb_typeof(steps) = 'array' AND jsonb_array_length(steps) BETWEEN 1 AND 20),   -- [{"n":1,"text":"…","minutes":5}]
  safety_notes     jsonb NOT NULL DEFAULT '[]'::jsonb,  -- food-safety lines for cooking cards, e.g. "Cook chicken until no pink remains."
  status           text NOT NULL DEFAULT 'published' CHECK (status IN ('draft','published','retired')),
  source_ref       text NOT NULL,
  licence          text NOT NULL,                      -- 'original-work-md-mahmudul-hasan' for the demo set
  ref_version      text NOT NULL
);
CREATE INDEX ix_recipe_title_trgm ON app.recipe USING gin (title gin_trgm_ops);

CREATE TABLE app.recipe_ingredient (
  recipe_id      uuid NOT NULL REFERENCES app.recipe(id) ON DELETE CASCADE,
  position       smallint NOT NULL,
  ingredient_id  uuid NOT NULL REFERENCES app.ingredient(id),
  qty_value      numeric(12,3),                        -- for servings_base
  unit_code      text REFERENCES app.unit(code),
  scaling        text NOT NULL DEFAULT 'linear' CHECK (scaling IN ('linear','fixed','to_taste')),
  optional       boolean NOT NULL DEFAULT false,
  prep_note      text CHECK (char_length(prep_note) <= 80),   -- "finely chopped"
  PRIMARY KEY (recipe_id, position),
  CONSTRAINT ck_recipe_ingredient_qty CHECK ((qty_value IS NULL) = (unit_code IS NULL)
                                             AND (scaling = 'to_taste' OR qty_value IS NOT NULL))
);
CREATE INDEX ix_recipe_ingredient_ingredient ON app.recipe_ingredient (ingredient_id);
```

### 2.4 Identity (account-scoped, no RLS; only the identity module touches it)

Assumes: 01 §5 signs people in with an opaque session cookie whose SHA-256 is stored in `auth_session`, and creates judge accounts (`is_judge`). If 01 picks a token-only scheme, drop `auth_session`.

```sql
CREATE TABLE app.user_account (
  id                 uuid PRIMARY KEY DEFAULT app.uuidv7(),
  email              citext NOT NULL,
  display_name       text CHECK (char_length(display_name) <= 60),
  ui_locale          text NOT NULL DEFAULT 'en' CONSTRAINT ck_user_account_ui_locale CHECK (ui_locale ~ '^[a-z]{2,3}(-[A-Z]{2})?$'),
  is_platform_admin  boolean NOT NULL DEFAULT false,   -- may call /v1/admin/*
  is_judge           boolean NOT NULL DEFAULT false,   -- competition judge account (01 §5)
  adult_attested_at  timestamptz NOT NULL,             -- 18+ attestation at sign-up
  status             text NOT NULL DEFAULT 'active' CHECK (status IN ('active','locked')),
  last_login_at      timestamptz,
  created_at         timestamptz NOT NULL DEFAULT now(),
  updated_at         timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_user_account_email UNIQUE (email)
);

CREATE TABLE app.auth_session (
  id               uuid PRIMARY KEY DEFAULT app.uuidv7(),
  user_account_id  uuid NOT NULL REFERENCES app.user_account(id) ON DELETE CASCADE,
  token_hash       bytea NOT NULL UNIQUE,              -- SHA-256 of the session cookie value
  expires_at       timestamptz NOT NULL,
  revoked_at       timestamptz,
  last_seen_at     timestamptz,
  created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_auth_session_user ON app.auth_session (user_account_id) WHERE revoked_at IS NULL;
```

### 2.5 Household, members and roles

```sql
CREATE TABLE app.household (
  id                uuid PRIMARY KEY DEFAULT app.uuidv7(),
  name_display      text NOT NULL CHECK (char_length(name_display) BETWEEN 1 AND 60),
  pack_code         char(2) NOT NULL DEFAULT 'XX' REFERENCES app.country_pack(pack_code),
  country_code      char(2) CONSTRAINT ck_household_country CHECK (country_code ~ '^[A-Z]{2}$'),   -- optional ISO 3166-1; NULL = global
  currency          char(3) NOT NULL REFERENCES app.currency(code),   -- immutable once a money row exists (service + test)
  city              text NOT NULL CHECK (char_length(city) BETWEEN 1 AND 80),   -- display only; never GPS
  timezone          text NOT NULL CONSTRAINT ck_household_timezone
                      CHECK (timezone ~ '^[A-Za-z_]+(/[A-Za-z0-9_+-]+){0,2}$'),   -- IANA; validated in code with zoneinfo
  locale            text NOT NULL DEFAULT 'en' CONSTRAINT ck_household_locale CHECK (locale ~ '^[a-z]{2,3}(-[A-Z]{2})?$'),
  unit_system       text NOT NULL DEFAULT 'metric' CHECK (unit_system IN ('metric','imperial')),
  week_start        text NOT NULL DEFAULT 'mon' CHECK (week_start IN ('sat','sun','mon')),
  meal_slots        text[] NOT NULL DEFAULT ARRAY['breakfast','lunch','dinner']
                      CONSTRAINT ck_household_meal_slots CHECK (meal_slots <@ ARRAY['breakfast','lunch','snack','dinner']),
  default_servings  smallint NOT NULL DEFAULT 4 CHECK (default_servings BETWEEN 1 AND 30),
  brief_time        time NOT NULL DEFAULT '07:00',      -- household-local wall time
  is_demo           boolean NOT NULL DEFAULT false,
  demo_key          text UNIQUE CONSTRAINT ck_household_demo_key CHECK (demo_key ~ '^[a-z0-9-]{3,40}$'),   -- 'demo-main', 'judge-07'
  last_active_at    timestamptz,
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_household_demo CHECK (demo_key IS NULL OR is_demo)
);
CREATE INDEX ix_household_timezone ON app.household (timezone);

CREATE TABLE app.household_state (
  household_id  uuid PRIMARY KEY REFERENCES app.household(id) ON DELETE CASCADE,
  version       bigint NOT NULL DEFAULT 0,             -- bumped by every plan-affecting write (inventory, plans, attendance)
  updated_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE app.membership (
  id               uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id     uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  user_account_id  uuid NOT NULL REFERENCES app.user_account(id) ON DELETE CASCADE,
  role             text NOT NULL CONSTRAINT ck_membership_role CHECK (role IN ('owner','adult')),
  status           text NOT NULL DEFAULT 'active' CHECK (status IN ('active','removed')),
  joined_at        timestamptz NOT NULL DEFAULT now(),
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_membership_household_user UNIQUE (household_id, user_account_id)
);
CREATE INDEX ix_membership_user ON app.membership (user_account_id) WHERE status = 'active';
CREATE UNIQUE INDEX ux_membership_one_owner ON app.membership (household_id) WHERE role = 'owner' AND status = 'active';

CREATE TABLE app.member_profile (                     -- family members, adults and children
  id               uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id     uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  user_account_id  uuid REFERENCES app.user_account(id) ON DELETE SET NULL,   -- adults with a login; NULL for children
  display_name     text NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 40),
  age_band         text NOT NULL CHECK (age_band IN ('0-1','2-4','5-9','10-13','14-17','18-59','60+')),
  is_child         boolean NOT NULL GENERATED ALWAYS AS (age_band IN ('0-1','2-4','5-9','10-13','14-17')) STORED,
  allergen_groups  app.allergen_list NOT NULL DEFAULT '{}',   -- hard constraint for plans and cooking cards
  allergy_severity text CHECK (allergy_severity IN ('mild','severe')),
  diet_flags       text[] NOT NULL DEFAULT '{}' CONSTRAINT ck_member_profile_diet
                     CHECK (diet_flags <@ ARRAY['vegetarian','vegan','no_pork','no_beef','halal','low_salt']),
  avoid_ingredient_ids uuid[] NOT NULL DEFAULT '{}',   -- dislikes (soft)
  servings_factor  numeric(3,2) NOT NULL DEFAULT 1.00 CHECK (servings_factor BETWEEN 0.25 AND 3.00),
  position         smallint NOT NULL DEFAULT 0,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_member_profile_hid_id UNIQUE (household_id, id),
  CONSTRAINT ck_member_profile_severity CHECK ((cardinality(allergen_groups) = 0) = (allergy_severity IS NULL))
);

-- household: an account sees the households it belongs to; only demo households can be deleted (demo reset).
ALTER TABLE app.household ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.household FORCE ROW LEVEL SECURITY;
CREATE POLICY household_visibility ON app.household AS PERMISSIVE FOR SELECT TO hc_app
  USING (id = (SELECT app.current_household_id())
         OR id IN (SELECT m.household_id FROM app.membership m
                   WHERE m.user_account_id = (SELECT app.current_user_id()) AND m.status = 'active'));
CREATE POLICY household_insert ON app.household AS PERMISSIVE FOR INSERT TO hc_app
  WITH CHECK (id = (SELECT app.current_household_id()));
CREATE POLICY household_update ON app.household AS PERMISSIVE FOR UPDATE TO hc_app
  USING (id = (SELECT app.current_household_id())) WITH CHECK (id = (SELECT app.current_household_id()));
CREATE POLICY household_demo_delete ON app.household AS PERMISSIVE FOR DELETE TO hc_app
  USING (id = (SELECT app.current_household_id()) AND is_demo);
CREATE POLICY worker_scope ON app.household AS RESTRICTIVE FOR ALL TO hc_app
  USING (NOT (SELECT app.is_worker_session()) OR id = (SELECT app.current_household_id()))
  WITH CHECK (NOT (SELECT app.is_worker_session()));

-- membership: visible to the bound household and to the account itself (for /v1/households).
ALTER TABLE app.membership ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.membership FORCE ROW LEVEL SECURITY;
CREATE POLICY membership_visibility ON app.membership AS PERMISSIVE FOR SELECT TO hc_app
  USING (household_id = (SELECT app.current_household_id())
         OR user_account_id = (SELECT app.current_user_id()));
CREATE POLICY membership_write ON app.membership AS PERMISSIVE FOR ALL TO hc_app
  USING (household_id = (SELECT app.current_household_id()))
  WITH CHECK (household_id = (SELECT app.current_household_id()));
CREATE POLICY worker_scope ON app.membership AS RESTRICTIVE FOR ALL TO hc_app
  USING (NOT (SELECT app.is_worker_session())) WITH CHECK (NOT (SELECT app.is_worker_session()));

SELECT app.enable_tenant_rls('household_state', 'true');   -- a worker task update bumps the version
SELECT app.enable_tenant_rls('member_profile');
```

### 2.6 Staff member

```sql
CREATE TABLE app.staff_member (
  id                     uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id           uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  nickname               text NOT NULL CHECK (char_length(nickname) BETWEEN 1 AND 40),
  role                   text NOT NULL CHECK (role IN ('cook','cleaner','part_time','live_in','nanny','driver','other')),
  age_band               text NOT NULL CONSTRAINT ck_staff_member_age_band CHECK (age_band IN ('minor','18-59','60+')),   -- below labour_guidance.min_work_age: no record
  guardian_attested_at   timestamptz,
  preferred_language     text NOT NULL DEFAULT 'en' CONSTRAINT ck_staff_member_language
                           CHECK (preferred_language ~ '^[a-z]{2,3}(-[A-Z]{2})?$'),   -- hook; service accepts only 'en'
  visit_start            time,                          -- household-local wall time
  visit_end              time,
  visit_days             smallint[] NOT NULL DEFAULT '{1,2,3,4,5,6}',   -- ISO weekdays, Mon = 1 … Sun = 7
  employment_started_on  date,
  employment_ended_on    date,
  sathi_enabled          boolean NOT NULL DEFAULT false,   -- Sathi Link allowed
  ask_sathi_enabled      boolean NOT NULL DEFAULT false,   -- Ask Sathi allowed (adults only)
  archived_at            timestamptz,
  created_at             timestamptz NOT NULL DEFAULT now(),
  updated_at             timestamptz NOT NULL DEFAULT now(),
  created_by             uuid,
  CONSTRAINT uq_staff_member_hid_id UNIQUE (household_id, id),
  CONSTRAINT ck_staff_visit_window CHECK ((visit_start IS NULL) = (visit_end IS NULL)),
  CONSTRAINT ck_staff_weekdays CHECK (visit_days <@ '{1,2,3,4,5,6,7}'::smallint[]),
  CONSTRAINT ck_staff_employment CHECK (employment_ended_on IS NULL OR employment_started_on IS NULL OR employment_ended_on >= employment_started_on),
  CONSTRAINT ck_staff_minor_guardian CHECK (age_band <> 'minor' OR guardian_attested_at IS NOT NULL),
  CONSTRAINT ck_staff_ask_sathi CHECK (NOT ask_sathi_enabled OR (sathi_enabled AND age_band <> 'minor'))
);
CREATE INDEX ix_staff_member_active ON app.staff_member (household_id) WHERE archived_at IS NULL;

SELECT app.enable_tenant_rls('staff_member', 'id = (SELECT app.current_staff_member_id())', 'false');
```

### 2.7 Kitchen, meals, grocery and approvals (flow a)

```sql
CREATE TABLE app.inventory_item (
  id                uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id      uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  ingredient_id     uuid REFERENCES app.ingredient(id),   -- NULL only when unresolved
  display_name      text NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 80),
  location          text NOT NULL DEFAULT 'fridge' CHECK (location IN ('fridge','freezer','pantry','counter')),
  qty_value         numeric(12,3) CHECK (qty_value >= 0),
  unit_code         text REFERENCES app.unit(code),
  qty_base          numeric(14,3),                       -- same amount in the ingredient's base unit (engines.units)
  qty_level         text CHECK (qty_level IN ('full','half','low','unknown')),
  state             text NOT NULL DEFAULT 'fresh' CHECK (state IN ('fresh','opened','frozen','consumed','discarded')),
  acquired_on       date,                                -- household-local date
  opened_on         date,
  expires_on        date,                                -- household-local "use by / best before" date
  expiry_source     text NOT NULL DEFAULT 'unknown' CHECK (expiry_source IN ('user','label','rule','unknown')),
  source            text NOT NULL DEFAULT 'manual' CHECK (source IN ('manual','agent','grocery','seed')),
  client_op_id      text,
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  created_by        uuid,
  updated_by        uuid,
  CONSTRAINT uq_inventory_item_hid_id UNIQUE (household_id, id),
  CONSTRAINT uq_inventory_item_op UNIQUE (household_id, client_op_id),
  CONSTRAINT ck_inventory_qty CHECK ((qty_value IS NOT NULL AND unit_code IS NOT NULL) OR qty_level IS NOT NULL),
  CONSTRAINT ck_inventory_expiry_source CHECK ((expires_on IS NULL) = (expiry_source = 'unknown'))
);
CREATE INDEX ix_inventory_item_expiry ON app.inventory_item (household_id, expires_on)
  WHERE state NOT IN ('consumed','discarded') AND expires_on IS NOT NULL;
CREATE INDEX ix_inventory_item_ingredient ON app.inventory_item (household_id, ingredient_id)
  WHERE state NOT IN ('consumed','discarded');
CREATE INDEX ix_inventory_item_name_trgm ON app.inventory_item USING gin (display_name gin_trgm_ops);

CREATE TABLE app.meal_plan (
  id                uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id      uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  kind              text NOT NULL CHECK (kind IN ('day','week')),
  start_date        date NOT NULL,
  end_date          date NOT NULL,
  version           integer NOT NULL DEFAULT 1,
  status            text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','proposed','applied','superseded','cancelled')),
  proposal_id       uuid,
  generated_by      text NOT NULL CHECK (generated_by IN ('meal_planner','user','seed')),
  validator_report  jsonb,                               -- violations from plan_validator (codes + ids)
  conversation_id   uuid,
  created_at        timestamptz NOT NULL DEFAULT now(),
  updated_at        timestamptz NOT NULL DEFAULT now(),
  created_by        uuid,
  CONSTRAINT uq_meal_plan_hid_id UNIQUE (household_id, id),
  CONSTRAINT ck_meal_plan_dates CHECK (end_date >= start_date AND end_date - start_date <= 6)
);
CREATE INDEX ix_meal_plan_applied ON app.meal_plan (household_id, start_date) WHERE status = 'applied';

CREATE TABLE app.meal_plan_entry (
  id                        uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id              uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  meal_plan_id              uuid NOT NULL,
  plan_date                 date NOT NULL,
  slot                      text NOT NULL CHECK (slot IN ('breakfast','lunch','snack','dinner')),
  position                  smallint NOT NULL DEFAULT 0,
  recipe_id                 uuid REFERENCES app.recipe(id),
  dish_name                 text CHECK (char_length(dish_name) <= 80),
  ai_suggested              boolean NOT NULL DEFAULT false,
  servings                  numeric(5,1) NOT NULL CHECK (servings > 0),
  uses_inventory_item_ids   uuid[] NOT NULL DEFAULT '{}',   -- expiring stock this dish uses up (checked by code)
  assignee_staff_member_id  uuid,                          -- worker who cooks it (cooking card on the Day Sheet)
  status                    text NOT NULL DEFAULT 'planned' CHECK (status IN ('planned','cooked','skipped')),
  created_at                timestamptz NOT NULL DEFAULT now(),
  updated_at                timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_meal_plan_entry_hid_id UNIQUE (household_id, id),
  CONSTRAINT ck_meal_plan_entry_dish CHECK (recipe_id IS NOT NULL OR (dish_name IS NOT NULL AND ai_suggested)),
  CONSTRAINT ck_meal_plan_entry_cook CHECK (assignee_staff_member_id IS NULL OR recipe_id IS NOT NULL),   -- worker cooks only allergy-checked recipes
  FOREIGN KEY (household_id, meal_plan_id) REFERENCES app.meal_plan (household_id, id) ON DELETE CASCADE,
  FOREIGN KEY (household_id, assignee_staff_member_id) REFERENCES app.staff_member (household_id, id)
    ON DELETE SET NULL (assignee_staff_member_id)
);
CREATE INDEX ix_meal_plan_entry_date ON app.meal_plan_entry (household_id, plan_date, slot);
CREATE INDEX ix_meal_plan_entry_staff ON app.meal_plan_entry (household_id, assignee_staff_member_id, plan_date)
  WHERE assignee_staff_member_id IS NOT NULL;

CREATE TABLE app.grocery_list (
  id             uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id   uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  name_display   text CHECK (char_length(name_display) <= 60),
  status         text NOT NULL DEFAULT 'draft' CHECK (status IN ('draft','active','shopping','done','discarded')),
  meal_plan_id   uuid,                                  -- plan whose gaps produced it
  proposal_id    uuid,
  for_date       date,
  created_at     timestamptz NOT NULL DEFAULT now(),
  updated_at     timestamptz NOT NULL DEFAULT now(),
  created_by     uuid,
  CONSTRAINT uq_grocery_list_hid_id UNIQUE (household_id, id),
  FOREIGN KEY (household_id, meal_plan_id) REFERENCES app.meal_plan (household_id, id) ON DELETE SET NULL (meal_plan_id)
);
CREATE INDEX ix_grocery_list_open ON app.grocery_list (household_id, created_at DESC) WHERE status IN ('draft','active','shopping');

CREATE TABLE app.grocery_item (
  id               uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id     uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  grocery_list_id  uuid NOT NULL,
  ingredient_id    uuid REFERENCES app.ingredient(id),
  display_name     text NOT NULL CHECK (char_length(display_name) BETWEEN 1 AND 80),
  qty_value        numeric(12,3) CHECK (qty_value > 0),
  unit_code        text REFERENCES app.unit(code),
  qty_base         numeric(14,3),
  reason           text NOT NULL CHECK (reason IN ('plan','runout','manual')),
  reason_refs      uuid[] NOT NULL DEFAULT '{}',        -- meal_plan_entry ids that need it
  store_section    text NOT NULL CONSTRAINT ck_grocery_item_store_section
                     CHECK (store_section IN ('produce','fish_meat','dairy_eggs','bakery','frozen','dry_goods','supermarket','pharmacy')),
  est_price_minor  bigint CHECK (est_price_minor >= 0),   -- NULL when no price history (XX pack)
  price_provider   text,                                -- 'household_history'
  paid_minor       bigint CHECK (paid_minor >= 0),
  currency         char(3) NOT NULL CONSTRAINT ck_grocery_item_currency CHECK (currency ~ '^[A-Z]{3}$'),
  status           text NOT NULL DEFAULT 'needed' CHECK (status IN ('needed','bought','removed')),
  bought_at        timestamptz,
  position         integer NOT NULL DEFAULT 0,
  client_op_id     text,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  created_by       uuid,
  updated_by       uuid,
  CONSTRAINT uq_grocery_item_op UNIQUE (household_id, client_op_id),
  CONSTRAINT ck_grocery_item_qty CHECK ((qty_value IS NULL) = (unit_code IS NULL)),
  FOREIGN KEY (household_id, grocery_list_id) REFERENCES app.grocery_list (household_id, id) ON DELETE CASCADE
);
CREATE INDEX ix_grocery_item_list ON app.grocery_item (grocery_list_id, store_section, position) WHERE status = 'needed';

CREATE TABLE app.proposal (                           -- approval cards
  id                    uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id          uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  kind                  text NOT NULL CONSTRAINT ck_proposal_kind CHECK (kind IN ('meal_plan','grocery_list','salary_settlement')),
  risk_tier             text NOT NULL CHECK (risk_tier IN ('T2','T3')),
  subject_id            uuid NOT NULL,                  -- meal_plan / grocery_list / pay_period the card is about
  payload               jsonb NOT NULL,                 -- canonical JSON snapshot of what is approved; money as {amount_minor, currency}
  payload_sha256        text NOT NULL CHECK (payload_sha256 ~ '^[0-9a-f]{64}$'),
  summary_template_key  text NOT NULL,                  -- i18n key, e.g. 'proposal.grocery_list.summary'
  summary_params        jsonb NOT NULL DEFAULT '{}'::jsonb,   -- code-computed values only
  base_state_version    bigint NOT NULL,
  required_role         text NOT NULL DEFAULT 'owner' CHECK (required_role IN ('owner','adult')),   -- lowest role that may decide
  status                text NOT NULL DEFAULT 'pending'
                          CHECK (status IN ('pending','approved','rejected','expired','stale','executed','failed')),
  expires_at            timestamptz NOT NULL,
  idempotency_key       text NOT NULL,
  created_by            text NOT NULL CHECK (created_by IN ('agent','user','job')),
  requested_by_user_id  uuid,
  conversation_id       uuid,
  trace_id              text,
  decided_by            uuid,
  decided_at            timestamptz,
  executed_at           timestamptz,
  result                jsonb,                          -- ids of rows written
  error_code            text,
  created_at            timestamptz NOT NULL DEFAULT now(),
  updated_at            timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_proposal_hid_id UNIQUE (household_id, id),
  CONSTRAINT uq_proposal_idempotency UNIQUE (household_id, idempotency_key),
  CONSTRAINT ck_proposal_pay_tier CHECK (kind <> 'salary_settlement' OR (risk_tier = 'T3' AND required_role = 'owner'))
);
CREATE INDEX ix_proposal_pending ON app.proposal (household_id, created_at DESC) WHERE status = 'pending';
CREATE INDEX ix_proposal_subject ON app.proposal (household_id, subject_id);

SELECT app.enable_tenant_rls('inventory_item');
SELECT app.enable_tenant_rls('meal_plan');
SELECT app.enable_tenant_rls('meal_plan_entry', 'assignee_staff_member_id = (SELECT app.current_staff_member_id())', 'false');
SELECT app.enable_tenant_rls('grocery_list');
SELECT app.enable_tenant_rls('grocery_item');
SELECT app.enable_tenant_rls('proposal');
```

### 2.8 Routines, tasks and Sathi (flow b)

Worker (`helper_link`) access, all other tables denied:

| Table | Worker may read | Worker may write |
|---|---|---|
| `household` | its own row (name, timezone) | — |
| `household_state` | yes | version bump |
| `staff_member` | own row | — |
| `task` | tasks assigned to them | `staff_status*` columns (service-enforced) |
| `meal_plan_entry` | entries assigned to them | — |
| `house_note` | rows with `staff_visible` | — |
| `staff_briefing`, `staff_access_link` | own rows | link `last_used_at`, `use_count`, `notice_ack_at`, `revoked_at` (worker "stop") |
| `conversation`, `message` | own Ask Sathi thread only (employer cannot read it) | own thread |
| `agent_run`, `llm_call`, `audit_event` | — | insert only |
| `attendance_record`, `pay_*`, `staff_ledger_entry`, `payslip` | **never** over a link | — |

```sql
CREATE TABLE app.routine (                            -- the worker's recurring duties
  id               uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id     uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  staff_member_id  uuid NOT NULL,
  title            text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 120),
  category         text NOT NULL DEFAULT 'cleaning' CHECK (category IN ('cooking','cleaning','laundry','shopping','childcare','other')),
  weekdays         smallint[] NOT NULL CONSTRAINT ck_routine_weekdays CHECK (weekdays <@ '{1,2,3,4,5,6,7}'::smallint[] AND cardinality(weekdays) >= 1),
  start_time       time,                                -- household-local suggested time
  duration_min     smallint CHECK (duration_min BETWEEN 1 AND 600),
  notes            text CHECK (char_length(notes) <= 500),
  active           boolean NOT NULL DEFAULT true,
  created_at       timestamptz NOT NULL DEFAULT now(),
  updated_at       timestamptz NOT NULL DEFAULT now(),
  created_by       uuid,
  CONSTRAINT uq_routine_hid_id UNIQUE (household_id, id),
  FOREIGN KEY (household_id, staff_member_id) REFERENCES app.staff_member (household_id, id) ON DELETE CASCADE
);

CREATE TABLE app.task (
  id                        uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id              uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  title                     text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 120),
  notes                     text CHECK (char_length(notes) <= 1000),
  category                  text NOT NULL DEFAULT 'other' CHECK (category IN ('cooking','cleaning','laundry','shopping','childcare','other')),
  due_on                    date NOT NULL,              -- household-local date
  start_time                time,                       -- household-local suggested start
  duration_min              smallint CHECK (duration_min BETWEEN 1 AND 600),
  routine_id                uuid,
  meal_plan_entry_id        uuid,                       -- cooking task for a planned dish
  assignee_member_id        uuid,
  assignee_staff_member_id  uuid,
  status                    text NOT NULL DEFAULT 'open' CHECK (status IN ('open','done','skipped','cancelled')),
  staff_status              text CHECK (staff_status IN ('done','cannot_do','need_help')),   -- set by the worker
  staff_status_reason       text CHECK (char_length(staff_status_reason) <= 280),             -- untrusted text
  staff_status_at           timestamptz,
  source                    text NOT NULL CHECK (source IN ('user','agent','routine','plan','seed')),
  client_op_id              text,
  created_at                timestamptz NOT NULL DEFAULT now(),
  updated_at                timestamptz NOT NULL DEFAULT now(),
  created_by                uuid,
  updated_by                uuid,
  CONSTRAINT uq_task_hid_id UNIQUE (household_id, id),
  CONSTRAINT uq_task_op UNIQUE (household_id, client_op_id),
  CONSTRAINT uq_task_routine_day UNIQUE (routine_id, due_on),      -- idempotent materialization
  CONSTRAINT uq_task_meal_entry UNIQUE (meal_plan_entry_id),      -- one cooking task per dish
  CONSTRAINT ck_task_one_assignee CHECK (assignee_member_id IS NULL OR assignee_staff_member_id IS NULL),
  CONSTRAINT ck_task_staff_status CHECK ((staff_status IS NULL) = (staff_status_at IS NULL)),
  FOREIGN KEY (household_id, routine_id) REFERENCES app.routine (household_id, id) ON DELETE CASCADE,
  FOREIGN KEY (household_id, meal_plan_entry_id) REFERENCES app.meal_plan_entry (household_id, id) ON DELETE CASCADE,
  FOREIGN KEY (household_id, assignee_member_id) REFERENCES app.member_profile (household_id, id) ON DELETE SET NULL (assignee_member_id),
  FOREIGN KEY (household_id, assignee_staff_member_id) REFERENCES app.staff_member (household_id, id) ON DELETE SET NULL (assignee_staff_member_id)
);
CREATE INDEX ix_task_staff_day ON app.task (household_id, assignee_staff_member_id, due_on);
CREATE INDEX ix_task_day ON app.task (household_id, due_on) WHERE status = 'open';

CREATE TABLE app.house_note (
  id                 uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id       uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  title              text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 80),
  body               text NOT NULL CHECK (char_length(body) BETWEEN 1 AND 1000),
  source_locale      text NOT NULL DEFAULT 'en' CONSTRAINT ck_house_note_locale CHECK (source_locale ~ '^[a-z]{2,3}(-[A-Z]{2})?$'),
  staff_visible      boolean NOT NULL DEFAULT false,
  safety_checked_at  timestamptz,                       -- red-flag + cleaning-chemical check passed (03 §6)
  position           smallint NOT NULL DEFAULT 0,
  updated_by         uuid,
  created_at         timestamptz NOT NULL DEFAULT now(),
  updated_at         timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT ck_house_note_visible_checked CHECK (NOT staff_visible OR safety_checked_at IS NOT NULL)
);
CREATE INDEX ix_house_note_visible ON app.house_note (household_id) WHERE staff_visible;

CREATE TABLE app.staff_access_link (                  -- Sathi Link
  id               uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id     uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  staff_member_id  uuid NOT NULL,
  token_hash       bytea NOT NULL,                      -- SHA-256 of a 128-bit random token; the raw token is never stored
  scopes           text[] NOT NULL DEFAULT ARRAY['day.view','tasks.update'],
  expires_at       timestamptz NOT NULL DEFAULT (now() + interval '7 days'),   -- max 30 days
  revoked_at       timestamptz,
  revoked_by       text CHECK (revoked_by IN ('employer','worker','system')),
  notice_ack_at    timestamptz,                         -- worker read the first-open notice
  last_used_at     timestamptz,
  use_count        integer NOT NULL DEFAULT 0,
  attested_at      timestamptz NOT NULL,                -- employer confirmed they explained Sathi to the worker
  created_by       uuid NOT NULL,
  created_at       timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_staff_access_link_token UNIQUE (token_hash),
  CONSTRAINT ck_link_scopes CHECK (scopes <@ ARRAY['day.view','tasks.update','requests.create']),
  CONSTRAINT ck_link_expiry CHECK (expires_at <= created_at + interval '30 days'),
  CONSTRAINT ck_link_revoked CHECK ((revoked_at IS NULL) = (revoked_by IS NULL)),
  FOREIGN KEY (household_id, staff_member_id) REFERENCES app.staff_member (household_id, id) ON DELETE CASCADE
);
CREATE INDEX ix_staff_access_link_staff ON app.staff_access_link (staff_member_id) WHERE revoked_at IS NULL;

CREATE TABLE app.staff_briefing (                     -- Day Sheet snapshot; built by code, never by the LLM
  id                  uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id        uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  staff_member_id     uuid NOT NULL,
  for_date            date NOT NULL,                    -- household-local date
  version             integer NOT NULL DEFAULT 1,
  content             jsonb NOT NULL CONSTRAINT ck_staff_briefing_schema CHECK ((content ->> 'schema') = '1'),   -- §5.9
  rendered_text       text NOT NULL,                    -- plain-text share version
  locale              text NOT NULL DEFAULT 'en',
  machine_translated  boolean NOT NULL DEFAULT false,   -- hook; always false (English only)
  source_state_version bigint NOT NULL,                 -- household_state.version it was built from
  created_by          uuid,                             -- NULL when sathi.day_prepare built it
  created_at          timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_staff_briefing_version UNIQUE (staff_member_id, for_date, version),
  FOREIGN KEY (household_id, staff_member_id) REFERENCES app.staff_member (household_id, id) ON DELETE CASCADE
);
CREATE INDEX ix_staff_briefing_latest ON app.staff_briefing (staff_member_id, for_date DESC, version DESC);

SELECT app.enable_tenant_rls('routine');
SELECT app.enable_tenant_rls('task', 'assignee_staff_member_id = (SELECT app.current_staff_member_id())');
SELECT app.enable_tenant_rls('house_note', 'staff_visible', 'false');
SELECT app.enable_tenant_rls('staff_access_link', 'staff_member_id = (SELECT app.current_staff_member_id())');
SELECT app.enable_tenant_rls('staff_briefing', 'staff_member_id = (SELECT app.current_staff_member_id())', 'false');

-- Resolve a Sathi Link token hash to its binding (ID-only, cross-tenant by design, never content).
CREATE FUNCTION app.resolve_sathi_link(p_token_hash bytea)
RETURNS TABLE (link_id uuid, household_id uuid, staff_member_id uuid, scopes text[], ask_sathi boolean, expires_at timestamptz)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, app AS $$
  SELECT l.id, l.household_id, l.staff_member_id, l.scopes,
         (s.ask_sathi_enabled AND s.age_band <> 'minor'),
         l.expires_at
  FROM app.staff_access_link l
  JOIN app.staff_member s ON s.household_id = l.household_id AND s.id = l.staff_member_id
  WHERE l.token_hash = p_token_hash
    AND l.revoked_at IS NULL
    AND l.expires_at > now()
    AND s.sathi_enabled
    AND s.archived_at IS NULL
$$;
REVOKE ALL ON FUNCTION app.resolve_sathi_link(bytea) FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.resolve_sathi_link(bytea) TO hc_app;
```

### 2.9 Attendance and staff pay (flow c)

```sql
CREATE TABLE app.attendance_record (                  -- append-only; a correction inserts a new row (§3)
  id               uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id     uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  staff_member_id  uuid NOT NULL,
  work_date        date NOT NULL,                       -- household-local date
  presence         text NOT NULL CONSTRAINT ck_attendance_presence
                     CHECK (presence IN ('present','half_day','paid_leave','unpaid_leave','absent','day_off')),
  source           text NOT NULL DEFAULT 'employer' CHECK (source IN ('employer','staff_self')),   -- staff_self: later hook, unused
  status           text NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed','pending','disputed')),
  note             text CHECK (char_length(note) <= 280),
  supersedes_id    uuid,                                -- the row this correction replaces
  superseded_at    timestamptz,                         -- set when a newer row replaces this one
  client_op_id     text,
  created_at       timestamptz NOT NULL DEFAULT now(),
  created_by       uuid,
  CONSTRAINT uq_attendance_hid_id UNIQUE (household_id, id),
  CONSTRAINT uq_attendance_op UNIQUE (household_id, client_op_id),
  FOREIGN KEY (household_id, staff_member_id) REFERENCES app.staff_member (household_id, id) ON DELETE CASCADE,
  FOREIGN KEY (household_id, supersedes_id) REFERENCES app.attendance_record (household_id, id) ON DELETE SET NULL (supersedes_id)
);
CREATE UNIQUE INDEX ux_attendance_current ON app.attendance_record (staff_member_id, work_date) WHERE superseded_at IS NULL;
CREATE INDEX ix_attendance_month ON app.attendance_record (household_id, staff_member_id, work_date) WHERE superseded_at IS NULL;

CREATE FUNCTION app.attendance_append_only() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.superseded_at IS NOT NULL
     OR (NEW.household_id, NEW.staff_member_id, NEW.work_date, NEW.presence, NEW.note, NEW.supersedes_id, NEW.created_at, NEW.created_by)
        IS DISTINCT FROM
        (OLD.household_id, OLD.staff_member_id, OLD.work_date, OLD.presence, OLD.note, OLD.supersedes_id, OLD.created_at, OLD.created_by) THEN
    RAISE EXCEPTION 'attendance_record % is append-only; insert a correction instead', OLD.id;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_attendance_append_only BEFORE UPDATE ON app.attendance_record
  FOR EACH ROW EXECUTE FUNCTION app.attendance_append_only();

CREATE TABLE app.pay_agreement (                      -- the employer's pay rule, versioned
  id                            uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id                  uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  staff_member_id               uuid NOT NULL,
  version                       integer NOT NULL,
  effective_from                date NOT NULL,
  effective_to                  date,                   -- exclusive; NULL = open-ended
  status                        text NOT NULL DEFAULT 'active' CHECK (status IN ('active','superseded')),
  rule_type                     text NOT NULL DEFAULT 'monthly_fixed' CHECK (rule_type IN ('monthly_fixed')),   -- daily_rate, per_visit: later
  base_amount_minor             bigint NOT NULL CHECK (base_amount_minor >= 0),
  currency                      char(3) NOT NULL CONSTRAINT ck_pay_agreement_currency CHECK (currency ~ '^[A-Z]{3}$'),
  weekly_off_days               smallint[] NOT NULL DEFAULT '{7}' CONSTRAINT ck_pay_agreement_off CHECK (weekly_off_days <@ '{1,2,3,4,5,6,7}'::smallint[]),
  deduction_basis               text NOT NULL DEFAULT 'scheduled_days' CHECK (deduction_basis IN ('scheduled_days','calendar_days')),
  unapproved_absence_deduction  boolean NOT NULL DEFAULT false,   -- worker-favourable default
  extra_work_rates              jsonb NOT NULL DEFAULT '[]'::jsonb,   -- [{"code":"guest_dinner","label":"Extra guests dinner","amount_minor":2000}]
  deduction_cap_pct             smallint NOT NULL DEFAULT 25 CHECK (deduction_cap_pct BETWEEN 0 AND 100),
  in_kind                       text[] NOT NULL DEFAULT '{}',   -- recorded, never turned into money
  pay_by_day                    smallint NOT NULL CHECK (pay_by_day BETWEEN 1 AND 28),   -- day of the following month
  notice_terms                  text NOT NULL DEFAULT 'as_agreed',
  net_round_up_increment_minor  integer NOT NULL DEFAULT 1 CONSTRAINT ck_pay_agreement_round CHECK (net_round_up_increment_minor > 0),
  approved_by                   uuid,
  approved_at                   timestamptz,
  created_at                    timestamptz NOT NULL DEFAULT now(),
  updated_at                    timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_pay_agreement_hid_id UNIQUE (household_id, id),
  CONSTRAINT uq_pay_agreement_version UNIQUE (staff_member_id, version),
  CONSTRAINT ck_pay_agreement_range CHECK (effective_to IS NULL OR effective_to > effective_from),
  CONSTRAINT ex_pay_agreement_overlap EXCLUDE USING gist
    (staff_member_id WITH =, daterange(effective_from, effective_to) WITH &&) WHERE (status = 'active'),
  FOREIGN KEY (household_id, staff_member_id) REFERENCES app.staff_member (household_id, id) ON DELETE CASCADE
);

CREATE TABLE app.pay_period (                         -- a pay run: one month, one worker
  id                   uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id         uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  staff_member_id      uuid NOT NULL,
  period_start         date NOT NULL,                   -- first day of the calendar month
  period_end           date NOT NULL,                   -- last day (inclusive)
  due_on               date NOT NULL,                   -- pay_by_day of the following month
  status               text NOT NULL DEFAULT 'draft' CONSTRAINT ck_pay_period_status
                         CHECK (status IN ('draft','awaiting_approval','approved','paid','void')),
  settlement           jsonb,                           -- engines.payroll output: lines, totals, inputs (§4.6)
  gross_minor          bigint,
  deductions_minor     bigint,
  net_minor            bigint CHECK (net_minor >= 0),
  carry_forward_minor  bigint NOT NULL DEFAULT 0 CHECK (carry_forward_minor >= 0),
  currency             char(3) NOT NULL CONSTRAINT ck_pay_period_currency CHECK (currency ~ '^[A-Z]{3}$'),
  engine_version       text,
  inputs_sha256        text CHECK (inputs_sha256 ~ '^[0-9a-f]{64}$'),
  computed_at          timestamptz,
  proposal_id          uuid,
  approved_by          uuid,
  approved_at          timestamptz,
  paid_at              timestamptz,
  payment_entry_id     uuid,
  created_at           timestamptz NOT NULL DEFAULT now(),
  updated_at           timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_pay_period_hid_id UNIQUE (household_id, id),
  CONSTRAINT ck_pay_period_range CHECK (period_end >= period_start),
  CONSTRAINT ck_pay_period_computed CHECK (status IN ('draft','void')
                                           OR (settlement IS NOT NULL AND net_minor IS NOT NULL AND inputs_sha256 IS NOT NULL)),
  CONSTRAINT ck_pay_period_approved CHECK (status NOT IN ('approved','paid') OR approved_at IS NOT NULL),
  CONSTRAINT ck_pay_period_paid CHECK (status <> 'paid' OR (paid_at IS NOT NULL AND payment_entry_id IS NOT NULL)),
  FOREIGN KEY (household_id, staff_member_id) REFERENCES app.staff_member (household_id, id) ON DELETE CASCADE
);
CREATE UNIQUE INDEX ux_pay_period_month ON app.pay_period (staff_member_id, period_start) WHERE status <> 'void';

CREATE TABLE app.staff_ledger_entry (                 -- money given or owed outside the base salary; recorded only, never moved
  id                         uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id               uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  staff_member_id            uuid NOT NULL,
  kind                       text NOT NULL CONSTRAINT ck_ledger_kind
                               CHECK (kind IN ('advance','instalment','deduction','bonus','extra_work','payment')),
  amount_minor               bigint NOT NULL CHECK (amount_minor > 0),
  currency                   char(3) NOT NULL CONSTRAINT ck_staff_ledger_entry_currency CHECK (currency ~ '^[A-Z]{3}$'),
  entry_date                 date NOT NULL,           -- household-local date
  pay_period_id              uuid,                    -- the pay run that used / produced it
  advance_entry_id           uuid,                    -- instalment -> the advance it repays
  recovery_per_period_minor  bigint CHECK (recovery_per_period_minor > 0),   -- advances: agreed recovery per pay run; NULL = all next run
  deduction_reason           text CHECK (deduction_reason IN ('requested_purchase','other_agreed')),   -- no punitive reasons exist
  extra_work_code            text,
  bonus_kind                 text CHECK (bonus_kind IN ('festival','other')),
  payment_method             text CHECK (payment_method IN ('cash','mobile_money','bank_transfer','other')),
  note                       text CHECK (char_length(note) <= 280),
  status                     text NOT NULL DEFAULT 'confirmed' CHECK (status IN ('confirmed','voided')),
  voided_by_id               uuid,
  client_op_id               text,
  created_at                 timestamptz NOT NULL DEFAULT now(),
  updated_at                 timestamptz NOT NULL DEFAULT now(),
  created_by                 uuid,
  CONSTRAINT uq_staff_ledger_hid_id UNIQUE (household_id, id),
  CONSTRAINT uq_staff_ledger_op UNIQUE (household_id, client_op_id),
  CONSTRAINT ck_ledger_deduction CHECK ((kind = 'deduction') = (deduction_reason IS NOT NULL)),
  CONSTRAINT ck_ledger_deduction_note CHECK (deduction_reason IS DISTINCT FROM 'other_agreed' OR note IS NOT NULL),
  CONSTRAINT ck_ledger_payment CHECK ((kind = 'payment') = (payment_method IS NOT NULL)),
  CONSTRAINT ck_ledger_instalment CHECK ((kind = 'instalment') = (advance_entry_id IS NOT NULL)),
  CONSTRAINT ck_ledger_extra CHECK ((kind = 'extra_work') = (extra_work_code IS NOT NULL)),
  CONSTRAINT ck_ledger_bonus CHECK ((kind = 'bonus') = (bonus_kind IS NOT NULL)),
  CONSTRAINT ck_ledger_recovery CHECK (recovery_per_period_minor IS NULL OR kind = 'advance'),
  FOREIGN KEY (household_id, staff_member_id) REFERENCES app.staff_member (household_id, id) ON DELETE CASCADE,
  FOREIGN KEY (household_id, pay_period_id) REFERENCES app.pay_period (household_id, id) ON DELETE SET NULL (pay_period_id),
  FOREIGN KEY (household_id, advance_entry_id) REFERENCES app.staff_ledger_entry (household_id, id) ON DELETE CASCADE
);
CREATE INDEX ix_staff_ledger_staff_date ON app.staff_ledger_entry (staff_member_id, entry_date) WHERE status = 'confirmed';

ALTER TABLE app.pay_period ADD CONSTRAINT fk_pay_period_payment
  FOREIGN KEY (household_id, payment_entry_id) REFERENCES app.staff_ledger_entry (household_id, id) ON DELETE SET NULL (payment_entry_id);

CREATE TABLE app.payslip (
  id               uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id     uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  staff_member_id  uuid NOT NULL,
  pay_period_id    uuid NOT NULL,
  serial           text NOT NULL,                       -- per household, e.g. 'HC-2026-12-001'
  content          jsonb NOT NULL,                      -- the same lines the employer approved
  rendered_text    text NOT NULL,                       -- plain-text share version
  locale           text NOT NULL DEFAULT 'en',
  currency         char(3) NOT NULL CONSTRAINT ck_payslip_currency CHECK (currency ~ '^[A-Z]{3}$'),
  issued_at        timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_payslip_period UNIQUE (pay_period_id),
  CONSTRAINT uq_payslip_serial UNIQUE (household_id, serial),
  FOREIGN KEY (household_id, staff_member_id) REFERENCES app.staff_member (household_id, id) ON DELETE CASCADE,
  FOREIGN KEY (household_id, pay_period_id) REFERENCES app.pay_period (household_id, id) ON DELETE CASCADE
);

-- Confirmed ledger rows are immutable (void + new row instead); approved pay runs are frozen.
CREATE FUNCTION app.staff_ledger_immutable() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.status = 'confirmed'
     AND (NEW.amount_minor, NEW.currency, NEW.kind, NEW.entry_date, NEW.staff_member_id)
         IS DISTINCT FROM (OLD.amount_minor, OLD.currency, OLD.kind, OLD.entry_date, OLD.staff_member_id) THEN
    RAISE EXCEPTION 'confirmed staff_ledger_entry % is immutable; void it and record a new entry', OLD.id;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_staff_ledger_immutable BEFORE UPDATE ON app.staff_ledger_entry
  FOR EACH ROW EXECUTE FUNCTION app.staff_ledger_immutable();

CREATE FUNCTION app.pay_period_freeze() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
  IF OLD.status IN ('approved','paid')
     AND (NEW.settlement, NEW.gross_minor, NEW.deductions_minor, NEW.net_minor, NEW.currency, NEW.inputs_sha256,
          NEW.period_start, NEW.period_end, NEW.staff_member_id)
         IS DISTINCT FROM
         (OLD.settlement, OLD.gross_minor, OLD.deductions_minor, OLD.net_minor, OLD.currency, OLD.inputs_sha256,
          OLD.period_start, OLD.period_end, OLD.staff_member_id) THEN
    RAISE EXCEPTION 'pay_period % is approved; its figures cannot change', OLD.id;
  END IF;
  IF OLD.status = 'paid' AND NEW.status <> 'paid' THEN
    RAISE EXCEPTION 'pay_period % is recorded as paid', OLD.id;
  END IF;
  RETURN NEW;
END $$;
CREATE TRIGGER trg_pay_period_freeze BEFORE UPDATE ON app.pay_period
  FOR EACH ROW EXECUTE FUNCTION app.pay_period_freeze();

SELECT app.enable_tenant_rls('attendance_record');
SELECT app.enable_tenant_rls('pay_agreement');
SELECT app.enable_tenant_rls('pay_period');
SELECT app.enable_tenant_rls('staff_ledger_entry');
SELECT app.enable_tenant_rls('payslip');
```

### 2.10 Briefs, notifications, chat, agent runs and LLM usage

```sql
CREATE TABLE app.nudge (                              -- in-app notification; morning brief = type 'morning_brief'
  id                 uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id       uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  type               text NOT NULL CONSTRAINT ck_nudge_type CHECK (type ~ '^[a-z_]+$'),   -- morning_brief, expiry_soon, proposal_pending, salary_due
  class              text NOT NULL CHECK (class IN ('standard','critical','digest')),
  recipient_user_id  uuid,                              -- NULL = all adults of the household
  local_date         date NOT NULL,                     -- household-local date it belongs to
  dedupe_key         text NOT NULL,                     -- '{type}:{subject}:{local_date}'
  status             text NOT NULL DEFAULT 'pending'
                       CHECK (status IN ('pending','composing','delivered','opened','acted','dismissed','expired')),
  deliver_at         timestamptz,
  delivered_at       timestamptz,
  opened_at          timestamptz,
  acted_at           timestamptz,
  dismissed_at       timestamptz,
  template_key       text NOT NULL,                     -- i18n key, e.g. 'nudge.morning_brief'
  params             jsonb NOT NULL DEFAULT '{}'::jsonb,   -- code-built content (brief sections, item ids, Money objects)
  llm_line           text CHECK (char_length(llm_line) <= 160),   -- the one AI tip, after grounding
  llm_line_source    text NOT NULL DEFAULT 'none' CHECK (llm_line_source IN ('llm','template','none')),
  agent_run_id       uuid,
  proposal_id        uuid,
  created_at         timestamptz NOT NULL DEFAULT now(),
  updated_at         timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_nudge_hid_id UNIQUE (household_id, id),
  CONSTRAINT uq_nudge_dedupe UNIQUE (household_id, dedupe_key),
  CONSTRAINT ck_nudge_llm_line CHECK ((llm_line IS NULL) = (llm_line_source = 'none'))
);
CREATE INDEX ix_nudge_inbox ON app.nudge (household_id, created_at DESC) WHERE status <> 'expired';
CREATE INDEX ix_nudge_brief ON app.nudge (household_id, local_date DESC) WHERE type = 'morning_brief';

CREATE TABLE app.conversation (
  id               uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id     uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  agent            text NOT NULL CHECK (agent IN ('homechef_orchestrator','staff_assistant')),
  staff_member_id  uuid,                                -- set iff agent = 'staff_assistant' (Ask Sathi)
  started_by       uuid,                                -- user_account id; NULL for helper_link
  route            text NOT NULL CHECK (route IN ('chat','staff_chat')),
  deployment       text NOT NULL,                       -- model deployment pinned for the thread (03 §1)
  prompt_version   text NOT NULL,                       -- tool catalogue + system prompt version pinned for the thread
  thread_id        text NOT NULL GENERATED ALWAYS AS (household_id::text || ':' || id::text) STORED,
  local_date       date NOT NULL,                       -- a new thread starts each household-local day
  turn_count       smallint NOT NULL DEFAULT 0 CHECK (turn_count <= 40),
  last_message_at  timestamptz,
  retain_until     timestamptz NOT NULL,                -- 90 days; Ask Sathi 30 days
  created_at       timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_conversation_hid_id UNIQUE (household_id, id),
  CONSTRAINT ck_conversation_audience CHECK ((agent = 'staff_assistant') = (staff_member_id IS NOT NULL)),
  CONSTRAINT ck_conversation_route CHECK ((agent = 'staff_assistant') = (route = 'staff_chat')),
  FOREIGN KEY (household_id, staff_member_id) REFERENCES app.staff_member (household_id, id) ON DELETE CASCADE
);
CREATE INDEX ix_conversation_recent ON app.conversation (household_id, staff_member_id, local_date DESC);

CREATE TABLE app.message (                            -- append-only
  id                 uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id       uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  conversation_id    uuid NOT NULL,
  staff_member_id    uuid,                              -- copied from the conversation (audience policy)
  seq                integer NOT NULL,
  role               text NOT NULL CHECK (role IN ('user','assistant','system','tool')),
  kind               text NOT NULL CHECK (kind IN ('user_text','assistant_reply','tool_call','tool_result','context_snapshot','refusal_notice','error_notice')),
  content            jsonb NOT NULL,                    -- provider-neutral content parts
  cards              jsonb NOT NULL DEFAULT '[]'::jsonb,   -- [{"card_type":"MealPlanCard","ref":{"kind":"meal_plan","id":"…"}}]; no figures
  client_message_id  uuid,
  agent_run_id       uuid,
  created_at         timestamptz NOT NULL DEFAULT now(),
  CONSTRAINT uq_message_seq UNIQUE (conversation_id, seq),
  CONSTRAINT uq_message_client UNIQUE (conversation_id, client_message_id),
  FOREIGN KEY (household_id, conversation_id) REFERENCES app.conversation (household_id, id) ON DELETE CASCADE
);

CREATE TABLE app.agent_run (                          -- one chat turn, Ask Sathi turn, planner call or job run
  id            uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id  uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  conversation_id uuid,
  agent         text NOT NULL CHECK (agent IN ('homechef_orchestrator','meal_planner','brief_composer','staff_assistant')),
  trigger       text NOT NULL CHECK (trigger IN ('chat','sathi_chat','api','job','eval')),
  route         text NOT NULL,
  status        text NOT NULL DEFAULT 'running' CHECK (status IN ('running','succeeded','failed','refused','timeout')),
  rounds        smallint NOT NULL DEFAULT 0,            -- model calls in the tool loop
  tool_calls    jsonb NOT NULL DEFAULT '[]'::jsonb,     -- [{"tool":"get_expiring_items","ok":true,"ms":42}]
  proposal_ids  uuid[] NOT NULL DEFAULT '{}',
  error_code    text,
  trace_id      text,
  started_at    timestamptz NOT NULL DEFAULT now(),
  finished_at   timestamptz,
  CONSTRAINT uq_agent_run_hid_id UNIQUE (household_id, id)
);
CREATE INDEX ix_agent_run_recent ON app.agent_run (household_id, started_at DESC);

CREATE TABLE app.llm_call (                           -- one LLM request; no prompt or reply text
  id                   uuid PRIMARY KEY DEFAULT app.uuidv7(),
  created_at           timestamptz NOT NULL DEFAULT now(),
  household_id         uuid,                            -- no FK: kept after a demo reset for spend tracking
  agent_run_id         uuid,
  route                text NOT NULL CONSTRAINT ck_llm_call_route CHECK (route ~ '^[a-z_]+$'),   -- chat, meal_plan, brief_compose, staff_chat, eval_judge
  provider             text NOT NULL,                   -- 'azure_openai'
  deployment           text NOT NULL,                   -- deployment name used
  model                text,                            -- model name + version the service reported
  reasoning_effort     text,
  service_tier         text,
  streamed             boolean NOT NULL DEFAULT false,
  attempt              smallint NOT NULL DEFAULT 1,
  input_tokens         integer NOT NULL DEFAULT 0,      -- includes cached input
  cached_input_tokens  integer NOT NULL DEFAULT 0,
  output_tokens        integer NOT NULL DEFAULT 0,      -- includes reasoning
  reasoning_tokens     integer NOT NULL DEFAULT 0,
  cost_usd             numeric(12,8) NOT NULL DEFAULT 0,   -- from the price table version below
  price_version        text NOT NULL,
  latency_ms           integer,
  ttft_ms              integer,
  finish_reason        text,                            -- completed, tool_call, max_tokens, content_filter, error
  safety_outcome       text NOT NULL DEFAULT 'none' CHECK (safety_outcome IN ('none','input_blocked','output_blocked','refusal')),
  error_code           text,
  trace_id             text,
  CONSTRAINT ck_llm_call_cached CHECK (cached_input_tokens <= input_tokens),
  CONSTRAINT ck_llm_call_reasoning CHECK (reasoning_tokens <= output_tokens)
);
CREATE INDEX ix_llm_call_household_time ON app.llm_call (household_id, created_at);
CREATE INDEX ix_llm_call_route_time ON app.llm_call (route, created_at);

SELECT app.enable_tenant_rls('nudge');
SELECT app.enable_tenant_rls('conversation', 'true');
SELECT app.enable_tenant_rls('message', 'true');
SELECT app.enable_tenant_rls('agent_run', 'false', 'true');   -- workers insert, never read

-- Each side sees only its own conversations: the employer never reads Ask Sathi chats.
CREATE POLICY conversation_audience ON app.conversation AS RESTRICTIVE FOR ALL TO hc_app
  USING (CASE WHEN (SELECT app.is_worker_session())
              THEN staff_member_id = (SELECT app.current_staff_member_id())
              ELSE staff_member_id IS NULL END)
  WITH CHECK (CASE WHEN (SELECT app.is_worker_session())
              THEN staff_member_id = (SELECT app.current_staff_member_id())
              ELSE staff_member_id IS NULL END);
CREATE POLICY message_audience ON app.message AS RESTRICTIVE FOR ALL TO hc_app
  USING (CASE WHEN (SELECT app.is_worker_session())
              THEN staff_member_id = (SELECT app.current_staff_member_id())
              ELSE staff_member_id IS NULL END)
  WITH CHECK (CASE WHEN (SELECT app.is_worker_session())
              THEN staff_member_id = (SELECT app.current_staff_member_id())
              ELSE staff_member_id IS NULL END);

-- llm_call: nullable tenant (eval and platform calls have no household); workers insert only.
ALTER TABLE app.llm_call ENABLE ROW LEVEL SECURITY;
ALTER TABLE app.llm_call FORCE ROW LEVEL SECURITY;
CREATE POLICY tenant_isolation ON app.llm_call AS PERMISSIVE FOR ALL TO hc_app
  USING (household_id IS NOT DISTINCT FROM (SELECT app.current_household_id()))
  WITH CHECK (household_id IS NOT DISTINCT FROM (SELECT app.current_household_id()));
CREATE POLICY worker_scope ON app.llm_call AS RESTRICTIVE FOR ALL TO hc_app
  USING (NOT (SELECT app.is_worker_session())) WITH CHECK (true);
```

### 2.11 Jobs, audit, cross-tenant functions, triggers and grants

```sql
CREATE TABLE app.local_job_run (                      -- "already ran for this household-local date" marks (§6)
  household_id  uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  job           text NOT NULL CONSTRAINT ck_local_job_run_job CHECK (job ~ '^[a-z_]+\.[a-z_]+$'),
  local_date    date NOT NULL,
  subject_key   text NOT NULL DEFAULT '',               -- '' for household jobs; staff_member_id for per-worker jobs
  run_at        timestamptz NOT NULL DEFAULT now(),
  PRIMARY KEY (household_id, job, local_date, subject_key)
);
CREATE INDEX ix_local_job_run_prune ON app.local_job_run (run_at);

CREATE TABLE app.audit_event (                        -- append-only
  id            uuid PRIMARY KEY DEFAULT app.uuidv7(),
  household_id  uuid NOT NULL REFERENCES app.household(id) ON DELETE CASCADE,
  at            timestamptz NOT NULL DEFAULT now(),
  actor_type    text NOT NULL CHECK (actor_type IN ('member','helper_link','agent','job','admin')),
  actor_id      uuid,                                   -- user_account id, or staff_member id for helper_link
  action        text NOT NULL CONSTRAINT ck_audit_action CHECK (action ~ '^[a-z_]+\.[a-z_]+$'),   -- attendance.corrected, pay_period.approved
  entity_type   text NOT NULL,
  entity_id     uuid,
  details       jsonb NOT NULL DEFAULT '{}'::jsonb,     -- before/after values; never secrets
  trace_id      text
);
CREATE INDEX ix_audit_entity ON app.audit_event (household_id, entity_type, entity_id, at);

SELECT app.enable_tenant_rls('local_job_run');
SELECT app.enable_tenant_rls('audit_event', 'false', 'true');   -- workers insert, never read

-- Job sweeps: list households in the given time zones (ids only), then process each in its own bound transaction.
CREATE FUNCTION app.enumerate_households(p_timezones text[], p_demo_only boolean, p_after uuid, p_limit integer)
RETURNS TABLE (household_id uuid, timezone text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, app AS $$
  SELECT h.id, h.timezone
  FROM app.household h
  WHERE (p_timezones IS NULL OR h.timezone = ANY (p_timezones))
    AND (NOT p_demo_only OR h.is_demo)
    AND (p_after IS NULL OR h.id > p_after)
  ORDER BY h.id
  LIMIT least(p_limit, 1000)
$$;

CREATE FUNCTION app.household_timezones()
RETURNS TABLE (timezone text)
LANGUAGE sql STABLE SECURITY DEFINER SET search_path = pg_catalog, app AS $$
  SELECT DISTINCT h.timezone FROM app.household h
$$;

REVOKE ALL ON FUNCTION app.enumerate_households(text[], boolean, uuid, integer), app.household_timezones() FROM PUBLIC;
GRANT EXECUTE ON FUNCTION app.enumerate_households(text[], boolean, uuid, integer), app.household_timezones() TO hc_app;

-- updated_at triggers for every table that has the column.
DO $$
DECLARE r record;
BEGIN
  FOR r IN SELECT c.table_name FROM information_schema.columns c
           WHERE c.table_schema = 'app' AND c.column_name = 'updated_at' LOOP
    EXECUTE format('CREATE TRIGGER trg_%s_touch BEFORE UPDATE ON app.%I FOR EACH ROW EXECUTE FUNCTION app.touch_updated_at()',
                   r.table_name, r.table_name);
  END LOOP;
END $$;

-- Grants: DML on tenant tables; read-only reference data; append-only audit and messages.
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA app TO hc_app;
REVOKE INSERT, UPDATE, DELETE ON app.currency, app.country_pack, app.labour_guidance, app.unit,
                                 app.ingredient, app.recipe, app.recipe_ingredient FROM hc_app;
REVOKE UPDATE, DELETE ON app.audit_event, app.message FROM hc_app;
```

**CI invariants** (the migration test fails when a query returns rows): every `app` table with a `household_id` column has RLS enabled and forced and a policy named `tenant_isolation`; every such table except `household_state`, `conversation` and `message` has a `worker_scope` policy whose worker predicate is not `true`; no table holds a column named `*_poisha`, `*_bdt` or a provider-specific model column.

Validator note: all `sql` blocks of this section ran in order in PostgreSQL 17 (PGlite with pgcrypto, pg_trgm, citext, btree_gist) with 0 failed statements on 2026-12-08.

## 3. Attendance
(pending)

## 4. Deterministic staff pay
(pending)

## 5. API
(pending)

## 6. Jobs and scheduling
(pending)

## 7. Seed and demo data
(pending)

## 8. Open points
(pending)
