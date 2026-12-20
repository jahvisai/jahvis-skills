# Sample: the practice pages for Bright Smile Dental (made-up business)

Both reports below are real runs on the 2 practice pages that come with the skill. This is the text version. The same run also made `report.html` for the owner: [see the top of it](../assets/report.png). The ad says "$199 teeth whitening in 1 visit".

## Landing page audit

- **Page:** http://localhost:4180/bad/
- **Date:** 2026-12-20

**FAIL. 5 of 100 points.** A pass is 80 or more with no hard fail. A hard fail stops the page at any score.

"Measured" means a script read it from the page. "Judged" means Claude decided by looking at the screenshots and the text.

### Hard fails: fix before any ad runs

- The ad says $199 in 1 visit. The page says from $249. (judged)
- No privacy policy link is on the page (measured)
- The countdown said 09:40. A new visitor 10 seconds later saw 09:55. It does not end at the same moment for each person (measured)
- It promises a cure for a disease, with no proof. client.json says never promise a medical result. (judged)
- The countdown starts again for each visitor, and client.json says nothing about 2 spots. (judged)

### Score by area

| Area | Points |
|---|---|
| Message match with the ad | 0 of 20 |
| Offer | 2 of 15 |
| Proof | 0 of 15 |
| Form friction | 0 of 15 |
| Phone | 0 of 10 |
| Speed | 2 of 10 |
| Policy | 1 of 15 |

### Fix these first

In order of likely effect: hard fails first, then the most points lost. No one can promise a lift from a fix. Change it, then watch your cost per lead.

#### 1. The price badge (hard fail)

- **Problem (judged):** The ad says $199 in 1 visit. The page says from $249.
- **Problem (judged):** A price is there, but "from" hides the real cost.
- **Now:** `Whitening from $249`
- **Change to:** `Whitening in 1 visit: $199 (normally $320)`
- **Effort:** small. **Worth:** 9 points.

#### 2. The countdown and "spots left" bar (hard fail)

- **Problem (judged):** The countdown starts again for each visitor, and client.json says nothing about 2 spots.
- **Problem (measured):** The countdown said 09:40. A new visitor 10 seconds later saw 09:55. It does not end at the same moment for each person
- **Problem (judged):** The countdown is not real, so it does not count as a reason.
- **Now:** `Offer ends in 09:59. Only 2 spots left!`
- **Change to:** `Book by January 31`
- **Effort:** small. **Worth:** 7 points.

#### 3. By the form and at the bottom (hard fail)

- **Problem (measured):** No privacy policy link is on the page
- **Now:** `(no privacy link)`
- **Change to:** `<a href="/privacy">Privacy policy</a>, and a page there that says what you do with the details`
- **Effort:** medium. **Worth:** 4 points.

#### 4. The health promise above the form (hard fail)

- **Problem (judged):** It promises a cure for a disease, with no proof. client.json says never promise a medical result.
- **Now:** `Our treatment is guaranteed to cure gum disease forever.`
- **Change to:** `(Delete this line)`
- **Effort:** small. **Worth:** 4 points.

#### 5. The proof line, right above the form

- **Problem (judged):** No name, number or date.
- **Problem (judged):** The only line near the form is not proof.
- **Problem (judged):** A visitor cannot check it.
- **Now:** `Everyone loves us!`
- **Change to:** `4.9 stars from 212 patient reviews`
- **Effort:** small. **Worth:** 15 points.

#### 6. The main headline, at the top

- **Problem (judged):** The ad is about whitening. The top of the page is a welcome line and an empty picture.
- **Problem (measured):** 0% of the ad headline's main words are in the page headline "Welcome to the Bright Smile family"
- **Problem (measured):** In the ad but not on the page: 199, 1
- **Now:** `Welcome to the Bright Smile family`
- **Change to:** `$199 teeth whitening in 1 visit`
- **Effort:** small. **Worth:** 14 points.

#### 7. The form fields

- **Problem (measured):** 9 fields on view: First name, Last name, Email, Phone, Home address, Date of birth, Insurance company, Insurance member number, Tell us about your dental history
- **Problem (judged):** Insurance and dental history can wait until the visit.
- **Now:** `First name, Last name, Email, Phone, Home address, Date of birth, Insurance company, Insurance member number, Tell us about your dental history`
- **Change to:** `Name, Email, Phone (keep only what you need to call the person back)`
- **Effort:** small. **Worth:** 9 points.

### Later

