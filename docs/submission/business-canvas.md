# HomeChef AI: AI Agent Business Canvas (portal draft)

Draft answers to the 12 sections × 4 questions of the portal's Business Canvas (guide p. 33). Author: Md. Mahmudul Hasan. Draft of 17 December 2026, updated on 21 December 2026 with the survey answers.

Labels:
- **(measured)**: tested on the live prototype (`docs/eval/README.md`);
- **(survey)**: from the survey of 5 families with a helper in Dhaka, self-reported (`survey-results.md`);
- **(source)**: a published figure, listed at the end;
- **(estimate)**: worked out from stated assumptions;
- **(proposal)**: a business choice for the owner to confirm;

Interviews and tests with families in Dubai are not part of this submission (owner decision, 20 December 2026). The only user evidence is a survey of **5 families with a helper in Dhaka, Bangladesh**: 20–21 December 2026, the owner's personal network (not a random sample), self-reported. They had a link to a demo video. Nobody in it has used HomeChef on their own home yet. It shows the problem and first reactions, not demand or the price in Dubai; the Dubai pilot tests those.

The deck, both videos, the Agent Card (`agent-card.md`) and the survey results (`survey-results.md`) must use the same numbers.

---

## 1. Problem

**What specific problem does your agent solve?**
Running a home with a domestic helper is a second job that nobody sees: what to cook from what is in the fridge before it spoils, what to buy, what the helper should do today, keeping a child with a food allergy safe, and paying the helper fairly. It lives in one person's head and in scattered notes, chats and spreadsheets.

