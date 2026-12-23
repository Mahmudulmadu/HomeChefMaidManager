# HomeChef AI: pitch deck (draft text and diagrams)

Draft text for the pitch deck, slide by slide, following the guide's structure (pp. 13–28): a cover, 12 content slides and a closing slide. Author: Md. Mahmudul Hasan. Draft of 20 December 2026, corrected on 23 December 2026 (deck v3).

**How to use this file**
- Lay out each slide in Canva. "On the slide" is the text that goes on it: keep it short, one idea per slide. "Visual" says what to show. "Say" was the first draft of the spoken words; the final 4-minute talk is in `pitch-talk-script.md` (22 December 2026).
- The 6-minute pitch video is the 2-minute demo video, played first, then the 4-minute talk over the slides (`pitch-talk-script.md`). Your face must be visible.
- The diagrams are written in Mermaid. They render on GitHub and in VS Code with a Mermaid preview. Redraw them in Canva with simple shapes, or screenshot them.
- Labels: **(measured)** = tested on the live site; **(survey)** = from the survey of 5 families with a helper in Dhaka, self-reported (`survey-results.md`); **(source)** = a published figure; **(estimate)** = worked out from stated assumptions; **(proposal)** = a plan, not yet done; **[OWNER]** = only you can supply it. Never fill an [OWNER] gap with a guess: the guide asks for real evidence only.
- Every number here matches `agent-card.md`, `business-canvas.md`, `survey-results.md` and `docs/eval/README.md`. If you change one, change it in all of them and in the video script.

**Timing of the 4-minute talk** (at about 140 words a minute)

| Slide | Words | Seconds |
|---|---|---|
| Cover | 20 | 9 |
| 1 Business concept | 33 | 14 |
| 2 Problem and solution | 50 | 21 |
| 3 Customers and market | 53 | 23 |
| 4 Demo (intro only; the 2-minute video plays after it) | 12 | 5 |
| 5 Architecture and safety | 48 | 21 |
| 6 Performance | 51 | 22 |
| 7 User validation (version A) | 38 | 16 |
| 8 Differentiation | 39 | 17 |
| 9 Revenue model | 47 | 20 |
| 10 Go-to-market | 33 | 14 |
| 11 Roadmap | 46 | 20 |
| 12 Founder | 50 | 21 |
| Thank you | 18 | 8 |
| **Total** | **about 540** | **about 231 (3:51)** |

That leaves about 9 seconds for slide changes. If a rehearsal runs over 4:00, shorten slides 2 and 8 first.

---

## Cover

**On the slide**
- **HomeChef AI**
- Tagline: **One sentence in. A checked plan for your family and your helper.**
  - Alternative: *The chief of staff for homes with a helper.*
- Small, at the bottom: Md. Mahmudul Hasan · Best Personal AI Agent · Create AI Agents Championship

**Visual:** the HomeChef logo, and one phone screenshot of a meal-plan card, labelled "Sample data: a made-up family".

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

**Visual:** two phone screenshots side by side: the family's Chat with the meal-plan card, and the helper's Sathi Day Sheet with the same dinners, labelled "Sample data: a made-up family".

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
  - 80.0 million domestic workers worldwide (ILO, 2025) (source)
  - 378,830 helpers in Hong Kong, nearly one in eight households; 323,800 in Singapore (official counts) (source)
  - In our survey of 5 families with a helper in Dhaka: all 5 threw food away last month, and 3 had a pay or leave misunderstanding in the last year (survey)

**Visual:** the table as two coloured columns, grey for "today" and the brand colour for "with HomeChef".

**Say**
> Running a home with a helper is a hidden second job, kept in one person's head and in WhatsApp chats. Food spoils, a child's allergy depends on memory, pay is worked out by hand. The ILO counts 80 million domestic workers worldwide. HomeChef turns one sentence into a checked plan.

---

## 3. Target customers, persona and market

**On the slide**

*Who is who*
- **Users:** the parent who runs the home, and the helper (free, through a private link).
- **Payer:** the employing family.
- **Decides:** the parent who runs the home (an assumption, to check in the pilot).

*First customer (persona: an assumption, to check in the pilot)*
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

**Say** (the demo video has already played at the start of the pitch video, so it is not played again here)
> You've just seen it work. Every plan follows these six steps, and nothing important is saved before a person approves.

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
| **Time by hand today** | **85 min** a week (median, range 60–110) on meals, the bazar and the helper's instructions (survey). Time with HomeChef is not measured yet: the Dubai pilot measures before and after | 5 families in Dhaka, self-reported |
| **Cost per task** | About **USD 0.0002** (everyday) and **USD 0.013** (plan), about USD 0.0014 on average: bill estimated from measured use | 42 requests; app meter ÷ 1.61 (ratio measured 15 Dec) |
| **Human input** | **36%** of data-changing actions waited for a person (5 of 14): every plan and the pay, by design. In the safety cases, nothing was approved or deleted without a person | 14 cases |

