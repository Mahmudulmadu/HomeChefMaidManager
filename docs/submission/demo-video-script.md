# HomeChef AI: 2-minute demo video script

The script for the demo video. It follows the guide's 120-second storyboard (p. 19) and shows the whole app with the sample family. Author: Md. Mahmudul Hasan. Draft of 22 December 2026 (replaces the draft of 20 December).

**The rules this video follows** (guide pp. 18–19, 29)
- At most 2:00, about 265 spoken words.
- The real app is on screen the whole time. The numbers appear as captions over the app, not as separate slides.
- Your webcam in a corner for the whole video.
- Sample data and any sped-up wait are labelled on screen.
- Every number comes from our own tests (`docs/eval/README.md`), from our survey (`survey-results.md`) or from a published source (`business-canvas.md`).
- The video is embedded on slide 4 of the deck (`pitch-deck.md`) and is also played in the 6-minute pitch video.

The guide's storyboard (p. 19) has 6 parts: 1 user and problem, 2 the agent at work, 3 how it works, 4 evidence, 5 why it wins, 6 next and try it. **Owner decision, 22 December 2026:** this video keeps parts 1, 2, 3 and 6 and uses the time of parts 4 and 5 for more of the working app: Ask Sathi, attendance and pay, the grocery list and the budget. Evidence is a caption in part 3 only; the test results and cost come in the slide talk (deck slide 6), and the price and today's alternatives in slides 8 and 9.

The only user research the video claims is the survey of 5 families with a helper in Dhaka (`survey-results.md`; deck slide 7, version A), always with the place. The spoken lines and captions say "several families" and use percentages; the sample size (5 answers) is shown on deck slide 7. Nobody in it has used HomeChef on their own home yet, so the video does not claim time saved.

---

## The sample data you will see

After **Start over** the demo household is always the same. The dates move with the day you record.

| What | On screen |
|---|---|
| The family | **Alex & Sam's home**: Alex, Sam (dislikes mushrooms) and **Mia, severe peanut allergy** |
| The helper | **Rosa**, USD 600 a month, Sunday off. This month so far: Sundays off, 1 absent day ("Sick", 3 days ago) and 1 half day ("Left at noon", 6 days ago) |
| Use soon (Home and Kitchen) | spinach 300 g and mushrooms 250 g **expire tomorrow**; bread 8, chicken breast 600 g and yogurt 500 g in **2 days**; bananas in 3 days. Peanut butter is in the pantry |
| Today's meals before the new plan | Breakfast: Banana oat pancakes. Dinner: Chicken and spinach curry. An approved new plan **replaces** these for its days |
| Today's tasks | Rosa's routine (07:00 breakfast, 07:30 "Pack Mia's lunch box (no peanuts)", cleaning, 17:30 dinner prep) plus the family's tasks. The list changes by weekday |
| Coming up | Mia's school concert (Friday, 17:30); **Sam's birthday dinner** in 9 days, 19:00, **6 guests, one allergic to tree nuts, "No plan yet"** |
| Household memory (Settings) | "Weekday dinners should take 30 minutes or less." "We do the big grocery shop on Saturday mornings." |
| Budget | USD 2,140 a month. **Eating out USD 182 of 120: over budget** (from the 19th of the month on) |
| Recipes | 20 recipes, two with peanuts (Chicken satay with peanut sauce, Peanut noodle salad). HomeChef never plans them for this family |

---

## Before you record