**Who experiences it, and how often?**
- The person who runs the home, often a working parent: every day (meals, groceries, the helper's tasks) and every month (the pay).
- The helper: every day, needing clear instructions, allergy warnings and their own rights.

**What does this problem cost in time or money?**
- **Time (survey):** a median of 85 minutes a week (range 60–110) on deciding meals, the bazar list and shopping, and telling the helper the day's tasks.
- **Food (survey):** 5 of 5 families threw food away in the last month.
- **Pay (survey):** 3 of 5 had a misunderstanding about pay, leave or days off in the last 12 months.
- The Dubai pilot (from February 2027) will measure the minutes per week before and after HomeChef, and the food thrown away.

**What evidence confirms the problem exists?**
- **Scale (source):**
  - 80.0 million domestic workers worldwide in 2025 (ILO), most of them informally employed;
  - Hong Kong: 378,830 foreign domestic helpers (Immigration Department, end of 2025); experts quoted by China Daily say helpers support nearly one in eight Hong Kong households;
  - Singapore: 323,800 migrant domestic workers (Ministry of Manpower, June 2026).
- **Today's tools (source):** the helper apps found are mostly hiring platforms. None joins meal planning, the helper's tasks and pay (section 8).
- **User evidence (survey):**
  - 5 families with a helper in Dhaka: all 5 threw food away last month, 3 had a pay or leave misunderstanding;
  - they keep it in their heads, on paper, in phone calls, in chat messages or in a notes app; none uses a household app for it;
  - in their words: "Along with the helper, I have to be a helper myself."
  - Nobody has used HomeChef on their own home yet. The Dubai pilot (February–April 2027, after the semi-final selection) will provide the first evidence of real use, with first results at the March 2027 semi-final.

## 2. Market opportunity

**How large is the addressable market?**
About 80 million employing relationships worldwide. ILO counts domestic workers, not households: one part-time worker can serve several homes, and one home can employ several workers (source; the proxy is an estimate).

**What evidence shows demand for the solution?**
- Family AI meal planners and helper apps exist and are used, but each solves one piece (section 8).
- **First signal (survey):** given a short description and a link to a demo video, 5 families with a helper in Dhaka rated HomeChef's usefulness a median 6 of 7 (4 of 5 gave 5 or more). The most wanted parts were the bazar list and meal plans. Willingness to pay was low there: 3 of 5 wanted only a free app.
- Direct evidence for Dubai (pilot sign-ups, weekly use, willingness to pay) will come from the Dubai pilot.

**What are your TAM, SAM and SOM estimates?**
All estimates use the Family plan price of USD 4.99 a month, about USD 60 a year (section 10).

| | Who | Households | Per year |
|---|---|---|---|
| **TAM** | All homes that employ a domestic worker (proxy: workers worldwide) | about 80 million | about USD 4.8 billion |
| **SAM** | Live-in helper homes in Hong Kong and Singapore, where English is common and official counts exist | about 0.70 million (378,830 + 323,800) | about USD 42 million |
| **SOM** | 1% of the SAM within 3 years (a target, not a forecast) | about 7,000 | about USD 0.42 million |

The UAE is not in the SAM: no current official count of domestic workers is published, and older estimates (2014) range from 600,000 to 750,000. Dubai's yearly Labour Force Survey does not report domestic workers separately. With a verified count, the UAE could roughly double the SAM.

**Which market segment will you target first?**
English-speaking, dual-income families in **Dubai** with one live-in helper and at least one child (owner decision, 17 December 2026). Dubai comes first because the company will be registered there and the Championship's network is there. Singapore and Hong Kong follow, and their official counts size the next step. With no official Dubai count, the Dubai pilot will measure demand directly: sign-ups, weekly use and willingness to pay.

## 3. Solution

**What task does the agent complete end to end?**
From one sentence, such as "Plan dinners for the next 3 days using what's expiring", HomeChef:
- reads the kitchen stock;
- plans allergy-safe meals that use food before it spoils;
- prices the grocery list;
- after the family's approval, saves the plan and puts the cooking on the helper's Day Sheet.

The same team records attendance, prepares the monthly pay by a fixed rule, plans events for guests, keeps tasks and the calendar, and tracks the budget.

**Why use an agent instead of an app or chatbot?**
- **An app** needs the family to enter and connect everything by hand.
- **A chatbot** cannot see the family's data, cannot act, and cannot be trusted with pay or allergies.
- **HomeChef's agents** use the household's own data through tools, take the action, and hand off to each other ("Kitchen → Meal planner"). Code checks every safety and money result, and a person approves anything consequential.

**What triggers it and what result does it deliver?**
- **Triggers:** a family member's chat message, the daily morning brief, the helper's question in Sathi, a tap on Approve.
- **Results:** saved meal and event plans, a priced grocery list, tasks on the helper's Day Sheet, attendance and pay records, budget warnings.

**What is already working in your prototype? (measured)**
- Live on Azure since 17 December 2026: all three core flows plus tasks, memory, the calendar and events, and the budget.
- 8 specialist agents with a router; visible steps under each reply.
- 42 of 42 test cases passed on the final build (22 standard, 20 challenging).
- Median reply time: 3.5 s for everyday requests, 6.4 s for planning.

## 4. Current solutions

**How do users solve this problem today?**
- Memory, paper notes, WhatsApp messages to the helper, spreadsheets or a notebook for pay.
- Separate apps: a recipe or meal-plan app, a family calendar, a helper-hiring app.
- (These two points come from desk research; the Dubai pilot checks them for Dubai.)
- **In the survey** (5 families in Dhaka): 3 keep it in their head, 2 use phone calls, 1 paper, 1 chat messages, 1 a notes app. None uses a meal, helper or household app.

**What tools, processes or workarounds exist?**
- **Hiring platforms:** HelperPlace (Hong Kong, Singapore, UAE), Ministry of Helpers and HelperBridge (Singapore). Ministry of Helpers adds AI matching and a scheduler for household tasks; HelperBridge adds a salary and rest-day calculator under Singapore's Ministry of Manpower rules.
- **A helper management app:** Helppy (Hong Kong), with payday reminders, task assignment and expense records. These come from a Little Steps Asia article; no current app-store listing was found on 21 December 2026.
- **AI meal planners:** for example KitchenCalm and MealThinker, which plan from the pantry.
  - KitchenCalm says it flags allergies per person and filters every suggestion (USD 3.99 a month).
  - MealThinker saves allergies as context and tells users to check allergens themselves (USD 15 a month).
  - Ollie, a funded AI family assistant with a meal-planning app, closed on 6 November 2026 (TechCrunch).
- **General AI chatbots.**

**Where do these alternatives fall short?**
- Each covers one piece: hiring, a task list, recipes or a calendar.
- No tool links the kitchen, the helper's day and pay.
- Meal planners do not plan the helper's cooking.
- Helper apps do not plan meals or check allergies.
- Chatbots forget, cannot act, and have no approval step.
- No tool gives the helper their own assistant.

**What would make users switch?**
- Less to remember: one sentence gives a finished, checked plan.
- Safety: allergy checks by code on every plan.
- Fair pay that is clear to both sides.
- A Day Sheet that helps the helper.
- **In the survey:** the most wanted parts were the bazar list (3 of 5) and meal plans (2 of 5). The biggest barrier: all 5 worry that their helper couldn't use it, and only 1 says the helper could use an English page. The Dubai pilot checks whether helpers there can use the English page.
- Switching and the price are tested in the Dubai pilot.

## 5. Target audience

**Who benefits directly from the agent?**
- The person who runs the home: less mental load and fewer mistakes.
- The helper: clear daily instructions, allergy alerts, cooking steps, and their rights and where to get help.
- The children: allergy-safe meals.

**Who uses it, and who pays for it?**
- **Users:** the employing family (one or more adults) and the helper (free, through a private link).
- **Payer:** the employing family. A helper employment agency could also pay, as part of placing a helper (proposal, section 9).

**Which industries or communities are targeted?**
- Households in cities with many live-in helpers: Gulf, Singapore, Hong Kong.
- Through them: helper employment agencies and community groups of expatriate parents.

**How will you reach your first users? (proposal)**
- A pilot with Dubai families found online: parents' and expatriate groups, LinkedIn and the Championship network.
- Introductions through one or two helper employment agencies.
- The recruitment messages and a call guide are ready (`outreach-kit.md`); the sign-up form is prepared after the semi-final selection.

## 6. Ideal customer persona

**Describe your ideal user and their daily tasks. (proposal, to check in the pilot)**
A working parent, 30–45, in Dubai with two children (one with a food allergy) and one live-in helper. Every day they:
- decide meals with the helper and send shopping lists;
- remind the helper of the day's tasks;
- keep track of school events and guests;
- each month, work out the pay after leave days.

**What frustrations or constraints do they face?**
- No time during the workday.
- Food spoiling because nobody planned around it.
- Worry about allergens.
- Misunderstandings with the helper.
- Pay worked out by hand.
- A budget they don't see until the month is over.
- Two of these were also reported in the Dhaka survey: food thrown away (5 of 5) and pay or leave misunderstandings (3 of 5).

**How frequently would they use the agent? (estimate)**
- Several times a day: questions, records and the brief.
- A few planning requests a week: meals and events.
- Monthly pay.
- The helper uses Sathi every working day.

**What proof do you have from real users?**
Early evidence only, and we say so openly.
- **The survey:** 5 families with a helper in Dhaka, 20–21 December 2026, through the owner's personal network.
  - Every family threw food away last month, and 3 had a pay or leave misunderstanding.
  - They spend a median of 85 minutes a week on meals, the bazar and the helper's instructions.
  - Given a short description and a link to a demo video, they rated usefulness a median 6 of 7.
  - All 5 worry their helper couldn't use it, and only 1 says the helper could use an English page.
- **In their words** (quoted with permission): "Their uncertain leaves" · "to understand her when what to do how to do" · "Along with the helper, I have to be a helper myself" (translated from Bangla).
- **Not yet:** nobody has used HomeChef on their own home. The prototype was tested with 42 live test cases on a made-up sample household. The Dubai pilot (February–April 2027) will provide the first evidence of real use: weekly use, time saved, plans approved without edits, the helper's use of Sathi, and willingness to pay.

## 7. Key differentiators

**What makes your solution hard to replace?**
- **Both sides of the home:** the family's agent team and the helper's Sathi share one source of truth.
- **The household memory** grows with the family's approvals.
- **Approved history** of plans, pay and spending.

**What unique data, workflow or capability helps?**
- **One workflow across domains:** kitchen stock → meal plan → grocery list → the helper's Day Sheet → the budget.
- **Code-checked safety:** allergens for family and guests; the helper's day off is protected.
- **Pay by a transparent rule:** shown on every pay card and recorded in the budget.
- **Approval cards** for every consequential step.

**How is it better than existing alternatives?**
- Alternatives solve one piece; HomeChef finishes the whole task and keeps a person in control.
- Its everyday answers cost about USD 0.0002 each (estimated from measured use), so the price can stay low.

**How will you demonstrate measurable value?**
- **Measured already:**
  - 42/42 test cases;
  - in every allergy case, no planned dish contained a family member's or a guest's allergen;
  - 36% of data-changing actions waited for approval, and in the safety tests nothing was approved or deleted without a person;
  - replies in 3.5 s (everyday) and 6.4 s (planning) median.
- **In the pilot (February–April 2027):** time per week before and after, food waste, plans approved without edits, and the helper's feedback.

## 8. Competitors

**Who are your direct and indirect competitors?**
- **Direct:** helper management apps such as Helppy (Hong Kong).
- **Indirect:**
  - hiring platforms that add tools (HelperPlace, Ministry of Helpers, HelperBridge);
  - AI family meal planners;
  - family organisers (shared calendars and lists);
  - general AI chatbots;
  - the default: notes, chats and spreadsheets.

**What are their strengths and limitations?**

| Alternative | Strength | Limitation |
|---|---|---|
| Hiring platforms | Large helper networks, trusted in their cities; some add AI matching, a scheduler or a salary calculator | Built for hiring, not for running the day |
| Helppy | Tasks, payday reminders, expenses | No meal planning, no allergy checks, no AI agent |
| AI meal planners | Recipes and grocery lists from the pantry; some filter allergies per person | No helper, no pay, no budget; the family still runs the day |
| General chatbots | Flexible, often free | No household data, no actions, no approvals, nothing for the helper |
| Notes and spreadsheets | Free and familiar | All the remembering stays with one person |

**How do features, costs and outcomes compare?**
- HomeChef is the only one of these that turns one request into a checked, approved plan covering meals, the grocery list, the helper's tasks and the budget.
- Its AI cost: about USD 0.0014 per request on the bill, averaged over the test mix (estimated from measured use).
- **Published prices (App Store, 21 December 2026):** Ministry of Helpers SGD 35 for a month of hiring access; HelperBridge Premium USD 34.99; KitchenCalm USD 3.99 a month; MealThinker USD 15 a month or USD 150 a year; Helppy has a free version and a paid premium (price not published). HomeChef: USD 4.99 a month.

**What is your sustainable competitive edge?**
- The two-sided design: family and helper.
- Code-checked safety and pay.
- Low cost per request, from the agent team on a fast model.
- The household memory and history that grow with use.

## 9. Go-to-market plan

**How will you acquire your first customers? (proposal)**
A free pilot with 10–30 families in Dubai, found through online parents' and expatriate groups, LinkedIn, helper agencies and the Championship network, starting once HomeChef is named a semi-finalist (end of January 2027). The recruitment messages are in `outreach-kit.md`; the sign-up form is prepared then.

**Which channels and partnerships will you use? (proposal)**
- Parents' and expatriate community groups.
- Helper employment agencies: offer HomeChef with Sathi when a helper is placed.
- The Championship network.
- Short videos of real household tasks.
- Later: grocery delivery partners (ordering only after approval).

**What is your 6–12 month launch plan? (proposal)**
- **Month 2 (February 2027):** the pilot with Dubai families starts, with interviews and fixes; every family is asked whether their helper can use an English page.
- **Months 3–4 (March–April):** the pilot continues, with first results at the March semi-final; family accounts with several households, notifications and a mobile-friendly app, ready for the Grand Finale (6 May 2027).
- **Months 5–7 (mid-May–July):** paid beta in Dubai; one agency partnership.
- **Months 7–12 (July–December):** Singapore and Hong Kong; voice and photo input; weather-aware planning.

**How will you measure adoption and retention?**
- Weekly active households.
- Planning requests per household per week.
- Share of cards approved without edits.
- Helper Sathi use per working day.
- Retention after 30 and 90 days.
- AI cost per active household.

## 10. Commercial model

**Who pays, for what unit and at what price?**
- **Family plan:** **USD 4.99 a month (about AED 18) or USD 49 a year (about AED 180)** per household, with fair-use AI (meal and event planning, pay cards, memory). Owner decision, 20 December 2026; the Dubai pilot will test it.
- **Free plan (proposal):** stock, tasks, the calendar, the budget and Sathi, with a small daily number of AI requests.
- **Price signal (survey):** in Dhaka, 3 of 5 families wanted only a free app, 1 would pay up to BDT 200 a month and 1 BDT 500–1,000. So Bangladesh is not a first paid market, and the free plan stays. The USD 4.99 price is tested in Dubai.
- **Agency bundle (proposal):** a helper employment agency pays per placed household. The price is to be agreed with the first agency.

The helper never pays.

**What does one completed task cost, including retries? (meter measured, bill estimated)**
These include every model call (routing, tool loops, handoffs). The billed figures are estimates: the bill was about 1.6 times below the meter when measured on 15 December 2026.
- Everyday request: USD 0.0003 on the meter, about USD 0.0002 billed.
- Planning request: USD 0.022 on the meter, about USD 0.013 billed.
- Average over the test mix: about USD 0.0014 billed.
- Hosting: about USD 0.00008 per request at list price (estimate).

**How do usage and customer volume affect margin? (estimate)**
- **Assumption:** an active household makes 450 AI requests a month (15 a day).
- **AI cost:** about USD 0.63 a month at the test-mix average. Most real requests are everyday ones (about USD 0.0002 each), so it is likely lower.
- **Hosting:** about USD 0.04 a month.
- **Gross margin:** about 85% at USD 4.99, before app-store or payment fees.
- **With more customers:** AI cost grows in step with use; hosting is a small cost shared by all households. Clear requests skip the router model, and six of the eight agents use the fast model, so cost per request stays low.

**How will you fund or sustain the solution?**
- Today: self-funded by the owner, with no outside investment. The demo stays under USD 5 of Azure in total (hard AI budget USD 3; free hosting grant).
- Next: an investor, about **USD 44,000 (pre-seed) for 12 months** (estimate): a second developer USD 24,000, Azure USD 2,400, UAE legal advice USD 5,000, a Dubai company and licence USD 6,000, marketing USD 6,600. The Championship grant if won.
- Then: subscriptions and agency bundles.

## 11. Operational & agent model

**Which models, tools and data does it use?**
- **Models:** Azure OpenAI: `gpt-6.2-sol` for the two planners; `gpt-6-luna` for the router, the six everyday agents, Sathi and the brief.
- **Orchestration and tools:** LangGraph; 25 tools inside the app.
- **Data:** the household's own data (stock, recipes, plans, the helper's attendance and pay rule, tasks, the calendar, spending, approved memories) in Azure Cosmos DB.
- **Hosting:** Azure Container Apps and Static Web Apps.

