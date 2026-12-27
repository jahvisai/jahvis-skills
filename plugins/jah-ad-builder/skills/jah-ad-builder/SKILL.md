---
name: jah-ad-builder
description: Gets finished ads into Meta switched off, for your own business, a student project or a client. It checks the offer and the copy, decides where each ad goes (an existing ad set, a new ad set or a new campaign) with the reason, writes the ad package, checks it, and drafts everything PAUSED through the jah-meta skill. It never designs ads and never turns one on. Use for "draft these ads in Meta", "where does this ad go", "build the campaign paused", "check my ad copy".
---

# Ad builder: check, place, draft paused

This skill takes finished ads (pictures or videos and a launch sheet) and gets them into Meta **paused**. It works the same for your own business, a student project or a client. It does not make pictures or videos: other skills do that. It does not turn ads on.

## Needs

- The `jah-meta` skill, set up and checked (`jah-meta check` shows OK). All Meta changes go through it.
- The advertiser's ads folder with `advertiser.json` (or an old `client.json`) and an approved `brief.json`. A new folder keeps files in stages (`1-research/`, `2-creative/<dated batch>/`, `3-launches/`); an old flat folder keeps them side by side. The script finds the right place itself.
- `kpis.json` is strongly advised. Without it the script still runs the first 3 test ads from the approved brief, but warns that there is no stop rule yet (no target cost per result).
- A `.env` file in the ads folder holding `META_AD_ACCOUNT_ID`, `META_PAGE_ID` and `META_PIXEL_ID` (IDs only; the script reads only those 3 names, never a token).
- Meta's official ads CLI, `meta`, which `jah-meta` uses.

`<folder>` below is the ads folder. `--client` still works in place of `--folder`.

## Steps

1. **Read first.** `advertiser.json` (or `client.json`), `rules.md` if there is one, `kpis.json`, `brief.json`, `launch-sheet.json` if present. Who approves comes from `budget.approver`; on your own business that is you, in this chat.
2. **Check the offer.** Read `offer_score` in `brief.json` (`parts`, `weakest`, `total`). The validator warns when the total is under 4 and names the weakest part. Open `references/offer-and-money.md`. Say what is missing and propose the fix before building. Use only the advertiser's real facts.
3. **Look at the account.** Run `jah-meta campaign list` and `jah-meta adset list` (read only). Note the objective, status and budget of what exists.
4. **Decide where each ad goes.** Open `references/structure-rules.md`. For each ad, choose `fits_existing_ad_set`, `new_ad_set` or `new_campaign` and write the reason in a full sentence. Show the person the decision and the money check. Flag the placement, age and tracking traps listed in that file.
5. **Always ask:** "Is this ad about housing, credit, employment, politics, gambling or financial products?" Write the answer in `special_ad_categories` (`[]` for none). The validator fails without it.
6. **Write the copy.** Open `references/copy-guide.md`. Up to 5 primary texts, headlines and descriptions per ad, in the advertiser's own voice. The headline limit is a default (40 characters fails, over 27 is a note) that the advertiser's `rules.md` can change. Use the launch sheet's text if it is there and good.
7. **Write the ad package** (`launch/ad-package.json`, or `3-launches/ad-package.json` in a staged folder). Copy `templates/ad-package.example.json`, change the campaign and ad set, then fill the ads from `brief.json`. Only ideas with status `approved` go in:

   ```bash
   python3 <skill folder>/scripts/ad_package.py fill-ads <package> --folder <folder> --url <landing page> --campaign-slug <campaign> --adset-slug <ad set>
   ```

   It fails if there are 0 approved ideas. The package keys are:
   - `approval {covers, by, date}`: what the yes covered, word for word: `"build sheet only"` or `"build, switched off"`.
   - `special_ad_categories` (list), `placement {decision, reason}`, `campaign {name, objective, existing_id, daily_budget_cents}`, `ad_set {name, existing_id, optimization_goal, billing_event, custom_event_type, daily_budget_cents, countries, start_time, advantage_audience}`, `ads[] {name, idea, files {1x1, 4x5, 9x16, video}, primary_texts, headlines, descriptions, cta, url, utm {...}, reuse_creative_id}`, `ids {ad_account_id, page_id, pixel_id, instagram_user_id}` (or from `.env`), `economics {target_cost_per_result, weekly_loss_limit}` (target falls back to `kpis.json`).
   - Budgets are in cents: `10000` is $100.00 a day. Say the dollar amount out loud.
