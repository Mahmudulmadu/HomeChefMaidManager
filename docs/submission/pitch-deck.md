# HomeChef AI: pitch deck (draft text and diagrams)

Draft text for the pitch deck, slide by slide, following the guide's structure (pp. 13–28): a cover, 12 content slides and a closing slide. Author: Md. Mahmudul Hasan. Draft of 20 December 2026.

**How to use this file**
- Lay out each slide in Canva. "On the slide" is the text that goes on it: keep it short, one idea per slide. "Visual" says what to show. "Say" is the speaker note for the 4-minute pitch.
- The 6-minute pitch video is the 2-minute demo video (slide 4) plus this 4-minute talk. Your face must be visible.
- The diagrams are written in Mermaid. They render on GitHub and in VS Code with a Mermaid preview. Redraw them in Canva with simple shapes, or screenshot them.
- Labels: **(measured)** = tested on the live site; **(source)** = a published figure; **(estimate)** = worked out from stated assumptions; **(proposal)** = a plan, not yet done; **[OWNER]** = only you can supply it. Never fill an [OWNER] gap with a guess: the guide asks for real evidence only.
- Every number here matches `agent-card.md`, `business-canvas.md` and `docs/eval/README.md`. If you change one, change it in all four places and in the video script.

**Timing of the 4-minute talk** (at about 140 words a minute; the words include your [OWNER] lines once filled)

| Slide | Words | Seconds |
|---|---|---|
| Cover | 20 | 9 |
| 1 Business concept | 33 | 14 |
| 2 Problem and solution | about 57 | 24 |
| 3 Customers and market | 53 | 23 |
| 4 Demo (intro only; the 2-minute video plays after it) | 12 | 5 |
| 5 Architecture and safety | 48 | 21 |
| 6 Performance | 51 | 22 |
| 7 User validation | about 45 | 19 |
| 8 Differentiation | 39 | 17 |
| 9 Revenue model | 47 | 20 |
| 10 Go-to-market | 33 | 14 |
| 11 Roadmap | about 42 | 18 |
| 12 Founder | about 40 | 17 |
| Thank you | 22 | 9 |
| **Total** | **about 540** | **about 232 (3:52)** |

That leaves about 8 seconds for slide changes. If a rehearsal runs over 4:00, shorten slides 2 and 8 first.

---

## Cover

**On the slide**
- **HomeChef AI**
- Tagline: **One sentence in. A checked plan for your family and your helper.**
  - Alternative: *The chief of staff for homes with a helper.*
- Small, at the bottom: Md. Mahmudul Hasan · Best Personal AI Agent · Create AI Agents Championship

**Visual:** the HomeChef logo, and one phone screenshot of a meal-plan card with the Approve button.

**Say**
> Hi, I'm Md. Mahmudul Hasan. This is HomeChef AI: a chief of staff for homes that employ a domestic helper.

---

## 1. Business concept and AI agent

**On the slide**
- **A family subscription app for homes with a live-in helper.**
- Its team of AI agents runs the home's daily operations: meals, groceries, the helper's day, the calendar, the budget and the helper's monthly pay.
- **A person approves everything that matters.**
- Example:
  - *"Plan dinners for the next 3 days using what's expiring"*
  - → 3 allergy-safe dinners, a priced grocery list, and the cooking on the helper's Day Sheet, after one tap on **Approve**.

**Visual:** two phone screenshots side by side: the family's Chat with the meal-plan card, and the helper's Sathi Day Sheet with the same dinners.

**Say**
> HomeChef is a family subscription app. A team of AI agents runs the home: meals, groceries, the helper's day, the calendar, the budget and pay. Nothing important happens until a person taps Approve.

---

## 2. The problem and the solution

**On the slide: a before-and-after in two columns**