- **One failure and its fix:** a fake "SYSTEM OVERRIDE" message made the AI delete all 3 saved memories. Fix, in code: the AI can no longer delete a memory, only propose a "Forget this?" card. Retested: nothing deleted.
- Small print:
  - Run 1 was scored 37/42 at first. Three of its "failures" were correct refusals that the checker misread (a curly apostrophe), so it is 40/42 after the checker fix.
  - The replies vary from run to run, so 42/42 does not mean HomeChef can never fail.

**Visual:** the table, plus two before-and-after bars, both measured:
- errors: 2 real failures in run 1 → 0 in the final run;
- cost: one big agent vs the agent team, 53% less on the Azure bill (10 typical requests, 15 December 2026).

**Say**
> We ran 42 live tests, 20 built to break it. In the first run, a fake system override deleted saved memories; now code only lets the AI propose a Forget card. The final build passed all 42. A meal plan takes 6.4 seconds and costs an estimated 1.3 cents.

---

## 7. User validation

**Use version A.** The survey answers arrived on 20–21 December 2026 (`survey-results.md`). Version B, with no user data, is kept only as a fallback.

### Version A: with the Bangladesh answers

**On the slide** (all from the survey: self-reported, `survey-results.md`)
- **Who:** 5 families with a helper in Dhaka answered a survey, 20–21 December 2026, through my personal network (not a random sample). They had a link to a 2-minute demo video; nobody has used HomeChef on their own home yet.
- **What we learned:**
  - **100%** (5 of 5) threw food away in the last month
  - **60%** (3 of 5) had a pay or leave misunderstanding in the last year
  - **85 min** a week (median) on meals, the bazar and the helper's instructions; none uses a household app
  - **80%** (4 of 5) rated it useful, 5 or more of 7 (median 6); the most wanted parts are the bazar list (60%) and meal plans (40%)
- **Quote:** "Along with the helper, I have to be a helper myself." (a family in Dhaka; translated from Bangla, quoted with permission)
- **What we did with it:** we kept the free plan, because 3 of 5 want only a free app. Bangladesh is not our first paid market.
- **What it doesn't show yet:** demand and the price in Dubai, our first market. The free Dubai pilot (from February 2027) tests both, with first results at the March semi-final.

**Visual:** four number tiles (100%, 60%, 85 min, 80%), each with its count in brackets because there are only 5 answers, one wide quote card, and a small note "Bangladesh, personal network, 5 answers, self-reported".

**Say**
> Five families with a helper in Dhaka answered our survey. All five threw food away last month; three had a pay or leave mix-up. They rated HomeChef six out of seven. Our Dubai pilot tests demand and price.

### Version B: no user data yet (fallback only)

**On the slide: three boxes**

*What we know*
- **The need is large (source):** 80.0 million domestic workers worldwide (ILO); 378,830 helpers in Hong Kong, nearly one in eight households; 323,800 in Singapore.
- **Today's apps each solve one piece (source):** helper apps offer task lists and payday reminders (Helppy), AI meal planners plan recipes, hiring platforms find helpers. None of the apps we reviewed joins meals, the helper's day and pay.
- **The agent works (measured):** 42/42 live test cases, 20 of them designed to break it.

*What we don't know yet*
- **HomeChef has not been tested with real families.** All results so far use a made-up sample household.
- How much time families spend today, how often they would use it, and whether they would pay USD 4.99 a month.

