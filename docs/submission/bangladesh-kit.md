# HomeChef AI: survey and test kit for families in Bangladesh

For Md. Mahmudul Hasan, to collect real answers from families you know in Bangladesh who employ a domestic helper, before the 4 January 2027 submission. Draft of 20 December 2026.

**Status, 21 December 2026:** 5 answers so far, counted in `survey-results.md`. Deck slide 7 (version A), the Canvas, the Agent Card and the video script use them. The survey can stay open until 29 December. If more answers come in, recount them and update `survey-results.md` and every place its last section lists.

**What these answers can show, and what they can't**
- **They can show** that running a home with a helper takes real time and causes real problems (meals, the bazar, instructions, pay), and how people react to the prototype.
- **They can't show** demand or the right price in Dubai, the first market. The deck must say where the answers came from. Dubai demand and the USD 4.99 price are tested in the Dubai pilot.
- **Friends and family tend to be kind.** Report that the answers came through your personal network (not a random sample), and give the real numbers, even small ones.

**Goal by 29 December** (a target): 10–20 survey answers, and 3–5 people who try the prototype.

**Rules**
- Send it only to people who employ a helper (or did in the last 2 years). Ask them to forward it to relatives and friends who do.
- The survey is anonymous. Never ask for the helper's name, age, salary, phone or any personal detail.
- **Send the passcode privately, never in a group.** Keep testers to about 10: each one uses about USD 0.03–0.05 of the USD 3 AI budget (estimate).
- Keep the answers and any contact details private, outside the GitHub repository.
- Report only what people really answered.

## Plan

| When | What |
|---|---|
| 20–21 Dec | Build the survey (below) in Google Forms; fill it in once yourself on a phone. Send Message 1 to 15–25 people you know |
| 21–24 Dec | Send the test link (Message 2) to the people who said they would try the app, and the passcode in a separate message |
| 24 Dec | One reminder (Message 3) |
| 22–29 Dec | Optional: 15-minute calls with people who agreed (`outreach-kit.md`, Part 3) |
| 29 Dec | Close the survey |
| 30 Dec | Count the results (below) and fill in deck slide 7, version A |

---

## The messages

Use your usual greeting. WhatsApp, Messenger or IMO all work.

### Message 1: the request

> Hi [name]! I'm entering Dubai's Create AI Agents Championship with HomeChef, an app that helps families with a domestic helper plan meals and the bazar list, organise the helper's day and work out the monthly pay. Could you help me in one of these ways?
> 1. If you have a helper (full-time or part-time), fill in this 5-minute survey. It's anonymous: [survey link]
> 2. Try the app for 10 minutes and tell me what you think. I'll send you the link and the passcode.
> 3. Forward the survey to relatives or friends who have a helper.
>
> Thank you so much!

### Message 2: for people who will try the app

Send the tester message from `feedback-form.md` (Part 1), with this line added after "Good to know":

> - The sample family uses US dollars and English recipes. Please imagine your own home while you try it.

**The video.** `media/homechef-tour-for-testers.mp4` in the project folder (not in GitHub): 1:57, portrait for phones, captions, no sound, sample data. It shows the 3 tasks in order. Share it in one of two ways:
- send the MP4 file itself on WhatsApp or Messenger (8 MB); or
- share the Google Drive link: https://drive.google.com/file/d/1EzdvZ6zZ6ipDCwlzKYz_RGRU0ZEOHzdM/view?usp=sharing (in Drive, **Share** → General access → **Anyone with the link**, Viewer).

The tester message in `feedback-form.md` and the survey (the "About HomeChef" section) already contain this link.

**If you already made the form** before the link was added: open the form → click any question in the "About HomeChef" section → in the toolbar on the right, click **Add title and description** (the "Tt" icon) → title "Watch the 2-minute demo video first (sample data, no sound needed)", description: the Drive link → drag the block to the top of the section. Google Forms' own **Add video** button accepts only YouTube links, so use this text block for Drive.

Then send the passcode in a separate message. They fill in the feedback form in `feedback-form.md` (Part 2). For this group, make a copy of the form: in question 3, add the choice "Bangladesh"; replace questions 13 and 14 (the USD 4.99 price) with question 20 of the survey below (the most they would pay, in taka).

### Message 3: one reminder, after 3–4 days

> Hi [name], a gentle reminder about the 5-minute survey on homes with a helper: [survey link]. It closes on 29 December. If it's not for you, no problem at all. Thank you!

