# HomeChef AI demo build spec — Part 01: Platform and delivery
Part of the HomeChef demo build spec — binding for the competition build. Owner: Md. Mahmudul Hasan.
Date: 2026-12-08 (updated 2026-12-10: open points; aligned with Part 03)

## 1. Architecture at a glance

One Azure resource group in **Southeast Asia (`southeastasia`)** holds the whole demo environment `hc-demo`. Three containers run in one Container Apps environment: `web`, `api` and `worker`. One PostgreSQL server holds all data, including the job queue. Azure OpenAI is called only by `api` and `worker`, through the in-process LLM gateway. Judges reach the app over HTTPS on two hostnames: `app.<domain>` and `api.<domain>`.

```mermaid
flowchart LR
  J["Judge or employer browser (PWA)"] -->|"HTTPS app.domain"| WEB
  W["Worker phone (Sathi Link, no account)"] -->|"HTTPS app.domain/s/token"| WEB
  J -->|"HTTPS api.domain (JSON + SSE)"| API
  W -->|"HTTPS api.domain/v1/sathi/token"| API
  subgraph RG["Resource group rg-hc-demo-sea (southeastasia)"]
    subgraph CAE["Container Apps environment cae-hc-demo-sea (Consumption)"]
      WEB["ca-hc-web: Next.js PWA"]
      API["ca-hc-api: FastAPI + LangGraph + LLM gateway"]
      WRK["ca-hc-worker: Procrastinate jobs + periodic tasks"]
      MIG["caj-hc-migrate: Alembic job (manual trigger)"]
    end
    PG[("psql-hc-demo: PostgreSQL 17 Flexible, Burstable B1ms")]
    KV["kv-hc-demo: Key Vault (secrets)"]
    ACR["crhcdemo: Container Registry Basic"]
    AOAI["aoai-hc-demo: Azure OpenAI, Global Standard deployments"]
    MON["log-hc-demo + appi-hc-demo: Log Analytics + Application Insights"]
    AA["aa-hc-demo: Automation runbook (spend kill switch)"]
  end
  API --> PG
  WRK --> PG
  MIG --> PG
  API -->|"managed identity"| AOAI
  WRK -->|"managed identity"| AOAI
  WEB -. "secrets" .-> KV
  API -. "secrets" .-> KV
  WRK -. "secrets" .-> KV
  ACR -. "image pull" .-> CAE
  WEB --> MON
  API --> MON
  WRK --> MON
  BUD["Cost Management budget"] --> AG["Action group: email + mobile push"]
  AG --> AA
  AA -->|"disable public network access"| AOAI
  GH["GitHub Actions (OIDC)"] -->|"push images, update apps"| ACR
  GH --> CAE
```

### 1.1 Components, SKUs and monthly cost (demo, Jan–May 2027)

Prices: Azure Retail Prices API (`https://prices.azure.com/api/retail/prices`), region `southeastasia`, pay-as-you-go list prices in USD, queried 2026-12-08. One month = 730 h = 2,628,000 s. "Expected" assumes low traffic (a few judges a day) and always-on minimum replicas.

