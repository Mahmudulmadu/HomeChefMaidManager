/**
 * Builds the HomeChef survey for families in Bangladesh (bangladesh-kit.md) as a Google Form,
 * with its sections, skip logic, number checks and an answers sheet.
 *
 * How to use:
 *   1. Open https://script.google.com and click "New project".
 *   2. Delete the lines already there and paste this whole file.
 *   3. Click Save, then Run (the function is buildSurvey).
 *   4. Allow access when Google asks. The script only creates one form and one sheet in your Google Drive.
 *   5. The Execution log shows the link to share, the link to edit the form and the answers sheet.
 *
 * Author: Md. Mahmudul Hasan
 */
const VIDEO_URL = 'https://drive.google.com/file/d/1EzdvZ6zZ6ipDCwlzKYz_RGRU0ZEOHzdM/view?usp=sharing';

function buildSurvey() {
  const form = FormApp.create('Running a home with a helper: a 5-minute survey');
  form.setDescription(
    "Hi! I'm Md. Mahmudul Hasan, and I'm building HomeChef, an app for families who employ a domestic helper, " +
    "for Dubai's Create AI Agents Championship. This survey takes about 5 minutes and is anonymous: please don't " +
    "write your name, your helper's name or other personal details. Your answers may be used, without names, " +
    'in my competition entry.');
  form.setCollectEmail(false);
  form.setProgressBar(true);
  form.setAllowResponseEdits(false);
  form.setShowLinkToRespondAgain(false);
  form.setConfirmationMessage('Thank you! Your answers really help.');

  const NEXT = FormApp.PageNavigationType.CONTINUE;
  const SUBMIT = FormApp.PageNavigationType.SUBMIT;

  // Section 1: consent (question 1). "I don't agree" ends the form.
  const q1 = form.addMultipleChoiceItem()
    .setTitle('Your answers may be used, without your name, in the HomeChef competition entry. Do you agree?')
    .setRequired(true);
  q1.setChoices([
    q1.createChoice('I agree, and you may quote my written answers', NEXT),
    q1.createChoice("I agree, but don't quote me", NEXT),
    q1.createChoice("I don't agree", SUBMIT),
  ]);

  // Section 2: the helper (question 2). "No" ends the form.
  form.addPageBreakItem().setTitle('Your helper');
  const q2 = form.addMultipleChoiceItem()
    .setTitle('Do you employ a domestic helper?')
    .setRequired(true);
  q2.setChoices([
    q2.createChoice('Yes, full-time (lives with us)', NEXT),
    q2.createChoice('Yes, part-time (comes for some hours)', NEXT),
    q2.createChoice('Both', NEXT),
    q2.createChoice('Not now, but in the last 2 years', NEXT),
    q2.createChoice('No', SUBMIT),
  ]);

  // Section 3: your home (questions 3-6).
  form.addPageBreakItem().setTitle('Your home');
  single(form, 'How many people work in your home (for example a cook, a cleaner, a nanny, a driver)?',
    ['1', '2', '3 or more']);
  single(form, 'Where do you live?',
    ['Dhaka', 'Chattogram', 'Elsewhere in Bangladesh', 'UAE', 'Another country']);
  single(form, 'How many children live at home?', ['None', '1', '2', '3 or more']);
  single(form, 'Does anyone at home have a food allergy, a strict diet or a health diet (for example diabetes)?',
    ['Yes, a food allergy', 'Yes, a strict or health diet', 'No', 'Prefer not to say']);

  // Section 4: how it works today (questions 7-15).
  form.addPageBreakItem().setTitle('How it works today').setHelpText('Please estimate for last week.');
  minutes(form, 'Last week, about how many minutes did you spend deciding meals and telling your helper or cook what to cook?');
  minutes(form, 'Last week, about how many minutes did you spend on the bazar (grocery) list and shopping?');
  minutes(form, "Last week, about how many minutes did you spend telling your helper the day's tasks (in person, by phone or by chat)?");
  single(form, 'Who usually does the bazar?',
    ['I do', 'Another family member', 'The helper', 'Online delivery', 'A mix']);
  single(form, 'In the last month, how often did food spoil or get thrown away because nobody used it in time?',
    ['Never', 'Once', '2-3 times', 'Every week or more']);
  single(form, "How do you work out your helper's monthly pay when there were leave days or absences?",
    ['Always the same amount', 'I work it out myself', 'Someone else does it']).showOtherOption(true);
  single(form, 'In the last 12 months, was there a misunderstanding about pay, leave or days off?',
    ['Yes', 'No', 'Prefer not to say']);
  form.addCheckboxItem()
    .setTitle("What do you use today for meals, the bazar and the helper's tasks?")
    .setChoiceValues(['I keep it in my head', 'Phone calls', 'Chat messages (WhatsApp, Messenger, IMO)',
      'A paper list', 'A notes app', 'A spreadsheet', 'A recipe or meal app'])
    .showOtherOption(true);
  form.addParagraphTextItem().setTitle('What is the hardest part of running your home with a helper?');

  // Section 5: about HomeChef (questions 16-22).
  form.addPageBreakItem().setTitle('About HomeChef').setHelpText(
    'HomeChef is an app for the family and the helper. You write one sentence, for example "Plan dinners for the ' +
    "next 3 days using what's in the fridge\". HomeChef plans meals that use food before it spoils, checks every " +
    "dish against the family's allergies, makes the bazar list and puts the cooking on the helper's daily page. " +
    'It also records leave days and works out the monthly pay by a clear rule. Nothing is saved until you approve ' +
    "it. The helper gets their own page with today's tasks, cooking steps and allergy warnings. Today the app is " +
    'in English only.');
  form.addSectionHeaderItem()
    .setTitle('Watch the 2-minute demo video first (sample data, no sound needed)')
    .setHelpText('Open this link to see the app: ' + VIDEO_URL);
  form.addScaleItem()
    .setTitle('How useful would this be for your home?')
    .setBounds(1, 7)
    .setLabels('Not useful', 'Very useful');
  single(form, 'Which part would help you most?',
    ["Meal plans from what's at home", 'The bazar list', "The helper's daily tasks", 'Pay and attendance',
      'Family calendar and events', 'Budget', "The helper's own page", 'None']);
  single(form, 'Could your helper use a simple page in English on a smartphone?',
    ['Yes', 'With some help', 'No', 'Not sure']);
  form.addCheckboxItem()
    .setTitle('What would worry you about an app like this?')
    .setChoiceValues(["Privacy of my family's data", "My helper couldn't use it", 'Too much setup', 'The price',
      "I don't trust AI with this", 'Nothing'])
    .showOtherOption(true);
  single(form, 'What is the most you would pay per month for an app like this?',
    ['Nothing, only a free app', 'Up to BDT 200', 'BDT 200-500', 'BDT 500-1,000', 'More than BDT 1,000']);
  form.addCheckboxItem()
    .setTitle('May I contact you?')
    .setChoiceValues(['Yes, for a 15-minute call', 'Yes, to try new versions', 'No, thank you']);
  form.addTextItem()
    .setTitle('If yes: your phone or email (used only for this, and deleted afterwards)');

  // The answers go to a private Google Sheet in your Drive.
  const sheet = SpreadsheetApp.create('HomeChef survey answers (private)');
  form.setDestination(FormApp.DestinationType.SPREADSHEET, sheet.getId());

  let shareUrl = form.getPublishedUrl();
  try {
    shareUrl = form.shortenFormUrl(shareUrl);
  } catch (e) {
    // The long link works too.
  }
  Logger.log('Link to share: ' + shareUrl);
  Logger.log('Edit the form: ' + form.getEditUrl());
  Logger.log('Answers sheet: ' + sheet.getUrl());
}

/** A question with one answer (Google Forms calls it "Multiple choice"). Optional. */
function single(form, title, choices) {
  return form.addMultipleChoiceItem().setTitle(title).setChoiceValues(choices);
}

/** A minutes question: a short answer that must be a number of 0 or more. Optional. */
function minutes(form, title) {
  const check = FormApp.createTextValidation()
    .setHelpText('Please write the minutes as a number, for example 60. Write 0 if none.')
    .requireNumberGreaterThanOrEqualTo(0)
    .build();
  return form.addTextItem().setTitle(title).setHelpText('Minutes, as a number').setValidation(check);
}