1. **Record on a Tuesday to Saturday in December** (by 31 December). Then "Rosa was absent yesterday" falls on a working day and the pay card shows the numbers in part 3. On a Monday, "yesterday" is Rosa's Sunday off.
2. **Wake the server and enter the passcode before you start recording,** so it is never in the video. Open https://blue-mud-04657e000.5.azurestaticapps.net and wait until the "Waking up HomeChef…" notice goes (about 45 seconds after a pause).
3. **Fresh sample data.** In **Settings**, tap **Start over**. Then open **Home** once: the **Morning brief** writes itself in a few seconds. Start over works once every 5 minutes; the demo also starts fresh every day at 00:00 UTC (04:00 in Dubai).
4. **In Chat, tap New chat** so the chat is empty.
5. **Mind the daily AI allowance.** Your browser counts as a visitor: 60 AI requests or USD 0.25 a day. One full take uses about 7 AI requests and about USD 0.05 (the meal plan, the birthday plan and the peanut request use the planning model; Ask Sathi and the rest use the fast one). Rehearse once, then record two or three takes. If the limit is reached, record the next day. Pages without AI (Home, Kitchen, Budget, Staff, Settings, Rosa's Day Sheet) cost nothing.
6. **Press F11** for a full-screen browser. It hides the address bar, so the private token in Rosa's Sathi link is never shown. Keep the mouse away from the top edge.
7. **Screen:** 1920 × 1080, browser zoom 125%, other tabs closed, notifications off.
8. **Recorder:** Clipchamp (built into Windows 11): **Record & create → Screen and camera**, webcam as a small circle in the bottom-right corner. Record the whole flow in **one take**, in the order of the parts below, saying each part's lines as you go. Then cut the waits in Clipchamp and label each cut "Sped up".
9. **The AI's words vary from run to run.** Say what your take shows. Code makes sure no planned dish contains peanuts and computes every price, total and pay.

---

## Shot list and voice-over

### Part 1 · 0:00–0:22 · The family and the problem

**Screen** (Home page)
- 0:00–0:04: your webcam, large; then shrink it to the corner.
- 0:04–0:22: scroll Home slowly: the sample-data banner → **Morning brief** ("Mushrooms and spinach expire in 1 day", "Eating out is over budget") → **Today's tasks** (07:30 "Pack Mia's lunch box (no peanuts)") → **Coming up** (Sam's birthday dinner, 6 guests, "Guest allergy: Tree nuts", "No plan yet") → **Use soon**.

**On-screen text**
- "Sample data: a made-up family" (the app's banner shows it; keep it in view)
- "100% of the families with a helper we surveyed in Dhaka threw food away last month (survey, December 2026, self-reported)"

**Say**
> I'm Md. Mahmudul Hasan. HomeChef AI runs the home for families with a live-in helper. Meet a sample family: Mia is allergic to peanuts, Rosa is their helper. This morning's brief: spinach and mushrooms expire tomorrow, and eating out is over budget. In our survey of several families in Dhaka, all threw food away last month.

### Part 2 · 0:22–0:46 · The agent at work: one task, start to finish

**Screen**
- **Chat** → tap the suggestion **"Plan dinners for the next 3 days using what's expiring"**.
- "Thinking…" for about 6 seconds: show it **in real time**, or cut it and label the cut.
- The reply and the **Meal plan** card: three dinners from today, each with "Uses soon-to-expire", **"Allergy check passed: Checked 3 meals against allergies: Mia (peanut)"**, and the **Grocery list** with prices and the estimated total.
  - Example from a test run on 22 December: Chickpea and spinach stew (Tue), Chicken wraps with yogurt sauce (Wed), Spaghetti with tomato sauce (Thu); 2 items to buy, about USD 2.25. Your take may choose other dishes.
- Tap **Approve**. The card turns to "Approved".
- Go to **Staff** → Rosa → **Sathi link** → **Open**. Rosa's **Day Sheet** opens: "Good morning, Rosa", **Allergy alerts** (Mia: peanut), **Today's tasks**, and under **Today's meals** tonight's new dinner. Tap **Show steps** on the dinner: the ingredients and the cooking steps.
- If your plan starts tomorrow instead of today, the Day Sheet has no dinner tonight. Then tap **Reject**, and send "Plan dinners for the next 3 days, starting tonight, using what's expiring".

**On-screen text**
- "Real time" during the wait (or "Sped up" if you cut it)
- "Before: 3 separate jobs (meal plan, grocery list, the helper's instructions) · With HomeChef: 1 request, 6.4 s median reply (measured) + one tap"

**Say**
> One request: plan dinners for three days using what's expiring. In about six seconds, the meal planner uses the spinach, chicken and yogurt first, checks Mia's peanut allergy and lists what to buy, with prices. Nothing is saved until I tap Approve. Then tonight's dinner, with its steps, is on Rosa's Day Sheet.

### Part 3 · 0:46–1:16 · How it works: eight agents, each with its own tools

**Where "Show steps" is:** under HomeChef's reply in Chat there is a line **"Handled by: Meal planner"**, and under it a small link **"Show steps (3)"**. Tap it to open the list: "Meal planner: Checked food about to expire", "Meal planner: Searched recipes (allergens left out)", "Meal planner: Made a meal plan card for your approval". A meal plan needs only one agent, so only the Meal planner appears. The other requests below show other agents: **Staff and pay**, **Event planner**.

**Screen** (fast cuts; label every cut wait "Sped up")
- 0:46–0:51: back in **Chat**, tap **Show steps (3)** under the meal-plan reply.
- 0:51–0:56: **Settings** → **AI team**: the 8 agents (Concierge, Kitchen, Meal planner, Staff and pay, Home and memory, Calendar, Event planner, Budget), each marked "Fast model" or "Planning model".
- 0:56–1:03: **Chat** → tap **"Rosa was absent yesterday"** ("Handled by: Staff and pay"), then **"Prepare Rosa's pay for this month"**. The **Pay settlement** card: Monthly salary $600.00 · Deduction: 2.5 unpaid days of 31 (2 absent, 1 half day) −$48.39 · **Net pay $551.61**, and "How it is calculated". Tap **Approve** (the approved pay is also recorded as a staff expense in the Budget).
- 1:03–1:09: **Home** → **Coming up** → Sam's birthday dinner → **Plan it in Chat**. The message is filled in; tap send. The **Event plan** card ("Handled by: Event planner"): a prep checklist, a menu, "Also buying", and **"Allergy check passed"** for Mia's peanuts and the guest's tree nuts. Tap **Approve**.
- 1:09–1:16: type **"Plan chicken satay with peanut sauce for Mia tomorrow"**. HomeChef refuses the peanut dish and offers a safe one (say what yours shows). If it makes a new meal-plan card, do not approve it.

**On-screen text**
- "8 specialist agents · 25 tools · Azure OpenAI"
- "Tested: 42 / 42 live test cases on the final build, 20 designed to break it · a meal plan costs about USD 0.013 (estimated from measured use)"
- "Pay, prices and totals: computed by code, not by the AI"
- "Code checks every planned dish against every allergy, guests' too"
- "Rosa's link: no account; she sees her work, never the budget or private notes"

**Say**
> Show steps lists each tool the agent used. A router passes every message to one of eight agents, each with only its own tools. The staff agent records Rosa's absence and prepares her pay, computed by code. The event planner makes Sam's birthday menu safe for a guest's tree-nut allergy. Ask for peanut satay for Mia, and it refuses. Rosa's link shows only her work, never the budget or private notes.

### Part 4 · 1:16–1:50 · The whole home in one place

**Screen** (label every cut wait "Sped up")
- 1:16–1:27: switch to **Rosa's Day Sheet** (keep it open in its own tab from part 2; Ctrl+Tab). Scroll to **Ask Sathi**, type **"What do I cook tonight, and what must I keep away from Mia?"** and tap **Ask**. The answer comes from her Day Sheet: tonight's dinner and Mia's peanut allergy (say what yours shows). Then scroll to **Your rights and help**: one day off each week, pay on time, she can say no to unsafe work, and the emergency number.
- 1:27–1:33: **Staff** → Rosa → **Attendance**: yesterday now shows **A** (absent, recorded from Chat in part 3). **Pay-run history**: this month is **Approved**.
- 1:33–1:42: **Kitchen** → **Grocery list**: the items from the meal plan and the birthday shopping (marked "Event"), with prices. Tick them → **Add bought items to the budget** → the amount starts at the estimate → **Add to budget** → "… added to Groceries."
- 1:42–1:50: **Budget**: **Staff** now includes Rosa's approved pay, **Groceries** includes the shop just added, **Eating out: Over budget**, and the saving idea.

**On-screen text**
- "Ask Sathi answers only from Rosa's Day Sheet. Nothing she asks is shown to the family."
- "Every total and warning is worked out by the app, not guessed by the AI"

**Say**
> Rosa has her own assistant too. She asks Sathi what to cook tonight; it answers from her Day Sheet and reminds her: no peanuts for Mia. Her page also lists her rights: a weekly day off and pay on time. For the family, yesterday's absence is on the attendance sheet and the pay is approved. Bought groceries go straight into the budget, which warns that eating out is over budget.

### Part 5 · 1:50–1:59 · Next, and try it

**Screen:** your webcam, large, next to the QR code (`media/deck-screenshots/qr.png`) and the link.

**On-screen text**
- "Built: live on Azure · Next: Dubai pilot, family accounts · Limit: English only, sample data · Goal: a fully working agent for real families by May 2027"
- https://blue-mud-04657e000.5.azurestaticapps.net (the passcode is in the portal)

**Say**
> Live today, in English, with sample data. Next: a Dubai pilot with family accounts. Try the link.

---

## The voice-over in one piece (for reading or a teleprompter)

About 265 words.

> I'm Md. Mahmudul Hasan. HomeChef AI runs the home for families with a live-in helper. Meet a sample family: Mia is allergic to peanuts, Rosa is their helper. This morning's brief: spinach and mushrooms expire tomorrow, and eating out is over budget. In our survey of several families in Dhaka, all threw food away last month.
>
> One request: plan dinners for three days using what's expiring. In about six seconds, the meal planner uses the spinach, chicken and yogurt first, checks Mia's peanut allergy and lists what to buy, with prices. Nothing is saved until I tap Approve. Then tonight's dinner, with its steps, is on Rosa's Day Sheet.
>
> Show steps lists each tool the agent used. A router passes every message to one of eight agents, each with only its own tools. The staff agent records Rosa's absence and prepares her pay, computed by code. The event planner makes Sam's birthday menu safe for a guest's tree-nut allergy. Ask for peanut satay for Mia, and it refuses. Rosa's link shows only her work, never the budget or private notes.
>
> Rosa has her own assistant too. She asks Sathi what to cook tonight; it answers from her Day Sheet and reminds her: no peanuts for Mia. Her page also lists her rights: a weekly day off and pay on time. For the family, yesterday's absence is on the attendance sheet and the pay is approved. Bought groceries go straight into the budget, which warns that eating out is over budget.
>
> Live today, in English, with sample data. Next: a Dubai pilot with family accounts. Try the link.

## After recording: checks

- [ ] 2:00 or less.
- [ ] The passcode is never visible, and the address bar never shows Rosa's Sathi link.
- [ ] "Sample data" is visible in every app shot; every cut wait is labelled "Sped up".
- [ ] The approval moments (meal plan, pay, birthday plan) are clearly visible.
- [ ] "Show steps (3)" is opened on screen, and the AI team list in Settings is readable.
- [ ] What you say about the dishes, the steps, the peanut reply and Sathi's answer matches what the screen shows.
- [ ] Rosa's attendance shows yesterday as absent, and the Budget shows her pay and the grocery shop.
- [ ] The pay card's numbers match what you say (December: net $551.61).
- [ ] Every number matches `docs/eval/README.md` and the deck.
- [ ] Webcam visible in the corner throughout.
- [ ] Exported as MP4 (1080p), uploaded unlisted (YouTube or Vimeo), the link added to the portal, to slide 4 and to the Agent Card (item 13).

## Where each number comes from

| Number | Source |
|---|---|
| About 6 seconds; 6.4 s median for a plan | `docs/eval/README.md`, Time per request (planning: 4 requests, median 6.4 s) |
| 42 cases, 20 challenging; 42/42 on the final build | `docs/eval/README.md`, Result |
| USD 0.013 per meal plan (bill, estimated from measured use) | `docs/eval/README.md`, Cost per request |
| 8 agents, 25 tools | `agent-card.md`, sections 4 and 6; Settings → AI team |
| All the families we surveyed (5 of 5, 100%) threw food away last month | `survey-results.md` (5 families with a helper in Dhaka, 20–21 December 2026, self-reported) |
| Pay: $600 salary, 2.5 unpaid days of 31, deduction $48.39, net $551.61 | the pay rule in code (`apps/api/src/homechef/services/payroll.py`): deduction = salary × unpaid days ÷ days in the month. Sample attendance: 1 absent and 1 half day (`seed.py`), plus "absent yesterday" in the video. Valid for a December recording |
| Expiry, Mia's peanut allergy, Rosa, Sam's birthday (6 guests, tree nuts), memories, budget | the sample data (`apps/api/src/homechef/seed_data.py`), fresh after Start over |