---

## The survey (about 6 minutes)

### Make the form: the quick way (about 2 minutes)

A small script builds the whole form for you: every question, the sections, the skip logic, the number checks and a private answers sheet.

1. Open https://script.google.com, signed in with your Google account, and click **New project**.
2. Delete the few lines already there, and paste the whole file `bangladesh-survey-form.gs` (in this folder).
3. Click **Save** (the disk icon), then **Run**.
4. Google asks for permission: click **Review permissions** and choose your account. If it says "Google hasn't verified this app", click **Advanced**, then **Go to Untitled project (unsafe)**. This is your own script, and it only creates one form and one sheet in your Google Drive. Click **Allow**.
5. The **Execution log** at the bottom shows three links: **Link to share**, **Edit the form** and **Answers sheet**.
6. Open the share link on your phone and fill it in once to test. Then delete your test answer: in the form, **Responses** tab → ⋮ → **Delete all responses**, and delete its row in the answers sheet.

### Or make it by hand (about 20 minutes)

1. Open https://forms.google.com → **Blank form**. Type the title and the intro text (below) at the top.
2. For each question in the tables: click **+** (Add question), type the question, pick the **Type** shown in the table from the list on the right, and type the choices. Where a list ends with "Other", click **add "Other"** instead of typing it.
3. **Minutes questions (7, 8, 9):** Short answer → ⋮ → **Response validation** → Number → **Greater than or equal to** → 0.
4. **Sections:** click **Add section** (the icon with two bars) before question 2, before question 3, before question 7, and before the HomeChef text. Put the HomeChef text in that last section's description.
5. **Skip logic:** on question 1, ⋮ → **Go to section based on answer** → for "I don't agree" choose **Submit form**. Do the same on question 2 for "No".
6. Turn on **Required** for questions 1 and 2 only.
7. **Settings** tab → Responses → **Collect email addresses: Do not collect**. Leave **Limit to 1 response** off, because it makes people sign in. Presentation → **Confirmation message**: the end-page text.
8. **Responses** tab → **Link to Sheets**, for the answers sheet.

### Share it and read the answers

- **Send** (top right) → the link icon → tick **Shorten URL** → **Copy**. Put that link in Message 1.
- The **Responses** tab shows charts. The answers sheet has one row per person: use `=MEDIAN(...)` on a minutes column for the medians.
- On 29 December: **Responses** tab → switch off **Accepting responses**.

The tables below use Google Forms' own type names: **Multiple choice** = one answer, **Checkboxes** = several answers.

**Title:** Running a home with a helper: a 5-minute survey

**Intro text:**
> Hi! I'm Md. Mahmudul Hasan, and I'm building HomeChef, an app for families who employ a domestic helper, for Dubai's Create AI Agents Championship. This survey takes about 5 minutes and is anonymous: please don't write your name, your helper's name or other personal details. Your answers may be used, without names, in my competition entry.

### Section 1: your home

| # | Question | Type | Choices |
|---|---|---|---|
| 1 | Your answers may be used, without your name, in the HomeChef competition entry. Do you agree? | Multiple choice, required | I agree, and you may quote my written answers / I agree, but don't quote me / I don't agree (→ end) |
| 2 | Do you employ a domestic helper? | Multiple choice, required | Yes, full-time (lives with us) / Yes, part-time (comes for some hours) / Both / Not now, but in the last 2 years / No (→ end) |
| 3 | How many people work in your home (for example a cook, a cleaner, a nanny, a driver)? | Multiple choice | 1 / 2 / 3 or more |
| 4 | Where do you live? | Multiple choice | Dhaka / Chattogram / Elsewhere in Bangladesh / UAE / Another country |
| 5 | How many children live at home? | Multiple choice | None / 1 / 2 / 3 or more |
| 6 | Does anyone at home have a food allergy, a strict diet or a health diet (for example diabetes)? | Multiple choice | Yes, a food allergy / Yes, a strict or health diet / No / Prefer not to say |

### Section 2: how it works today (please estimate for last week)