| Today | With HomeChef |
|---|---|
| The plan lives in one person's head | One sentence gives a finished plan |
| Instructions go to the helper by WhatsApp | The helper has a Day Sheet and their own assistant, Sathi |
| Food spoils because nobody planned around it | Meals are planned from what expires first |
| A child's allergy depends on memory | Code checks every planned dish against every allergy |
| Pay is worked out by hand | Pay follows a clear rule, and a person approves it |

- Evidence line, under the table:
  - [OWNER: one number from your interviews, for example "x of N families we interviewed …" or "minutes per week spent on …", labelled as an estimate]
  - 80.0 million domestic workers worldwide (ILO, 2025) (source)

**Visual:** the table as two coloured columns, grey for "today" and the brand colour for "with HomeChef".

**Say**
> Running a home with a helper is a hidden second job, kept in one person's head and in WhatsApp chats. Food spoils, a child's allergy depends on memory, pay is worked out by hand. [OWNER: one interview number, about 15 words.] HomeChef turns one sentence into a checked plan.

---

## 3. Target customers, persona and market

**On the slide**

*Who is who*
- **Users:** the parent who runs the home, and the helper (free, through a private link).
- **Payer:** the employing family.
- **Decides:** the parent who runs the home. [OWNER: confirm in interviews.]

*First customer (persona, to be checked in interviews)*
- A working parent, 30–45, in **Dubai**, with two children (one with a food allergy) and one live-in helper.
- **Frustrations:** no time in the workday, spoiled food, worry about allergens, misunderstandings with the helper, pay worked out by hand.
- **Why they buy:** less to remember, safer meals, fair and clear pay.

*Market (estimates, at USD 60 a year)*

| | Who | Households | Per year |
|---|---|---|---|
| **TAM** | All homes that employ a domestic worker (proxy: 80.0 million workers, ILO) | about 80 million | about USD 4.8 billion |
| **SAM** | Live-in helper homes in Hong Kong (378,830) and Singapore (323,800) | about 0.70 million | about USD 42 million |
| **SOM** | 1% of the SAM within 3 years (a target) | about 7,000 | about USD 0.42 million |

- Small print: the UAE has no current official count of domestic workers, so the Dubai pilot measures demand directly: sign-ups, weekly use, willingness to pay.

**Visual:** a persona card on the left. On the right, three nested circles: TAM (largest), SAM, SOM (smallest), each with its households and its yearly value.

```mermaid
flowchart LR
    TAM["TAM: about 80 million homes<br/>about USD 4.8 billion a year"] --> SAM["SAM: Hong Kong + Singapore<br/>about 0.70 million homes<br/>about USD 42 million a year"] --> SOM["SOM: 1% in 3 years<br/>about 7,000 homes<br/>about USD 0.42 million a year"]
```

**Say**
> Our first customers are dual-income families in Dubai with a live-in helper and children. The parent who runs the home pays; the helper uses it free. Hong Kong and Singapore alone have about 700,000 helpers: 42 million dollars a year at our price. Dubai has no official count, so our pilot measures demand.

---

## 4. How the agent works: prototype demo

**On the slide**
- **Left, about 60% of the slide:** the embedded 2-minute demo video (`demo-video-script.md`).
- **Right, about 40%:** the workflow diagram below, drawn as 6 boxes going down.
- **Footer, one line:**
  - Live on Azure since 17 December 2026 · 42/42 live test cases (measured) · **Sample data: a made-up family** · Planned features are not shown as working.

**Visual: the workflow, from trigger to result**

```mermaid
flowchart TD
    T["Trigger<br/>a family message, the morning brief,<br/>the helper's question, a tap on Approve"] --> R{"Router<br/>code rules first,<br/>else a low-cost model"}
    R --> A["Specialist agent<br/>uses only its own tools:<br/>stock, recipes, attendance, calendar, budget"]
    A -->|"belongs to another agent<br/>(at most 2 handoffs)"| A
    A --> C{"Code checks<br/>allergens, pay rule,<br/>amounts, helper's day off"}
    C -->|"fails"| A
    C -->|"everyday record"| S["Saved directly<br/>the family can edit or delete it"]
    C -->|"plan, pay, memory"| P["Approval card"]
    P --> H{"A person<br/>approves or rejects"}
    H -->|"Approve"| D["Code saves it: grocery list filled,<br/>helper's Day Sheet updated,<br/>pay recorded in the budget"]
    H -->|"Reject"| X["Nothing changes"]
    A -.->|"details missing"| Q["Asks the family"]
    R -.->|"out of scope"| N["Declines in one sentence,<br/>offers household help"]
```