8. **Validate.** Exit 1 means fix it. Warnings are notes, not errors: read them to the person. The output says which defaults were used (the skill's, or the ones changed in `rules.md`).

   ```bash
   python3 <skill folder>/scripts/ad_package.py validate <package> --folder <folder>
   ```

9. **Generate the commands.** This refuses unless `approval.covers` is `"build, switched off"`.

   ```bash
   python3 <skill folder>/scripts/ad_package.py commands <package> --folder <folder>
   ```

   It writes `draft-commands.md` and `.json` in the launch folder. Every create command has `--status PAUSED`. The script refuses to write anything else.
10. **Check the account.** Before the first command, run `account-check` with the account `jah-meta check` shows. A mismatch stops the run:

    ```bash
    python3 <skill folder>/scripts/ad_package.py account-check <package> --folder <folder> --account act_123
    ```

11. **Say the pop-up out loud.** Creating paused items runs straight away in `jah-meta`, but tell the person what you are about to create (names, budget in dollars) and get a yes first.
12. **Run the commands one at a time** through `jah-meta`. After each create, copy the new ID into the next command (`<CAMPAIGN_ID>`, `<ADSET_ID>`, `<CREATIVE_ID>`) and save it in the build record. Stop at the first error and show it:

    ```bash
    python3 <skill folder>/scripts/ad_package.py record <package> --folder <folder> --level ad --name "<ad name>" --id <new id>
    ```

    If a create failed and Meta made nothing, mark it with `--not-created` in place of `--id`. On a retry, run `commands` again first: anything in the record is skipped. Anything sent with no id recorded stops the run (see Launch guards).
13. **Read it back.** Run the last command (`jah-meta ad list <ad set id>`) and report the real status of every ad. All must say PAUSED.
14. **Give the person the Ads Manager steps** from the "Do these in Ads Manager" list, because the CLI cannot do them:
    - It sends one image per creative (the 4x5). Different pictures for Stories and Reels (9x16) and square (1x1) are set in Ads Manager: open the ad, **Edit**, **Placement asset customization**.
    - It sets 1 primary text, 1 headline, 1 description. The other options are added as text options in Ads Manager.
15. Write one line in `change-log.md`: the date, "drafted paused", and the ad names.

## Launch guards

- **Same account.** The ad account in the package, `META_AD_ACCOUNT_ID` in `.env`, the launch sheet, `advertiser.json` (or `client.json`) and the build record must all agree. Every value is read on its own (each `.env` file and line, each advertiser field), and `act_123` and `123` count as the same. Any two that differ stop the run and the message names each one. Every printed command starts `jah-meta --account act_...` with that one account, so `jah-meta` cannot act on a different account. Before a budget change or switch-on, `account-check` also compares the account `jah-meta` is about to use.
- **Build record.** Every built item is saved by its Meta id in `launch/build-record.json`. `commands` reads it first and skips what exists.
- **Sent, no id yet.** Before `commands` prints a create, it writes that item into the build record as "sent, no id yet". The next `commands` run prints no create at all while any such item is left: it prints the `jah-meta ... list` command to find the item by its exact name. Record the id you find (`record --id`), or `record --not-created` when nothing with that name exists. Only then is that create printed again. The blocked run also replaces both saved drafts (`draft-commands.md` and `.json`) with a BLOCKED notice that holds only the lookup and the two record answers, so an old draft cannot be followed by mistake. Every draft that prints creates opens with: run each create once, then record its id before the next one.
- **One run at a time.** `commands` and `record` hold a lock file (`build-record.json.lock`) while they run. A second run stops. After a crash, delete the lock file by hand.
- **What this does not promise.** The script checks its own record. It does not look inside Meta by itself, and it cannot stop a create someone runs by hand outside these steps. The lookup step is how a lost id is found.
- **Safe values.** Word fields (objective, optimization goal, billing event, conversion event, button, countries) must be one of the allowed values, ids and budgets must be numbers, and every value in a command is quoted. A value with `;`, `|`, `&` or a line break cannot run as a second command.
- **Named countries.** An ad set lists its countries as 2-letter codes. Worldwide, or an audience that only lists countries to leave out, fails.
- **Start time.** Every new ad set has a `start_time`.
- **The yes covers what it says.** `"build sheet only"` lets you check the package; `"build, switched off"` lets you build it paused. Switching ads on is a separate, named yes in `jah-meta`.
- **Structure.** One ad set per angle with 3 to 5 ads (outside that range is a note). The budget comes from what the advertiser can afford to lose in a week, split across the ad sets. If one ad set's week is under about twice the cost of a result, cut the number of ad sets. A winner is copied with `reuse_creative_id`, so it keeps its likes and comments.

## Hard rules

- **Never ACTIVE.** Do not pass `--status ACTIVE`, do not run `update` to turn anything on, do not use `meta` directly. Turning on is the go-live step: tracking passes, the approver says yes (on your own business that is you, in this chat), then `jah-meta` asks the person and waits for their Approve click. This holds for every advertiser.
- Never edit a winning ad. Copy it with one change.
- Never invent an ID, a result, a review, a number or a deadline. Ask.
- Never print a key. IDs are fine to print, tokens are not.

## What it cannot do

Per-size images per placement, and more than 1 text option per ad, are not in the CLI's create commands. Dynamic creative (`--images`, `--bodies`) exists but needs its own ad set and allows only 1 ad there, so this skill does not use it.

## Test

```bash
python3 -m unittest discover -s <skill folder>/tests
```

The tests check that no generated command can hold ACTIVE, the own-business and old client folder runs, the headline defaults and `rules.md` changes, the launch guards, and (when `meta` is installed) that every flag we generate exists in the CLI's own `--help`.