| # | Question | Type | Choices |
|---|---|---|---|
| 7 | Last week, about how many minutes did you spend deciding meals and telling your helper or cook what to cook? | Short answer (number) | |
| 8 | Last week, about how many minutes did you spend on the bazar (grocery) list and shopping? | Short answer (number) | |
| 9 | Last week, about how many minutes did you spend telling your helper the day's tasks (in person, by phone or by chat)? | Short answer (number) | |
| 10 | Who usually does the bazar? | Multiple choice | I do / Another family member / The helper / Online delivery / A mix |
| 11 | In the last month, how often did food spoil or get thrown away because nobody used it in time? | Multiple choice | Never / Once / 2–3 times / Every week or more |
| 12 | How do you work out your helper's monthly pay when there were leave days or absences? | Multiple choice | Always the same amount / I work it out myself / Someone else does it / Other |
| 13 | In the last 12 months, was there a misunderstanding about pay, leave or days off? | Multiple choice | Yes / No / Prefer not to say |
| 14 | What do you use today for meals, the bazar and the helper's tasks? | Checkboxes | I keep it in my head / Phone calls / Chat messages (WhatsApp, Messenger, IMO) / A paper list / A notes app / A spreadsheet / A recipe or meal app / Other |
| 15 | What is the hardest part of running your home with a helper? | Paragraph | |

### Section 3: about HomeChef

**Text before question 16:**
> HomeChef is an app for the family and the helper. You write one sentence, for example "Plan dinners for the next 3 days using what's in the fridge". HomeChef plans meals that use food before it spoils, checks every dish against the family's allergies, makes the bazar list and puts the cooking on the helper's daily page. It also records leave days and works out the monthly pay by a clear rule. Nothing is saved until you approve it. The helper gets their own page with today's tasks, cooking steps and allergy warnings. Today the app is in English only.

| # | Question | Type | Choices |
|---|---|---|---|
| 16 | How useful would this be for your home? | Linear scale 1–7 | 1 = not useful, 7 = very useful |
| 17 | Which part would help you most? | Multiple choice | Meal plans from what's at home / The bazar list / The helper's daily tasks / Pay and attendance / Family calendar and events / Budget / The helper's own page / None |
| 18 | Could your helper use a simple page in English on a smartphone? | Multiple choice | Yes / With some help / No / Not sure |
| 19 | What would worry you about an app like this? | Checkboxes | Privacy of my family's data / My helper couldn't use it / Too much setup / The price / I don't trust AI with this / Nothing / Other |
| 20 | What is the most you would pay per month for an app like this? | Multiple choice | Nothing, only a free app / Up to BDT 200 / BDT 200–500 / BDT 500–1,000 / More than BDT 1,000 |
| 21 | May I contact you? | Checkboxes | Yes, for a 15-minute call / Yes, to try new versions / No, thank you |
| 22 | If yes: your phone or email (used only for this, and deleted afterwards) | Short answer | |

**End page:**
> Thank you! Your answers really help.

---

## Counting the results

1. **Keep only valid answers:** question 1 is "I agree…" and question 2 is a "Yes" or "Not now, but in the last 2 years".
2. **Split by place** (question 4): Bangladesh, the UAE, elsewhere.

| Questions | What to calculate | Where it goes |
|---|---|---|
| 7, 8, 9 | Median minutes for each, and the median of the total; label them "self-reported estimates" | Deck slides 2, 6 and 7; Canvas §1 |
| 3, 6, 10–13 | How many of N: several helpers, an allergy or diet at home, food thrown away, pay worked out by hand, a pay misunderstanding | Deck slides 2 and 7; Canvas §1 and §6 |
| 14 | The tools people use today | Canvas §4 |
| 15 | 2–3 exact quotes, only from people who chose "you may quote" | Deck slide 7; Canvas §6 |
| 16, 17 | Median usefulness; the most wanted part | Deck slide 7; Canvas §7 |
| 18, 19 | How many helpers could use an English page; the main worries | Deck slide 7 (an honest limit); Canvas §12 risks |
| 20 | The spread of prices named, in taka. **Do not use it to set the Dubai price** | Canvas §10, as a note on a possible later market |
| 21 | Calls and testers | Deck slide 7 |

Add the testers' feedback forms: how many tasks worked, the median ease and usefulness, and **one change** someone asked for. Make that change if it is small (the feature freeze allows small fixes), and note who asked and when.

**How to report it:** for example, "N families with a helper in Bangladesh (Dhaka and Chattogram) answered a survey, 21–29 December 2026, through my personal network (not a random sample). Median y minutes a week on meals, the bazar and the helper's instructions (self-reported). z of N had a misunderstanding about pay or leave in the last year. M people tried the prototype; median usefulness u of 7." Use only your real numbers.
