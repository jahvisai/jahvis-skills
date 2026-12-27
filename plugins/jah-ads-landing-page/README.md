# jah-ads-landing-page

Build one landing page and one thank-you page for one Meta ad campaign. The lead form saves the lead first, then sends the same standard event (Lead, StartTrial, CompleteRegistration...) from the browser pixel and from the Conversions API with one event_id, so Meta counts one, not two and not zero.

![Example session: building the landing page](assets/demo.svg)

## What it produces

- **A picker.** `library/gallery.html` shows eleven templates on phone frames. Pick your business type (contractor, dentist, gym, accountant, shop, nonprofit, app, creator or membership, and 24 more) and see the best template, a runner-up and a style.
- **A choose step.** `build_page.py choose --folder <ads folder> --idea <id>` names the template, style, runner-up, Meta event, missing facts, and when to skip a page.
- **Your brand design** (`brand.design` in `advertiser.json`: palette by job, fonts by job, light or dark) becomes a full palette that always passes 4.5:1; it tells you what it changed. Older folders with only `brand.colors` still work.
- **A design brief** (audience, one feeling, one signature idea, what must be real) and a machine-look warning.
- **An optional text-message checkbox**, never pre-ticked, saved with its exact wording and time.
- **Eleven templates**, each with two styles: Instant Quote, Book a Visit, Quiz, Free Trial, Free Consultation, Product Offer, SaaS Trial, Event Registration, Local Voucher, Donate, App Waitlist. They differ in layout, type, colour and photo treatment. They are not recolours.
- **Swappable sections:** heroes, proof, multi-step and address-first forms, conditional questions, comparison, gallery, calculator, pricing, FAQ, sticky phone button.
- **`landing/`:** the page, one thank-you page for each answer path, and the one Vercel function that saves, hashes and sends.
- **Routing:** each answer can go to a different thank-you page, calendar or inbox. The business can get an email or Slack notice (the lead is saved even if the notice fails).
- The ad tags saved with every lead: utm_source, utm_medium, utm_campaign, utm_term, utm_content, fbclid, _fbc, _fbp, and one event_id.

Phone view of two sample pages (made-up businesses, AI sample photos):

![Instant Quote sample on a phone](assets/sample-quote-phone.png) ![Book a Visit sample on a phone](assets/sample-visit-phone.png)

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have an approved idea in `brief.json` and an ad that sends people to a page.
- You want leads counted only when they were saved.
- You want to test the page and the tracking before any money is spent.

Skip it when a Meta instant form is enough, when the goal is messages or calls, or when the business already has a page that converts. For a full website, use a web design skill. To put ads into Meta, use the ad-builder skill.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-ads-landing-page/` | You build pages for more than one business (yours, students', clients'). |
| Project | `<your-business-folder>/.claude/skills/jah-ads-landing-page/` | One business, and you want the skill saved with it. |

## Install

**Option A: copy it in (best if you will customize it)**

```
Install the jah-ads-landing-page skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-ads-landing-page/skills/jah-ads-landing-page) into ~/.claude/skills/
```

**Option B: install as a plugin (best if you want updates and no edits)**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-ads-landing-page@jahvis-skills
```

Run it with `/jah-ads-landing-page`. Check it worked: type `/skills` and look for `jah-ads-landing-page`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview).
- [Node.js](https://nodejs.org) 20 or newer, and Python 3.9 or newer.
- Your ads folder with `advertiser.json` (or an old `client.json`, with a `privacy_url`) and `brief.json`. A staged folder (`marketing/ads/` with `2-creative/<dated batch>/`) works too. No facts file yet? Set one up with the `jah-meta-client-intake` skill (it sets up your own business too).
- `META_PIXEL_ID` in the ads folder's `.env`.
- To go live: a [Vercel](https://vercel.com) account. The free Hobby plan is for personal, non-commercial use only. A business should use a paid plan or another host.

To try it without your own files: use `skills/jah-ads-landing-page/example/bright-smile/` and pass `--pixel-id 123456789012345`.

## How to use it

```
/jah-ads-landing-page Build the landing page for the approved idea. Test it. Do not deploy yet.
```

1. Open `library/gallery.html` and pick your business type.
2. Claude copies that sample into the ads folder (`init`) and replaces every sample word, number and photo with the business's own facts, in its own voice.
3. For health, legal, money and housing pages it shows you the warning list first and waits for your yes. Then it checks the headline repeats the ad's promise, builds `landing/` and runs the tests with Meta, email and Slack faked.
4. It opens the page on a local test server at phone and desktop width, clicks each answer path, and shows you.
5. You approve the words. Only then does it deploy.

Commands you can run yourself: `python3 scripts/build_page.py choose | init | brief | build | check | look`, `node --test tests/*.test.js`, `node scripts/dev_server.mjs landing`.


Tests, from `skills/jah-ads-landing-page/`: `python3 -m unittest discover -s tests` (93 python tests, all pass) and `node --test tests/*.test.js` (44 node tests: 43 pass and 1 is skipped unless you set `LANDING_DIR` to a built `landing` folder, then all 44 pass). Three example eval cases are in `skills/jah-ads-landing-page/evals/`.

## Customize it

- **Words, sections, form questions, routing:** `landing/page.json` (see `references/page-fields.md` and `library/components.md`).
- **Style:** switch `style` between `a` and `b`, or edit `templates/<id>/style.css`.
- **Colors and fonts:** `brand.design` in `advertiser.json` comes first (colors and fonts), then the colors in `brand/brand.json`, then `brand.colors`. The scripts do not read a logo file.
- **Where leads go:** private Blob store by default. `CRM_WEBHOOK_URL` also sends each lead to your CRM. Email and Slack notices: the `NOTIFY_*` and `SLACK_WEBHOOK_URL` names in `.env.example`.
- **Phone required, country code:** `REQUIRE_PHONE` (or `require_phone` in routing), `DEFAULT_COUNTRY_CODE`.
- **Photos:** use the business's own. The library photos are samples and a real build refuses them.
- **Fonts:** open-licence, bundled (`library/fonts/FONTS.md`).
- **Third-party components:** optional, see `library/21st-components.md`. None are bundled.
- **Rate limit:** `RATE_LIMIT_MAX` and `RATE_LIMIT_WINDOW_MS`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `STOP: message match` | Change the page headline to repeat the ad's promise, or change the ad. |
| `STOP: no privacy policy link` | Add `privacy_url` to `advertiser.json` (or the old `client.json`). |
| `STOP: No advertiser.json (or old client.json)` | Set one up with the `jah-meta-client-intake` skill, or run `python3 scripts/advertiser.py init --folder . --type own --name "Your Business"`. |
| Form shows "We could not save that" | The store failed. Nothing was sent to Meta, by design. Check the Blob store is connected. |
| Events Manager shows two Leads, not one | The event_id did not match. Check both events carry the same ID. |
| Lead counted but nothing in the store | Not possible by design. Open an issue if you see it. |
| `STOP: sample` | You left sample words or a sample photo in a real page. Replace them with the business's own. |
| `STOP: ... regulated business` | The warning list was not confirmed. Show it to the owner, get a yes, then add `--regulated-ok`. |
| `STOP: disclaimer` | Regulated templates (visit, quiz, consult) need a `disclaimer` section. |
| The form is inside another site's box | Move the form onto this page. An iframe hides the lead from the pixel. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE).
