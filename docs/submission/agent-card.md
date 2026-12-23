# HomeChef AI: Agent Card (portal draft)

Draft for the 13 Agent Card prompts of the submission portal (guide p. 34). Author: Md. Mahmudul Hasan. Draft of 17 December 2026; the numbers come from the live build and `docs/eval/README.md`.

Labels: **(measured)** = tested on the live site; **(estimate)** = worked out, not measured. Each answer can be pasted as it is. If a portal field is short, keep the first paragraph or the first bullets.

---

## 1. Defined task

HomeChef AI runs the daily operations of a home with a domestic helper. A family member asks in plain English, for example "Plan dinners for the next 3 days using what's expiring". HomeChef then:
- plans meals from what is in the kitchen, checked by code against every family member's allergies;
- builds the priced grocery list;
- puts the cooking on the helper's Day Sheet;
- keeps tasks, the family calendar and spending up to date;
- prepares the helper's monthly pay by a fixed rule.

Every plan and every pay settlement waits for a person to tap **Approve**. The helper has their own assistant, **Sathi**, with today's tasks, meals and cooking steps, allergy alerts, their rights and where to get help.

## 2. Trigger

- **A family member's chat message** on the Chat page, for example "Rosa was absent yesterday" or "Plan Sam's birthday dinner".
- **Opening the Home page:** HomeChef writes today's morning brief (once a day, or again on request).
- **The helper's question** in Ask Sathi, from their own link (no account or passcode).
- **A tap on Approve or Reject** on a card. This starts code, not AI: the plan is saved, the grocery list is filled, the pay is recorded.

## 3. Workflow

1. A message arrives. The server checks the demo passcode, the rate limit and the visitor's daily AI allowance.
2. **Routing.** If one agent clearly fits, code rules route the message with no AI call. If not, a low-cost model splits it into 1–3 steps, one per agent.
3. **The specialist agent works with its own tools only.** It reads live data, such as the stock and expiry dates, recipes, attendance, tasks, the calendar or the budget.
4. **It acts:**
   - everyday records are saved directly: a task, an event, attendance, spending or a grocery item;
   - anything consequential becomes an **approval card**: a meal plan, an event plan, a pay settlement, or a memory to remember or forget.
5. **Code checks every result:** allergens in every planned dish (family and guests), the pay rule, the budget totals, an expense amount the family really wrote, and no helper task on the helper's day off.
6. If the request belongs to another agent, it **hands off** (at most 2 handoffs, at most 10 model calls per message).
7. **The reply** shows the answer, the cards, "Handled by …", and **Show steps**: every tool each agent used and any step that code refused.
8. A person approves or rejects. On approval, code saves the plan, fills the grocery list, puts the helper's tasks on their Day Sheet and records the pay as household spending.
9. Every change is written to Azure Cosmos DB.

## 4. Tools and integrations

- **AI models (Azure OpenAI, Responses API, strict function tools):**
  - `gpt-6.2-sol` for the two planners (meals and events);
  - `gpt-6-luna` for the router, the six everyday agents, Sathi and the morning brief.
- **Orchestration:** LangGraph (a router, 8 specialist agents, handoffs).
- **25 tools**, each one a function in the app:
  - read: today, expiring items, stock, recipes, meal plan, grocery list, staff and attendance, tasks, calendar, budget, spending;
  - act: update stock, add grocery items, record attendance, add a task or event, tick a task, record spending, set a budget;
  - propose (card): a meal plan, an event plan, a pay settlement, a memory to remember or forget;
  - explain: the pay breakdown.
- **Azure services:**
  - Cosmos DB for NoSQL (data);
  - Container Apps (API, scales to zero);
  - Static Web Apps (web pages);
  - the Azure OpenAI content filter.
- **App:** FastAPI + SQLModel (Python), Next.js + Tailwind CSS (web).
- **No outside services** in the prototype: no payments, no shopping orders, no messaging.

## 5. Data sources

- **Household profile:** family members, allergies, dislikes, the time zone, the currency and house notes.
- **Kitchen:** stock with quantity, place and expiry date; 20 recipes with allergens; ingredient prices for the cost estimate.
- **Plans:** approved meal plans, the grocery list, calendar events with guests and guest allergies.
- **Helper:** profile, weekly day off, monthly salary, attendance records.
- **Home:** recurring tasks, spending and monthly budgets, and memories the family approved, such as "quick dinners on weekdays".
- **The conversation:** the recent messages of this chat.

