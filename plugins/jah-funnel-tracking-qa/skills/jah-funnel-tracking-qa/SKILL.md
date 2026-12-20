---
name: jah-funnel-tracking-qa
description: The go-live tracking check for Meta ads. Sends one test lead down each way a lead can come in, then grades the evidence: the ad name reaches the form, the lead lands in the CRM with the right ad name and click id, the thank-you page has its own address, Meta counts the event once (page code plus server), and Meta's Test events tab sees it. Writes tracking/proof.json and proof.md. Missing evidence fails, and 0 paths tested fails. Use before ads are turned on, after any change to the page, form or pixel, and for "is tracking working", "can we launch", "test the funnel".
---

# Funnel tracking check

A form can look fine and still record nothing about the ad. Then a month of spend cannot be traced to a customer. Every check needs evidence from the live page, and missing evidence counts as a failure.

Ads go on only after two things: the client's yes (the plan page) and a PASS from this check.

## What you need

- The live landing page and form, and the client's permission to add 1 test lead to their records.
- The pixel installed, and the Conversions API sending from the server (lesson 7.1).
- The client's lead list as a CSV export, or one pasted row. No key to the client's tools is needed.
- A browser. You can do the page steps by hand, or with any browser tool you already use.

## Before the first test lead

A test lead writes a row in the client's records and can trigger their automations (an email, a text). Ask first, and write the answers down:

1. Which list or board does the test lead go into?
2. What is the test name? Use `TEST DELETE ME`.
3. Who deletes the row afterwards?

Test events sent to Meta are **not dropped**: they count like real ones [1]. Tell the person.

## Steps

1. **List every way a lead can come in** (`focused_page`, `website_page`, `text_signup`, `instant_form`) and create the evidence file:

   ```bash
   python3 <skill folder>/scripts/qa.py init --client <client folder> --paths focused_page,website_page
   ```

2. **Print the test links.** Each has the 3 ad tags and a made-up click id (`fbclid=QATEST...`):

   ```bash
   python3 <skill folder>/scripts/qa.py links --client <client folder>
   ```

   The made-up click id is for the client's records only. Never send it to Meta as a real click.
3. **For each path, in a real browser:**
   - Open the test link. After the form loads, find the address the form loaded from. For a form inside another site's box (an iframe), that is the iframe's `src`, not the page address. Copy it into `form_url_seen`. If the 3 tags are not in it, that is the failure.
   - Send 1 test lead named `TEST DELETE ME`.
   - Write down the thank-you page address, and whether the page jumped there by itself (`auto_redirect`). It needs its own address and no automatic redirect.
   - In Events Manager, open **Test events**. Write each event into `events`: one `"via": "browser"` and one `"via": "server"`, each with its event id. The ids must match.
   - Fill `meta_checker` with `"ok": true` and where and when you saw it. No evidence, no pass.
4. **Read the lead back from the client's records.** Export their list to CSV (or copy the row) and run:

   ```bash
   python3 <skill folder>/scripts/qa.py crm --client <client folder> --path focused_page --csv leads-export.csv --find "TEST DELETE ME"
   ```

   With a pasted row use `--row "ID: 17; Name: TEST DELETE ME; utm_campaign: ..."` instead of `--csv`. If the row is not found, the test lead never arrived: that is a failure, report it.
5. **Fill in `cleanup`:** who deletes the test rows, and `"test_code_removed": true` once the test event code is out of the live sign-up.
6. **Grade it:**

   ```bash
   python3 <skill folder>/scripts/qa.py check --client <client folder>
   ```

   Exit 0 is PASS. Exit 1 lists what to fix: fix it and test again. It writes `tracking/proof.json` and `tracking/proof.md` either way.
7. Tell the person which test rows are now in the client's records so they get deleted.

## The 7 checks per path

Tags reach the form. Test lead is in the CRM. CRM shows the right ad name. Click id saved with the lead. Own thank-you page, no auto-redirect. Meta counts the event once. Meta's Test events tab sees it.

Meta merges the page copy and the server copy into 1 event only when the event name and the event id match, and only if both arrive within 48 hours of the first one [2].

## Facts and sources

1. Test events are processed like normal events (`test_event_code` is for testing only; remove it from live sign-ups): https://developers.facebook.com/documentation/ads-commerce/conversions-api/get-started
2. Deduplication needs the same `event_name` and `event_id`, within 48 hours: https://developers.facebook.com/documentation/ads-commerce/conversions-api/deduplicate-pixel-and-server-events

## Test

```bash
python3 -m unittest discover -s <skill folder>/tests
```
