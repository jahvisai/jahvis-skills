---
name: jah-ads-audit
description: Audit a Meta (Facebook and Instagram) ad account without changing anything, for your own business, a student project or a client. Reads with GET requests only, checks setup, tracking, structure, spend with no results, ad fatigue, delivery limits and spend by country and placement, then writes the audit, numbers.json and an ad strategy reference with a ranked fix list. A number Meta did not send shows as "not returned", never 0. Use for "audit this ad account", "what is wrong with these ads" or /jah-ads-audit. Not for making changes.
---

# jah-ads-audit

A read-only health check for one Meta ad account. A script reads the account and does all the counting. You explain
the result in plain words and help the person decide what to fix first. You change nothing in Meta.

## What the script does and what you do

- **The script (`scripts/audit.py`)** pulls the data with GET requests only, applies the checks, and writes
  `reference/audit-YYYY-MM-DD.md`, `reference/numbers.json` and `reference/ad-strategy-reference.md` (account snapshot, what works, what does not, open gaps with owners; later ad skills read it, and its notes section is kept between runs). Every number comes from it.
- **You** read the audit aloud in plain words, answer questions, and turn the fix list into a short to-do list with
  an owner on each line. You never add a number the script did not write.

## Before you run it

1. A `.env` file with `META_ACCESS_TOKEN` and `META_AD_ACCOUNT_ID` (starts with `act_`), in the folder you pass, the ads folder, or the work folder above it.
   Check the names are there. Never print or ask for a value.
2. Optional files make the audit sharper: `kpis.json` (the goal event and cost limits) and `advertiser.json` (or an old
   `client.json`). The goal event comes from `--goal-event`, then `kpis.json`, then `goal.result` in the facts file. Name
   the countries you sell to as `"countries": ["US"]` in either file, and spend anywhere else is flagged. With no goal
   event the audit still runs, but results show as **no data**. Ask the person which
   result counts (for example `lead`), and pass it with `--goal-event lead`.

## Run it

```bash
python3 "<this skill's folder>/scripts/audit.py" --folder "<ads folder>"
```

`--client` works the same as `--folder`. In a staged folder the files go in `1-research/account/` (the strategy reference in `1-research/`). Add `--target 20` to set the target cost per result (else `kpis.json`), `--days 60` to look further back, or `--raw <folder>` to re-run on data saved by `scripts/pull_account.py --out`.
Exit codes: `0` written, `1` a core read failed (nothing was written: say so and show the error text), `2` a key is missing.

## What it checks

- **Setup:** account status, payment method, spending limit, Page.
- **Tracking:** pixel, last fire, goal event seen, ad set event, attribution.
- **Structure:** idle campaigns; objectives that do not fit the goal, both on campaigns that spent and across the whole
  account (0 campaigns aimed at the goal is high, even with no spend); interests Meta has retired; no custom, lookalike
  or saved audiences; ad sets with one ad.
- **Spend with no results**, **Ad fatigue**: as described below.
- **Spend by country and placement** (when Meta sends the breakdown): spend outside the named countries is a fix.
- **Delivery limits:** learning limited, disapproved ads, budget against real cost, and the planned daily budget against
  the target (target x 50 / 7), also when nothing has spent.

The audit finds problems. It fixes nothing.

## After it runs

1. Open `reference/audit-YYYY-MM-DD.md`. Read the **Status by section** lines first, then the **Ranked fix list**.
2. Say what each fix means in one plain sentence, who owns it, and the minutes (these are estimates: say so).
3. Read **What this audit cannot see** aloud. It is part of the audit, not a footnote.
4. If the account has no campaigns, say it is a setup-only audit and stop at the setup and tracking fixes.
5. Offer to turn the fix list into a to-do list. On your own business every owner is "You"; on a client's account some items are the client's. Pausing ads or changing budgets is a separate step, done
   with `jah-meta`, where the approver clicks Approve.

## Honesty rules (never break these)

- **Not returned is not zero.** If the audit says "not returned" or no data, say "I could not see it". Do not write 0.
- **Wait is not a verdict.** Do not call an ad good or bad when the audit says "wait".
- **One result event.** Results are counted by the goal event only, never by "any conversion".
- **No loss claims.** The only money figure about waste is "spent on ads with no results", computed from real spend.
  Never say "you lost" or "you wasted" a number the audit did not compute.
- **Label rules.** A rule marked "our default (estimate)" is a rule of thumb, not a Meta number.
- If the audit says the goal event was never recorded, tell the person to prove tracking first. Results are not trusted until then.
- Never state which attribution setting Meta uses by default. The audit lists what each ad set stores. Tell the person to confirm it in Ads Manager.

## Where the checks come from

- Learning limited and the "about 50 results" idea: Meta's help page on the learning phase.
  https://www.facebook.com/business/help/112167992830700
- Insights are reported in the ad account's time zone. The audit uses explicit dates, never `last_7d`, because
  `last_7d` means the 7 full days before today.
- Everything else is **our starting rule, not Meta's**, and the audit says so near the top. An ad stops
  when it spent 5 x the target plus 1.5 x the target for each result. It waits under that line, in its first 3 days, and for 7 days after
  an edit. Keep it at 20 results or more, at 1.2 x the target or less.
- The audit reads totals, so late results may be missing. Say that before anyone stops an ad.
- An ad is tired only when 3 things are true, and one of them is its first week. The audit does not read that week, so it says
  "not enough data". Never call an ad tired from the audit alone.

## Weekly run (optional)

Make a Claude scheduled task for Monday morning in the ads folder:
`/jah-ads-audit Audit the ad account in this folder. Read only. Compare with last week's audit and tell me what changed.`
It runs read only, so it is safe to schedule. Changes still go through `jah-meta`, where a person clicks Approve.

## Customize it

Set the rules in `kpis.json` under `rules` (`stop_base_multiple`, `watch_multiple`, `stop_per_result_multiple`, `min_days`, `ignore_recent_days`, `keep_min_results`, `keep_multiple`, `scale_min_results`, `scale_window_days`, `scale_step_pct`, `scale_every_days`, `fatigue_frequency`, `fatigue_ctr_drop_pct`, `fatigue_cost_rise_pct`). A starter file is in
`templates/kpis.example.json`. A `kpis.json` made before this rule is refused. Run `jah-ads-kpis` again. With no `kpis.json`, the audit uses `DEFAULTS` in `scripts/ad_rules.py`.

In `scripts/audit.py` you can edit `MIN_IMPRESSIONS`, `EXPECTED_OBJECTIVE` (which campaign objective fits which goal) and the
`minutes` on each `F.add(...)` line.

## Tests

```bash
python3 -m unittest discover -s "<this skill's folder>/tests"
```

The tests use made-up Meta replies. They prove every request is a GET, the key never reaches a web address, and a
failed read writes nothing.
