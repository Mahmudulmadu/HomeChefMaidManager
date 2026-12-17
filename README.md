# HomeChef AI

**HomeChef AI is a household chief of staff.** It handles the invisible work of running a home with a domestic helper:
- what to cook from what's in the fridge, and what to buy;
- what the helper should do today;
- fair pay and the family budget.

It turns that work into plans the family approves with one tap.

Built by **Md. Mahmudul Hasan** for the **Create AI Agents Championship** (Dubai), category *Best Personal AI Agent*.

| | |
|---|---|
| **AI** | A team of 8 agents orchestrated with **LangGraph**, on **Azure OpenAI** (Responses API with tools) |
| **Cost** | About **USD 0.003 per message**, measured on the real Azure bill (53% less than one big agent) |
| **Safety** | The AI proposes and people approve. Allergy checks, pay and budget totals run in code, not in the AI |
| **Stack** | FastAPI + SQLModel, Azure Cosmos DB for NoSQL, Next.js + Tailwind CSS, one container on Azure Container Apps |
| **Checks** | 163 API tests, a 75-step end-to-end smoke test, headless-browser checks, and a 42-case live evaluation with the real AI ([docs/eval](docs/eval/README.md)) |

## What it does

### Three core flows

| Flow | In the app |
|---|---|
| **Meal plan from the fridge** | In **Chat**, ask "Plan dinners for the next 3 days using what's expiring". The agent reads the inventory and recipes with its tools, and proposes meals that use food before it expires. The server checks every meal against the family's allergies. An **approval card** shows the meals, the grocery list and the price estimate. Approve it and the plan and the grocery list are saved. |
| **Sathi, the helper's assistant** | The helper opens their **Sathi link**; no account is needed. It shows today's allergy alerts, tasks, meals with cooking steps, house notes, and their rights and where to get help. They can **Ask Sathi** about their day. Nothing they do is reported back: there is no tracking. |
| **Morning brief, attendance and fair pay** | **Home** shows a short morning brief. **Staff** has an attendance calendar. Pay is worked out by fixed rules in code, never by the AI. The family approves the pay card. No money moves; the app records the decision. |

### More features

The feature list and status are in [docs/prototype/FEATURES.md](docs/prototype/FEATURES.md).

