# Deploying HomeChef AI to Azure

Owner: Md. Mahmudul Hasan. Region: **Southeast Asia (`southeastasia`)** for every resource.

HomeChef runs as **one container** on Azure Container Apps, and the image holds the API and the web pages.
- **Data** lives in **Azure Cosmos DB for NoSQL**, so it survives redeploys and restarts.
- **The AI** comes from **Azure OpenAI**.
- **Every setting is optional:** without Cosmos settings the app uses a local SQLite file, which is reset when the container is replaced; without AI settings it uses fake AI.

> **How the store works.** Cosmos DB is the system of record: every change is written to Cosmos DB before it is accepted, and at startup the app loads all documents into a local working copy for its queries. Because the working copy belongs to one process, **run at most one replica** (`--max-replicas 1`). Scaling to zero (`--min-replicas 0`) is safe: every start reloads the data from Cosmos DB.

## The live deployment (since 2026-12-17)

**Site for judges and users:** https://blue-mud-04657e000.5.azurestaticapps.net. The employer pages need the demo passcode; the Sathi link from the Staff page does not.

**The pages and the API live in two places:**
- The web pages are on **Azure Static Web Apps (Free plan)**, so they load at once even while the API sleeps.
- The API runs on Azure Container Apps at https://homechef.whitebeach-10f5e59c.southeastasia.azurecontainerapps.io. That address also serves the same pages, as a fallback.
- When the API has scaled to zero, the pages show **"Waking up HomeChef…"** with a seconds counter until it answers (`WakeNotice` in the web app). They also check again when a visitor returns after more than 4 quiet minutes.

The app reuses the Azure OpenAI, Cosmos DB and registry that already existed in the subscription's `ainvio` resource group, so it adds no new idle cost. Everything new is in its own group, `rg-homechef`: the container app, its environment and the static web app.

| What | Name | Resource group | Notes |
|---|---|---|---|
| Container app (the API) | `homechef` | `rg-homechef` (new) | **0.5 vCPU / 1 GiB** since 2026-12-17 (was 0.25 / 0.5; measured locally, the app itself starts in 9–11 s instead of 14), 0–1 replicas, single revision mode, ingress on port 8000 |
| Static web app (the pages) | `homechef-web` | `rg-homechef` (new) | **Free** plan, region **East Asia**. Static Web Apps is not offered in Southeast Asia; the pages are served from Azure's global edge anyway |
| Container Apps environment | `homechef-env` | `rg-homechef` (new) | Consumption only, `--logs-destination none` |
| Azure OpenAI | `ragainvio` | `ainvio` (existing, shared) | Deployments **`gpt-6.2-sol`** (strong) and **`gpt-6-luna`** (fast). Their names are the model names, not `hc-chat` / `hc-fast` |
| Cosmos DB for NoSQL | `ainviocosmosdb` | `ainvio` (existing, shared) | **Serverless**; database `homechef`, container `items` |
| Container registry | `ainviotamregistry` | `ainvio` (existing, shared) | Basic; repository `homechef`, tags `<commit>-<yyyyMMdd-HHmm>` |

**Secrets in the app:** `aoai-key`, `cosmos-key`, `admin-key` (the same value as `ADMIN_KEY` in `.env`), `demo-passcode` (the owner has it), and the registry password that `az` stored. **Settings:** `LLM_MODE=azure`, `LLM_BUDGET_USD=3.00`, `LLM_DAILY_CALL_CAP=400`, `LLM_REASONING_EFFORT=low`, `DEMO_TIMEZONE=UTC`, `COSMOS_DATABASE=homechef`, `COSMOS_CONTAINER=items`, `CORS_ORIGINS=https://blue-mud-04657e000.5.azurestaticapps.net` (the API accepts browser calls only from the static pages), `DEMO_DAILY_RESET=1` (since 2026-12-17: fresh sample data every day at midnight UTC). The visitor allowance uses its defaults: 60 AI requests and USD 0.25 per visitor per UTC day (PROTOTYPE.md §12).

