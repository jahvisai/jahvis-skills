---
name: jah-ads-optimizer
description: Weekly Meta ads decisions for your own business, a student project or a client. Sorts each ad into keep, fix, stop or too early with the number behind it, finds which step broke and the level to change (ad, ad set, campaign, page, follow-up), shows return on ad spend beside cost per result on a sales goal, proposes budget moves and 2 new ad ideas. Changes nothing itself. Use for "optimize the ads", "what should I cut or scale", "why did my ads get worse" or /jah-ads-optimizer. Not for building new ads.
---

# jah-ads-optimizer

A weekly decision file. A script reads files you already have and does all the sorting and arithmetic. You write the
words of the two new ad ideas and explain the calls. You change nothing in Meta: the file ends with `jah-meta`
commands that the approver (you, on your own business) says yes to one at a time.

## What the script does and what you do

- **The script (`scripts/optimize.py`)** is offline. It never calls Meta. It sorts each ad into keep, fix, stop or
  too early, finds which step broke, names the level to change, proposes budget moves, picks which one thing each new
  idea changes, and writes `decisions/YYYY-MM-DD.md` with the commands (in a folder with stage folders: `4-reports/decisions/`).
- **You** fill the gaps marked `[[WRITE: ...]]` (the two ideas), using `brief.md` and `research.md`, then run
  `python3 scripts/optimize.py --folder . --check` until it reports 0 gaps. You also explain the calls in plain words.

## Needs

- The folder with `advertiser.json` (or an old `client.json`). In a staged folder the reports are in `4-reports/` and `kpis.json` in `1-research/`; the script finds them.
- `reports/*/numbers.json` from the `jah-ads-report` skill. The newest must end within the last 14 days, or the
  script stops (exit 1) and writes nothing. Run the report first.
- `kpis.json` with `goal_event`, `target_cost_per_result`, `max_cost_per_result`, and under `rules`:
  `stop_base_multiple`, `stop_per_result_multiple`, `min_days`, `ignore_recent_days`, `keep_min_results`, `keep_multiple`, `scale_min_results`, `scale_window_days`, `scale_step_pct`, `scale_every_days`, `fatigue_frequency`, `fatigue_ctr_drop_pct`, `fatigue_cost_rise_pct`.
  A `kpis.json` made before this rule is refused. Run `jah-ads-kpis` again. `max_cost_per_qualified_lead` and `max_cost_per_customer` let it judge what happens after the lead. With no
  `scale_step_pct` or `scale_every_days` the script proposes no budget move: a wrong guess there spends money.
- 2 or more weekly reports to see what broke. With one report there is nothing to compare, so no cause is named. To call an ad tired it
  also needs the report from the ad's first week and the 2 reports before the newest.
- Optional: `change-log.md` (one line per live change, starting with a date, such as `2026-12-10 | Set 1: raised budget`),
  `budget.monthly` in the facts file (caps any raise), `rules.md` (for example `- Price in ideas: no`), `brief.md` and `research.md` for the ideas.

## Run it

```bash
python3 "<this skill's folder>/scripts/optimize.py" --folder "<ads folder>"
```

`--client` works the same as `--folder`. Exit `0` written, `1` no usable report (nothing written), `2` `kpis.json` missing or incomplete.

## The calls, in plain words

- **Keep:** 20 results or more, at 1.2 times the target or less.
- **Fix:** people are tired of the ad, or it is past its stop line but the page is what broke. Make a new version that changes
  one thing. Never edit a live ad.
- **Stop:** start with 5 times the target. Add 1.5 times the target for each result so far. The ad has spent that much.
  At a $20 target that is $100 with 0 results, and $160 with 2.
- **Too early:** this means wait. The ad is under its stop line, live under 3 days, edited in the last 7 days, or has no result data.
  A new or edited ad waits even when it is over the line. Do not argue with that.

**Tired** needs all 3: seen 3 times or more in 7 days, link CTR down 20 percent or more from the ad's first week, and cost per result
up 25 percent or more on the 14 days before. If one is missing, the file says "not enough data". Never call that ad tired.

The weekly reports hold totals, so late results may be missing. The file says so. When a report has daily rows, the script leaves out
the last 2 days (3 for sales), both the spend and the results.

When the budget is on the campaign, judge the whole campaign. Do not stop or raise one ad set because of one row.