**What are the workflow and approval points?**
- **Workflow:** request → router → specialist agent with its own tools → code checks → reply with cards and visible steps → a person approves → code saves.
- **Approval needed:** meal plans, event plans, pay settlements, remembering and forgetting memories. No AI tool can approve.

**How are user data and access protected?**
- A passcode for the family's pages; a private link for the helper, who never sees the salary or the family's memories.
- Keys kept as Azure secrets.
- Passwords, PINs and card or ID numbers are refused.
- Visitors' network addresses kept only as a salted hash, for one day.
- No tracking of the helper.
- Under Microsoft's Azure OpenAI data policy, prompts are not used to train models.
- Made-up sample data in the demo.

**What tests, failures and retests prove reliability? (measured)**
- 169 automated API tests and an end-to-end smoke test (63 checks on the live site).
- A 42-case live evaluation: 40/42, then 41/42, then 42/42 on the final build.
- Three real failures, each fixed and retested:
  - a homework essay → a scope rule;
  - a fake "SYSTEM OVERRIDE" deleted memories → now a "Forget this?" approval card, in code;
  - a bill recorded with no amount → amounts must be written by the family, in code.

## 12. Key partners & scale

**Which partners or platforms are essential?**
- Microsoft Azure: OpenAI, Cosmos DB, Container Apps, Static Web Apps.
- Later: helper employment agencies, community groups of parents and helpers, grocery delivery services.
- No partner in talks yet.