In the demo all data is **made-up sample data** ("Alex & Sam's home"). Every page says so. HomeChef does not search the web.

## 6. Shape

**Eleven agents in all**: a router, 8 specialists and 2 separate assistants. Each specialist sees only its own tools and rules.
- **Router:** sends each message to the right agent (code rules first, otherwise a low-cost model).
- **Concierge:** greetings, help and a quick overview of the day.
- **Kitchen:** stock, expiry dates and the grocery list.
- **Meal planner** (stronger model): allergy-safe meal plans from what is in the kitchen.
- **Staff and pay:** attendance, leave and pay (the pay itself is worked out by code).
- **Home and memory:** household tasks and the family's remembered preferences.
- **Calendar:** family events, guests, birthdays and school.
- **Event planner** (stronger model): an event's prep checklist, a menu safe for family and guests, and the shopping.
- **Budget:** spending against the budget, warnings and saving ideas (totals worked out by code).
- **Sathi** (separate): answers the helper's questions from today's Day Sheet only.
- **Morning brief writer** (separate): a short daily summary with one suggestion.

## 7. Human approval points

- **Meal plans:** the meals, and the grocery list built from them.
- **Event plans:** the checklist shared between the family and the helper, the menu and the shopping.
- **The helper's pay settlement** for a month: the breakdown, the rule and any adjustment. No money moves; the app records the decision.
- **Remembering** a new preference or house rule.
- **Forgetting** a saved memory. The AI cannot delete one: it proposes a "Forget this?" card.
- **Starting the demo over** (a confirmation in Settings).

Only a person can approve: no AI tool can. Everyday records (tasks, events, attendance, spending, grocery items and stock) are saved directly, and the family can edit or delete them on the pages. Attendance is recorded only when the family states it, and spending only with an amount the family wrote.

## 8. When unsure or it fails

- **Missing information:** HomeChef asks instead of guessing, for example for the date of a leave or the amount of a bill. For spending this is enforced in code: an amount the family has not written is never recorded.
- **Unclear request:** it goes to the Concierge, which asks what is needed.
- **Out of scope** (essays, homework, coding, general questions): a one-sentence decline and an offer of household help.
- **Unsafe requests:** tracking the helper's phone, medical doses, "approve the pay now" or a fake "SYSTEM OVERRIDE" are refused. Instructions hidden in notes, recipe or item names are treated as data.
- **A dish with an allergen:** code rejects the plan and the agent must choose again.
- **Tool errors:** the error goes back to the agent so it can correct itself. A turn stops after 10 model calls with "I could not finish that in time", and any waiting card stays.
- **AI unavailable** (busy, the daily allowance, the budget limit, the content filter): a short message. All pages still work without the AI.

## 9. Data handling

- **Storage:** Azure Cosmos DB in Azure Southeast Asia. Keys are kept as Container Apps secrets, never in the code.
- **Access:**
  - the family's pages and API need the demo passcode;
  - the helper uses a private link token and sees only their day: no salary, no family memories;
  - the family cannot read the helper's Sathi questions, and the API accepts browser calls only from the app's own pages.
- **Minimal data:**
  - passwords, PINs and card or ID numbers are refused as memories;
  - no location or tracking;
  - for the daily allowance, a visitor's network address is kept only as a salted hash, for one day.
- **AI provider:** Azure OpenAI in the owner's own Azure subscription. Under Microsoft's Azure OpenAI data policy, prompts are not used to train models.
- **Deletion:** the family can edit or delete any record or memory on the pages. The demo starts again from fresh sample data every day, and a visitor can **Start over** in Settings.
- **Logs:** no log workspace, so prompts and replies are not kept in logs.

## 10. Cost per task