A number Meta did not send is written "not returned", never 0.

## Return on ad spend (sales goals)

When `goal_event` is `sale` and the reports hold purchase value, the file shows ROAS (sales value divided by ad spend) for the
account and for each ad, beside cost per result, and compares it with `break_even_roas` from `kpis.json`. An ad with a fine cost per
result but ROAS under break-even does not pay for itself yet: say so. When purchase value is missing, the file says ROAS cannot be
read and the calls use cost per result only: send value and currency with each Purchase (the `jah-funnel-tracking-qa` skill tests it).

## Which level to change

The script compares last week with the weeks before, one step at a time, in this order. A step **broke** when it got at
least 25 percent worse on enough data. The step that moved the cost most is the cause.

1. **CPM rose:** Meta charges more to show the ads. **Change the ad set** (wider audience or placements).
2. **Link CTR fell:** people stopped clicking. **Change the ad** (new hook or picture).
3. **Landing page view rate fell:** they click but the page does not open. **Fix the page** (speed, pixel).
4. **Conversion rate fell:** they see the page but do not finish. **Fix the page or form.**
5. **After the lead:** too few real buyers means **fix the form or the message**. Enough real leads but too few customers
   means **fix the follow-up**. This needs `qualified` and `customer` columns in the report's `customer-records.csv`.

Other answers:

- **Leave it:** the cost is at or under target, it is too early, it was changed in the last 7 days, or Meta still shows
  it learning. Learning limited with a good cost is also "leave it". Meta says that is not a penalty.
- **Change the ad:** also when the tired ads took half or more of last week's spend.
- **Change the ad set:** also when it is learning limited and the cost is over target.
- **Start a new campaign:** the goal in `kpis.json` is not the goal the ads were built for. No ad is judged in that case.
  A different offer or objective also needs a new campaign. The script cannot see those, so you ask.

When the page broke for the whole ad set, the script does not pause an ad for it. Say that clearly.

## After it runs

Explain the level first, with its number. Then:

1. Fill every `[[WRITE: ...]]` gap. Each idea changes ONLY the one thing named, keeps the rest of the base ad, uses
   plain words. A price may be shown by default (many long-running ads show one). The file says which set of rules it used
   ("Price in ideas: allowed" or "not allowed"). An advertiser who never shows a price writes `- Price in ideas: no` in `rules.md`.
   Near-copies count as one idea.
2. Run `--check`. Read the file to the person: calls first, then budget moves, then ideas.
3. The commands block lists pauses and budget raises. Run one only when the approver says yes to that line. `jah-meta`
   asks for the click. Budgets are in cents. After each change, add a dated line to `change-log.md`.
4. Never run a command that is not in the file. Never edit a live ad.

## Whose rules are these

- **Meta says:** an ad set usually leaves the learning phase after about 50 results in the week after its last significant
  edit [1]. Learning limited means it is unlikely to get there [2]. A change to targeting, creative, optimization event or
  bid strategy restarts learning. So does a new ad in the ad set, or a pause of 7 days or longer. A budget change may, by
  size. Meta publishes no percentage [3].
- **Ours:** the stop line, the 3-day and 7-day waits, 20 results to keep, 30 on the ad set in 28 days to scale, raise 20 percent then
  wait 7 days, the 3 signs of a tired ad, one batch of new ads a week, and 25 percent as "broke". These are starting rules. The
  stop, keep, scale and tired rules live in `kpis.json`. The file labels each one.

Sources: [1] https://www.facebook.com/business/help/112167992830700 [2] https://www.facebook.com/business/help/269269737396981
[3] https://www.facebook.com/business/help/316478108955072

## Customize it

- Change the rules in `kpis.json`, not in code.
- In `scripts/optimize.py`: `BROKE_PCT`, `BATCH_DAYS`, `MAX_REPORT_AGE_DAYS`, `EDIT_WORDS` and `LAUNCH_WORDS` (the
  words in `change-log.md` that count as an edit or a launch), and `VARIABLES` (the things an idea may change).

## Tests

```bash
python3 -m unittest discover -s "<this skill's folder>/tests"
```

They use made-up report files. They prove each call carries its number, every level above, a raise that obeys the rules, stale or missing
input writes nothing, and the script has no code that can reach Meta or run a command.