**What dependencies and risks could block growth?**
- AI model prices and availability.
- Data-protection laws in each market (UAE PDPL, Singapore PDPA, Hong Kong PDPO).
- Different labour and pay rules per country.
- Families' trust with household data.
- **The helper's language:** all 5 surveyed families worry their helper couldn't use the app, and only 1 says the helper could use an English page (survey). The Dubai pilot checks whether helpers there can use the English page.
- App-store fees.
- Today the prototype runs as one server, with a one-minute wake-up after idle.

**How will you handle more users and requests?**
- Move the data layer to native Cosmos DB access so the app can run on many servers; Container Apps then scales out automatically.
- AI cost is already metered per request and limited per visitor.
- Code routing and fast-model agents keep each request cheap.

**What resources and milestones come next?**
- **Milestones:**
  - semi-final pitch (March 2027): first pilot results;
  - Grand Finale (6 May 2027): a fully working agent with family accounts.
- **Resources:** one more developer if funded (product design stays with the founder, using AI-powered tools), a Dubai company (needed for the grant; not registered yet: the founder plans to establish it in Dubai if HomeChef AI is selected), and a small Azure budget.

---

## Sources

- ILO, "The state of domestic work in 2025: 15 years after Convention No. 189": https://www.ilo.org/node/747726
- ILO news, domestic workers and informality: https://www.developmentaid.org/amp/news-stream/post/212135/domestic-workers-see-progress-but-informality-remains-widespread-ilo-reports
- Hong Kong Immigration Department, foreign domestic helpers by nationality (CSV, 2025 total 378,830): https://www.immd.gov.hk/opendata/eng/law-and-security/visas/statistics_FDH.csv
- China Daily, 22 September 2025 (helpers support nearly one in eight Hong Kong households): https://www.chinadaily.com.cn/a/202509/22/WS68d0fe9da3108622abca2242.html
- Singapore Ministry of Manpower, foreign workforce numbers (MDW 323,800, June 2026): https://www.mom.gov.sg/documents-and-publications/foreign-workforce-numbers
- UAE estimates (2014, unverified): https://www.migrant-rights.org/2014/02/over-750000-domestic-workers-work-in-the-uae/
- Dubai Labour Force Survey 2026, households only, no domestic-worker figure (WAM): https://www.wam.ae/en/article/c2q0nve-digital-dubai-launches-labour-force-survey-2026
- HelperPlace (App Store): https://apps.apple.com/us/app/helperplace/id1400717910
- Helppy (Little Steps Asia): https://www.littlestepsasia.com/hong-kong/family-life/domestic-helpers/helppy-app
- HelperBridge (App Store): https://apps.apple.com/app/helperbridge/id6764260444
- Ministry of Helpers (App Store): https://apps.apple.com/us/app/-/id6444262606
- Ollie closure on 6 November 2026 (TechCrunch, 30 October 2026): https://techcrunch.com/2026/10/30/ollie-a-privacy-focused-ai-assistant-is-shutting-down/ (its App Store listing is no longer available)
- MealThinker (App Store): https://apps.apple.com/us/app/mealthinker/id6757604137
- KitchenCalm (App Store): https://apps.apple.com/mx/app/kitchencalm/id6767912387
- HomeChef survey of 5 families with a helper in Dhaka, 20–21 December 2026: `survey-results.md`
- HomeChef live evaluation and costs: `docs/eval/README.md`; deployment and cost plan: `docs/prototype/DEPLOY.md`