**Bookkeeping documents in Cosmos DB** (kept by every demo reset): `meta-llm-spend` (the AI spend total), `meta-llm-daily-usage` (each visitor's AI use today, by salted hash) and `meta-demo-state` (the day the sample data was seeded).

**How it was deployed.** The image was built with the local Docker (free) and pushed to the existing registry. The app was then created from that image with `az containerapp create --image …`, not with `az containerapp up`, so nothing builds in the registry and no new registry can be created by mistake.

| Task | How |
|---|---|
| Redeploy after a code change | `scripts/redeploy.ps1` (Docker Desktop running, `az login`): builds, pushes, switches the app to the new image and checks `/api/health`. About 1–2 minutes (5 when the image's lower layers change). `-SetEnv "NAME=value"` also adds or changes plain settings in the same revision. **Then** `scripts/deploy-web.ps1` if the web pages changed |
| Deploy the web pages | `scripts/deploy-web.ps1` (`az login`, Node.js): builds the pages with `NEXT_PUBLIC_API_BASE` set to the API's address, reads the deployment token with `az` (never printed) and uploads with the Static Web Apps CLI 2.1.0. About 3 minutes. It warns if the API's `CORS_ORIGINS` does not include the pages' address |
| Change the judges' passcode | `az containerapp secret set -n homechef -g rg-homechef --secrets demo-passcode=<new>`, then `az containerapp revision restart -n homechef -g rg-homechef --revision <active revision>` (a secret change needs a restart) |
| Test the live site | `HC_PASSCODE=<passcode> apps/api/.venv/Scripts/python.exe scripts/smoke.py <site> <admin key>`. It calls the real AI 4 times (about USD 0.02 on the meter) and resets the demo data at the end. It sends the admin key, so its requests are not counted in the visitor allowance |

**Checked on 2026-12-17:**
- `check-azure.py`: Cosmos DB and both AI deployments OK.
- The new image locally in fake mode: smoke 73/73.
- The live site:
  - smoke 60/60, in 32 s (Azure mode skips the 13 checks that depend on the fake model's exact wording);
  - a browser check in headless Edge: passcode gate (wrong code refused), all six pages, one real chat reply with "Handled by" in 3.9 s, the Sathi day sheet without the passcode.
- AI meter after all of this: USD 0.021 of 3.00.

**Checked again on 2026-12-17, after the demo guards (PROTOTYPE.md §12):**
- 163 API tests; locally in fake mode: smoke 75/75 and the browser check below.
- The live site (image `1f6cfa6-dirty-20261217-1628`, `DEMO_DAILY_RESET=1`):
  - smoke 63/63 (USD 0.021 on the meter); the owner's run was not counted in the allowance;
  - a browser check on the static pages: the new passcode text, the sample-data note (employer pages and Sathi), "Show steps" under a real reply ("Kitchen: Checked food about to expire", 3.4 s), the Settings Demo card, Start over, and the 5-minute cool-down;
  - that browser visit counted 2 AI requests and USD 0.0005 in the visitor allowance.
- AI meter after all checks so far: USD 0.325 of 3.00.

**Checked on 2026-12-20, after plain-text replies (PROTOTYPE.md §11.4):**
- 169 API tests; ruff clean.
- The live site (image `9468e9b-dirty-20261220-1242`): smoke 63/63; a real meal-plan reply and a pay reply came back with "- " lists and no Markdown marks; demo data reset afterwards.
- AI meter after the checks: USD 0.437 of 3.00.

**Cleanup after the competition.** `az group delete -n rg-homechef` removes only the app, its environment and the static web app. **Never delete the `ainvio` group:** it holds other apps and the shared AI, database and registry. To remove HomeChef's data and images as well:
- `az cosmosdb sql database delete -a ainviocosmosdb -g ainvio -n homechef`
- `az acr repository delete -n ainviotamregistry --repository homechef`

The general guide below still applies. In the commands there, read `RG=rg-homechef`, `APP=homechef` and `REGISTRY=ainviotamregistry.azurecr.io`.

## Cost plan: stay under USD 5 in total (owner rule, 2026-12-15)

The whole project (building, testing and the competition demo) must cost **less than USD 5** on Azure.

| Item | How it stays cheap | Expected cost |
|---|---|---|
| **Azure OpenAI** (the only cost that grows with use) | The app has a **hard limit, `LLM_BUDGET_USD=3.00`**, on the total AI cost. It prices the token usage of every call, keeps the total in Cosmos DB (restarts, redeploys and demo resets don't reset it), and pauses the assistant at the limit. The Settings page shows "AI budget used". The **agent team** (everyday agents on `hc-fast`, short prompts) costs about USD 0.003 per message on the real Azure bill, 53% less than one big agent (measured 2026-12-15). The meter is never below the bill (cached input at the full price, cache writes with Azure's surcharge), so the limit pauses the assistant after about 620 messages, which is about USD 1.9 of real spend. Since 2026-12-17 each visitor also has a **daily allowance** (60 AI requests or USD 0.25 per UTC day, saved in Cosmos DB), so no single visitor can use up the budget for the judges. `LLM_DAILY_CALL_CAP` (400 model calls a day for the whole app) is counted in memory only and starts again after each cold start; the budget and the visitor allowance are the limits that hold. | at most USD 3 (about USD 1.9 real) |
| **Cosmos DB** | **Free tier** (1000 RU/s and 25 GB free). If the portal says the free tier is already used in this subscription, choose **Serverless** instead (you pay per request: cents for a demo). **Never** choose Provisioned throughput without the free tier: its minimum of 400 RU/s is billed every hour, idle or not, and uses up USD 5 in about a week. | USD 0 (Serverless: cents) |
| **Container Apps** | **Scale to zero** (`--min-replicas 0 --max-replicas 1`) with 0.5 vCPU / 1 GiB (0.25 / 0.5 until 2026-12-17). The monthly free grant of 180,000 vCPU-seconds, 360,000 GiB-seconds and 2 million requests per subscription covers about **100 awake hours** a month at this size (200 at the old size). The environment has only the Consumption profile: no management fee (that applies only to Dedicated profiles, private endpoints or planned maintenance). | USD 0 |
| **Static Web Apps** | **Free** plan: the web pages only (no functions, no custom domain needed). | USD 0 |
| **Container registry** | Use the registry **you already have** (`--registry-server`), so `up` doesn't create another one (Basic tier costs about USD 0.167 a day). Builds in the registry are billed per second of build time, a small amount per deploy. | your existing registry |
| **Logs** | Create the environment with `--logs-destination none`: no Log Analytics workspace. Live logs still work (`az containerapp logs show`). | USD 0 |
| `scripts/check-azure.py` | one tiny call per AI deployment | less than 1 cent |

**Cold start.** With scale to zero, the API sleeps after 5–8 idle minutes, and the next request waits while it starts. Measured on 2026-12-17: 44 s at 0.25 vCPU, of which the app itself is about 14 s; the rest is the platform (wake-up, image pull, loading the data from Cosmos DB). The static pages appear at once and show "Waking up HomeChef…" meanwhile. Measured again on 2026-12-17 after the change, from a sleeping API: page visible after 0.7 s, the notice after 3.0 s, the API ready after 45.2 s. The bigger server (0.5 vCPU) did not shorten the total, because the platform part dominates; it costs nothing within the free grant. Before an important session, open the site once. Or set `--min-replicas 1` for that day only and back to `0` afterwards: an always-on replica costs about USD 6 a month after the free grant, more than the USD 5 rule allows.

**After the competition:** `az group delete -n $RG` removes everything in that group and stops its costs. For the live deployment, that group is `rg-homechef` only; see "Cleanup after the competition" above, and never delete the shared `ainvio` group.

## 0. Before you start (once)

1. **Subscription:** an Azure subscription on **Pay-As-You-Go** or better. The free tier cannot run the GPT-6 models.
2. **Budget alert:** in the Azure portal go to **Cost Management → Budgets**, create a budget of **USD 5**, and set email alerts at 50 %, 80 % and 100 % (actual) and at 100 % (forecast). A budget only sends emails; it doesn't stop anything. The app's `LLM_BUDGET_USD` is what stops the AI.
3. **Tools:** install the Azure CLI, then run:

```bash
az login
az extension add --name containerapp --upgrade
az provider register --namespace Microsoft.App
az provider register --namespace Microsoft.OperationalInsights
az provider register --namespace Microsoft.CognitiveServices
```

Set names once per shell. The resource names must be globally unique, so change the `XXXX` suffix:

```bash
RG=rg-homechef
LOC=southeastasia
AOAI=aoai-homechef-XXXX      # Azure OpenAI resource
APP=homechef                 # container app
az group create -n $RG -l $LOC
```

## 1. Azure OpenAI: one resource, one or two deployments

The recommended models, per `docs/prototype/PROTOTYPE.md` §6.1:

| Deployment name | Model | Used for |
|---|---|---|
| `hc-chat` | **gpt-6.2-sol** (Global Standard) | the two planner agents: meal plans and event plans |
| `hc-fast` (**recommended**) | **gpt-6-luna** (Global Standard) | the router, the five everyday agents of the team, the morning brief and Ask Sathi |

Create both. The agent team (`PROTOTYPE.md` §11) saves about half of the AI cost (97% on everyday requests, measured on Azure), and most of that saving comes from running the everyday agents on `hc-fast`. Without it, every agent falls back to `hc-chat`.

**Portal (simplest).**
1. Create an **Azure OpenAI** resource in **Southeast Asia**, in `$RG`.
2. Open it in **Azure AI Foundry → Deployments → Deploy model**.
3. Pick the model, choose the **Global Standard** deployment type, and use the deployment names above.
4. The resource's **Keys and Endpoint** page shows the endpoint (`https://<name>.openai.azure.com`) and a key.

**CLI (alternative).** If a command rejects a model version, copy the exact version from the portal's model catalogue. `--sku-capacity` is in thousands of tokens per minute.

```bash
az cognitiveservices account create -n $AOAI -g $RG -l $LOC --kind OpenAI --sku S0 --custom-domain $AOAI --yes
az cognitiveservices account deployment create -n $AOAI -g $RG --deployment-name hc-chat \
  --model-name gpt-6.2-sol --model-version 2026-11-17 --model-format OpenAI \
  --sku-name GlobalStandard --sku-capacity 50
az cognitiveservices account deployment create -n $AOAI -g $RG --deployment-name hc-fast \
  --model-name gpt-6-luna --model-version 2026-09-22 --model-format OpenAI \
  --sku-name GlobalStandard --sku-capacity 50
AOAI_ENDPOINT=$(az cognitiveservices account show -n $AOAI -g $RG --query properties.endpoint -o tsv)
AOAI_KEY=$(az cognitiveservices account keys list -n $AOAI -g $RG --query key1 -o tsv)
```

**Try the real AI locally first.**
1. Put the values in a root `.env` (copy `.env.example`):

   ```bash
   AZURE_OPENAI_ENDPOINT=https://<name>.openai.azure.com
   AZURE_OPENAI_API_KEY=<key>
   AZURE_OPENAI_DEPLOYMENT_CHAT=hc-chat
   AZURE_OPENAI_DEPLOYMENT_FAST=hc-fast
   ```

2. Run `scripts/run-local.ps1` (or `bash scripts/run-local.sh`). The start line should say `AI mode: azure`.
3. In Chat, ask "Plan dinners for the next 3 days using what's expiring".

## 1b. Azure Cosmos DB for NoSQL (the database)

**Portal (simplest).**
1. **Create a resource → Azure Cosmos DB → Azure Cosmos DB for NoSQL.**
2. Choose resource group `$RG`, an account name, and location **Southeast Asia**.
3. Capacity mode **Provisioned throughput**, with **Apply Free Tier Discount: Apply**. That makes the first 1000 RU/s and 25 GB free; one free-tier account is allowed per subscription. **If the free-tier option is greyed out** (it's already used in this subscription), choose capacity mode **Serverless** instead. Never use Provisioned throughput without the free tier (see the cost plan).
4. When the account is ready, open **Settings → Keys** and copy the **URI** (→ `COSMOS_ENDPOINT`) and the **PRIMARY KEY** (→ `COSMOS_KEY`).

You don't need to create a database or container yourself: on first start the app creates `homechef` / `items` (partition key `/household_id`) and fills it with the demo data.

**CLI (alternative).**

```bash
COSMOS=cosmos-homechef-XXXX
az cosmosdb create -n $COSMOS -g $RG --locations regionName=$LOC --enable-free-tier true --default-consistency-level Session
# If the free tier is already used in this subscription, use Serverless instead:
# az cosmosdb create -n $COSMOS -g $RG --locations regionName=$LOC --capabilities EnableServerless --default-consistency-level Session
COSMOS_ENDPOINT=$(az cosmosdb show -n $COSMOS -g $RG --query documentEndpoint -o tsv)
COSMOS_KEY=$(az cosmosdb keys list -n $COSMOS -g $RG --query primaryMasterKey -o tsv)
```

**Check your `.env`.** After filling in the Cosmos and Azure OpenAI values, run this from the repository root:

```bash
apps/api/.venv/Scripts/python.exe scripts/check-azure.py
```

It tests Cosmos DB (it writes, reads and deletes one probe document) and each AI deployment, and it never prints keys. Then `scripts/run-local.ps1` uses Cosmos DB as well, and `/api/health` shows `"store": "cosmos"`.

## 2. Deploy the container app

Run these from the repository root. `az containerapp up` builds the Dockerfile in **your existing container registry** (no local Docker needed). First create the environment without a Log Analytics workspace (see the cost plan):

```bash
REGISTRY=<your-registry>.azurecr.io     # the container registry you already have
az containerapp env create -n homechef-env -g $RG -l $LOC --logs-destination none
az containerapp up -n $APP -g $RG -l $LOC --environment homechef-env --source . \
  --registry-server $REGISTRY \
  --ingress external --target-port 8000 \
  --env-vars AZURE_OPENAI_ENDPOINT=$AOAI_ENDPOINT AZURE_OPENAI_DEPLOYMENT_CHAT=hc-chat AZURE_OPENAI_DEPLOYMENT_FAST=hc-fast \
             LLM_BUDGET_USD=3.00 LLM_DAILY_CALL_CAP=400
```

If `up` reports that it can't sign in to the registry, enable the registry's admin user (`az acr update -n <your-registry> --admin-enabled true`) and run it again.

Then add the secrets: the AI key, the Cosmos DB key and endpoint, an admin key for the demo reset, and a passcode for judges. Set the cost-saving size and scale: **at most one replica**, because of the working copy described at the top, and scale to zero.

```bash
az containerapp secret set -n $APP -g $RG \
  --secrets aoai-key=$AOAI_KEY cosmos-key=$COSMOS_KEY admin-key=<a-long-random-string> demo-passcode=<passcode-for-judges>
az containerapp update -n $APP -g $RG \
  --set-env-vars AZURE_OPENAI_API_KEY=secretref:aoai-key COSMOS_ENDPOINT=$COSMOS_ENDPOINT COSMOS_KEY=secretref:cosmos-key \
                 ADMIN_KEY=secretref:admin-key DEMO_PASSCODE=secretref:demo-passcode \
  --cpu 0.25 --memory 0.5Gi --min-replicas 0 --max-replicas 1
```

Get the public address:

```bash
echo "https://$(az containerapp show -n $APP -g $RG --query properties.configuration.ingress.fqdn -o tsv)"
```

**Check it.**
1. `https://<fqdn>/api/health` should show `"llm_mode": "azure"`, `"store": "cosmos"` and the AI budget (`ai_spent_usd` of `ai_budget_usd`). The budget total is shared with local runs that use the same Cosmos DB.
2. Open the site and enter the passcode once.
3. On **Staff**, copy Rosa's Sathi link. The full link is `https://<fqdn>/sathi/?t=…`, and it works without the passcode.

**What judges receive:** the site URL, the passcode, and a Sathi link.

## 3. Everyday operations

| Task | Command |
|---|---|
| Redeploy after code changes (env vars and secrets stay) | `az containerapp up -n $APP -g $RG --source . --registry-server $REGISTRY` |
| See the AI budget | Settings page → About, or `https://<fqdn>/api/health` |
| Before a judging session (no cold start) | `az containerapp update -n $APP -g $RG --min-replicas 1`, and back to `0` afterwards |
| Live logs | `az containerapp logs show -n $APP -g $RG --follow` |
| Change a setting | `az containerapp update -n $APP -g $RG --set-env-vars LLM_DAILY_CALL_CAP=200` |
| Reset the demo data (clears Cosmos DB and reseeds) | Settings page → Demo reset (needs the admin key) |
| Turn the AI off quickly (fake mode) | `az containerapp update -n $APP -g $RG --set-env-vars LLM_MODE=fake` |
| Delete everything | `az group delete -n $RG` |

**Cost.** See the cost plan at the top: the total must stay under USD 5.
- `LLM_BUDGET_USD` is the hard limit on the AI; `LLM_DAILY_CALL_CAP` also limits calls per day.
- Check the real numbers in **Cost Management** after the first days, and keep the USD 5 budget alert on.

**Not in this build yet** (it comes later, per `docs/build-spec/`):
- managed identity instead of the API and Cosmos DB keys;
- Key Vault;
- a native Cosmos DB data layer that can run several replicas;
- infrastructure as code (Bicep);
- a GitHub Actions pipeline.