- The biggest item showed after 15.0 seconds on a slow phone line (good is 2.5 or less) (measured)
- The page weighs 3004 KB in 4 files (measured)
- The page was fully loaded after 15.0 seconds on a slow phone line (measured)
- The first screen talks about the business, not what the person gets. (judged)
- client.json has a refund. The page does not say it. (judged)
- 9 of 10 fields have no label. The hint goes away when you type (measured)
- The page is 150 pixels wider than the phone (measured)
- No button or form is on the first phone screen, and none stays in view. The form starts 1.0 screens down (measured)
- The main button "Submit" is 61 by 24 pixels (measured)
- The button says "Submit" (measured)
- Wrong phone keyboard: Email, Phone. Cannot fill itself: First name, Last name, Email, Phone (measured)
- Hardest to read: "Submit", contrast 1.35 to 1 (needs 4.5) (measured)
- The form does not say how the person will be contacted, and a box is already ticked: "Send me offers from our partners" (measured)

### Better words

- **Headline now:** Welcome to the Bright Smile family
- **Headline option 1, our pick:** $199 teeth whitening in 1 visit
- **Headline option 2:** Coffee stains? Whiter teeth in 1 visit for $199
- **Headline option 3:** Get your teeth whitened in 1 visit. $199, or we refund you.
- **Why that one:** It repeats the ad, so people know they are in the right place.
- **Offer now:** Whitening from $249
- **Offer new:** Whitening in 1 visit: $199 (normally $320). Book by January 31. Not happy? We refund you.
- **Button now:** Submit
- **Button new:** Book my $199 visit
- **Proof now:** Everyone loves us!
- **Proof new:** 4.9 stars from 212 patient reviews

Every number above is from the page, the ad or client.json. The owner says yes to new words before they go live.

### Tracking

The Meta pixel is on the page and reports a page view. This carries no points. The form test checks the Lead event.

### Could not check

- How fast the page answers a tap (INP). This needs real visitors. Look it up at https://pagespeed.web.dev
- If the form works. The audit never sends a form. Use the form test for that.
- Which price is right, $199 or $249. The ad and client.json say $199. Ask the owner

### Ruled out: these are fine

- The layout jump score is 0 (good is 0.1 or less) (measured)
- No pop-up covers the page (measured)

---

## Form test

- **Page:** http://localhost:4181/bad/
- **Date:** 2026-12-20
- **Kind of test:** dry run. No lead was sent. The save was a pretend one inside the browser.

**FAIL. 3 passed, 6 failed, 3 not tested.**

| Check | Result | What was seen |
|---|---|---|
| Every path through the form can be finished | **pass** | 1 path walked to the last button |
| The thank-you shows only after the lead is saved | **fail** | The save was made to fail. The page still said thank you, and it still told Meta about a lead |
| The lead is in the lead list | not tested | Dry run: no lead was sent |
| Tapping the button twice makes 1 lead | **fail** | Two quick taps sent 2 leads |
| Empty boxes and a bad email are stopped, with a message | **fail** | The page sent an empty form and a bad email to the server |
| The business gets the notice | not tested | Dry run: no lead was sent |
| The ad tags and the click id are saved with the lead | **fail** | Not sent with the lead: utm_source, utm_medium, utm_campaign, utm_term, utm_content, fbclid |
| The page and the server tell Meta about the lead with the same id | **fail** | The page tells Meta about the lead with no event id. Meta cannot match it with the server copy, so it can count 2 leads |
| The thank-you page has its own address, and opening it alone does not count a lead | **fail** | The thank-you shows on the same address as the form. Give it its own page |
| Each answer goes to the right place | **pass** | The form has no choices. Every lead goes to /bad/ |
| The form works at phone size and at desktop size | **pass** | Filled in and sent at 390 and 1280 pixels wide (pretend save) |
| The form works on a real phone, opened from the ad | not tested | A script cannot do this. Open the ad preview on your phone, send 1 test lead, then run "record --phone" |

### Paths through the form

1. No choices in the form. Asks: First name, Last name, Email, Phone, Home address, Date of birth, Insurance company, Insurance member number, Tell us about your dental history, Send me offers from our partners. Last button: Submit.

### Delete the test leads

No test lead was sent, so there is nothing to delete.

### Before ads go on

This test shows that the form works. It does not show that Meta ties a lead to the right ad. Run `jah-funnel-tracking-qa` for that, right before launch.

---

## The good practice page

- **Audit:** **PASS. 97 of 100 points.** A pass is 80 or more with no hard fail.
- **Form test, after a real send to the practice server:** **PASS. 12 passed, 0 failed, 0 not tested.**