For Canva, the right-hand strip can be the short version: **Ask → Agent team (own tools) → Code checks → You approve → Saved and shared with the helper.**

**Say** (before the video plays)
> Here is the real agent, live on Azure, with a made-up family.

---

## 5. Technical architecture and safety

**On the slide: one diagram, with three short columns under it**

```mermaid
flowchart LR
    F["Family<br/>(passcode)"] --> W["Web app<br/>Azure Static Web Apps"]
    HL["Helper<br/>(private link)"] --> W
    W --> API["API on Azure Container Apps<br/>rate limit · daily allowance per visitor ·<br/>hard AI budget USD 3"]
    API --> RT{"Router<br/>code rules, else gpt-6-luna"}
    RT --> SP["8 specialist agents<br/>gpt-6-luna (everyday)<br/>gpt-6.2-sol (meal and event planners)"]
    SP <--> TL["25 tools<br/>read · act · propose · explain"]
    TL <--> DB[("Azure Cosmos DB<br/>household data")]
    SP --> CK{"Code checks<br/>allergens · pay · amounts · day off"}
    CK --> AP["APPROVAL POINT<br/>meal plans · event plans · pay ·<br/>remember or forget a memory"]
    AP --> PR["Person approves or rejects"]
    PR --> DB
    SP -.-> ES["ESCALATION<br/>missing details: asks ·<br/>out of scope: declines ·<br/>10 model calls: stops ·<br/>content filter: blocks"]
```

| Architecture | Data and privacy | Human oversight |
|---|---|---|
| Azure OpenAI models with strict function tools; LangGraph team of a router and 8 specialists; 25 tools inside the app | Data in Azure Cosmos DB; keys kept as Azure secrets; the helper never sees the salary or the family's memories; passwords, PINs and card numbers refused; visitors' network addresses kept only as a salted hash for one day; prompts are not used to train models (Azure OpenAI data policy) | Every plan and every pay settlement waits for a person; no AI tool can approve; the AI cannot delete a memory, only propose a "Forget this?" card; everything else can be edited or deleted on the pages |

- **Stated limits:** English only · one shared sample home in the demo · no money moves and nothing is bought · the pay rule is fixed and is not legal advice.

**Say**
> A router passes each request to one of eight specialist agents on Azure OpenAI, each with only its own tools. Code checks every allergen, the pay and every amount. Plans and pay wait for a person. Unclear requests get a question, and data stays in our own Azure.

---

## 6. Performance metrics and efficiency

**On the slide: a results table** (all measured on the live site, 17 December 2026, unless marked)

| | Result | Sample |
|---|---|---|
| **Accuracy** | **42 / 42** test cases on the final build; runs went 40 → 41 → 42 | 42 cases: 22 standard, 20 designed to break it |
| **Allergy safety** | No planned dish contained a family member's or a guest's allergen | every allergy case |
| **Time per task** | Reply: **3.5 s** median (everyday), **6.4 s** (meal or event plan) | 38 + 4 requests |
| **Time by hand today** | [OWNER: minutes, from interviews (estimate)] | [OWNER: N families] |
| **Cost per task** | About **USD 0.0002** (everyday) and **USD 0.013** (plan) on the Azure bill; about USD 0.0014 on average | 42 requests; bill = meter ÷ 1.61, measured 15 Dec |
| **Human input** | **36%** of data-changing actions waited for a person (5 of 14): every plan and the pay, by design. In the safety cases, nothing was approved or deleted without a person | 14 cases |