| Component | Azure service and SKU | Size | Why | Monthly cost (formula) |
|---|---|---|---|---|
| `web` | Container Apps app `ca-hc-web`, Consumption profile | 0.25 vCPU / 0.5 GiB, min 1, max 1 | Next.js standalone server; min 1 means judges never wait for a cold start | shared Container Apps line below |
| `api` | Container Apps app `ca-hc-api`, Consumption profile | 0.5 vCPU / 1 GiB, min 1, max 3 (HTTP scaler: 50 concurrent requests) | FastAPI with SSE chat; the ingress request timeout is 240 s, longer than any chat turn | shared line |
| `worker` | Container Apps app `ca-hc-worker` (no ingress), Consumption profile | 0.25 vCPU / 0.5 GiB, min 1, max 1 | Procrastinate needs one always-on process for `LISTEN` and periodic tasks (morning brief, demo purge) | shared line |
| `migrate` | Container Apps job `caj-hc-migrate`, manual trigger | 0.25 vCPU / 0.5 GiB per run | Runs `alembic upgrade head` once per deploy; billed only while it runs | ≈ $0 (inside the free grant) |
| **Container Apps total** | Environment `cae-hc-demo-sea`, workload-profiles type, **Consumption profile only** | 1.0 vCPU / 2.0 GiB always allocated | No Dedicated profile, no private endpoint, no planned-maintenance window: each of these adds a $0.10/h management fee (≈ $73/month) | **Expected ≈ $29.60**: memory (2 GiB × 2,628,000 s − 360,000 free GiB-s) × $0.000004 = $19.58; idle vCPU (1.0 × 2,628,000 s × 95%) × $0.000004 = $9.99; active vCPU (5% = 131,400 vCPU-s) inside the 180,000 vCPU-s free grant = $0; requests < 2M free. **Ceiling ≈ $102.80** if all three run active all month: (2,628,000 − 180,000) × $0.000034 + $19.58 |
| Database | **Azure Database for PostgreSQL Flexible Server**, PostgreSQL **17**, Burstable **Standard_B1ms** (1 vCore, 2 GiB), 32 GiB Premium SSD, no HA, backup 7 days LRS | 1 database `homechef` | Cheapest always-on PostgreSQL; holds data, pgvector and the Procrastinate queue (no LangGraph checkpointer in the demo: conversation state is replayed from `message.items`, 03 §3). Extensions allow-listed: `vector`, `pg_trgm`, `unaccent`, `pgcrypto`, `citext`, `btree_gist` (all offered on PG 17). No built-in PgBouncer on Burstable: connect directly on 5432 | **$23.40** = $0.026/h × 730 + 32 GiB × $0.138; backup storage up to 32 GiB is free |
| Secrets | **Key Vault Standard** `kv-hc-demo-<sfx>`, RBAC mode, soft-delete 7 days, purge protection off (so the vault can be deleted in May) | ≈ 10 secrets | Container Apps reads secrets by managed identity; nothing secret in images or in GitHub | **< $0.10** = operations × $0.03 per 10K |
| Images | **Container Registry Basic** `crhcdemo<sfx>`, admin user off | 2 repositories (`hc-api`, `hc-web`), ≤ 10 GiB | Pull by managed identity (`AcrPull`); `az acr build` gives a cloud build if local Docker breaks | **$5.07** = $0.1666/day × 30.42 (+ ≤ $0.20 storage) |
| LLM | **Azure OpenAI** in a Microsoft Foundry resource `aoai-hc-demo-<sfx>` (kind `AIServices`, S0), keys disabled, Entra ID auth | The three Global Standard deployments of [03 §1](03-ai-and-ux.md#1-ai-routes-in-the-demo) (`hc-gpt62-sol`, `hc-gpt61-terra`, `hc-gpt6-luna`; no embeddings, no speech); TPM capacity per deployment set in §6.3; guardrail policies `hc-guard-employer` and `hc-guard-sathi` (§6.4) | Owner decision 1 and 4 | Pay per token. **Expected $30–120**, hard-capped at **$250** by the api (§6.3). Formula and per-route prices: 03 §1 |
| Logs and traces | **Log Analytics** workspace `log-hc-demo-sea` (Analytics logs, 30-day retention, daily cap 0.3 GB) + workspace-based **Application Insights** `appi-hc-demo-sea` | ≈ 1–3 GB/month | One place for console logs, OpenTelemetry traces, metrics and alerts | **Expected $0** (first 5 GB/month free). Ceiling at the daily cap: (9.1 GB − 5 GB) × $2.99 = $12.30 |
| Uptime check | Application Insights **standard availability test** on `https://app.<domain>/api/health` (deep check: web and api) | every 10 min, 2 locations | Judges may try the app at any hour | **$5.69** = 2 × 6/h × 24 × 30.4 × $0.00065 |
| Alerts | Azure Monitor: 4 log-search alerts at 15-min frequency + action group `ag-hc-demo-owner` | §7.3 | Few, actionable alerts | **$2.10** = 4 × $0.50 + metric alerts $0.10 |
| Spend kill switch | **Automation account** `aa-hc-demo-sea` (Basic) with one PowerShell runbook | runs only when the budget fires | Budgets alone never stop spend (§6.3) | **$0** (first 500 job-minutes free) |
| DNS | **Azure DNS** public zone for `<domain>`; Container Apps **managed certificates** (free) | 1 zone | Same-site cookies need `app.` and `api.` under one registered domain (§5.3) | **$0.50** (+ domain ≈ $10–20/year at any registrar) |
| Email for sign-in | **Not used.** Judges sign in with access codes (§5) | — | Azure Communication Services Email is retiring (2028) and no email is needed for the demo | $0 |
| Blob Storage | **Not provisioned.** Photo upload is off in the demo; no audio or exports. Assumes: 03 needs no file upload or generated files for the three flows | — | Fewer moving parts | $0 |
| Egress | Internet data transfer | < 5 GB/month | — | $0 (first 100 GB/month free) |

**Total infrastructure: expected ≈ $67/month** (ceiling ≈ $152), **LLM ≤ $250/month** (expected $30–120). For Jan–May 2027 (5 months): infrastructure ≈ $335, LLM ≈ $150–600. December 2026 (build month) adds ≈ $67 + development tokens.

### 1.2 Left out of the demo, and when each comes back

| Service | Why it is left out now | Comes back |
|---|---|---|
| Azure Front Door + WAF | $35/month base (Standard) and managed WAF rules need Premium ($330/month); Microsoft does not document Server-Sent Events through Front Door, so the chat stream is a risk. Container Apps ingress already gives HTTPS and free certificates; rate limits live in the api (§6.2) | R1.0 (first real households), after a ½-day SSE spike through Front Door |
| API Management (AI gateway) | Token limits and circuit breakers need Basic v2 or higher (≈ $150/month); the in-process LLM gateway already does routing, retry, failover, budgets and metering | When several apps share model quota, or for provisioned-throughput spillover |
| VNet, private endpoints | Synthetic data only; a VNet needs delegated subnets, private DNS and a jump job for database admin (≈ 1–2 developer-days); PostgreSQL stays protected by TLS, strong passwords and the "Azure services" firewall rule (§6.1) | R1.0, before any real household data (`hc-prod`) |
| Notification Hubs | Its browser push does not cover Safari; the demo sends no outbound messages (canon P4 §11.12) | Only if native mobile apps ship; PWA push stays direct Web Push (VAPID) |
| Service Bus | ADR-001: no broker; Procrastinate on PostgreSQL gives retries, deduplication and per-household locks | Only if job volume outgrows PostgreSQL |
| App Configuration | Feature flags live in environment variables and one runtime-flag table (§2.5) | R1.0, if flags need a UI or per-cohort targeting |
| Azure AI Speech | No audio in the January build (03 §7) | Stretch only: pre-generated "Listen" files after 3 Jan (03 §7); otherwise R1.0 with the worker languages |


## 2. Repository and stack

### 2.1 Monorepo layout

One private GitHub repository `homechef`. The worker is **a module of the api package**: both run from the same image `hc-api` with different commands, so they share models, engines and settings.

```text
homechef/
├─ apps/
│  ├─ web/                      Next.js PWA (App Router, TypeScript)
│  │  ├─ app/                   routes; app/s/[token]/ = Sathi Link pages; app/api/health/route.ts
│  │  ├─ public/sw.js           hand-written service worker (no PWA plugin)
│  │  ├─ instrumentation.ts     OpenTelemetry (§7.1)
│  │  └─ Dockerfile             output: "standalone"
│  └─ api/                      Python package `homechef`
│     ├─ src/homechef/
│     │  ├─ core/               config (pydantic-settings), db, security, rate limits, telemetry, pii_guard
│     │  ├─ api/                FastAPI routers (/v1/...), SSE helpers, /healthz, /readyz
│     │  ├─ llm/                LLM gateway: OpenAI SDK client, routing, retries, budgets, metering
│     │  ├─ agent/              LangGraph graph and tools (03 §4)
│     │  ├─ domains/            inventory, meals, grocery, tasks, staff, sathi, brief, demo
│     │  ├─ engines/            deterministic code: payroll, units, allergen guard (02 §4)
│     │  ├─ jobs/               Procrastinate app, tasks, periodic schedule (02 §6) = the worker
│     │  └─ cli.py              `homechef` CLI: migrate, seed, demo reset, demo codes
│     ├─ migrations/            Alembic
│     ├─ tests/                 unit, property, integration (PostgreSQL + RLS)
│     ├─ pyproject.toml, uv.lock
│     └─ Dockerfile             one image, three commands: homechef-api, homechef-worker, homechef
├─ evals/                       eval cases and runner (owned by 03 §5)
├─ infra/
│  ├─ bootstrap/day1.sh         the §3 checklist as a script
│  ├─ main.bicep, modules/*.bicep, env/demo.bicepparam
│  └─ runbooks/Stop-DemoSpend.ps1
├─ tests/
│  ├─ e2e/                      Playwright: the three demo flows
│  └─ smoke/smoke.sh            post-deploy smoke test (§4.3)
├─ docs/                        build-spec/, architecture/, runbooks/
├─ .github/workflows/           ci.yml, deploy.yml, rollback.yml
├─ docker-compose.yml, .env.example, .gitignore (.env, .env.*, !.env.example)
├─ .pre-commit-config.yaml
└─ package.json, pnpm-workspace.yaml (workspace: apps/web)
```

### 2.2 Stack versions (checked 2026-12-08; pin exact versions in the lock files)

| Layer | Choice and version | Note |
|---|---|---|
| Node.js | **26 LTS** ("Lithium", 26.14.x) | Active LTS since Oct 2026; base image `node:26-bookworm-slim` |
| Package manager (web) | **pnpm 12.26** via Corepack | `packageManager` field in the root `package.json` |
| Web framework | **Next.js 16.5**, **React 19.3** | `output: "standalone"`; PWA = `app/manifest.ts` + `public/sw.js` (Next.js PWA guide), no plugin |
| Language (web) | **TypeScript 6.0.3** | Not 7.x: `typescript-eslint` 8.75 and `eslint-config-next` 16.5 support TypeScript < 6.1 |
| UI | **shadcn/ui** components on Radix UI (copied into `apps/web/components/ui` with the `shadcn` CLI; pin the CLI version at init), **Tailwind CSS 4.3**, `lucide-react` icons; zod 4.6 for form and SSE event validation | Design system choice of [03 §6](03-ai-and-ux.md#6-screens-and-user-flows). API types generated with `openapi-typescript` 7.13 from FastAPI's OpenAPI schema |
| i18n hook | **next-intl** (latest 4.x at init; verify) with one catalogue `apps/web/messages/en.json`, locale `en` only | Owner decision 2: no other locale ships; the api's `HC_DEFAULT_LOCALE` is `en` |
| Python | **3.14** (3.14.x) | 3.15 is two months old; 3.14 has wheels for every dependency. Base image `python:3.14-slim-bookworm` |
| Package manager (api) | **uv 0.13** | `uv sync --frozen` in CI and Docker |
| API framework | **FastAPI 0.165**, Uvicorn 0.56, Pydantic 2.14, pydantic-settings 2.16, sse-starlette 3.7 | Uvicorn with `--proxy-headers --forwarded-allow-ips="*"` (behind the Container Apps ingress) and `--no-access-log` (the access log would print Sathi tokens, §6.5) |
| ORM and migrations | **SQLAlchemy 2.1** (async) + **Alembic 1.20**; driver **psycopg 3.3** (`psycopg[binary,pool]`) | The documents' choice; the same driver serves SQLAlchemy and Procrastinate |
| Vectors | **pgvector**: extension 0.8.7 on the server, Python `pgvector` 0.5.1 | Same extension version locally (image `pgvector/pgvector:0.8.7-pg17`) and on Azure |
| Agent | **LangGraph 1.2**, no checkpointer package in the demo (state replayed from `message.items`, 03 §3) | No framework model wrappers: graph nodes call the gateway in `homechef.llm` |
| LLM SDK | **openai 3.66.0** (official Python SDK), `AsyncOpenAI` on the Azure v1 endpoint `https://<resource>.openai.azure.com/openai/v1/`; **azure-identity 1.27** token provider, scope `https://ai.azure.com/.default` | Pin exactly: the SDK releases almost daily. `max_retries=0`: the gateway owns retries (03 §1) |
| Jobs | **Procrastinate 3.12** on PostgreSQL | Direct connection on port 5432 (needs `LISTEN/NOTIFY`) |
| Telemetry | `azure-monitor-opentelemetry` 1.8 (Python), `@azure/monitor-opentelemetry` 1.21 (Node) | §7 |
| Database | **PostgreSQL 17** (Azure Flexible Server; `pgvector/pgvector:0.8.7-pg17` locally) | Server time zone UTC |

### 2.3 Quality tools

| Purpose | Python (`apps/api`) | TypeScript (`apps/web`) |
|---|---|---|
| Lint | `ruff check` 0.17 | ESLint 10 + `eslint-config-next` 16.5 + `typescript-eslint` 8.75 |
| Format | `ruff format` | Prettier 3.10 |
| Type check | `mypy` 2.4, `--strict` on `homechef.engines`, `homechef.llm`, `homechef.core` | `tsc --noEmit` |
| Unit and property tests | `pytest` 9.2, `pytest-asyncio` 1.5, `hypothesis` 6.170 (payroll, units) | Vitest 5.1 |
| Integration tests | pytest against a real PostgreSQL 17 (Compose locally, a service container in CI); one test proves a cross-household read fails (RLS) | — |
| End-to-end | Playwright 1.65 (`tests/e2e`), runs the three demo flows against Compose with `HC_LLM_MODE=replay` | — |
| Ban list | a pytest check fails if `homechef.llm` calls `chat.completions` or imports a framework model wrapper (`langchain_openai`) | — |

`.pre-commit-config.yaml` (pre-commit 4.7; pin hook versions with `pre-commit autoupdate`): `ruff` (check with `--fix`, then format), `prettier`, `check-yaml`, `end-of-file-fixer`, `trailing-whitespace`, `detect-private-key`, **`gitleaks`** (blocks committed secrets). mypy, tsc and tests run in CI only, so commits stay fast.

### 2.4 Local development

**Work inside WSL2 (Ubuntu 24.04)**, with the repository on the Linux file system. Reason: production runs Linux, and async psycopg does not work with the default Windows event loop. Docker Desktop uses the same WSL2 back end.

Daily loop: PostgreSQL runs in Compose; `api`, `worker` and `web` run on the host with hot reload, and the api reaches Azure OpenAI with your `az login` (DefaultAzureCredential). The Compose profile `app` runs the three app images as well (image check before a deploy; there the LLM runs in `replay` mode because containers have no Azure login).

```yaml
# docker-compose.yml
name: homechef
services:
  postgres:
    image: pgvector/pgvector:0.8.7-pg17
    environment:
      POSTGRES_DB: homechef
      POSTGRES_USER: hc_admin
      POSTGRES_PASSWORD: local-only
      TZ: UTC
    ports: ["5432:5432"]
    volumes: ["pgdata:/var/lib/postgresql/data"]
    healthcheck:
      test: ["CMD-SHELL", "pg_isready -U hc_admin -d homechef"]
      interval: 5s
      retries: 10
  migrate:
    profiles: ["app"]
    build: { context: apps/api }
    command: ["homechef", "migrate"]
    env_file: .env
    environment: { HC_LLM_MODE: replay }
    depends_on: { postgres: { condition: service_healthy } }
  api:
    profiles: ["app"]
    build: { context: apps/api }
    command: ["homechef-api"]
    env_file: .env
    environment: { HC_LLM_MODE: replay }
    ports: ["8000:8000"]
    depends_on: { migrate: { condition: service_completed_successfully } }
  worker:
    profiles: ["app"]
    build: { context: apps/api }
    command: ["homechef-worker"]
    env_file: .env
    environment: { HC_LLM_MODE: replay }
    depends_on: { migrate: { condition: service_completed_successfully } }
  web:
    profiles: ["app"]
    build:
      context: apps/web
      args: { NEXT_PUBLIC_API_BASE_URL: "http://localhost:8000" }
    ports: ["3000:3000"]
    depends_on: [api]
volumes:
  pgdata: {}
```

```bash
# first time
cp .env.example .env                      # edit HC_AOAI_BASE_URL
az login                                  # your account needs "Cognitive Services OpenAI User" on aoai-hc-demo-<sfx>
docker compose up -d postgres
cd apps/api && uv sync && uv run homechef migrate && uv run homechef seed --profile demo
# every day: three terminals
uv run homechef-api --reload              # http://localhost:8000
uv run homechef-worker
cd apps/web && pnpm install && pnpm dev   # http://localhost:3000
# image check (all in containers, LLM replay)
docker compose --profile app up --build
```

Locally, `localhost:3000` and `localhost:8000` are the same site for cookies (§5.3), so sign-in works without a domain.

### 2.5 Environment variables

The backend reads one `pydantic-settings` class (`homechef.core.config.Settings`, prefix `HC_`). Standard Azure and OpenTelemetry names keep their own spelling. **The route → deployment mapping is not an environment variable:** it is owned by [03 §1](03-ai-and-ux.md#1-ai-routes-in-the-demo). Runtime kill switches (for example `llm.chat.enabled`) live in a database table read with a 30-second cache. Assumes: 02 §2 defines `app.runtime_flag (key text primary key, enabled boolean, updated_at timestamptz)`.

| Name | Used by | Purpose | Example (demo) | Secret |
|---|---|---|---|---|
| `HC_ENV` | api, worker, jobs | `local` \| `ci` \| `demo` | `demo` | no |
| `HC_DEMO_MODE` | api, worker | Demo rules: access codes, banner flag in `/v1/me`, no-op message sinks, sandbox purge | `true` | no |
| `HC_LOG_LEVEL` | api, worker | Log level | `INFO` | no |
| `HC_DATABASE_URL` | api, worker | App role `hc_app` (RLS applies) | `postgresql+psycopg://hc_app:<pw>@psql-hc-demo-<sfx>.postgres.database.azure.com:5432/homechef?sslmode=require` | **yes** |
| `HC_DATABASE_MIGRATOR_URL` | migrate job, CLI | Schema owner `hc_migrator` (Alembic, seed, demo reset) | same host, user `hc_migrator` | **yes** |
| `HC_DB_POOL_SIZE` / `HC_DB_MAX_OVERFLOW` | api, worker | Pool per replica; B1ms allows about 50 connections (verify `max_connections`): api 3 × (5 + 5) + worker 5 + jobs ≤ 40 | `5` / `5` | no |
| `HC_AOAI_BASE_URL` | api, worker | Azure OpenAI v1 endpoint | `https://aoai-hc-demo-<sfx>.openai.azure.com/openai/v1/` | no |
| `HC_AOAI_AUTH` | api, worker | `entra` (Azure and local `az login`) \| `key` (emergency only, §4.4) | `entra` | no |
| `HC_AOAI_API_KEY` | api, worker | Only when `HC_AOAI_AUTH=key`; empty otherwise | — | **yes** |
| `AZURE_CLIENT_ID` | api, worker, jobs | Client ID of the user-assigned identity `id-hc-demo-backend` (DefaultAzureCredential picks it) | `00000000-0000-0000-0000-000000000000` | no |
| `HC_LLM_MODE` | api, worker | `live` \| `replay` (recorded responses, no network; tests and Compose `app` profile) | `live` | no |
| `HC_APP_HMAC_KEY` | api | 32-byte key (base64) to hash access codes and IP addresses in rate-limit keys | — | **yes** |
| `HC_WEB_ORIGIN` | api | Allowed CORS and CSRF origin; Sathi Link base URL | `https://app.homechef.example` | no |
| `HC_API_ORIGIN` | api | Own public origin (absolute URLs) | `https://api.homechef.example` | no |
| `HC_SESSION_TTL_HOURS` | api | Demo session lifetime (canon: 8 h) | `8` | no |
| `HC_LLM_BUDGET_SANDBOX_DAILY_USD` | api, worker | Per-sandbox LLM cap per UTC day (§6.3) | `1.50` | no |
| `HC_LLM_MAX_TOKENS_PER_SANDBOX_DAY` | api, worker | Per-sandbox token cap per UTC day | `600000` | no |
| `HC_LLM_BUDGET_DEMO_DAILY_USD` | api, worker | Whole-demo LLM cap per UTC day | `20` | no |
| `HC_LLM_BUDGET_DEMO_MONTHLY_USD` | api, worker | Whole-demo LLM cap per calendar month (also binds the presenter code) | `250` | no |
| `HC_RATE_LIMITS` | api | Rate-limit table override (JSON); defaults in §6.2 | `{}` | no |
| `HC_VAPID_PUBLIC_KEY` / `HC_VAPID_PRIVATE_KEY` / `HC_VAPID_SUBJECT` | api, worker | Web Push to the judge's own browser, only if 03 shows push in the demo | `mailto:owner@homechef.example` | private key **yes** |
| `HC_DEFAULT_LOCALE` | api | i18n hook; only `en` exists | `en` | no |
| `HC_WORKER_CONCURRENCY` | worker | Procrastinate concurrency | `4` | no |
| `HC_GIT_SHA` | all | Build version (set by CI as an image env) | `3f2a9c1` | no |
| `APPLICATIONINSIGHTS_CONNECTION_STRING` | all | Telemetry target | `InstrumentationKey=...;IngestionEndpoint=...` | **yes** (low risk, kept out of git) |
| `OTEL_SERVICE_NAME` | all | `homechef-web` \| `homechef-api` \| `homechef-worker` \| `homechef-migrate` | `homechef-api` | no |
| `OTEL_RESOURCE_ATTRIBUTES` | all | `deployment.environment=demo,service.version=<sha>` | — | no |
| `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT` | api, worker | Never record prompts or replies in telemetry | `false` | no |
| `TZ` | all | Process time zone; household time zones come from settings (canon G-rules) | `UTC` | no |
| `NEXT_PUBLIC_API_BASE_URL` | web (**build time**) | API origin compiled into the browser bundle | `https://api.homechef.example` | no |
| `NEXT_PUBLIC_DEMO_MODE` | web (build time) | Shows the demo banner | `true` | no |
| `PORT`, `HOSTNAME` | web | Next.js standalone server | `3000`, `0.0.0.0` | no |

GitHub repository **variables** (not secrets; OIDC needs no stored credential): `AZURE_TENANT_ID`, `AZURE_SUBSCRIPTION_ID`, `AZURE_CLIENT_ID_DEPLOY` (`id-hc-demo-github`), `AZURE_CLIENT_ID_PR` (`id-hc-demo-github-pr`), `AZURE_RG` (`rg-hc-demo-sea`), `ACR_NAME`, `HC_AOAI_BASE_URL`, `PUBLIC_DOMAIN`.

### 2.6 Secrets

- **Azure:** every secret is a Key Vault secret (names in kebab case: `hc-database-url`, `hc-database-migrator-url`, `hc-app-hmac-key`, `hc-vapid-private-key`, `appinsights-connection-string`). Container Apps references them as Key Vault secrets (`keyVaultUrl` + `identity`) using the app's user-assigned identity with **Key Vault Secrets User**. A rotated secret reaches the app on the next revision (`az containerapp update` or a deploy).
- **No secret at all** for Azure OpenAI (managed identity, keys disabled), the registry (`AcrPull` by identity) or GitHub Actions (OIDC).
- **Local:** a git-ignored `.env` copied from the committed `.env.example` (names only, no values). Local values are local-only (`local-only` passwords, a random HMAC key from `openssl rand -base64 32`). Never copy a demo secret to a laptop; use `az login` instead.
- **Sathi Link tokens and access codes are not secrets in Key Vault:** only their hashes are stored (§5).


## 3. Azure setup checklist (day 1)

Do the steps in this order on Thu 10 Dec 2026 (≈ 3–4 hours; owner decision 6). Run the commands in WSL2 bash with Azure CLI ≥ 2.94 (`az upgrade`), Bicep ≥ 0.49 (`az bicep upgrade`) and the GitHub CLI. Save them as `infra/bootstrap/day1.sh` while you go. From week 2 the Bicep stack (§4.1) manages the same resources under the same names.

- [ ] **1. Pay-As-You-Go subscription.** Portal: **Subscriptions → + Add → Pay-As-You-Go** (credit card). If you only have a free trial: **Subscriptions → (trial) → Overview → Upgrade**. A free (Tier 0) subscription has no quota for the GPT-6 models and cannot ask for more (research R1 §2.3). Name it `hc-demo`.
- [ ] **2. Sign in, pick the subscription, register providers.**

```bash
az login
az account set --subscription "hc-demo"
SUB=$(az account show --query id -o tsv); TENANT=$(az account show --query tenantId -o tsv)
ME=$(az ad signed-in-user show --query id -o tsv)
for ns in Microsoft.App Microsoft.OperationalInsights Microsoft.Insights Microsoft.DBforPostgreSQL \
          Microsoft.CognitiveServices Microsoft.KeyVault Microsoft.ContainerRegistry \
          Microsoft.ManagedIdentity Microsoft.Automation Microsoft.Network Microsoft.CostManagement; do
  az provider register --namespace "$ns"
done
az extension add -n containerapp --upgrade -y
az extension add -n application-insights --upgrade -y
```

- [ ] **3. Names and resource group** (one random suffix makes global names unique).

```bash
LOC=southeastasia; RG=rg-hc-demo-sea; SFX=$(openssl rand -hex 3)
AOAI=aoai-hc-demo-$SFX; KV=kv-hc-demo-$SFX; ACR=crhcdemo$SFX; PG=psql-hc-demo-$SFX
LAW=log-hc-demo-sea; APPI=appi-hc-demo-sea; CAE=cae-hc-demo-sea
echo "SFX=$SFX" >> infra/bootstrap/names.env      # commit this file: names are not secrets
az group create -n $RG -l $LOC --tags app=homechef env=demo owner="Md. Mahmudul Hasan" delete-after=2027-05-31
```

- [ ] **4. Alerts to your phone, then the budget.** Install the Azure mobile app and sign in. Then:

```bash
az monitor action-group create -g $RG -n ag-hc-demo-owner --short-name hcowner \
  --action email owner-mail <your-email> --action azureapppush owner-app <your-email>
```

  Portal: **Cost Management + Billing → Cost Management → Budgets → + Add**. Scope `rg-hc-demo-sea`; name `budget-hc-demo`; reset **Monthly**; expiry 2027-06-30; amount **$300**. Alert conditions: Actual 50%, 80%, 100%; Forecasted 100%; action group `ag-hc-demo-owner`. (The automatic kill switch is wired to this budget in week 2, §6.3.)
- [ ] **5. Azure OpenAI resource, keyless.**

```bash
az cognitiveservices account create -g $RG -n $AOAI -l $LOC --kind AIServices --sku S0 --custom-domain $AOAI --yes
AOAI_ID=$(az cognitiveservices account show -g $RG -n $AOAI --query id -o tsv)
az resource update --ids $AOAI_ID --set properties.disableLocalAuth=true
az role assignment create --assignee $ME --role "Cognitive Services OpenAI User" --scope $AOAI_ID
```

- [ ] **6. Quota check, then the deployments.** Check the quota tier in the Foundry portal: **ai.azure.com → Management center → Quota** (Global Standard, Southeast Asia). Also run `az cognitiveservices usage list -l $LOC -o table`. If a GPT-6 model shows 0 quota, create the interim deployment `hc-gpt54-mini` (`gpt-5.4-mini`) for every route as [03 §1](03-ai-and-ux.md#1-ai-routes-in-the-demo) says, and file a quota request the same day (`https://aka.ms/oai/stuquotarequest`). The deployment names, models and versions are owned by 03 §1.1; there is no embeddings and no speech deployment. The capacities below (in 1,000 tokens per minute) are the spend brake of §6.3.

```bash
deploy() {  # $1 = deployment name, $2 = model, $3 = model version (03 §1.1), $4 = capacity (x 1,000 TPM)
  az cognitiveservices account deployment create -g $RG -n $AOAI --deployment-name "$1" \
    --model-name "$2" --model-version "$3" --model-format OpenAI --sku-name GlobalStandard --sku-capacity "$4"
}
az cognitiveservices account list-models -g $RG -n $AOAI --query "[?starts_with(name,'gpt-6')].{name:name,version:version}" -o table
deploy hc-gpt62-sol   gpt-6.2-sol   2026-11-17 150
deploy hc-gpt61-terra gpt-6.1-terra 2026-10-26 100
deploy hc-gpt6-luna   gpt-6-luna    2026-09-22 50
```

  **Guardrail policies** (owned by [03 §3.5](03-ai-and-ux.md#3-prompts-safety-and-conversation-state); creation and attachment owned here, §6.4): create `hc-guard-employer` and `hc-guard-sathi` with `az deployment group create -g $RG --template-file infra/modules/guardrails.bicep -p aoaiName=$AOAI` (file in §6.4). Then attach `hc-guard-employer` to all three deployments: Foundry portal **ai.azure.com → (resource) → Models + endpoints → (deployment) → Edit → Guardrail (content filter) → hc-guard-employer → Save**. From week 2, `openai.bicep` sets the same attachment (§4.1).

  Then run the day-1 smoke test of 03 §1 (Responses API, strict tool, streaming, cached tokens, a blocked prompt) with `uv run python -m homechef.llm.smoke`, plus one **policy check**: the same violence-medium test prompt (from the 03 §5 safety set) sent to `hc-gpt61-terra` must be blocked without a header and pass with the header `x-policy-id: hc-guard-sathi`. If the header is not honoured, attach `hc-guard-sathi` to `hc-gpt61-terra` instead (03 §3.5) and record it in `docs/runbooks/decisions.md`. Role assignments take up to 5 minutes to work.
- [ ] **7. Log Analytics and Application Insights.**

```bash
az monitor log-analytics workspace create -g $RG -n $LAW -l $LOC --retention-time 30 --quota 0.3
LAW_ID=$(az monitor log-analytics workspace show -g $RG -n $LAW --query id -o tsv)
az monitor app-insights component create -g $RG -a $APPI -l $LOC --workspace $LAW_ID --application-type web
```

- [ ] **8. Key Vault and Container Registry.**

```bash
az keyvault create -g $RG -n $KV -l $LOC --enable-rbac-authorization true --retention-days 7
KV_ID=$(az keyvault show -n $KV --query id -o tsv)
az role assignment create --assignee $ME --role "Key Vault Secrets Officer" --scope $KV_ID
az acr create -g $RG -n $ACR --sku Basic --admin-enabled false
ACR_ID=$(az acr show -n $ACR --query id -o tsv)
```

- [ ] **9. Identities and roles** (least privilege; §6.1 lists who gets what).

```bash
for id in id-hc-demo-backend id-hc-demo-web id-hc-demo-github id-hc-demo-github-pr; do az identity create -g $RG -n $id; done
pid() { az identity show -g $RG -n "$1" --query principalId -o tsv; }
BE=$(pid id-hc-demo-backend); WEBID=$(pid id-hc-demo-web); GHD=$(pid id-hc-demo-github); GHPR=$(pid id-hc-demo-github-pr)
grant() { az role assignment create --assignee-object-id "$1" --assignee-principal-type ServicePrincipal --role "$2" --scope "$3"; }
grant $BE "AcrPull" $ACR_ID;  grant $BE "Key Vault Secrets User" $KV_ID;  grant $BE "Cognitive Services OpenAI User" $AOAI_ID
grant $WEBID "AcrPull" $ACR_ID; grant $WEBID "Key Vault Secrets User" $KV_ID
grant $GHD "Contributor" "$(az group show -n $RG --query id -o tsv)"; grant $GHD "AcrPush" $ACR_ID
grant $GHPR "Cognitive Services OpenAI User" $AOAI_ID
```

- [ ] **10. PostgreSQL 17, Burstable.** First confirm that B1ms is offered in Southeast Asia (Microsoft's region table marks Burstable as unavailable there, while the price list has B1ms meters): `az postgres flexible-server list-skus -l $LOC -o json | grep -i '"Standard_B1ms"'`. If it is missing, use `--tier GeneralPurpose --sku-name Standard_D2ds_v5` and see open point 8.2.

```bash
PG_ADMIN_PW=$(openssl rand -base64 30 | tr -d '/+=')
az postgres flexible-server create -g $RG -n $PG -l $LOC --tier Burstable --sku-name Standard_B1ms \
  --version 17 --storage-size 32 --backup-retention 7 --high-availability Disabled \
  --public-access 0.0.0.0 --admin-user hcadmin --admin-password "$PG_ADMIN_PW" --yes
az postgres flexible-server parameter set -g $RG -s $PG --name azure.extensions \
  --value vector,pg_trgm,unaccent,pgcrypto,citext,btree_gist
az postgres flexible-server db create -g $RG -s $PG -d homechef
MYIP=$(curl -s https://api.ipify.org)
az postgres flexible-server firewall-rule create -g $RG -n $PG --rule-name dev-temp --start-ip-address $MYIP --end-ip-address $MYIP
az keyvault secret set --vault-name $KV -n pg-admin-password --value "$PG_ADMIN_PW" -o none
```

  Create the extensions (only the server admin may) and the two login roles. Assumes: [02 §2](02-data-and-api.md#2-postgresql-17-ddl) needs at most these six extensions and defines the grants and RLS policies for `hc_migrator` (schema owner) and `hc_app` (application, RLS applies).

```bash
PGHOST=$PG.postgres.database.azure.com
APP_PW=$(openssl rand -base64 30 | tr -d '/+='); MIG_PW=$(openssl rand -base64 30 | tr -d '/+=')
psql "host=$PGHOST dbname=homechef user=hcadmin password=$PG_ADMIN_PW sslmode=require" -v ON_ERROR_STOP=1 <<SQL
CREATE EXTENSION IF NOT EXISTS vector;   CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent; CREATE EXTENSION IF NOT EXISTS pgcrypto;
CREATE EXTENSION IF NOT EXISTS citext;   CREATE EXTENSION IF NOT EXISTS btree_gist;
CREATE ROLE hc_migrator LOGIN PASSWORD '$MIG_PW';
CREATE ROLE hc_app LOGIN PASSWORD '$APP_PW' NOBYPASSRLS;
GRANT CONNECT, CREATE ON DATABASE homechef TO hc_migrator;
GRANT CONNECT ON DATABASE homechef TO hc_app;
SQL
az keyvault secret set --vault-name $KV -n hc-database-url -o none \
  --value "postgresql+psycopg://hc_app:$APP_PW@$PGHOST:5432/homechef?sslmode=require"
az keyvault secret set --vault-name $KV -n hc-database-migrator-url -o none \
  --value "postgresql+psycopg://hc_migrator:$MIG_PW@$PGHOST:5432/homechef?sslmode=require"
az keyvault secret set --vault-name $KV -n hc-app-hmac-key --value "$(openssl rand -base64 32)" -o none
az keyvault secret set --vault-name $KV -n appinsights-connection-string -o none \
  --value "$(az monitor app-insights component show -g $RG -a $APPI --query connectionString -o tsv)"
```

- [ ] **11. Container Apps environment** (Consumption only; the apps are created by the first deploy, §4.2).

```bash
LAW_CID=$(az monitor log-analytics workspace show -g $RG -n $LAW --query customerId -o tsv)
LAW_KEY=$(az monitor log-analytics workspace get-shared-keys -g $RG -n $LAW --query primarySharedKey -o tsv)
az containerapp env create -g $RG -n $CAE -l $LOC --logs-destination log-analytics \
  --logs-workspace-id $LAW_CID --logs-workspace-key $LAW_KEY
```

- [ ] **12. Domain and DNS.** Buy a short domain at any registrar (open point 8.1). Then `az network dns zone create -g $RG -n <domain>` and set the registrar's name servers to the four `ns*-*.azure-dns.*` names it prints. The `app` and `api` records are added at the first deploy (§4.2).
- [ ] **13. GitHub repository and OIDC (no stored cloud secrets).**

```bash
gh repo create homechef --private --clone
GH_REPO=$(gh repo view homechef --json nameWithOwner -q .nameWithOwner)
fc() { az identity federated-credential create -g $RG --identity-name "$1" -n "$2" \
  --issuer https://token.actions.githubusercontent.com --subject "$3" --audiences api://AzureADTokenExchange; }
fc id-hc-demo-github    gh-env-demo "repo:$GH_REPO:environment:demo"
fc id-hc-demo-github-pr gh-pr       "repo:$GH_REPO:pull_request"
fc id-hc-demo-github-pr gh-main     "repo:$GH_REPO:ref:refs/heads/main"   # nightly evals-smoke on main (§4.2)
gh api -X PUT "repos/$GH_REPO/environments/demo" >/dev/null
cid() { az identity show -g $RG -n "$1" --query clientId -o tsv; }
gh variable set AZURE_TENANT_ID -b "$TENANT";  gh variable set AZURE_SUBSCRIPTION_ID -b "$SUB"
gh variable set AZURE_CLIENT_ID_DEPLOY -b "$(cid id-hc-demo-github)"
gh variable set AZURE_CLIENT_ID_PR -b "$(cid id-hc-demo-github-pr)"
gh variable set AZURE_RG -b "$RG"; gh variable set ACR_NAME -b "$ACR"
gh variable set HC_AOAI_BASE_URL -b "https://$AOAI.openai.azure.com/openai/v1/"
```

  Portal (GitHub): **Settings → Branches → Add rule** for `main`: require the `ci` checks to pass. Pull requests from forks get no OIDC token, which is fine for one developer.
- [ ] **14. Free security baseline.** Portal: **Microsoft Defender for Cloud → Environment settings → hc-demo → Defender plans**: keep **Foundational CSPM (free)** on and every paid plan off. Write down the first secure-score findings for week 2.


## 4. Infrastructure as code and CI/CD

### 4.1 Bicep, deployed as a deployment stack

**Bicep** (research R2 recommendation): no state file to host or lock, `what-if` shows every change before it happens, and deleting the stack deletes every resource it created, which makes the end-of-May teardown one command. (Alternative: OpenTofu with `azurerm`, only if non-Azure resources had to live in the same code.)

Write the modules in week 2 (by Fri 18 Dec) and adopt the day-1 resources: same names, same settings. `what-if` must show no delete and no replace before the first `stack create`.

| Module (`infra/modules/`) | Creates | Notes |
|---|---|---|
| `monitoring.bicep` | Log Analytics (30 days, cap 0.3 GB/day), Application Insights, action group, the availability test and the 4 alert rules of §7.3 | Outputs the connection string into Key Vault |
| `registry.bicep` | ACR Basic, admin user off | — |
| `keyvault.bicep` | Key Vault (RBAC mode, soft-delete 7 days, no purge protection) | Secret **values** are set by `day1.sh` or by hand, never in Bicep parameters |
| `identity.bicep` | 4 user-assigned identities, all role assignments, 3 federated credentials | The only module that needs Owner rights: you apply it by hand |
| `postgres.bicep` | Flexible Server PG 17, B1ms, 32 GiB, backup 7 days, `azure.extensions`, database `homechef`, firewall rule `AllowAllAzureServicesAndResourcesWithinAzureIps` | Admin password from a `@secure()` parameter read from Key Vault (`getSecret`) |
| `openai.bicep` | Foundry resource (`AIServices`, `disableLocalAuth: true`), the deployments of 03 §1.1 with §6.3 capacities, `versionUpgradeOption: 'NoAutoUpgrade'`, each with `raiPolicyName` | Deployments in a `@batchSize(1)` loop (parallel deployment updates fail); capacity is a parameter (open point 8.4) |
| `guardrails.bicep` | The two guardrail policies `hc-guard-employer` and `hc-guard-sathi` (§6.4) | Called by `openai.bicep`; also deployed alone on day 1 |
| `containerapps.bicep` | Environment (Consumption profile only), apps `ca-hc-web`, `ca-hc-api`, `ca-hc-worker`, job `caj-hc-migrate`, custom domains + managed certificates | Image tag is a parameter (default: the last deployed SHA). CI changes only images; Bicep changes everything else |
| `spendguard.bicep` | Automation account, runbook `Stop-DemoSpend` (§6.3), runbook webhook, budget `budget-hc-demo` wired to the action group | Webhook expiry 2027-06-30 |
| `dns.bicep` | DNS zone, `CNAME app`/`api`, `TXT asuid.app`/`asuid.api` | — |

```bicep
// openai.bicep (excerpt): one deployment per entry of the 03 §1.1 list
// deployments = [{ name: 'hc-gpt62-sol', model: 'gpt-6.2-sol', version: '2026-11-17', capacityKTpm: 150, raiPolicy: 'hc-guard-employer' }, ...]
module guard 'guardrails.bicep' = {
  name: 'guardrails'
  params: { aoaiName: aoai.name }
}

@batchSize(1)
resource dep 'Microsoft.CognitiveServices/accounts/deployments@2024-10-01' = [for d in deployments: {
  parent: aoai
  name: d.name
  sku: { name: 'GlobalStandard', capacity: d.capacityKTpm }
  properties: {
    model: { format: 'OpenAI', name: d.model, version: d.version }
    versionUpgradeOption: 'NoAutoUpgrade'
    raiPolicyName: d.raiPolicy
  }
  dependsOn: [ guard ]
}]
```

Apply (by hand, from WSL; CI never changes infrastructure):

```bash
az stack group create -g rg-hc-demo-sea -n hc-demo --template-file infra/main.bicep \
  --parameters infra/env/demo.bicepparam --action-on-unmanage detachAll --deny-settings-mode none
# before each change:
az deployment group what-if -g rg-hc-demo-sea --template-file infra/main.bicep --parameters infra/env/demo.bicepparam
# end of May 2027 (owner decision): delete everything the stack created
az stack group delete -g rg-hc-demo-sea -n hc-demo --action-on-unmanage deleteAll --yes
```

### 4.2 GitHub Actions workflows

| Workflow | Trigger | Steps | Fails when |
|---|---|---|---|
| `ci.yml` | every pull request; push to `main` | **api:** `uv sync --frozen` → `ruff check` → `ruff format --check` → `mypy` → `alembic upgrade head` on a `pgvector/pgvector:0.8.7-pg17` service container → `pytest` (unit, property, integration with RLS). **web:** `pnpm install --frozen-lockfile` → `eslint` → `tsc --noEmit` → `vitest run` → `next build`. **infra:** `az bicep build` + `az bicep lint` on `infra/main.bicep`. **job `evals-smoke`:** only when the PR touches `apps/api/src/homechef/{agent,llm,prompts}/**` or `evals/**`, and nightly on `main` (schedule): OIDC login as `id-hc-demo-github-pr` (no keys), then `uv run hc-evals run --set smoke` of [03 §5.5](03-ai-and-ux.md#5-evals-for-the-demo) (12 cases, ≤ 3 minutes, ≈ $0.50, live Azure OpenAI); excerpt below | any error, any failed test, any failed smoke eval case |
| `deploy.yml` | push to `main` (after `ci` passes); manual `workflow_dispatch` | build and push images (tag = git SHA) → run the migrate job and wait → update `api`, `worker`, `web` → smoke test | any step; a failed smoke test triggers the rollback job |
| `rollback.yml` | manual, input `sha` | point the three apps back to images `hc-api:<sha>` and `hc-web:<sha>` | — |

The `evals-smoke` job is a **required** check on `main`. It skips itself with a job-level `if` when no AI file changed, and GitHub counts a skipped job as passed, so a pull request without AI changes is not blocked. Its LLM calls are written to the CI database, not to the demo's `llm_call`, so the Azure budget (§6.3 layer 4) is the only cap on them; at 12 cases a run, that is ≈ $15/month nightly (open point 8.5).

```yaml
# .github/workflows/ci.yml (excerpt: the evals-smoke job)
on:
  pull_request: {}
  push:
    branches: [main]
  schedule:
    - cron: "0 20 * * *"   # 04:00 Singapore time, nightly on main
permissions:
  id-token: write
  contents: read
jobs:
  ai-changes:
    runs-on: ubuntu-24.04
    outputs:
      ai: ${{ steps.diff.outputs.ai }}
    steps:
      - uses: actions/checkout@v4
        with:
          fetch-depth: 0
      - id: diff
        run: |
          if [ "${{ github.event_name }}" != "pull_request" ]; then echo "ai=true" >> "$GITHUB_OUTPUT"; exit 0; fi
          if git diff --name-only "origin/${{ github.base_ref }}...HEAD" | grep -qE '^(apps/api/src/homechef/(agent|llm|prompts)/|evals/)'; then
            echo "ai=true" >> "$GITHUB_OUTPUT"
          else
            echo "ai=false" >> "$GITHUB_OUTPUT"
          fi
  evals-smoke:
    needs: ai-changes
    if: needs.ai-changes.outputs.ai == 'true' && github.event_name != 'push'
    runs-on: ubuntu-24.04
    timeout-minutes: 10
    services:
      postgres:
        image: pgvector/pgvector:0.8.7-pg17
        env:
          POSTGRES_PASSWORD: ci-only
        ports: ["5432:5432"]
        options: --health-cmd "pg_isready -U postgres" --health-interval 5s --health-retries 20
    env:
      HC_ENV: ci
      HC_LLM_MODE: live
      HC_AOAI_AUTH: entra
      HC_AOAI_BASE_URL: ${{ vars.HC_AOAI_BASE_URL }}
      HC_DATABASE_MIGRATOR_URL: postgresql+psycopg://postgres:ci-only@localhost:5432/postgres
      HC_DATABASE_URL: postgresql+psycopg://postgres:ci-only@localhost:5432/postgres
    defaults:
      run:
        working-directory: apps/api
    steps:
      - uses: actions/checkout@v4
      - uses: astral-sh/setup-uv@v6
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID_PR }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - run: uv sync --frozen
      - run: uv run homechef migrate && uv run homechef seed --demo
      - run: uv run hc-evals run --set smoke --report ../../evals/reports/ci.json
      - uses: actions/upload-artifact@v4
        if: always()
        with:
          name: evals-smoke-report
          path: evals/reports/ci.json
```

In CI the gateway authenticates through the Azure CLI login above (`DefaultAzureCredential` → Azure CLI credential); do not set `AZURE_CLIENT_ID` in this job. Assumes: 02 §7 names the seed command `homechef seed --demo` and 03 §5 accepts a `--report` path; if they name them differently, theirs win. The CI service container runs as the `postgres` superuser, so the RLS test of §2.3 runs in the integration-test job with the `hc_app` role, not here.

```yaml
# .github/workflows/deploy.yml
name: deploy
on:
  push:
    branches: [main]
  workflow_dispatch: {}
permissions:
  id-token: write
  contents: read
concurrency:
  group: deploy-demo
  cancel-in-progress: false
jobs:
  deploy:
    runs-on: ubuntu-24.04
    environment: demo
    env:
      RG: ${{ vars.AZURE_RG }}
      ACR: ${{ vars.ACR_NAME }}
      SHA: ${{ github.sha }}
    steps:
      - uses: actions/checkout@v4
      - uses: azure/login@v2
        with:
          client-id: ${{ vars.AZURE_CLIENT_ID_DEPLOY }}
          tenant-id: ${{ vars.AZURE_TENANT_ID }}
          subscription-id: ${{ vars.AZURE_SUBSCRIPTION_ID }}
      - name: Build and push images (cloud build in ACR)
        run: |
          az acr build -r "$ACR" -t "hc-api:$SHA" --build-arg "HC_GIT_SHA=$SHA" apps/api
          az acr build -r "$ACR" -t "hc-web:$SHA" \
            --build-arg "NEXT_PUBLIC_API_BASE_URL=https://api.${{ vars.PUBLIC_DOMAIN }}" \
            --build-arg "NEXT_PUBLIC_DEMO_MODE=true" apps/web
      - name: Remember the running version for rollback
        run: |
          PREV=$(az containerapp show -g "$RG" -n ca-hc-api --query "properties.template.containers[0].image" -o tsv)
          echo "PREV_IMAGE=$PREV" >> "$GITHUB_ENV"
      - name: Migrate (expand-only migrations)
        run: |
          az containerapp job update -g "$RG" -n caj-hc-migrate --image "$ACR.azurecr.io/hc-api:$SHA"
          EXEC=$(az containerapp job start -g "$RG" -n caj-hc-migrate --query name -o tsv)
          for i in $(seq 1 60); do
            STATUS=$(az containerapp job execution show -g "$RG" -n caj-hc-migrate --job-execution-name "$EXEC" --query properties.status -o tsv)
            [ "$STATUS" = "Succeeded" ] && exit 0
            [ "$STATUS" = "Failed" ] && exit 1
            sleep 10
          done
          exit 1
      - name: Deploy apps
        run: |
          az containerapp update -g "$RG" -n ca-hc-api    --image "$ACR.azurecr.io/hc-api:$SHA" --set-env-vars "HC_GIT_SHA=$SHA"
          az containerapp update -g "$RG" -n ca-hc-worker --image "$ACR.azurecr.io/hc-api:$SHA" --set-env-vars "HC_GIT_SHA=$SHA"
          az containerapp update -g "$RG" -n ca-hc-web    --image "$ACR.azurecr.io/hc-web:$SHA"
      - name: Smoke test
        run: tests/smoke/smoke.sh "https://app.${{ vars.PUBLIC_DOMAIN }}" "https://api.${{ vars.PUBLIC_DOMAIN }}" "$SHA"
      - name: Roll back on failure
        if: failure()
        run: |
          [ -n "${PREV_IMAGE:-}" ] || exit 0
          PREV_SHA="${PREV_IMAGE##*:}"
          az containerapp update -g "$RG" -n ca-hc-api    --image "$ACR.azurecr.io/hc-api:$PREV_SHA"
          az containerapp update -g "$RG" -n ca-hc-worker --image "$ACR.azurecr.io/hc-api:$PREV_SHA"
          az containerapp update -g "$RG" -n ca-hc-web    --image "$ACR.azurecr.io/hc-web:$PREV_SHA"
```

**First deploy (day 2–3, by hand, once):** create the three apps and the job with `az containerapp create` / `az containerapp job create` from the first images. Use `--user-assigned <identity id> --registry-server $ACR.azurecr.io --registry-identity <identity id>`, and Key Vault secret references such as `--secrets "db-url=keyvaultref:https://$KV.vault.azure.net/secrets/hc-database-url,identityref:<identity id>"` with `--env-vars HC_DATABASE_URL=secretref:db-url`. Settings: `api` with `--ingress external --target-port 8000 --min-replicas 1 --max-replicas 3 --scale-rule-name http --scale-rule-type http --scale-rule-http-concurrency 50`; `web` with `--ingress external --target-port 3000 --min-replicas 1 --max-replicas 1`; `worker` with no ingress, min = max = 1; job `caj-hc-migrate` with `--trigger-type Manual --replica-timeout 900 --command homechef --args migrate`. Probes: liveness `GET /healthz`, readiness `GET /readyz` (database reachable and Alembic at head). Then bind the custom domains: `az containerapp hostname add` and `az containerapp hostname bind --validation-method CNAME` (free managed certificate) for `api.<domain>` and `app.<domain>`. From then on the Bicep stack owns these settings.

### 4.3 Smoke test (`tests/smoke/smoke.sh`, ≤ 60 s)

1. `GET https://api.<domain>/readyz` → 200, and the body's `version` equals the deployed SHA.
2. `GET https://app.<domain>/api/health` → 200 (web up and able to reach the api).
3. Redeem the reserved CI access code (§5.4; exempt from the sandbox cap, purged after 1 hour) → `201` and a session cookie.
4. `GET /v1/me` with that cookie → 200, role `owner`, sandbox household present.
5. One chat turn ("What expires this week?") over SSE → at least one text event and the final event within 60 s (event names: [02 §5](02-data-and-api.md#5-api)). This costs ≈ $0.02 per deploy.
6. Open the seeded worker's Sathi Link (`GET /v1/sathi/{token}/day`) → 200, no pay fields in the body.

### 4.4 Rollback and hand deploy

- **Image rollback:** run `rollback.yml` with the last good SHA (`az acr repository show-tags -n $ACR --repository hc-api --orderby time_desc --top 5`). Migrations are **expand-only** during the demo period (add columns and tables; never drop or rename in the same release), so an older image always works with the newer schema.
- **Bad data or a destructive migration:** point-in-time restore (§6.6), then the demo reset (02 §7).
- **CI is broken, deploy by hand** (from WSL, signed in with `az login`; the same commands as `deploy.yml`):

```bash
SHA=$(git rev-parse --short HEAD); source infra/bootstrap/names.env
az acr build -r crhcdemo$SFX -t hc-api:$SHA apps/api      # cloud build: no local Docker needed
az acr build -r crhcdemo$SFX -t hc-web:$SHA --build-arg NEXT_PUBLIC_API_BASE_URL=https://api.<domain> apps/web
az containerapp job update -g rg-hc-demo-sea -n caj-hc-migrate --image crhcdemo$SFX.azurecr.io/hc-api:$SHA
az containerapp job start  -g rg-hc-demo-sea -n caj-hc-migrate      # wait for Succeeded in the portal
for app in ca-hc-api ca-hc-worker; do az containerapp update -g rg-hc-demo-sea -n $app --image crhcdemo$SFX.azurecr.io/hc-api:$SHA; done
az containerapp update -g rg-hc-demo-sea -n ca-hc-web --image crhcdemo$SFX.azurecr.io/hc-web:$SHA
tests/smoke/smoke.sh https://app.<domain> https://api.<domain> $SHA
```

- **Azure OpenAI auth breaks on demo day:** emergency only. Re-enable keys (`az resource update --ids $AOAI_ID --set properties.disableLocalAuth=false`), store key 1 as Key Vault secret `hc-aoai-api-key`, set `HC_AOAI_AUTH=key` with `HC_AOAI_API_KEY=secretref:...`. Disable keys again after the event and regenerate both keys.


## 5. Auth and judge access

### 5.1 Decision: access codes that open a private sandbox

Judges sign in with an **access code** only: no phone, no email, no password (canon P4 §11.12). A code opens a **private sandbox**, which is a fresh copy of the global demo household (02 §7). An ephemeral account owns the sandbox; it has no identity and lives in an 8-hour cookie session. Why: it is the simplest secure option. There is no email provider to set up (Azure Communication Services Email is retiring), judges do not wait for mail, the app holds no personal data about judges, and judges cannot see each other's data. Rejected: email one-time codes (adds a third-party email processor and a mail delay); shared seeded demo accounts (judges would overwrite each other's data).

### 5.2 Flow

```mermaid
sequenceDiagram
  participant J as Judge browser
  participant W as web (app.domain)
  participant A as api (api.domain)
  participant DB as PostgreSQL
  J->>W: open https://app.domain
  W-->>J: demo notice and access-code form
  J->>A: POST /v1/demo/access with code and notice version
  A->>A: rate limit per IP, normalise code, HMAC-SHA-256
  A->>DB: find active code, check expiry, revocation and sandbox count
  A->>DB: clone the demo household into a new sandbox (02 section 7)
  A->>DB: write consent_record (acknowledged) and auth_session (hash only)
  A-->>J: 201 and Set-Cookie __Host-hc_session (HttpOnly, Secure, SameSite=Lax, 8 h)
  J->>A: GET /v1/me with the cookie and X-HC-Client header
  A-->>J: member, role owner, household, demo flags
  Note over J,A: Every request binds household, member and role inside the DB transaction (RLS)
```

Assumes: [02 §5](02-data-and-api.md#5-api) defines `POST /v1/demo/access` (body `{code, notice_version}`), `POST /v1/demo/switch-member` (body `{member_id}`), `POST /v1/demo/sign-out` and `GET /v1/me`. It also defines the tables `demo_access_code`, `demo_sandbox` and `auth_session`. This part owns their security rules (below).

### 5.3 Sessions, cookies and CSRF

| Rule | Value |
|---|---|
| Hostnames | `app.<domain>` (web) and `api.<domain>` (api) under one registered domain, so they are the **same site** and `SameSite=Lax` cookies are sent on the web app's `fetch` calls (`credentials: "include"`). The default `*.azurecontainerapps.io` names are on the Public Suffix List and would make the cookie cross-site. Locally `localhost:3000` → `localhost:8000` is also same-site |
| Session token | 32 random bytes (`secrets.token_urlsafe(32)`); the cookie carries the token, the database stores only its SHA-256 in `auth_session` with `expires_at = created_at + 8 h` (absolute, `HC_SESSION_TTL_HOURS`) |
| Cookie | `__Host-hc_session`: `HttpOnly; Secure; SameSite=Lax; Path=/`, no `Domain` attribute (host-only on `api.<domain>`) |
| Sign-out | deletes the `auth_session` row and clears the cookie; the sandbox stays until the purge (02 §6) |
| CSRF | every state-changing request must carry an `Origin` equal to `HC_WEB_ORIGIN` **and** the header `X-HC-Client: web` (canon P3 §9.4); otherwise `403 csrf_rejected` |
| CORS | `Access-Control-Allow-Origin: https://app.<domain>` (exact), `Allow-Credentials: true`, methods `GET, POST, PATCH, DELETE`, headers `Content-Type, X-HC-Client, Last-Event-ID` |
| Request context | the session gives `(household_id, member_id, member_role)`; the api runs `SET LOCAL` for them at the start of every transaction, so RLS applies (GUC names: 02 §2) |
| Rendering | authenticated screens call the api from the browser. Assumes: 03 renders them as client components, because the web server cannot read an api-host cookie |

### 5.4 Roles in the demo

| Role (canon P3 §9.1) | How a judge gets it | Can do | Cannot do |
|---|---|---|---|
| `owner` (employer) | redeem an access code | everything in the sandbox: chat, approve grocery lists and salary, attendance, create and revoke the Sathi Link | — |
| `adult` (family member) | **"Switch person"** menu in the sandbox → `POST /v1/demo/switch-member` to the seeded family member; the session is re-bound, no new sign-in | family tasks, meal plan, grocery list, chat | staff pay, attendance edits, Sathi Link management (no `staff.links_manage` grant in the seed) |
| `helper_link` (worker) | open the Sathi Link (§5.5) | Day Sheet, tick tasks, preset requests, Ask Sathi | any employer route; pay data never leaves over a link |
| `system` | background jobs | jobs of 02 §6 | — |

### 5.5 The worker's Sathi Link (no account)

- **Create:** the owner taps **Share Sathi Link** on the worker's page. This needs the employer attestation of canon P4 §11.8, which is pre-filled in the demo seed. `POST …/staff/{sid}/access-links` returns the raw link **once**, as a URL and a QR code: `https://app.<domain>/s/<token>`. The judge scans it with a phone.
- **Token:** 128 random bits, base64url (22 characters). The database stores only `SHA-256(token)` in `staff_access_link.token_hash`. Lookup goes through `app.resolve_sathi_link(hash)`, which returns the scopes `day.view`, `tasks.update`, `requests.create` and the `ask_sathi` flag (canon P3 §9.2). The token is an **opaque random value, not a signed token**: revocation needs a database check anyway, and an opaque value carries no data if it leaks.
- **Expiry and revocation:** default 7 days (maximum 30, a database CHECK); in the demo it also dies with its sandbox (purge). The owner can revoke it at any time (`DELETE …/access-links/{lid}`); the worker's **Stop** button revokes it too.
- **Transport:** token in the path, no cookies (`credentials: "omit"`), `Referrer-Policy: no-referrer`, `Cache-Control: no-store`, `X-Robots-Tag: noindex`; 60 requests per minute per token; Ask Sathi limits as in canon P3 §7.3. Logs show only the route template and the link ID (§6.5).
- **No surveillance:** the link sends no location, camera, contacts or device fingerprint; the web page asks for no browser permission.

### 5.6 Access codes

| Item | Rule |
|---|---|
| Format | 12 characters Crockford base32 in 3 groups, `HC7K-2M9Q-XW4D` (60 bits); input is upper-cased, `O`→`0`, `I`/`L`→`1`, dashes ignored |
| Storage | `HMAC-SHA-256(HC_APP_HMAC_KEY, normalised code)`; the raw code is printed once by the CLI |
| Kinds | `judge` (max 20 sandboxes each, expires 2027-05-31, inside every budget), `presenter` (stage demos: exempt from the per-sandbox and daily caps, not from the monthly cap), `ci` (smoke tests: its sandboxes are purged after 1 hour) |
| Brute force | redemption limited to 5 per minute and 20 per hour per IP (§6.2); with 60-bit codes, guessing is not practical |
| Commands | `uv run homechef demo codes create --kind judge --label jan-judges-1 --max-sandboxes 20 --expires 2027-05-31`; `… codes list`; `… codes revoke <id>` (run as a Container Apps job execution or from WSL with the migrator URL) |

### 5.7 What judges receive (submission form, pitch deck appendix, video description)

1. **URL:** `https://app.<domain>` (works on a laptop and a phone; current Chrome, Edge, Safari, Firefox).
2. **Access codes:** three `judge` codes (up to 60 sandboxes). The `presenter` and `ci` codes stay private.
3. **"Try it in 10 minutes"** (one page): enter a code → read the demo notice → flow (a) ask "Plan dinners for 3 days from what is in my fridge" and approve the grocery list → flow (b) open **Staff → Share Sathi Link**, scan the QR code with your phone, tick a task, ask Sathi a cooking question → flow (c) open **Today** for the morning brief, then **Staff → Pay** and approve the calculated salary. The detailed script is [03 §8](03-ai-and-ux.md#8-demo-script).
4. **Facts:** all data is fictional; your sandbox is private and deleted 24 hours after your last activity (at most 7 days); the demo sends no email, SMS or messages.
5. **Contact:** a support email for the competition period.


## 6. Security, privacy and spend caps

### 6.1 Baseline

| Area | Rule |
|---|---|
| Data | **Synthetic only** (canon P4 §11.12): fictional names, no real photos, phone numbers or emails in the seed. No production data or keys ever enter `hc-demo` |
| Real-data guard | the api rejects chat, notes and Ask Sathi text that contains an email address, a possible phone number (`phonenumbers`) or a Luhn-valid card number: `422 pii_detected`. 03 owns the message shown to the user |
| HTTPS | Container Apps ingress with `allowInsecure: false` (HTTP is redirected), managed TLS certificates, HSTS (§6.2). TLS also between apps and PostgreSQL (`sslmode=require`; the server's `require_secure_transport` stays on) |
| Database access | public endpoint with the firewall rule "Allow Azure services" plus a temporary rule for your IP during setup (delete it after day 1 and add it back only when you need it). The `hcadmin` password lives only in Key Vault. The app uses `hc_app` (RLS, `NOBYPASSRLS`). Gap: any Azure customer's service may reach the port, so strong passwords and TLS carry the protection until the VNet returns in R1.0 (§1.2) |
| Identities | `id-hc-demo-backend`: AcrPull, Key Vault Secrets User, Cognitive Services OpenAI User. `id-hc-demo-web`: AcrPull, Key Vault Secrets User. `id-hc-demo-github`: Contributor on the resource group, AcrPush (cannot assign roles). `id-hc-demo-github-pr`: Cognitive Services OpenAI User only. Automation account (system identity): Cognitive Services Contributor on the Azure OpenAI resource only |
| Azure OpenAI | keys disabled (`disableLocalAuth`), Entra ID only, `store=false` on every call (03 §3), no fine-tuning, no files |
| Containers | non-root user, read-only root file system where the framework allows, images rebuilt on every deploy from pinned bases; `pip-audit` (Python) and `pnpm audit --prod` (web) run in CI as warnings |
| Repository | private; `gitleaks` in pre-commit; branch protection on `main` |

### 6.2 Secure headers and rate limits

Headers (the api sets them in middleware; the web sets them in `next.config.ts` `headers()`):

| Header | Value |
|---|---|
| `Strict-Transport-Security` | `max-age=31536000; includeSubDomains` |
| `Content-Security-Policy` (web) | `default-src 'self'; script-src 'self' 'nonce-<per-request>'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; connect-src 'self' https://api.<domain>; font-src 'self'; frame-ancestors 'none'; base-uri 'none'; form-action 'self'; object-src 'none'; manifest-src 'self'; worker-src 'self'` |
| `Content-Security-Policy` (api) | `default-src 'none'; frame-ancestors 'none'` |
| `X-Content-Type-Options` | `nosniff` |
| `Referrer-Policy` | `strict-origin-when-cross-origin`; `no-referrer` on `/s/*` and `/v1/sathi/*` |
| `Permissions-Policy` | `camera=(), microphone=(), geolocation=(), payment=(), usb=()` |
| `Cross-Origin-Opener-Policy` | `same-origin` |
| SSE responses | `Content-Type: text/event-stream`, `Cache-Control: no-cache`, `X-Accel-Buffering: no`, no compression, `: ping` comment every 15 s (the ingress cuts any request at 240 s) |

Rate limits are kept in PostgreSQL (canon I-8), so they hold across api replicas. One fixed-window counter per key; IP addresses are HMAC-hashed in the key. Assumes: 02 §2 defines an `UNLOGGED` table `app.rate_limit_bucket (bucket_key text, window_start timestamptz, hits int, PRIMARY KEY (bucket_key, window_start))`, purged hourly. Over the limit → `429 rate_limited` with `Retry-After`.

```sql
INSERT INTO app.rate_limit_bucket (bucket_key, window_start, hits)
VALUES ($1, date_trunc('minute', now()), 1)
ON CONFLICT (bucket_key, window_start)
DO UPDATE SET hits = app.rate_limit_bucket.hits + 1
RETURNING hits;
```

| Key | Limit |
|---|---|
| Access-code redemption, per IP | 5 per minute, 20 per hour |
| Any api request, per IP | 300 per minute |
| Any api request, per session | 120 per minute |
| Chat turns (`POST …/messages`), per session | 6 per minute and 1 open stream at a time |
| Sathi Link, per token | 60 per minute (Ask Sathi: canon P3 §7.3) |
| New sandboxes, whole demo | 200 per day (stops a scripted code abuse) |

### 6.3 LLM spend caps

Budgets in Azure **never stop resources**, and their cost data arrives 8–24 hours late. So the real caps are in the api, and Azure is the backstop:

| Layer | Speed | What it does |
|---|---|---|
| 1. api budget check | before every LLM call | The gateway sums today's usage from `llm_call` (Assumes: 02 §2 gives `llm_call` the columns `household_id`, `created_at`, `total_tokens`, `cost_usd` and an index on `(household_id, created_at)`). Limits: per sandbox per UTC day `HC_LLM_MAX_TOKENS_PER_SANDBOX_DAY` = 600,000 tokens and `HC_LLM_BUDGET_SANDBOX_DAILY_USD` = $1.50 (≈ 40 chat turns plus 3 meal plans); whole demo per UTC day $20; whole demo per calendar month $250. Over a limit → the call is not made; the route returns `429 llm_budget_exhausted` and 03 shows a friendly card. Deterministic screens (Day Sheet, pay, attendance, lists) keep working |
| 2. Deployment capacity | per minute | Small TPM capacity per deployment, so a runaway loop gets `429` from Azure instead of a big bill: `hc-gpt62-sol` 150K TPM, `hc-gpt61-terra` 100K (it is also the chat fallback), `hc-gpt6-luna` 50K. At the worst case (150K TPM of `hc-gpt62-sol` input, $2.00 per 1M) the brake allows ≈ $18/hour, and layer 1 stops it within the day |
| 3. Platform limits | static | `api` max 3 replicas, `worker` max 1, `web` max 1; Log Analytics daily cap 0.3 GB |
| 4. Budget + kill switch | hours–a day | `budget-hc-demo` $300/month: email and phone push at 50% and 80% actual and at 100% forecast. At **100% actual**, the action group also starts the runbook `Stop-DemoSpend`, which turns off public network access on the Azure OpenAI resource. Every LLM call then fails fast; the app shows "AI is paused" and all deterministic flows keep working. You turn it back on by hand after checking the cause |

```powershell
# infra/runbooks/Stop-DemoSpend.ps1 (Automation account, PowerShell 7.4, system-assigned identity)
param([object] $WebhookData)
Connect-AzAccount -Identity | Out-Null
$aoaiId = Get-AutomationVariable -Name 'AoaiResourceId'
$body = '{"properties":{"publicNetworkAccess":"Disabled"}}'
Invoke-AzRestMethod -Method PATCH -Path "$aoaiId`?api-version=2024-10-01" -Payload $body | Out-Null
Write-Output "Azure OpenAI public network access disabled at $(Get-Date -AsUTC -Format o)"
```

Turn the LLM back on: `az resource update --ids $AOAI_ID --set properties.publicNetworkAccess=Enabled`.

The budget also counts the CI eval runs and the owner's development calls, which do not pass the demo's `llm_call` caps (§4.2); 03 §1's January estimate (≈ $42 of demo traffic) leaves room for them inside $300.

Differs: 03 §1.1 sets each deployment's capacity to the quota tier's default (250K TPM); this part sets lower capacities as a spend brake (layer 2) and raises them only before live presentations (open point 8.4). The integrator picks one; this part recommends the lower capacities.

### 6.4 Azure OpenAI content filters

- Filters stay **on**. The two custom guardrail policies of [03 §3.5](03-ai-and-ux.md#3-prompts-safety-and-conversation-state) (`hc-guard-employer`, `hc-guard-sathi`) start from Microsoft's `DefaultV2` and only move thresholds, which any customer may do without approval (research R3 §5.1). 03 owns the settings; this part creates and attaches them. Do not ask for "modified content filters" (filters off or annotate-only): that needs Microsoft approval, and the demo does not need it.
- **Attachment:** `hc-guard-employer` is the default policy of all three deployments (`raiPolicyName`, §4.1). The gateway sends the header `x-policy-id: hc-guard-sathi` on every `staff_chat` call, including its fallback to `hc-gpt6-luna`. If the day-1 policy check (§3 step 6) shows that the header is not honoured, attach `hc-guard-sathi` to `hc-gpt61-terra` instead and drop the header (03 §3.5).

```bicep
// infra/modules/guardrails.bicep: the two policies of 03 §3.5 (verify the property names against the API version at build)
param aoaiName string

resource aoai 'Microsoft.CognitiveServices/accounts@2024-10-01' existing = {
  name: aoaiName
}

// Thresholds: 'Low' blocks low, medium and high. 'High' blocks only high. Order: [prompt, completion]
var policies = {
  'hc-guard-employer': { hate: ['Medium', 'Medium'], sexual: ['Low', 'Low'], violence: ['Medium', 'Medium'], selfharm: ['High', 'Medium'] }
  'hc-guard-sathi': { hate: ['Medium', 'Medium'], sexual: ['Low', 'Low'], violence: ['High', 'Medium'], selfharm: ['High', 'Medium'] }
}

func harm(name string, sev string, src string) object => {
  name: name
  enabled: true
  blocking: true
  severityThreshold: sev
  source: src
}

@batchSize(1)
resource guard 'Microsoft.CognitiveServices/accounts/raiPolicies@2024-10-01' = [for p in items(policies): {
  parent: aoai
  name: p.key
  properties: {
    basePolicyName: 'Microsoft.DefaultV2'
    mode: 'Blocking'
    contentFilters: [
      harm('Hate', p.value.hate[0], 'Prompt')
      harm('Hate', p.value.hate[1], 'Completion')
      harm('Sexual', p.value.sexual[0], 'Prompt')
      harm('Sexual', p.value.sexual[1], 'Completion')
      harm('Violence', p.value.violence[0], 'Prompt')
      harm('Violence', p.value.violence[1], 'Completion')
      harm('Selfharm', p.value.selfharm[0], 'Prompt')
      harm('Selfharm', p.value.selfharm[1], 'Completion')
      { name: 'Jailbreak', enabled: true, blocking: true, source: 'Prompt' }
      { name: 'Indirect Attack', enabled: false, blocking: false, source: 'Prompt' }
      { name: 'Protected Material Text', enabled: true, blocking: true, source: 'Completion' }
      { name: 'Protected Material Code', enabled: true, blocking: false, source: 'Completion' }
    ]
  }
}]
```

- The gateway never retries a request that the content filter blocked and never fails over to another deployment because of it (research R1 §5.2). It logs the filter category and request ID, never the text. How a blocked request appears to the user is owned by [03 §3](03-ai-and-ux.md#3-prompts-safety-and-conversation-state).
- Known false-positive risk: Microsoft's violence category lists "domestic servitude". Worker-related phrasing is part of the eval set (03 §5).

### 6.5 Logging without personal data

| Rule | How |
|---|---|
| No message content, tool arguments with free text, names, notes or Sathi chat in logs or traces | structured JSON logs with an allow-list of fields (`event`, `route`, `household_id`, `sandbox_id`, `trace_id`, `status`, `duration_ms`, counts); `OTEL_INSTRUMENTATION_GENAI_CAPTURE_MESSAGE_CONTENT=false` |
| No Sathi tokens, access codes, cookies or `Authorization` values | Uvicorn access log off; the api logs the **route template** (`/v1/sathi/{token}/day`) and the link ID; an OpenTelemetry span processor removes `url.full`, `url.path` and `url.query` and writes the template to `http.route`; the web logs no URLs under `/s/` |
| IP addresses | only in rate-limit keys (HMAC-hashed) and in Application Insights `client_IP`, which Application Insights masks to `0.0.0.0` by default — keep the default |
| Pseudonymous IDs are allowed | `household_id`, `sandbox_id`, `member_id`, `link_id` (UUIDs) |
| Retention | 7 days per table, as the canon asks for demo logs: `az monitor log-analytics workspace table update -g rg-hc-demo-sea --workspace-name log-hc-demo-sea -n <table> --retention-time 7` for `ContainerAppConsoleLogs_CL`, `ContainerAppSystemLogs_CL`, `AppRequests`, `AppDependencies`, `AppTraces`, `AppExceptions`, `AppMetrics`, `AppAvailabilityResults` (verify on day 1 that 7 days is accepted; otherwise keep the workspace default of 30 days) |
| No browser telemetry SDK | the web sends no client-side telemetry and sets no tracking cookies (only the session cookie, so no cookie banner) |

### 6.6 Backups, restore and demo reset

- **Automated backups:** 7 days of point-in-time restore (the Azure minimum; the canon wants 1 day for the demo — a documented deviation, harmless because all data is synthetic), locally redundant, no geo-backup.
- **Restore** (creates a new server, ≈ 15–30 minutes):

```bash
az postgres flexible-server restore -g rg-hc-demo-sea -n psql-hc-demo-$SFX-r1 \
  --source-server psql-hc-demo-$SFX --restore-time "2027-01-12T08:00:00Z"
# then: allow-list the extensions on the new server, update the two Key Vault secrets to the new host,
# run `az containerapp update` for api, worker and the migrate job (new revision reads the secrets), smoke test
```

- **Demo reset** (re-seed the template household, purge sandboxes, keep access codes) is owned by [02 §7](02-data-and-api.md#7-seed-and-demo-data). Run it as an execution of the migrate job with `--command homechef --args "demo reset --yes"`.

### 6.7 Demo privacy notice (replaces the canon text, which named the old LLM provider)

Shown once before the sandbox opens, recorded as `consent_record` (`purpose = core_service`, `action = acknowledged`, `legal_basis = legitimate_interests`, `jurisdiction = baseline`, `notice_version = demo-en-baseline-2027-01-10`):

> This is a demonstration of HomeChef AI with fictional households. Please do not enter real personal information about yourself or anyone else. What you type is sent to Microsoft Azure OpenAI to produce replies. Stored data stays in Microsoft's Southeast Asia region, but a reply may be computed in another Azure region. Microsoft does not use what you type to train models, but it may keep content flagged as abusive for a limited time for abuse monitoring. Your sandbox and everything in it are deleted 24 hours after your last activity, and at the latest 7 days after you start. We keep technical logs for up to 30 days to keep the service secure.

Processing register: one `competition_demo` row with the processor `microsoft_azure` (hosting and Azure OpenAI); controller until a company exists: Md. Mahmudul Hasan. The demo privacy assessment (canon P4 §11.4) is signed by Md. Mahmudul Hasan before the submission.


## 7. Observability

### 7.1 OpenTelemetry to Application Insights

All three services export traces, metrics and logs to `appi-hc-demo-sea` when `APPLICATIONINSIGHTS_CONNECTION_STRING` is set. Locally and in CI it is empty, so nothing is exported. One trace ID covers one user turn: web request → api → LangGraph nodes → tools → LLM gateway calls → jobs it enqueues. The trace ID is also written to `llm_call.trace_id` (02).

```python
# apps/api/src/homechef/core/telemetry.py — call once at process start (api, worker, CLI)
import os

from azure.monitor.opentelemetry import configure_azure_monitor
from opentelemetry import metrics
from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
from opentelemetry.instrumentation.psycopg import PsycopgInstrumentor


def init_telemetry() -> None:
    conn = os.environ.get("APPLICATIONINSIGHTS_CONNECTION_STRING", "")
    if not conn:
        return
    # Sathi routes are excluded from automatic HTTP spans: OTEL_PYTHON_FASTAPI_EXCLUDED_URLS=v1/sathi/
    configure_azure_monitor(connection_string=conn, logger_name="homechef", enable_live_metrics=False)
    PsycopgInstrumentor().instrument()
    HTTPXClientInstrumentor().instrument()


meter = metrics.get_meter("homechef.llm")
LLM_TOKENS = meter.create_counter("hc.llm.tokens", unit="{token}")
LLM_COST = meter.create_counter("hc.llm.cost_usd", unit="USD")
LLM_CALLS = meter.create_counter("hc.llm.calls", unit="{call}")
LLM_DURATION = meter.create_histogram("hc.llm.duration", unit="ms")
JOB_RUNS = meter.create_counter("hc.jobs.runs", unit="{run}")
```

```typescript
// apps/web/instrumentation.ts — Node.js runtime only; the browser sends no telemetry
export async function register(): Promise<void> {
  const connectionString = process.env.APPLICATIONINSIGHTS_CONNECTION_STRING;
  if (process.env.NEXT_RUNTIME !== "nodejs" || !connectionString) return;
  const { useAzureMonitor } = await import("@azure/monitor-opentelemetry");
  useAzureMonitor({
    azureMonitorExporterOptions: { connectionString },
    instrumentationOptions: {
      http: {
        enabled: true,
        ignoreIncomingRequestHook: (req) => (req.url ?? "").startsWith("/s/"),
      },
    },
  });
}
```

Sathi requests still get one manual span `sathi.request` with `http.route` (the template), `hc.link_id` and the status code, never the token. Container Apps console and system logs go to the same workspace (tables `ContainerAppConsoleLogs_CL`, `ContainerAppSystemLogs_CL`).

### 7.2 LLM usage metrics per route

The gateway records every call twice: one `llm_call` row (02; the cost system of record, used by the budgets in §6.3) and the metrics below (dashboards and alerts). Assumes: 03 §1 gives each call a `route` name and a price table per deployment for `cost_usd`.

| Metric | Type | Attributes | Answers |
|---|---|---|---|
| `hc.llm.tokens` | counter | `route`, `deployment`, `token_type` (`input`, `cached_input`, `cache_write`, `output`, `reasoning`), `code_kind` (`judge`, `presenter`, `ci`, `dev`) | tokens per route and per day; cache-hit ratio = `cached_input` / `input` |
| `hc.llm.cost_usd` | counter | `route`, `deployment`, `code_kind` | spend per route and per day, against the caps |
| `hc.llm.duration` | histogram (ms) | `route`, `deployment`, `phase` (`ttft`, `total`) | time to first token p50/p95 for chat; total latency per route |
| `hc.llm.calls` | counter | `route`, `deployment`, `outcome` (`ok`, `rate_limited`, `timeout`, `server_error`, `content_filter`, `budget_blocked`, `invalid_request`), `fallback` (`true`/`false`) | error rate per route; filter hits; failovers |
| `hc.jobs.runs` | counter | `job`, `outcome` | worker alive; morning brief ran |

Every LLM call also has a span `gen_ai.chat` with the OpenTelemetry GenAI attributes (`gen_ai.operation.name`, `gen_ai.request.model`, `gen_ai.response.model`, `gen_ai.usage.input_tokens`, `gen_ai.usage.output_tokens`) plus `hc.route`, `hc.cached_tokens`, `hc.cost_usd`, `hc.outcome`. No prompt or completion text is recorded (§6.5).

One Azure Workbook `HomeChef demo` (saved from the portal into `infra/workbooks/demo.json`): requests and 5xx per app; chat time to first token p50/p95; LLM tokens and cost by route per day; LLM outcomes; sandboxes created per day; job runs.

### 7.3 The five alerts that matter for the demo

All alerts go to the action group `ag-hc-demo-owner` (email + Azure mobile app push). Budget alerts are separate (§6.3). Assumes: 02 §6 adds a periodic job `ops.heartbeat` every 5 minutes that only records `hc.jobs.runs`.

| # | Alert | Type, frequency | Condition | Severity |
|---|---|---|---|---|
| A1 | Demo is down | metric alert on the availability test | availability < 100% from both locations for 2 consecutive runs (20 min) | Sev 1 |
| A2 | API errors | log search, 15 min | ≥ 10 responses with status ≥ 500 and > 5% of requests in 15 min | Sev 2 |
| A3 | LLM failing | log search, 15 min | ≥ 10 calls `rate_limited`/`timeout`/`server_error`, or ≥ 5 `content_filter`, in 15 min | Sev 2 |
| A4 | LLM spend high | log search, 15 min | today's `hc.llm.cost_usd` > $16 (80% of the daily demo cap) | Sev 2 |
| A5 | Worker stalled | log search, 15 min | no `ops.heartbeat` run in 30 min (no morning brief, no purge) | Sev 2 |

```kusto
// A2
AppRequests
| where TimeGenerated > ago(15m) and AppRoleName == "homechef-api"
| summarize total = count(), failed = countif(toint(ResultCode) >= 500)
| where failed >= 10 and failed * 100.0 / total > 5
// A3
AppMetrics
| where TimeGenerated > ago(15m) and Name == "hc.llm.calls"
| extend outcome = tostring(Properties["outcome"])
| summarize failures = sumif(Sum, outcome in ("rate_limited", "timeout", "server_error")), filtered = sumif(Sum, outcome == "content_filter")
| where failures >= 10 or filtered >= 5
// A4
AppMetrics
| where TimeGenerated > startofday(now()) and Name == "hc.llm.cost_usd"
| summarize usd = sum(Sum)
| where usd > 16
// A5
AppMetrics
| where TimeGenerated > ago(30m) and Name == "hc.jobs.runs" and tostring(Properties["job"]) == "ops.heartbeat"
| summarize runs = count()
| where runs == 0
```


## 8. Open points

Owner decisions for this part. Each has a recommended default: if no answer comes, build with the default. 00 collects them with the other parts' open points.

| # | Decision | Options | Recommended default | Needed by |
|---|---|---|---|---|
| 8.1 | Public domain for `app.` and `api.` (same-site cookies, §5.3) | (a) buy a new short domain at any registrar, ≈ $10–20/year; (b) use a subdomain of a domain you already own (`app.demo.<yours>`, `api.demo.<yours>`) | (a), a neutral name without the competition's name; DNS hosted in Azure DNS (§3 step 12) | day 1 (Thu 10 Dec) |
| 8.2 | PostgreSQL size if Burstable B1ms is not offered in `southeastasia` (§3 step 10) | (a) General Purpose `Standard_D2ds_v5` in `southeastasia`, ≈ $130–150/month compute (verify in the price list) instead of $19; (b) B1ms in another Asian region (breaks owner decision 3); (c) PostgreSQL in a container (no managed backups or restore) | (a): stays in the region and keeps point-in-time restore; scale down to Burstable as soon as it is offered | day 1 |
| 8.3 | Spend limits | (a) budget $300/month, api caps $20/day and $250/month for the LLM (§6.3); (b) tighter: $150 budget, $100/month LLM; (c) looser for live events | (a); before the semi-final and the Grand Finale, raise the daily cap for the `presenter` code only | before deploy (Fri 18 Dec) |
| 8.4 | Model capacity (TPM) per deployment (§6.3 layer 2) | (a) small capacities as a spend brake: `hc-gpt62-sol` 150K, `hc-gpt61-terra` 100K, `hc-gpt6-luna` 50K; (b) the quota tier's default (250K per model, 03 §1.1) | (a) for daily traffic; set (b) by Bicep parameter one day before a live presentation, back to (a) after it | first deploy |
| 8.5 | Nightly evals on `main` (§4.2) | (a) nightly, ≈ $0.50 a night ≈ $15/month; (b) only on pull requests; (c) weekly | (a) until the submission (10 Jan), then (c) until the semi-final | week 2 |
| 8.6 | Judge access codes (§5.6, §5.7) | (a) 3 shared `judge` codes, 20 sandboxes each; (b) one code per judge, if the organisers give a judge list; (c) one public code on the submission page | (a); switch to (b) if a judge list arrives; never (c) | submission (10 Jan) |
| 8.7 | Sandbox lifetime | (a) deleted 24 h after the last activity, at most 7 days; (b) kept until 31 May so judges can return | (a); a judge who returns redeems the code again and gets a fresh sandbox | week 3 |
| 8.8 | Log retention | (a) 7 days per table (canon demo rule, §6.5); (b) the workspace default of 30 days | (a) if Azure accepts 7 days for every table on day 1; else (b), and the privacy notice already says "up to 30 days" | day 1 |
| 8.9 | Support contact for judges (§5.7 item 5) | (a) a dedicated mailbox at a free provider; (b) a forwarding address on the domain of 8.1 | (b), forwarding to the owner's mailbox, so the owner's private address stays out of the submission | submission |
| 8.10 | Paying for Azure | (a) Pay-As-You-Go with a credit card (§3 step 1); (b) apply for startup or sponsorship credits as well | (a) now; (b) in parallel. Before moving the subscription to a credit offer, confirm that the offer has GPT-6 quota (unverified; research R1 §2.3) | day 1 |
| 8.11 | End of the demo environment | (a) delete the whole stack on 31 May 2027 (§4.1, tag `delete-after`); (b) keep it as the base of `hc-prod` | (a); a product environment starts from the Bicep code with VNet and private endpoints (§1.2), not from the demo resources | after 6 May 2027 |
