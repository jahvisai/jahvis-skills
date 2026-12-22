---
name: jah-ad-builder
description: Checks the offer and the ad copy, decides where each ad goes (fits an existing ad set, new ad set, or new campaign) with the reason, writes launch/ad-package.json, validates it, and drafts everything PAUSED in Meta through the jah-meta skill. It never designs the ads and never turns anything on. Use for "draft these ads in Meta", "where does this ad go", "build the campaign paused", "put these ads in Ads Manager", "check my ad copy".
---

# Ad builder: check, place, draft paused

This skill takes finished ads (pictures or videos and a launch sheet) and gets them into Meta **paused**. It does not make pictures or videos: other skills do that. It does not turn ads on.

## Needs

- The `jah-meta` skill, set up and checked (`jah-meta check` shows OK). All Meta changes go through it.
- A client folder with `client.json`, `kpis.json`, `brief.json` (with approved ideas), `launch-sheet.json`, `creative/` files, and `.env` holding `META_PAGE_ID` and `META_PIXEL_ID` (IDs only; the skill reads only those 2 names).
- Meta's official ads CLI, `meta`, which `jah-meta` uses.

## Steps

1. **Read first.** `client.json`, `kpis.json`, `launch-sheet.json`, `brief.json` if present. If `launch-sheet.json` is missing, stop and say which skill makes it.
2. **Check the offer.** Read `offer_score` in `brief.json` (`parts`, `weakest`, `total`). The validator warns when the total is under 4 and names the weakest part. Open `references/offer-and-money.md`. Say what is missing and propose the fix before building. Use only the client's real facts.
3. **Look at the account.** Run `jah-meta campaign list` and `jah-meta adset list` (read only). Note the objective, status and budget of what exists.
4. **Decide where each ad goes.** Open `references/structure-rules.md`. For each ad, choose `fits_existing_ad_set`, `new_ad_set` or `new_campaign` and write the reason in a full sentence. Show the person the decision and the money check. Flag the placement, age and tracking traps listed in that file.
5. **Always ask:** "Is this ad about housing, credit, employment, politics, gambling or financial products?" Write the answer in `special_ad_categories` (`[]` for none). The validator fails without it.
6. **Write the copy.** Open `references/copy-guide.md`. Up to 5 primary texts, headlines (40 characters or fewer) and descriptions per ad. Use the launch sheet's text if it is there and good. Name each ad's format (the table in the guide) and say if the account's mix is missing one.
7. **Write `launch/ad-package.json`.** Copy `templates/ad-package.example.json`, change the campaign and ad set, then fill the ads from `brief.json`. Only ideas with status `approved` go in. This keeps every copy option and sets the button, the 5 address tags and the file paths:

   ```bash
   python3 <skill folder>/scripts/ad_package.py fill-ads <client>/launch/ad-package.json --client <client> --url <landing page> --campaign-slug <campaign> --adset-slug <ad set>
   ```

   It fails if there are 0 approved ideas. The package keys are:
   - `special_ad_categories` (list), `placement {decision, reason}`, `campaign {name, objective, existing_id, daily_budget_cents}`, `ad_set {name, existing_id, optimization_goal, billing_event, custom_event_type, daily_budget_cents, countries, advantage_audience}`, `ads[] {name, idea, files {1x1, 4x5, 9x16, video}, primary_texts, headlines, descriptions, cta, url, utm {source, medium, campaign, term, content}}`, `ids {page_id, pixel_id, instagram_user_id}` (optional here, otherwise from `.env`), `economics {target_cost_per_result}` (optional, otherwise from `kpis.json`).
   - Budgets are in cents: `10000` is $100.00 a day. Say the dollar amount out loud.
8. **Validate.** Exit 1 means fix it. Warnings are not errors: read them to the person.

   ```bash
   python3 <skill folder>/scripts/ad_package.py validate <client>/launch/ad-package.json --client <client>
   ```

9. **Generate the commands.**

   ```bash
   python3 <skill folder>/scripts/ad_package.py commands <client>/launch/ad-package.json --client <client>
   ```

   It writes `launch/draft-commands.md` and `.json`. Every create command has `--status PAUSED`. The script refuses to write anything else.
10. **Say the pop-up out loud.** Creating paused items runs straight away in `jah-meta`, but tell the person what you are about to create (names, budget in dollars) and get a yes first.
11. **Run the commands one at a time** through `jah-meta`. After each create, copy the new ID from the output into the next command (`<CAMPAIGN_ID>`, `<ADSET_ID>`, `<CREATIVE_ID>`). Stop at the first error and show it.
12. **Read it back.** Run the last command (`jah-meta ad list <ad set id>`) and report the real status of every ad. All must say PAUSED.
13. **Give the person the Ads Manager steps** from the "Do these in Ads Manager" list, because the CLI cannot do them:
    - It sends one image per creative (the 4x5). Different pictures for Stories and Reels (9x16) and square (1x1) are set in Ads Manager: open the ad, **Edit**, **Placement asset customization**.
    - It sets 1 primary text, 1 headline, 1 description. The other options are added as text options in Ads Manager.
14. Write one line in `change-log.md`: the date, "drafted paused", and the ad names.

## Hard rules

- **Never ACTIVE.** Do not pass `--status ACTIVE`, do not run `update` to turn anything on, do not use `meta` directly. Turning on is the go-live step: tracking passes, the client says yes, then `jah-meta` asks the person and waits for their Approve click.
- Never edit a winning ad. Copy it with one change.
- Never invent an ID, a result or a claim. Ask.
- Never print a key. IDs are fine to print, tokens are not.

## What it cannot do

Per-size images per placement, and more than 1 text option per ad, are not in the CLI's create commands. Dynamic creative (`--images`, `--bodies`) exists but needs its own ad set and allows only 1 ad there, so this skill does not use it.

## Test

```bash
python3 -m unittest discover -s <skill folder>/tests
```

The test checks that no generated command can hold ACTIVE, and (when `meta` is installed) that every flag we generate exists in the CLI's own `--help`.