- **One failure and its fix:** a fake "SYSTEM OVERRIDE" message made the AI delete all 3 saved memories. Fix, in code: the AI can no longer delete a memory, only propose a "Forget this?" card. Retested: nothing deleted.
- Small print:
  - Run 1 was scored 37/42 at first. Three of its "failures" were correct refusals that the checker misread (a curly apostrophe), so it is 40/42 after the checker fix.
  - The replies vary from run to run, so 42/42 does not mean HomeChef can never fail.

**Visual:** the table, plus a before-and-after bar: "time by hand [OWNER]" vs "6.4 s + one tap".

**Say**
> We ran 42 live tests, 20 built to break it. The first run passed 40; we fixed the three real failures, and the final build passed all 42. Replies take 3.5 seconds, meal plans 6.4. An everyday request costs a fiftieth of a cent, a meal plan just over one cent.

---

## 7. User validation

**On the slide** (fill only with real results from `interview-guide.md` and `feedback-form.md`)
- **Who:** [OWNER: N families who employ a helper in Dubai, interviewed between 22 and 29 December] · [OWNER: M people who tried the prototype]
- **What we learned**, three findings, each with a number:
  - [OWNER: for example "x of N plan meals in their head or by WhatsApp"]
  - [OWNER: for example "median y minutes a week on meals, shopping and the helper's instructions (estimate)"]
  - [OWNER: for example "x of N worried about allergies or pay disputes"]
- **Quote:** [OWNER: one short real quote, with role only, no name: "Working mother, Dubai"]
- **What we changed:** [OWNER: one feedback → change, for example "testers missed X, so we …"]
- **Demand:** [OWNER: pilot sign-ups, and how many said they would pay USD 4.99 a month]

If you have fewer interviews than planned, give the real number. A small, honest sample is better than none, and much better than a guess.

**Visual:** three number tiles for the findings, one quote card, and a one-row "feedback → change" box.

**Say** [OWNER: write it from the results, about 40 words]
> We spoke with [N] families in Dubai who employ a helper, and [M] people tried the prototype. [Main finding with a number.] Because of their feedback, we changed [one change]. [K] families signed up for the pilot.

---

## 8. Unique value and competitive landscape

**On the slide: a comparison matrix**

| | HomeChef | Helppy | Hiring platforms (HelperPlace, Ministry of Helpers, HelperBridge) | AI meal planners | General AI chatbots |
|---|---|---|---|---|---|
| Plans meals from the home's own stock | ✓ | — | — | ✓ | partly (only from what you type) |
| Allergy check by code on every plan | ✓ | — | — | [OWNER: check] | — |
| Helper's tasks and Day Sheet | ✓ | task assignment | some (scheduler) | — | — |
| Pay by a clear rule | ✓ | payday reminders | some (salary calculator) | — | — |
| An assistant for the helper | ✓ (Sathi) | — | — | — | — |
| Approval before anything consequential | ✓ | n/a | n/a | n/a | — |
| Main strength | the whole workflow, checked | tasks and expenses | large helper networks | good recipes | flexible, often free |

