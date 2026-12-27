---
name: jah-ads-landing-page
description: Chooses and builds the landing page for one Meta ad campaign, for your own business, a student project or a client. It picks one of eleven tested templates and a style from your facts, says which Meta event to count and which facts are missing, says when a page is not needed, uses your brand design, and saves each lead before any event is sent. Use for "landing page for this ad", "lead form page", "which page for this campaign". Not for auditing an existing page (jah-landing-page-audit). It never deploys until you say so.
---

# jah-ads-landing-page

One page per offer, one form, thank-you pages on their own addresses, for one ad campaign. The page exists to make the event true: nothing is counted unless the lead was saved.

## What it needs

- The advertiser's ads folder (your own business or a client): `advertiser.json` (or an old `client.json`) with name, `business_type`, `privacy_url`, phone and the brand design, plus `brief.json` (an idea with `status: "approved"`) and optional `kpis.json`. An old flat folder and a staged folder (`marketing/ads/` with `1-research/`, `2-creative/<dated batch>/`) both work: the page goes in the batch's `landing/` folder. With no facts file, set one up with the `jah-meta-client-intake` skill (it sets up your own business too).
- `--folder <ads folder>` below; the old `--client <folder>` still works.
- Node 20+ and Python 3.9+. Standard library only.

## Steps

1. **Choose.** `python3 scripts/build_page.py choose --folder <ads folder> --idea <id>` (add `--json`). It prints the template and style, a runner-up, one plain reason each, the Meta event, the facts still missing, and when to skip a page (instant form, messages, calls, a page that already converts). Same files in, same answer out. If it asks what kind of business this is, ask the person in plain words, then run choose again with `--business-type "<their words>"` and save their words as `business_type` in `advertiser.json`. A creator, community or membership gets a page whose action is join or buy, never a quote form. Show the owner `library/gallery.html` before they commit.
2. **Read.** The advertiser's files and `rules.md` if there is one. Only an approved idea. Never invent a fact; ask for each missing one.
3. **Start.** `python3 scripts/build_page.py init --folder <ads folder> --template <id> --style a|b` writes `landing/page.json` and an empty `landing/design-brief.json`. It fills the name, phone and checkout link it finds in `advertiser.json`, and lists the sample sections that hold made-up facts: delete each one there are no real facts for, instead of rewriting it with guesses. Replace every other sample word, number and photo with the advertiser's own, in their own voice. Sections are listed in `library/components.md`; fields in `references/page-fields.md`.
4. **Design brief.** `build_page.py brief --folder <ads folder> --audience "..." --feeling warm --signature-kind promise --signature-text "..." --real price,phone` (or fill the file). List in `--real` only what you have for real: audience, one feeling (calm, bold, warm, precise, playful, serious), one signature idea (a promise, a real number or a real quote with its source) and what must be real (photo, price, reviews, address, phone). The feeling changes corners and spacing; the signature becomes a section after the hero. A real build stops without it.
5. **Colors and fonts.** The full design rules in `advertiser.json` `brand.design` come first: the palette by job (`primary`, `accent`, `text`, `background`), light or dark `mode`, and fonts by job (`headline`, `body`; the template font stays as the fallback until you add the font files). Then `brand/brand.json`, then the short `brand.colors` list (`["#primary", "#accent"]`). The builder builds a full palette that always passes 4.5:1 and prints what it changed, for example a pale yellow button darkened on a light page (a dark style can keep it). `page.json` `theme` overrides win. `"use_brand_colors": false` keeps the template palette.
6. **Event.** Each template names an honest Meta event (table below). Set `event` in `page.json` only to pick another allowed one, or to set a `value` you really know.
7. **Texts (optional).** `contact.sms_consent: true` adds its own box: not ticked, not required, plain words with STOP, only when there is a phone field. The lead record keeps the exact words and the time. The form works without it.
8. **Regulated?** For `visit`, `quiz`, `consult`, or health, legal, money, housing: show the owner the warning list below and wait for a clear yes. Only then add `--regulated-ok`.
9. **Build.** `python3 scripts/build_page.py build --folder <ads folder> --idea <id> [--regulated-ok]`. It stops with `STOP:` (exit 1) or prints notes. A "looks machine-made" note is a warning with the reason: fix it.
10. **Test.** From this folder: `node --test tests/*.test.js` (44 tests; 43 pass and 1 is skipped unless you set `LANDING_DIR=<folder>/landing`, then all 44 pass) and `python3 -m unittest discover -s tests` (93 pass). Meta, email and Slack are faked.
11. **Look.** `node scripts/dev_server.mjs <landing folder>`, screenshot at 390 and 1280, open them, fix, repeat. Stop the server after. Deploying is the owner's yes (`references/deploy-and-test.md`).

## The event each template counts

| Template | Event | Notes |
|---|---|---|
| quote, visit, quiz, voucher, consult, app | Lead | visit may use Schedule only if the visitor picks an exact time on the page |
| trial, saas | StartTrial | |
| event | CompleteRegistration | |
| donate | InitiateCheckout | a gift started. Value comes from the amount step and is checked on the server. Report Donate from the donation tool, after the gift is paid |
| product | InitiateCheckout | browser click only. Never Purchase |

`Purchase`, `Donate`, `Subscribe` and `AddPaymentInfo` never come from these pages: the money moves on another site, and a faked sale or gift poisons the ad's learning. If the owner wants sales or gifts counted, turn on Meta tracking in their shop or donation tool, so it reports the paid order. Only Meta standard names are allowed (`template/lib/events.json`). A value is a fixed number or an allowed amount from `routing.json`; a bad amount returns 400 and saves nothing.

## Do not use a landing page when

- a Meta instant form is enough, the goal is messages or calls, or the advertiser already has a page that converts. `choose` says so.

## Regulated businesses: warning list

The builder needs `--regulated-ok`, blocks outcome promises ("guaranteed", "cure", "pain free") and needs a `disclaimer` for `visit`, `quiz`, `consult`.

- No promise of a result, a cure, a win, an approval or a rate.
- No before and after photos, no fake reviews, no "best" without a named source.
- Show licence numbers and state. Do not collect health, case or financial details in the form.
- Credit, housing and employment have Meta special ad categories; health has rules. Ask a licensed professional to review. This is a checklist, not legal advice.

## The rules that make the event true

- **Save first.** If the save fails: error 500, nothing sent.
- **One event_id, one event name.** The server decides the name; the browser fires the name the server returns.
- **Hash what Meta says to hash.** Email lowercase SHA-256, phone digits. Never hash `fbc`, `fbp`, IP, user agent.
- **No key in a web address.** Token in the body, email key in a header.
- **`lead_event: false`** saves but sends nothing. **Thank-you pages never fire an event.** **No iframe forms.**
- **Honest limits.** The rate limit is per function copy. Vercel Hobby is non-commercial.

## Files

`library/` (gallery, index, `choose.json`, samples, thumbs, page-json), `templates/<id>/` (eleven), `shared/`, `scripts/` (`build_page.py`, `choose.py`, `brand.py`, `ai_look.py`, `components.py`, `ads_folder.py`, and `advertiser.py` with `ad_defaults.json`, the shared facts loader: do not edit those two), `template/` (`api/lead.js`, `lib/lead.js`, `lib/events.json`), `tests/`, `evals/` (3 cases), `references/`, `example/bright-smile/`.

## Fail closed

Missing file, unapproved idea, headline mismatch (under 70%), no privacy link, bad color or pixel id, low contrast, no hero first, no design brief, a disallowed event, a bad amount list, funds that do not add to 100, outcome promises, fake urgency, sample content in a real build, a bad route: `STOP:` and exit 1.