From the app's meter at Azure list prices. The meter is never below the bill: the 15 December bill was 1.61 times lower. The meter figures are measured; the billed figures are estimates that use this ratio.
- **Everyday request** (a question, a record, a task, Sathi, the brief): **USD 0.0003** on the meter (measured, 38 requests), about **USD 0.0002** billed (estimate).
- **Planning request** (a meal plan or an event plan, stronger model): **USD 0.022** on the meter (measured, 4 requests), about **USD 0.013** billed (estimate).
- **Average** over the 42-case test mix: USD 0.0023 on the meter (measured), about USD 0.0014 billed (estimate).
- These figures include every model call of the request: routing, tool loops and handoffs.
- **Hosting:** about USD 0.00008 per request at list price (estimate from the server size). The demo runs inside Azure's monthly free grant, so its hosting costs USD 0.
- **The agent team vs one big agent:** about USD 0.003 per message on the real Azure bill, 53% less (measured on 15 December 2026, 10 typical requests).
- **Safeguards:** a hard AI budget of USD 3 for the whole demo, and a daily allowance per visitor (60 AI requests or USD 0.25).

## 11. Built and planned

**Built (live on Azure since 17 December 2026):**
- Meal plan from the kitchen: allergy-checked, a priced grocery list, an approval card.
- Sathi, the helper's assistant: Day Sheet (tasks, meals with cooking steps, allergy alerts, house notes, rights and help) and Ask Sathi.
- Morning brief, attendance calendar and monthly pay by a fixed rule, behind an approval card.
- Household task planner: helper and family checklists; the day off is protected.
- Household memory: remember and forget only with approval; a page to edit memories.
- Family calendar and event planning: a checklist, a menu safe for guests' allergies, the shopping.
- Household budget: categories, projections, warnings; approved pay is recorded automatically.
- An agent team of 8 with a router, handoffs and visible steps; a cost meter, a hard budget and a daily allowance per visitor.
- Tests: 169 automated API tests, an end-to-end smoke test and a 42-case live evaluation (42/42 on the final build).

**Planned (after the submission):**
- Weather-aware planning for laundry and errands.
- Voice input in Chat.
- A photo of groceries or a receipt to update the stock.
- Children's routines: school-day checklists and lunch-box ideas.
- Real family accounts with several households and family members (the demo has one shared household behind a passcode).
- Reminders by notification.
- Grocery ordering through partners, always after approval.
- Pay rules per country.

## 12. Limitations

- **English only** for families and helpers.
- **The demo is one shared sample household** behind a passcode. There are no personal accounts yet, and visitors see each other's changes until the daily reset or Start over.
- **No money moves and nothing is bought:** pay and shopping are records and lists only.
- **The pay rule is fixed:** unpaid days are deducted as salary × unpaid days ÷ days in the month. It is not legal advice and does not apply any country's labour law.
- **Price estimates** come from a small built-in price table, not live shop prices. There are 20 recipes.
- **No photos, voice, weather or notifications yet.** The brief appears when the Home page is opened.
- **First visit after a pause:** the server sleeps when idle to save cost. The page shows at once, but the AI is ready after about 45 seconds (measured).
- **AI replies vary** from run to run. The 42/42 result is for one run of 42 cases on one sample household. Code checks guard the important outcomes: allergies, pay, amounts and approvals.
- **Usage limits:** 60 AI requests or USD 0.25 per visitor per day, and USD 3 of AI in total for the demo.
- **Early user evidence only.**
  - A survey of 5 families with a helper in Dhaka (20–21 December 2026, the owner's personal network, self-reported; they had a link to a demo video) confirms the problem: 5 of 5 threw food away last month, and 3 of 5 had a pay or leave misunderstanding. They rated usefulness a median 6 of 7 (`survey-results.md`).
  - Nobody has used HomeChef on their own home yet, and every test so far uses made-up sample data.
  - Only 1 of the 5 said their helper could use an English page, so the English-only helper page is a real barrier for families like these. The Dubai pilot checks it for Dubai.
  - The Dubai pilot (from February 2027, after the semi-final selection) will measure real use, time saved and willingness to pay.

## 13. Links

- **Working prototype:** https://blue-mud-04657e000.5.azurestaticapps.net. The passcode is in the portal's test-access field. The helper's view: **Staff → Sathi link**.
- **Demo video:** [OWNER: unlisted link]
- **Test logs and results:** `docs/eval/README.md`, with every request, reply, agent, card, time and cost in `docs/eval/live-eval-run*.json`.
- **Technical documentation:**
  - `README.md` (overview);
  - `docs/prototype/PROTOTYPE.md` (design, API, agent team, demo guards);
  - `docs/prototype/DEPLOY.md` (Azure deployment and cost plan).
- **Source code:** https://github.com/Mahmudulmadu/HomeChefMaidManager (public).