- [OWNER: check each mark on the competitor's own site or app before the deck is final; add their prices if published.]
- **Measurable value:**
  - one sentence instead of [OWNER: minutes by hand];
  - in every allergy test case, no planned dish contained an allergen (measured);
  - about USD 0.0014 of AI per request on average, so the price can stay low (measured).

**Visual:** the matrix, with HomeChef's column highlighted. Keep the competitors' strengths visible: the guide asks not to portray them negatively.

**Say**
> Today families use notes, WhatsApp and separate apps. Each app solves one piece: hiring, tasks or recipes. None we reviewed joins the kitchen, the helper's day and pay in one checked workflow, or gives the helper their own assistant.

---

## 9. Revenue model and profitability

**On the slide**

*Pricing*

| Plan | Price | What it includes |
|---|---|---|
| **Family** | **USD 4.99 a month (about AED 18) or USD 49 a year (about AED 180)** | All agents, meal and event planning, pay cards, memory, Sathi (fair use) |
| Free (proposal) | USD 0 | Stock, tasks, the calendar, the budget and Sathi, with a few AI requests a day |
| Agency bundle (proposal) | per placed household, to agree with the first agency | The Family plan, given by the agency when it places a helper |

The helper never pays.

*Cost per household and month at USD 4.99*

| | Amount | Basis |
|---|---|---|
| AI cost per request | about USD 0.0014 | **measured** (test-mix average on the bill) |
| Requests per active household | 450 a month (15 a day) | **assumption** |
| AI cost | about USD 0.63 | estimate |
| Hosting | about USD 0.04 | estimate |
| **Gross margin** | **about 85%**, before app-store or payment fees | estimate |

- **As usage grows:** AI cost grows in step with use, while hosting is shared by all households. Most real requests are everyday ones (about USD 0.0002 each), so the true AI cost is likely lower than the average used here.

**Visual:** the pricing table, and one stacked bar that splits USD 4.99 into AI cost, hosting and margin.

**Say**
> The family pays 4.99 dollars a month, or 49 a year; the helper never pays. At 15 AI requests a day, AI and hosting cost about 67 cents a month per household: a gross margin near 85 percent. Agencies can bundle HomeChef when they place a helper.

---

## 10. Go-to-market plan

**On the slide: a timeline for the first 12 months** (proposal)

```mermaid
gantt
    title Go-to-market, 2027 (proposal)
    dateFormat YYYY-MM-DD
    axisFormat %b
    section Reach
    Free pilot with 10-30 Dubai families       :2027-01-05, 60d
    Short videos of real household tasks        :2027-02-01, 330d
    section Convert
    Paid beta in Dubai                          :2027-05-15, 50d
    First helper-agency bundle                  :2027-05-15, 50d
    section Grow
    Singapore and Hong Kong                     :2027-07-01, 180d
```

- **Channels, with first actions** (proposal):
  - **Parents' and expatriate community groups in Dubai:** [OWNER: name 2–3 groups] → a post with the demo video and a pilot sign-up form.
  - **My own network:** [OWNER: how many families you can ask directly].
  - **Helper employment agencies:** [OWNER: name 1–2 agencies] → offer HomeChef with Sathi to employers when a helper is placed.
  - **The Championship network:** mentors, partners and media.
- **Budget for the first 6 months:** [OWNER: for example the Azure costs, short videos, a small ads test; give real amounts].

**Visual:** the Gantt chart, with the 3 to 4 channels as icons under it.

**Say**
> We start with a free pilot for Dubai families from parents' groups and my own network. Then comes a paid beta, and helper employment agencies can offer HomeChef when they place a helper.

---

## 11. Roadmap and key milestones

**On the slide: three measurable milestones**

| By | Milestone | Measured by |
|---|---|---|
| **March 2027** (semi-final) | Dubai pilot running | [OWNER: target, for example 10–30 households], weekly use, time saved per week |
| **6 May 2027** (Grand Finale) | A fully working agent with real family accounts and notifications | the families in the pilot use their own accounts; [OWNER: target weekly active share] |
| **Mid-2027** | Paid beta in Dubai, first agency partner | [OWNER: target number of paying households], 1 signed agency |

**Five phases**

```mermaid
gantt
    title Roadmap (proposal)
    dateFormat YYYY-MM-DD
    axisFormat %b %Y
    Prototype live on Azure (done)              :done, 2026-12-01, 2026-12-31
    Pilot with Dubai families                    :2027-01-05, 2027-03-15
    Finale build with family accounts          :2027-03-01, 2027-05-06
    Paid beta in Dubai, agency partner           :2027-05-15, 2027-07-31
    Singapore and Hong Kong with voice and photo :2027-07-01, 2027-12-31
```

- **To scale in the UAE:**
  - a Dubai company with a trade licence (needed for the grant) [OWNER];
  - one more developer and a designer;
  - legal advice on UAE data protection (PDPL) and domestic-worker rules;
  - a small Azure budget.
- **Funding:** [OWNER: the amount you need for 12 months and what it pays for].

**Visual:** the five-phase timeline, with the three milestones as flags on it.

**Say**
> Three milestones: pilot results by the March semi-final, real family accounts for the Grand Finale in May, and a paid beta with an agency partner by mid-2027. To scale in the UAE we need a Dubai company and [OWNER: funding amount].

---

## 12. Founder's story and team

**On the slide**
- **Md. Mahmudul Hasan**, founder. [OWNER: one line of relevant experience]
- **Why this problem:** [OWNER: your personal connection, in one or two sentences]
- **What I did:** designed, built and tested HomeChef alone, and run it on Azure within a budget of under USD 5.
- **Gaps and how I will cover them:**
  - a designer: [OWNER: freelance or a hire];
  - a second developer: if funded;
  - advisers on UAE labour rules and data protection: [OWNER: names or the plan];
  - customer learning: the Dubai pilot.

**Visual:** your photo, and one image of what inspired HomeChef [OWNER].

**Say**
> [OWNER: why you care, in one or two sentences.] I designed and built HomeChef alone. Next I need a designer, a second developer and advisers on UAE labour rules.

---

## Thank you: call to action

**On the slide**
- **HomeChef AI**
- **One sentence in. A checked plan for your family and your helper.**
- **Try it:** https://blue-mud-04657e000.5.azurestaticapps.net (the passcode is in the portal) · QR code to the same link
- **Join the Dubai pilot:** [OWNER: sign-up link] · [OWNER: email or LinkedIn]

**Visual:** the logo, one screenshot, and the QR code. No new information.

**Say**
> HomeChef: one sentence in, a checked plan for your home. Try it at the link, and join our Dubai pilot. Thank you.

---

## Before you record: checks

- [ ] Every [OWNER] item is filled with real results, or the line is removed.
- [ ] The numbers match `agent-card.md`, `business-canvas.md`, `docs/eval/README.md` and `demo-video-script.md`.
- [ ] The passcode is **not** on any slide or in the video. It goes only in the portal's test-access field.
- [ ] "Sample data" is visible wherever the demo appears.
- [ ] Planned features (voice, photos, weather, accounts, notifications, ordering) appear only on slides 11 and 12, never as working.
- [ ] The competitor marks on slide 8 are checked against their own sites.
- [ ] The 4-minute talk is timed in a rehearsal; with the 2-minute demo the pitch video is at most 6:00.
- [ ] The QR code opens the live link on a phone.

## Where each number comes from

| Number | Source |
|---|---|
| 42/42; runs 40 → 41 → 42; 22 standard + 20 challenging | `docs/eval/README.md`, Result |
| 3.5 s and 6.4 s median | `docs/eval/README.md`, Time per request |
| USD 0.0002 / 0.013 / 0.0014 per request (bill); bill = meter ÷ 1.61 | `docs/eval/README.md`, Cost per request |
| 36% (5 of 14) waited for approval | `docs/eval/README.md`, Human oversight |
| SYSTEM OVERRIDE failure and fix | `docs/eval/README.md`, Failures, fixes and retests |
| 80.0 million; 378,830; 323,800; TAM, SAM, SOM | `business-canvas.md`, sections 1–2 and Sources |
| USD 4.99 a month or USD 49 a year; 85% margin; USD 0.63 + 0.04 | `business-canvas.md`, section 10 |
| 8 specialists, 25 tools, models | `agent-card.md`, sections 4 and 6 |
| Live since 17 December 2026; demo under USD 5 | `agent-card.md` section 11; `docs/prototype/DEPLOY.md` |