| Feature | In the app |
|---|---|
| **Household task planner** | **Home** shows today's tasks for the helper and the family, with tick boxes. **Manage tasks** adds or deletes recurring tasks. In **Chat**: "What are today's tasks?", "Add a family task: water the plants at 6 pm on Saturdays", "Mark laundry as done". The helper sees only their own tasks on Sathi, and never on their weekly day off. |
| **Household memory** | HomeChef remembers preferences the family approves, and uses them when it plans and answers. In **Chat**, "Remember that we eat fish on Fridays" makes a **Remember this?** card to approve. "What do you remember?" and "Forget the grocery shop" also work. HomeChef doesn't suggest a memory it already has, even when it is worded differently. **Settings → Household memory** lists, edits, adds and deletes memories. Passwords, PINs and card or ID numbers are refused, and the helper never sees memories. |
| **Family calendar and events** | **Home → Coming up** lists guests, school events, birthdays and outings, with guest allergies and prep progress. Ask HomeChef to plan an event and it proposes one **Event plan** card. The card has a prep checklist shared fairly between the family and the helper (never on the helper's day off), a menu that is safe for the family *and* the guests, and the shopping. In **Chat**: "What's coming up?", "Plan Sam's birthday dinner", "Add an event: book club at 6 pm on Friday, 5 guests, one is allergic to nuts". |
| **Household budget and expenses** | The **Budget** page shows this month's spending against the budget, where the month is heading, each category with its status, the last 4 months and every entry. The app works out all totals, projections and warnings; the AI only explains them and suggests ways to save. Approved staff pay is recorded automatically and locked. In **Chat**: "How is our budget this month?", "We spent 45 dollars on groceries today", "Set the eating out budget to 150". |

## How the AI works: a team of agents

- **A router** reads each message.
  - Clear requests go straight to one agent through simple code rules, with no AI call.
  - Unclear or multi-part requests go to a small, low-cost model, which splits them into steps.
- **Eight specialist agents** each have only their own tools and rules.
  - Six run on the **fast, low-cost model** (gpt-6-luna): Concierge, Kitchen, Staff and pay, Home and memory, Calendar, Budget.
  - The Meal planner and the Event planner run on the **stronger model** (gpt-6.2-sol).
- **Handoffs:** an agent that gets a request it cannot do passes it to the right agent. For example, "Use the expiring spinach in tomorrow's lunch" goes from Kitchen to Meal planner.
- **Visible:** every reply says which agents handled it, and **Show steps** lists what each one did, for example "Kitchen: Checked food about to expire", including a step that code refused. **Settings → AI team** shows the team.
- **Separate assistants:** Sathi (the helper's assistant) and the morning-brief writer are their own small agents on the fast model.
- **Fallback:** `AGENT_MODE=single` switches back to one agent with every tool.

**Measured cost** (10 typical requests on Azure, 2026-12-15, Azure list prices):

| | Agent team | One big agent |
|---|---|---|
| Per message | **USD 0.003** | USD 0.0064 |
| Everyday requests (8 of the 10) | USD 0.0012 together (**97% less**) | USD 0.036 together |
| Planning requests (2 of the 10) | USD 0.029 together | USD 0.029 together (both use the strong model) |
| Time per message | about 5 s | about 5 s |

The app has a hard AI budget, **`LLM_BUDGET_USD`** (USD 3 for the demo). Its meter is never below Azure's bill, so the budget pauses the assistant after about 620 messages, which is about USD 1.9 of real spend.

To measure again, run `scripts/agent-cost-live.py` (about USD 0.10). For a free offline estimate, run `scripts/agent-cost.py`. Method and full tables: [PROTOTYPE.md §11.3](docs/prototype/PROTOTYPE.md).

Without an Azure key the app runs in **fake-AI mode**, a scripted assistant, so every flow, including the agent team, works offline.

## Safety by design

- **The AI proposes; people approve.** Meal plans, event plans, memories and pay change only when a person taps Approve. No AI tool can approve.
- **Allergy checks run in code** on every plan, for the family and for event guests, and again when a plan is approved. Recipes with a family member's allergen are never offered to the AI.
- **Pay and budget totals are computed by fixed rules in code**, in integer cents, with the rule shown on every pay card.
- **The helper's privacy is respected.** The Sathi page reports nothing back, and the employer cannot read the helper's questions.
- **Tool results are data, not instructions:** the agents are told to ignore instructions hidden in notes, recipes or memories.
- **A public demo is protected** by a passcode, rate limits, a daily AI allowance for each visitor and the hard AI budget. The demo uses made-up sample data, starts fresh every day, and visitors can **Start over** in Settings.

## Run it locally (one command)

You need Python 3.13 and Node.js 22.

```powershell
# Windows PowerShell
powershell -ExecutionPolicy Bypass -File scripts\run-local.ps1
```

```bash
# Git Bash, macOS or Linux
bash scripts/run-local.sh
```

Then open **http://localhost:8000**. The first run installs the dependencies, and every run builds the web app.

**Use Azure (real AI and the Cosmos DB database):**

1. Copy `.env.example` to `.env`. Never commit `.env`; it is in `.gitignore`.
2. Fill in `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY` and `AZURE_OPENAI_DEPLOYMENT_CHAT` (gpt-6.2-sol). Also fill in `AZURE_OPENAI_DEPLOYMENT_FAST` (gpt-6-luna); most of the cost saving comes from it.
3. Fill in `COSMOS_ENDPOINT` and `COSMOS_KEY` (Azure Cosmos DB for NoSQL: account → Settings → Keys). The app creates its database and container on first start.
4. Check the values with `apps/api/.venv/Scripts/python.exe scripts/check-azure.py`. It never prints keys.
5. Run the same command as above. [docs/prototype/DEPLOY.md](docs/prototype/DEPLOY.md) explains how to create the Azure resources.

Every Azure setting is optional:
- without the AI keys, the app uses fake AI;
- without the Cosmos DB keys, it uses a local SQLite file.

`/api/health` shows which is in use.

**Hot reload while developing:** `bash scripts/dev.sh`. The web runs on :3000 and the API on :8000.

## Tests

```bash
cd apps/api && .venv/Scripts/python.exe -m pytest -q                         # API unit and endpoint tests
cd apps/web && npm run build && npm run lint                                  # type-check, static export, lint
apps/api/.venv/Scripts/python.exe scripts/smoke.py http://localhost:8000     # end to end over HTTP (app running)
```

`scripts/e2e/ui-check.mjs` drives the three core flows in a headless browser (Microsoft Edge through Playwright). The top of the file says how to run it.

## Deploy

One container on **Azure Container Apps** in **Southeast Asia**, scaled to zero when idle. The whole project is planned to stay under USD 5 on Azure. See [docs/prototype/DEPLOY.md](docs/prototype/DEPLOY.md).

**Live since 17 December 2026:** https://blue-mud-04657e000.5.azurestaticapps.net (demo passcode required).
- The web pages are on Azure Static Web Apps (Free), so they load at once.
- The API sleeps when idle to keep costs near zero; the pages show "Waking up HomeChef…" while it starts.
- To redeploy after a change, run `scripts/redeploy.ps1` (the API), then `scripts/deploy-web.ps1` (the pages).

For a local container:

```bash
docker build -t homechef . && docker run --rm -p 8000:8000 homechef
```

## Project layout

```text
apps/api          FastAPI + SQLModel API: the Azure Cosmos DB store (cosmos_store.py), the AI agent team
                  (llm/: team, router, LangGraph orchestrator, tools, spend meter), services with the
                  pay, allergy and budget rules, tests
apps/web          Next.js (static export) + Tailwind CSS: Home, Chat, Kitchen, Staff, Budget, Settings, Sathi
scripts           run-local (one command), dev (hot reload), check-azure (test .env keys), smoke test,
                  browser check, agent-cost (offline estimate), agent-cost-live (real Azure cost)
docs/prototype    PROTOTYPE.md (design and contract), FEATURES.md (features and status), DEPLOY.md (Azure)
docs/build-spec   the longer-term build specification
docs/product      the product concept
Dockerfile        one image: web pages + API
```

## Status

This is the competition submission build. Features 1–4 are done; new features wait until after the submission. The app is deployed on Azure (17 December 2026). On the live site with the real AI it passed the smoke test, a browser check and a 42-case evaluation (42/42 on the final build; see [docs/eval](docs/eval/README.md)). The changes for the judges are done too (17 December 2026): visible agent steps, the sample-data note, a daily fresh demo, Start over and a daily AI allowance per visitor. Next are the pitch materials.

## Author

**Md. Mahmudul Hasan**
