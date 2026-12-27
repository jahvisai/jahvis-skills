---
name: jah-funnel-tracking-qa
description: The go-live tracking check for Meta ads, for your own business, a student project or a client. Sends one test lead, test order or test join down each path (lead form, store checkout, or a join on a hosted community platform) and grades the evidence: tags arrive, the record lands with the ad name, Meta counts the event once and its Test events tab sees it. Writes proof.json and proof.md; missing evidence fails. Use for "is tracking working", "can we launch", "test the funnel". Not for judging ad results.
---

# Funnel tracking check

A form or a checkout can look fine and still record nothing about the ad. Then a month of spend cannot be traced to a customer. Every check needs evidence from the live page, and missing evidence counts as a failure.

Ads go on only after two things: a yes from whoever approves the ads (you, on your own business) and a PASS from this check.

## What you need

- The live page and form or checkout, and permission to add 1 test record (a lead, an order, a join).
- The pixel installed, and the Conversions API (the server copy of each event) sending from the server (Events Manager walks you through it).
- The records as a CSV export, or one pasted row: the lead list, the order export, or the member list. No key to those tools is needed.
- A browser. Do the page steps by hand, or with any browser tool you already use.
- The facts file: `advertiser.json` (or an old `client.json`). The script reads the name, the website, `goal.result` and `offer.billing` from it.

## Pick the paths

| Path | When | What a pass needs |
|---|---|---|
| `focused_page`, `website_page`, `text_signup`, `instant_form` | a lead comes first (form, call, booking, free trial) | the 7 lead checks below |
| `checkout` | a direct purchase: a store or a one-time product | ViewContent, AddToCart or InitiateCheckout, Purchase with value and currency, counted once, the test order in the order records with the ad name, the click id sent, its own order confirmation page |
| `community_join` | a paid or free join on a hosted community or membership platform you do not fully control | the click out to the platform is recorded on your page, joins are counted one way (a welcome page that fires the join event, the platform's own conversion hook if it has one, or a hand count), the test join shows in the member list |

With no `--paths`, `init` picks from the facts and says why: a sales goal or a one-time price gives `checkout`, a join goal or monthly billing gives `community_join`, anything with a lead first gives `focused_page`.

On a hosted platform some things cannot be tracked: its own join page and payment (unless it offers a conversion hook), and a join days later or on another device. `proof.md` lists them. The honest fallback: count joins by hand each day and set them beside the ad clicks for the same dates.

## Before the first test

A test lead or order writes a row in real records and can trigger automations (an email, a text, a receipt). Ask first, and write the answers down:

1. Which list, store or member area does the test go into?
2. What is the test name? Use `TEST DELETE ME`.
3. Who deletes it afterwards (and refunds a test order or join)?

Test events sent to Meta are **not dropped**: they count like real ones [1]. Say so.

## Steps

1. **Make the evidence file:**

   ```bash
   python3 <skill folder>/scripts/qa.py init --folder <ads folder> [--paths focused_page,checkout]
   ```

   It goes in `tracking/evidence.json` (in a staged folder, `3-launches/tracking/`). `--client` works the same as `--folder`.
2. **Print the test links.** Each has the 3 ad tags and a made-up click id (`fbclid=QATEST...`):

   ```bash
   python3 <skill folder>/scripts/qa.py links --folder <ads folder>
   ```

   The made-up click id is for your own records only. Never send it to Meta as a real click.
3. **For each lead path, in a real browser:** open the test link; copy the address the form loaded from into `form_url_seen` (for a form inside another site's box, the iframe's `src`); send 1 test lead named `TEST DELETE ME`; write the thank-you page address and whether it jumped there by itself (`auto_redirect`); in Events Manager open **Test events**, and for each event you watched arrive set `"seen": true` in `events` and write its event id (one browser, one server, same event id). A new test file already lists the event names with `"seen": null`: a name that is only listed fails; fill `meta_checker` with `"ok": true` and where and when you saw it.
4. **For `checkout`:** copy the checkout address into `form_url_seen`; place one test order; for every event you watched arrive in Test events set `"seen": true` (and write its event id when one shows), with `value`, `currency` and `fbc` on each Purchase. An event that is only listed in the file fails its check; write the order confirmation page into `thank_you.url`.
5. **For `community_join`:** fill `click_out` (the platform address and the event your page fires on the click), then whichever ways joins are counted: `welcome_page`, `platform_hook`, `hand_count` (who counts, how). Make one test join (a free test seat or a refunded join).
6. **Read the test record back:**

   ```bash
   python3 <skill folder>/scripts/qa.py crm --folder <ads folder> --path focused_page --csv export.csv --find "TEST DELETE ME"
   ```

   With a pasted row use `--row "ID: 17; Name: TEST DELETE ME; utm_campaign: ..."`. If the row is not found, the test never arrived: that is a failure, report it.
7. **Fill in `cleanup`:** who deletes the test rows, and `"test_code_removed": true` once the test event code is out of the live sign-up.
8. **Grade it:**

   ```bash
   python3 <skill folder>/scripts/qa.py check --folder <ads folder>
   ```

   Exit 0 is PASS. Exit 1 lists what to fix: fix it and test again. It writes `proof.json` and `proof.md` either way.
9. Say which test rows are now in the records so they get deleted.

## The 7 lead checks per path

Tags reach the form. Test lead is in the records. The row shows the right ad name. Click id saved with the lead. Own thank-you page, no auto-redirect. Meta counts the event once. Meta's Test events tab sees it.

Meta merges the page copy and the server copy into 1 event only when the event name and the event id match, and only if both arrive within 48 hours of the first one [2].

## Facts and sources

1. Test events are processed like normal events (`test_event_code` is for testing only; remove it from live sign-ups): https://developers.facebook.com/documentation/ads-commerce/conversions-api/get-started
2. Deduplication needs the same `event_name` and `event_id`, within 48 hours: https://developers.facebook.com/documentation/ads-commerce/conversions-api/deduplicate-pixel-and-server-events

## Test

```bash
python3 -m unittest discover -s <skill folder>/tests
```
