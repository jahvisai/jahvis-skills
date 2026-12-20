---
name: jah-ads-landing-page
description: Pick and build a landing page for one Meta ad campaign from a library of nine tested templates (Instant Quote, Book a Visit, Quiz, Free Trial, Free Consultation, Product Offer, SaaS Trial, Event Registration, Local Voucher), chosen by business type, each with two styles and swappable sections. Builds the page, a thank-you page for each form answer, and one Vercel function that saves the lead first, then sends the same Lead event from the browser pixel and the Conversions API with one shared event_id. Answers can route a lead to a different calendar, inbox or thank-you page, and the business can get an email or Slack notice. It keeps the page headline the same as the ad's promise, saves the ad tags with each lead, and stops on missing privacy links, fake urgency, outcome promises in regulated fields and sample content in a real build. Use for "landing page for this ad", "lead form page", "page for my Meta campaign". It builds and tests; it does not deploy until you say so.
---

# jah-ads-landing-page

One page per offer, one form, thank-you pages on their own addresses, for one ad campaign. The page exists to make the Lead event true: no lead is counted unless it was saved.

## What it needs

- A client folder with `client.json` (name, `privacy_url`, phone, brand colors), `brief.json` (an idea with `status: "approved"`), optionally `kpis.json`.
- Node 20+ and Python 3.9+. Standard library only.

## Steps

1. **Pick by business type.** Open `library/gallery.html` (double-click it) or read `library/index.json`. Each business type has a best template, a runner-up and a style. Read `library/reference-pages.md` for real pages to look at. Show the student the gallery and let them choose.
2. **Read.** The client files. Use only the approved idea. Never build for an idea that is not approved.
3. **Start a page file.** `python3 scripts/build_page.py init --client <folder> --template <id> --style a|b` copies a sample to `<folder>/landing/page.json`. Replace every sample word, number and photo with the client's own facts. Never invent reviews, customers, badges or results. Swap or remove sections (see `library/components.md`). The first section stays a hero.
4. **Routing and notices.** In `routing`, send each answer where it should go (a thank-you page, an https calendar link, an inbox). Optional notices: set `RESEND_API_KEY` and the `NOTIFY_*` or `SLACK_WEBHOOK_URL` names in `template/.env.example`.
5. **Regulated business? Stop here first.** If the template is `visit`, `quiz` or `consult`, or the business is in health, legal, money or housing, show the owner the whole "Regulated businesses: warning list" below and wait for a clear yes in chat. Only then add `--regulated-ok`. Without it the builder refuses (`STOP:`), so a page cannot be built by accident.
6. **Build.** `python3 scripts/build_page.py build --client <folder> --idea <id>` (add `--regulated-ok` only after that yes). Fail closed: it prints `STOP:` and exits 1.
7. **Test.** From this folder run `node --test tests/*.test.js`: 29 tests, of which 28 run and pass and 1 is skipped (it checks a built page, so it runs only when you set `LANDING_DIR=<folder>/landing`; then all 29 pass). Run `python3 -m unittest discover -s tests`: 27 tests pass. Meta, email and Slack are faked. Then `node scripts/dev_server.mjs <folder>/landing`, open it at 390 and 1280 wide, click each answer path, check the redirect, then read `/__log`.
8. **Look.** Screenshot at 390 and 1280. Open them. Fix, repeat. Do not call it done unseen.
9. **Show it.** Tell the person what to approve: headline, claims, consent line, privacy link. Deploying is their yes. See `references/deploy-and-test.md`.

## Choose the template by what the visitor does

| Visitor wants | Template |
|---|---|
| a price now | `quote` |
| a time slot | `visit` |
| advice that fits | `quiz` |
| to try first | `trial` |
| to talk to a person | `consult` |
| to buy one thing | `product` |
| to see the tool | `saas` |
| a seat | `event` |
| a deal on their phone | `voucher` |

## Do not use a landing page when

- a Meta instant (lead) form is enough: the person is on their phone in the app and the ask is small.
- the goal is messages (Messenger, Instagram, WhatsApp) or a phone call.
- the client already has a page that converts: improve that page.

## Regulated businesses: warning list

Health, legal, money and housing. The builder refuses to build a regulated template until you pass `--regulated-ok`, blocks outcome promises ("guaranteed results", "cure", "pain free", "results in 30 days") and needs a `disclaimer` section for `visit`, `quiz` and `consult`.

- No promise of a result, a cure, a win, an approval or a rate. Say what you do, not what will happen.
- No before and after photos, no fake patient or client reviews, no "best" without a named source.
- Show licence numbers and state. Show who answers the phone.
- Do not collect health, case or financial details in the form. Collect a name, phone, email and a reason. Say "call us" for details.
- Money: no "pre-approved" or rate claims without the lender's required lines. Housing: follow fair-housing rules in targeting and words.
- Meta has special ad categories for credit, housing and employment, and rules for health. Read Meta's policy before launch. Ask a licensed professional to review the page.
- This is a checklist, not legal advice.

## The rules that make the Lead event true

- **Save first.** `api/lead.js` writes the lead to a private store. Only then does it send notices, call the CRM and Meta. If the save fails: error 500, no Lead.
- **One event_id.** The server makes the id, saves it, and the browser pixel Lead and the Conversions API Lead both carry it.
- **Hash what Meta says to hash.** Email: trim, lowercase, SHA-256. Phone: digits with country code. First name: letters only. Never hash `fbc`, `fbp`, IP or user agent.
- **`fbc`** from the cookie, or built from `fbclid` as `fb.1.<ms>.<fbclid>`.
- **Test code only in test mode.** Remove it after the test. Delete the test leads.
- **No key in a web address.** The token goes in the request body, the email key in a header.
- **`lead_event: false`** saves a lead but sends no Lead (for "just planning" people), and the page does not fire the pixel.
- **The thank-you pages never fire Lead.** A refresh would double count.
- **No iframe forms.** The form lives on the page.
- **Honest limits.** The rate limit is in memory per function copy; add a host firewall for more. Vercel's free Hobby plan is for non-commercial use only.

## Speed, access, motion

CSS inline, fonts self-hosted woff2, hero image sized with width and height and `fetchpriority=high`, other images lazy, about 4 KB of JS. Labels on every field, contrast at least 4.5:1 (checked), visible focus, and `prefers-reduced-motion` respected.

## Files

- `library/gallery.html`, `library/index.json`: the picker and the business map.
- `library/reference-pages.md`, `library/components.md`, `library/21st-components.md`: look first, swap sections, optional third-party sources.
- `library/fonts/` (with `FONTS.md`), `library/photos/` (sample AI photos, with `PHOTOS.md`), `library/samples/`, `library/thumbs/`, `library/page-json/`.
- `templates/<id>/`: `template.json` and `style.css` for nine templates.
- `shared/`: `base.css`, `sections.css`, `lead-form.js`.
- `scripts/`: `build_page.py`, `components.py`, `build_library.py`, `build_gallery.py`, `dev_server.mjs`.
- `template/`: `api/lead.js`, `lib/lead.js`, `vercel.json`, `package.json`, `.env.example`.
- `tests/`: `lead.test.js`, `test_build_page.py`, `fixtures/`.
- `references/page-fields.md`, `references/deploy-and-test.md`.
- `example/bright-smile/`: a made-up client to try it on.

## Fail closed

Missing file, unapproved idea, headline mismatch (under 70%), no privacy link, bad pixel id or color, low contrast, no hero first, a regulated page without a disclaimer, outcome promises, fake urgency, sample content or sample photos in a real build, a bad route: `STOP:` and exit 1.
