# Sample output: Bright Smile Dental (made-up business)

All names, numbers and links below are invented.

## What `check` prints

```
Client: Bright Smile Dental (bright-smile)
Known, shown for Approve or Suggest an edit: 11
  have     name: Business name
  have     website: Website address
  have     goal.result: The one result that matters most
  ...
Missing, the form will ask: 13
  REQUIRED budget.monthly: Monthly ad budget
  REQUIRED tools.website_host: What your website is built on
  REQUIRED tools.domain_manager: Who manages your domain name
  REQUIRED access.dataset.exists: Do you already have a Meta pixel on your website?
  REQUIRED access.payment.who_adds: Who will add the payment card to the ad account
  ...
Access to ask for:
  asked              ad_account
  client_says_shared page
  missing            instagram
  missing            dataset
OK: client.json and form.config.json are valid.
```

## What the client sees

Look at [assets/intake-form.png](../assets/intake-form.png): the known items, each with **Approve** or **Suggest an edit**, then
the missing questions, notes, links and files, the Drive folder button, the access steps with your portfolio ID and a Copy
button, and the payment steps.

## What `import-answers` prints

```
Imported d-d22fec678f731baa-ed948d1d: 6 new answers, 10 items approved, 1 suggested edits (goal.monthly_target: open item), 0 files, notes yes.
  access.ad_account: client_says_shared
  access.page: client_says_shared
  access.instagram: asked
  access.dataset: asked
Next: check each shared item in Meta (Business settings), set its status to verified, then run: intake.py check
```

## The open items it adds to `client.json`

```json
[
  {"question": "Client suggests changing \"How many of that result you want each month\" from \"30\" to \"35\". Confirm with the client, then edit client.json.", "owner": "you", "due": ""},
  {"question": "Client has not said they shared the Instagram account yet. Ask, then check it in Meta.", "owner": "client", "due": ""},
  {"question": "Client has not said they shared the Pixel (Meta calls it a dataset) yet. Ask, then check it in Meta.", "owner": "client", "due": ""}
]
```

## Files written

```
my-clients/bright-smile/
  client.json
  form.config.json
  intake/form/            the online form (index.html, api/submit.js, lib/spec.js)
  intake/form-offline/    the one-file form
  intake/answers.json     what the client sent
  intake/notes.md         their notes and links
```

## The optional notice

With a Slack webhook or a Resend key set, you get this when the client sends the form. It has counts only:

```
Intake form sent: bright-smile
13 answers, 1 suggested edits, 2 files.
Saved as draft-abcdef12-1a2b3c4d.
Import the answers to read them.
```
