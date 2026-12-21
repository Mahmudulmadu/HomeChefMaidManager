# HomeChef AI: tester message and feedback form

> **Status, 20 December 2026:** used for testers in Bangladesh before the submission (`bangladesh-kit.md`): add "Bangladesh" to question 3. Also kept for the Dubai pilot from January 2027.

For 3–5 people who try the live prototype: best if they employ a helper, in Dubai or anywhere. Friends and colleagues are fine; say who they were when you report. Part 1 is the message to send them. Part 2 is the form: copy the questions into Microsoft Forms or Google Forms, which collect the answers for you. Make the form anonymous; contact details are asked only for the pilot, and they are optional.

---

## Part 1: message to send with the link

> Hi! Thank you for helping me test **HomeChef**, an AI assistant for homes with a domestic helper. It takes about 10 minutes.
>
> **First, watch this 2-minute video** of the 3 tasks (no sound needed, it has captions): https://drive.google.com/file/d/1EzdvZ6zZ6ipDCwlzKYz_RGRU0ZEOHzdM/view?usp=sharing
>
> **Link:** https://blue-mud-04657e000.5.azurestaticapps.net
> **Passcode:** I'll send it in a separate message.
>
> Good to know:
> - It's a demo with **made-up sample data** ("Alex & Sam's home", helper "Rosa"). Nothing you do affects anyone real.
> - The first time it opens it can take **up to a minute** to wake up. After that it's quick.
> - Other testers use the same demo home, so you may see their changes. It starts fresh every day.
>
> **Please try these 3 tasks:**
> 1. **Meal plan:** open **Chat** and tap the suggestion **"Plan dinners for the next 3 days using what's expiring"**. Look at the card (meals, grocery list, price), then tap **Approve**. Tap **Show steps** under the reply to see what the AI did.
> 2. **The helper's pay:** in Chat, tap **"Rosa was absent yesterday"**, then **"Prepare Rosa's pay for this month"**. Check the pay card and how it was worked out.
> 3. **The helper's view:** open **Staff → Sathi link**. This is the page Rosa would see on her phone: today's tasks, meals with cooking steps and allergy alerts. Ask Sathi a question, such as "What should I cook tonight?"
>
> Then try anything else you like, for example "What's coming up?" or "How is our budget this month?"
>
> **Afterwards, please fill in this 3-minute form:** [form link]
>
> Thank you! Md. Mahmudul Hasan

---

## Part 2: the form (about 3 minutes)

**Title:** HomeChef: your feedback
**Intro:** Thank you for trying HomeChef. Your answers are anonymous and help improve it. They may be used, without names, in the creator's entry to Dubai's Create AI Agents Championship.

| # | Question | Type | Choices |
|---|---|---|---|
| 1 | May we use your answers, without your name, in the competition pitch? | Single choice, required | Yes, and you may quote me / Yes, but don't quote me / No, use them only to improve the app |
| 2 | Do you employ a domestic helper? | Single choice | Yes, live-in / Yes, part-time / Both / No |
| 3 | Where do you live? | Single choice | Dubai / elsewhere in the UAE / another country |
| 4 | Does anyone at home have a food allergy or a strict diet? | Single choice | Yes / No / Prefer not to say |
| 5 | Which tasks did you try? | Multiple choice | Meal plan / The helper's pay / The helper's view (Sathi) / Something else |
| 6 | Did they work as you expected? | Grid: one row per task in Q5 | Yes / Partly / No / Didn't try |
| 7 | Overall, how easy was HomeChef to use? | Rating 1–7 | 1 = very hard, 7 = very easy |
| 8 | How useful would HomeChef be for your home? | Rating 1–7 | 1 = not useful, 7 = very useful |
| 9 | Which part would help you most? | Single choice | Meal plans from what's in the kitchen / Grocery list / The helper's daily tasks / Pay and attendance / Calendar and events / Budget / Sathi for the helper / None |
| 10 | Did seeing the approval cards and "Show steps" make you trust it more? | Single choice | Yes / No difference / No |
| 11 | What was confusing, wrong or missing? | Long text | |
| 12 | What one change would make you use it every week? | Short text | |
| 13 | HomeChef will cost USD 4.99 a month (about AED 18) or USD 49 a year (about AED 180) per home. Would you pay that? | Single choice | Yes / Maybe / No |
| 14 | If not, what would be a fair price per month? | Short text, optional | |
| 15 | How many minutes a week do you spend today deciding meals, making grocery lists and telling your helper what to do? | Number, optional | |
| 16 | Would you like to join a free 4-week pilot in January 2027? | Single choice | Yes / No |
| 17 | If yes: your email or phone (used only for the pilot, deleted afterwards) | Short text, optional | |

**Closing text:** Thank you! If you said yes to the pilot, I'll be in touch in early January.

---

## Reading the results

- **Q6:** for each task, how many said it worked; that is the success rate from real testers (with the number of testers).
- **Q7 and Q8:** the median. Report it as "median 6 of 7 for usefulness (5 testers)".
- **Q9, Q11 and Q12:** the most-wanted part, the top problems, and the **one change** to make (see `interview-guide.md`).
- **Q10:** how many said the approval cards and steps raised their trust: evidence for the 15% trust and oversight criterion.
- **Q13 and Q16:** add these to the interview counts, for demand and pilot interest.
- **Q15:** add to the interview minutes, labelled as self-reported.
- Quote only people who chose "you may quote me" in Q1.
