# HomeChef features, one by one

The owner asked on 2026-12-15 to add features one at a time after the first version (v0.1). HomeChef is now the competition submission, so every feature is built to submission quality. Each feature is small and finished before the next one starts: code rules, API, AI tools, offline (fake) mode, web UI, tests, and smoke and browser checks. The details of each finished feature are in `PROTOTYPE.md` §10.

The order is a proposal from the product concept (`docs/product/concept.md`); the owner can reorder it at any time. Every feature must fit the USD 5 Azure cost rule (`DEPLOY.md`).

| # | Feature | From the concept | Status |
|---|---|---|---|
| 1 | **Household task planner**: recurring tasks for the helper or the family, today's checklist, AI can list, add and tick tasks; the helper's day off is protected | Phase 1 "Daily household task planner"; §5 dashboard | **Done** (2026-12-15) |
| 2 | **Household memory**: the agent remembers preferences and rules the family approves ("quick dinners on weekdays"); a page to see, edit and delete them | §3 Personalized household memory | **Done** (2026-12-15) |
| 3 | **Family calendar and events**: guests, school events, birthdays; the agent turns an event into a checklist, a menu and a grocery list | §2.10 Family calendar | **Done** (2026-12-15) |
| 4 | **Household budget and expenses**: spending by category and month against a monthly budget, projections, warnings and saving ideas, all computed in code; approved staff pay recorded automatically; a Budget agent in the team | §2.8 Budget and expenses | **Done** (2026-12-15) |
| 5 | **Weather-aware planning**: laundry and errands timed by the forecast (free weather service, no key) | §1.6 Laundry, §2.15 Weather | After the submission |
| 6 | **Voice input in Chat** (English, in the browser, no extra cost) | §2.13 Voice assistant | After the submission |
| 7 | **Photo to inventory**: a photo of groceries or a receipt suggests inventory items to confirm (small AI cost) | §1.1, §3 Multimodal | After the submission |
| 8 | **Children's routines**: school-day checklist, homework time, lunch-box ideas (safe for allergies) | §1.3 Childcare | After the submission |

**Feature freeze (2026-12-15).** The competition's submission deadline is 4 January 2027. The owner decided to stop adding features after feature 4. The time until the deadline goes to the submission: the live deployment, measured tests with the real model, the judges' test access, the portal answers, the pitch deck and the videos. Features 5–8 continue after the submission.

**Architecture change (2026-12-15, the owner's request "i want to multi agent orchestration it will be cost save").** The employer chat is now a team of specialist agents (eight since feature 4), orchestrated with LangGraph. It has a router (code rules first, then a low-cost model), handoffs between agents, and the fast model for everyday agents. Measured on Azure (2026-12-15), it costs about USD 0.003 per message, 53% less than one big agent, and 97% less on everyday requests. Details in `PROTOTYPE.md` §11.3.