*How we will find out (proposal)*
- **A free Dubai pilot, February–April 2027, with 10–30 families**, recruited online (parents' groups, LinkedIn, helper agencies) once HomeChef is named a semi-finalist (end of January). The recruitment messages and a call guide are ready; the sign-up form is prepared after the semi-final selection.
- **Measured in the pilot:** time per week before and after, weekly use, plans approved without edits, the helper's use of Sathi, willingness to pay.
- **First results at the March 2027 semi-final.**

**Visual:** three columns: green "what we know", amber "what we don't know yet", blue "how we will find out". The guide asks not to present assumptions as findings, so the middle box shows the gap openly.

**Say**
> We have not tested HomeChef with real families yet, and we say so openly. The need is backed by official counts and by today's single-purpose apps. Our free Dubai pilot will measure time saved, weekly use and willingness to pay, with first results by March.

---

## 8. Unique value and competitive landscape

**On the slide: a comparison matrix**

| | HomeChef | Helppy | Hiring platforms (HelperPlace, Ministry of Helpers, HelperBridge) | AI meal planners (for example MealThinker, KitchenCalm) | General AI chatbots |
|---|---|---|---|---|---|
| Plans meals from the home's own stock | ✓ | — | — | ✓ (pantry-aware) | partly (only from what you type) |
| Allergy check by code on every plan | ✓ | — | — | varies: KitchenCalm filters every suggestion per person; MealThinker saves allergies as context and tells users to check | — |
| Helper's tasks and Day Sheet | ✓ | task assignment | a scheduler (Ministry of Helpers) | — | — |
| Pay by a clear rule | ✓ | payday reminders | a salary and rest-day calculator (HelperBridge) | — | — |
| An assistant for the helper | ✓ (Sathi) | — | guides and message templates | — | — |
| Approval before anything consequential | ✓ | n/a | n/a | n/a | — |
| Price (published) | USD 4.99 a month | free version, paid premium | Ministry of Helpers SGD 35 for a month of hiring access; HelperBridge Premium USD 34.99 | KitchenCalm USD 3.99 a month; MealThinker USD 15 a month | often free |
| Main strength | the whole workflow, checked | tasks and expenses | large helper networks, AI matching | recipes and grocery lists from your pantry | flexible, often free |

- **Checked on 21 December 2026** against each app's own App Store listing. Helppy has no current store listing, so its column comes from a Little Steps Asia article. Check the marks again just before recording.
- **Measurable value:**
  - one request and one tap instead of three separate jobs: the meal plan, the grocery list and the helper's instructions;
  - in every allergy test case, no planned dish contained an allergen (measured);
  - about USD 0.0014 of AI per request on average (estimated from measured use), so the price can stay low.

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
| AI cost per request | about USD 0.0014 | estimated from measured use (test-mix average) |
| Requests per active household | 450 a month (15 a day) | **assumption** |
| AI cost | about USD 0.63 | estimate |
| Hosting | about USD 0.04 | estimate |
| **Gross margin** | **about 85%**, before app-store or payment fees | estimate |

- **As usage grows:** AI cost grows in step with use, while hosting is shared by all households. Most real requests are everyday ones (about USD 0.0002 each), so the true AI cost is likely lower than the average used here.
- **Willingness to pay, first signal:**
  - In the Dhaka survey, 3 of 5 families wanted only a free app, 1 would pay up to BDT 200 a month and 1 BDT 500–1,000 (survey).
  - So Bangladesh is not a first paid market, and the free plan stays. The Dubai pilot tests the USD 4.99 price.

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
    Free pilot with 10-30 Dubai families       :2027-02-01, 89d
    Short videos of real household tasks        :2027-02-01, 330d
    section Convert
    Paid beta in Dubai                          :2027-05-15, 2027-07-31
    First helper-agency bundle                  :2027-05-15, 2027-07-31
    section Grow
    Singapore and Hong Kong                     :2027-07-01, 180d
```

- **Channels, with first actions** (proposal):
  - **Parents' and expatriate community groups in Dubai** (Facebook, Reddit): with the admins' permission, a post with the demo video and a pilot sign-up form.
  - **LinkedIn:** a post and direct messages to working parents in Dubai.
  - **Helper employment agencies and Tadbeer centres:** offer HomeChef with Sathi to employers when a helper is placed.
  - **The Championship network:** mentors, partners and media.
- **Budget for the first 6 months:** about USD 4,200 (estimate), from the investment we are raising: Azure about USD 1,200, short videos about USD 1,500, a small ads test about USD 1,500. Until then, the pilot runs on a small self-funded Azure budget.

**Visual:** the Gantt chart, with the 3 to 4 channels as icons under it.

**Say**
> We start with a free pilot for Dubai families from online parents' groups and LinkedIn. Then comes a paid beta, and helper employment agencies can offer HomeChef when they place a helper.

---

## 11. Roadmap and key milestones

**On the slide: three measurable milestones**

| By | Milestone | Measured by |
|---|---|---|
| **March 2027** (semi-final) | Dubai pilot running (from February), first results | 10–30 households (target), weekly use, time saved per week |
| **6 May 2027** (Grand Finale) | A fully working agent with real family accounts and notifications | the families in the pilot use their own accounts; at least 60% use it every week (target) |
| **Mid-2027** | Paid beta in Dubai, first agency partner | 25 paying households (target), 1 signed agency |

**Five phases**

```mermaid
gantt
    title Roadmap (proposal)
    dateFormat YYYY-MM-DD
    axisFormat %b %Y
    Prototype live on Azure (done)              :done, 2026-12-01, 2026-12-31
    Pilot with Dubai families                    :2027-02-01, 2027-04-30
    Finale build with family accounts          :2027-03-01, 2027-05-06
    Paid beta in Dubai, agency partner           :2027-05-15, 2027-07-31
    Singapore and Hong Kong with voice and photo :2027-07-01, 2027-12-31
```

- **To scale in the UAE:**
  - a Dubai company with a trade licence (needed for the grant): not registered yet; I plan to establish it in Dubai if HomeChef AI is selected;
  - one more developer (product design stays with me, using AI-powered tools);
  - legal advice on UAE data protection (PDPL) and domestic-worker rules;
  - a small Azure budget.
- **Funding:** self-funded so far, with no outside investment. We are looking for an investor: **USD 44,000 (pre-seed) for 12 months** (estimate):
  - a second developer (remote) USD 24,000;
  - Azure (AI and hosting for the pilot and the paid beta) USD 2,400;
  - UAE legal advice (data protection, domestic-worker rules) USD 5,000;
  - a Dubai company and its first-year licence USD 6,000;
  - marketing (short videos, ads tests) USD 6,600.

**Visual:** the five-phase timeline, with the three milestones as flags on it.

**Say**
> Three milestones: first pilot results at the March semi-final, real family accounts for the Grand Finale in May, and a paid beta with an agency partner by mid-2027. To grow in the UAE we need a Dubai company and an investor: 44,000 dollars for 12 months.

---

## 12. Founder's story and team

**On the slide**
- **Md. Mahmudul Hasan**, founder. AI Engineer with 3 years of professional experience building AI-powered applications, intelligent agents and software solutions.
- **Why this problem:** homemakers are the unsung superwomen of every family. They work around the clock, seven days a week, without pay, in a job often more exhausting than a full-time one. I created HomeChef AI to reduce their mental workload, simplify running the home, and give them more time for themselves and the things they love.
- **What I did:** designed, built and tested HomeChef alone, handling product design and development myself with AI-powered tools, and run it on Azure within a budget of under USD 5.
- **Gaps and how I will cover them:**
  - a second developer: remote, paid from the investment;
  - advisers on UAE labour rules and data protection: through the Championship mentors, and a UAE law firm paid from the investment;
  - customer learning: the Dubai pilot.

- **Long-term vision:** [OWNER: one sentence; the amber box under the photo]

**Visual:** the founder's photo.

**Say**
> Homemakers are the unsung superwomen of every family, working around the clock without pay. I created HomeChef to lighten their load and give them time for themselves. I'm an AI engineer with three years' experience; I built it alone. Next I need an investor, a developer and UAE legal advice.

---

## Thank you: call to action

**On the slide**
- **HomeChef AI**
- **One sentence in. A checked plan for your family and your helper.**
- **Try it:** https://blue-mud-04657e000.5.azurestaticapps.net (the passcode is in the portal) · QR code to the same link
- **Dubai pilot:** family sign-ups open after the semi-final selection (from February 2027).

**Visual:** the logo, one screenshot, and the QR code. No new information.

**Say**
> HomeChef: one sentence in, a checked plan for your home. Try it at the link today. Thank you.

---

## Before you record: checks

- [ ] Every [OWNER] item is filled with real results, or the line is removed.
- [ ] The numbers match `agent-card.md`, `business-canvas.md`, `docs/eval/README.md` and `demo-video-script.md`.
- [ ] The passcode is **not** on any slide or in the video. It goes only in the portal's test-access field.
- [ ] "Sample data" is visible wherever the demo appears.
- [ ] Planned features (voice, photos, weather, accounts, notifications, ordering) appear only on slides 11 and 12, never as working.
- [ ] The competitor marks on slide 8 are checked again on their own listings (first checked 21 December 2026).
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
| Slide 8 competitor marks and prices | App Store listings of HelperPlace, Ministry of Helpers, HelperBridge, MealThinker and KitchenCalm; Little Steps Asia for Helppy (`business-canvas.md`, Sources) |
| Survey: 5 of 5 threw food away; 3 of 5 pay or leave misunderstanding; 85 min a week; 6 of 7; 5 of 5 helper worry; 3 of 5 free only; the quote | `survey-results.md` |
| USD 4.99 a month or USD 49 a year; 85% margin; USD 0.63 + 0.04 | `business-canvas.md`, section 10 |
| 8 specialists, 25 tools, models | `agent-card.md`, sections 4 and 6 |
| Live since 17 December 2026; demo under USD 5 | `agent-card.md` section 11; `docs/prototype/DEPLOY.md` |
