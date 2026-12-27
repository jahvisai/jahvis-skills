---
name: jah-ads-kpis
description: Set Meta ads targets from the business's own money, for your own business, a student project or a client. Works out the most you can pay per result for a lead business, a store or one-time product, or a monthly membership, reads past account numbers first, checks dated published benchmarks, then writes kpis.json and a plain kpis.md with the stop, wait, scale and tired-ad rules. Use for "set KPIs", "what should a lead cost", "what can I pay per sale" or /jah-ads-kpis. Not for judging live ads (use jah-ads-optimizer).
---

# jah-ads-kpis

Targets come from what the business can afford, then get checked against what others paid. Never the other way round.
A script does the math and shows every step. You write nothing about money from memory.

## Settings

- **Advertiser folder:** the folder with `advertiser.json` (or an old `client.json`). If neither is there, stop and say: make one with `python3 scripts/advertiser.py init --folder . --type own --name "Your Business"`.
- **Scripts:** `scripts/kpis.py` (math, save benchmark, build) and `scripts/validate_kpis.py` (check). Python 3, standard library only. Pass the folder with `--folder` (`--client` and `--dir` also work).
- **Reads:** the facts (`economics`, `offer`, `goal`, `budget`), `reference/numbers.json` if it exists, `research/benchmarks.json` if it exists.
- **Writes:** `research/benchmarks.json`, `kpis.json`, `kpis.md`. In a staged folder (`1-research/`, `2-creative/` ...) these live in `1-research/`; the script finds the right place. Changes nothing in any ad account.

## Three kinds of business

The script picks the kind from the facts and says which one it used.

| Kind | When | Money math | Close rate |
|---|---|---|---|
| Lead business | the goal is leads or calls | revenue per customer minus cost to deliver | needed |
| Direct sale or store | the goal is sales, a purchase or a checkout | price (or `revenue_per_customer`) minus `cost_to_deliver`. A $34 product that costs $14 gives $20 | skipped: the result IS the sale |
| Monthly membership | `offer.billing` is `monthly`, or `economics.price_per_month` is set | `price_per_month` x `months_kept`, minus `cost_to_deliver` a month x months kept. $25 a month kept 6 months is $150 | skipped for a paid join. A free trial or a lead first needs `economics.trial_to_paid_rate` |

If `economics.max_cost_per_result` is filled in, it is shown beside the math and the LOWER of the two is used, with a line saying which.

## Process

1. **Check the inputs.** Open the facts file. Every number the kind needs must be real: never guess one. Say what each means in one line: revenue per customer is what one customer pays in total; cost to deliver is what it costs to serve them; close rate is how many of 100 leads become customers; months kept is how long a member stays on average. For a lead goal, also ask: "Out of 100 leads, how many are real buyers for you?" Write it as `economics.qualified_rate` (it cannot be lower than the close rate). No answer is fine: leave it out.
2. **Membership with no months kept:** ask for it (billing records show it). Never guess it. If the person wants a first look, run with `--one-month-floor`: the math at 1 month, clearly marked ESTIMATE. Replace it with the real number before ads run.
3. **Show the math.** Run `python3 scripts/kpis.py math --folder <folder>`. Show the printed steps as they are. The script fails on a missing number or a business that loses money on every customer. Report that plainly. Do not work around it.
4. **Use the account's own numbers first.** If `reference/numbers.json` exists (the audit skill writes it), `build` reads it. The cost per result is the whole account's: total spend divided by total results. It uses an account total when the file has one, and adds up every ad or campaign when it does not. If spend or results are missing it prints "not returned": say that, never fill it in. Those numbers are ACCOUNT DATA and beat every benchmark. If the file is missing, say so.
5. **Research benchmarks.** Read `templates/benchmark-sources.md`. Use only a published data set that shows its year, says what it measured and how big its sample was. Open the page, read it yourself, then save each number:
   `python3 scripts/kpis.py add-benchmark --folder <folder> --metric cost_per_lead --value 61.56 --unit usd --source <page address> --year 2026 --published 2026-09-14 --segment "<industry>" --measured "<what it measured>" --sample "<how many campaigns>"`
   The script refuses a number with no source address, no year, no measured line or no sample. A refusal is the answer: find a better source. Never write a number from memory.
6. **Build.** Run `python3 scripts/kpis.py build --folder <folder>`. It writes `kpis.json` and `kpis.md`, prints which defaults it used, the reality check, then runs the validator. If the advertiser changed a rule in `kpis.json`, the build keeps it and prints it: repeat that line. Add `--reset-rules` only when they ask to go back to the starting rules.
7. **Check and report.** Run `python3 scripts/validate_kpis.py <path to kpis.json>` and report its exit code. Then say, in plain words: the kind of business, the most you can pay per result, the target, the one number to watch, any WARNING, and which numbers are ACCOUNT DATA, BENCHMARK or ESTIMATE.

## The one number to watch

- **Goal is leads:** cost per lead. Switch to cost per customer as soon as you know which leads bought.
- **Goal is calls:** cost per booked call. Same switch.
- **Goal is sales or paid joins:** cost per sale (or join). The sale is already a customer.

Why cost per customer beats cost per lead: $10 leads that buy 2 in 100 cost $500 per customer. $40 leads that buy 20 in 100 cost $200 per customer.

## Our rules (not Meta's)

`kpis.json` holds `rules`, and `rules_why` holds the reason for each in plain words. `kpis.md` explains them with real dollar amounts. They are our starting rules, and the advertiser can change any number in `kpis.json`. A new build keeps their number:

- **Stop:** `stop_base_multiple` 5 and `stop_per_result_multiple` 1.5: 5 times the target with 0 results, plus 1.5 times the target for each result. In our simulation this line wrongly stopped 4.5% of good ads and caught 79% of ads that cost double.
- **Watch:** `watch_multiple` 2. 0 results after 2 times the target, still under the stop line: still a wait, but watch it.
- **Wait:** under the stop line, live under `min_days` 3 full days, or edited in the last 7 days.
- **Late results:** leave out the newest `ignore_recent_days` days (2 for leads and calls, 3 for sales), so a verdict is never made on today.
- **Promising:** 3 or more results in 7 days at or under the target. Leave it alone. It is not a winner until the keep line.
- **Keep:** `keep_min_results` 20 or more, at `keep_multiple` 1.2 times the target or less.
- **Scale:** the ad set only. `scale_min_results` 30 in `scale_window_days` 28, at or under the target. Raise `scale_step_pct` 20 percent at most, then wait `scale_every_days` 7.
- **Tired:** all 3 signs: `fatigue_frequency` 3 or more in 7 days, link CTR down `fatigue_ctr_drop_pct` 20 percent from the first week, cost per result up `fatigue_cost_rise_pct` 25 percent on the 14 days before.

`max_cost_per_result` is the break-even number. It does not decide when an ad stops. The validator refuses a file with the old rule keys: run `build` again, never rename keys by hand.

Meta's own numbers: an ad set usually leaves the learning phase after about 50 results in the week after its last significant edit [1]. A new ad in the ad set, or a pause of 7 days or longer, restarts learning [2]. Say whose rule is whose whenever you explain them.

Sources: [1] https://www.facebook.com/business/help/112167992830700 [2] https://www.facebook.com/business/help/316478108955072

## Rules for you

- Label every number ACCOUNT DATA, BENCHMARK or ESTIMATE. A number you did not measure or read from a dated source is an ESTIMATE.
- A benchmark is a guide. Never present it as this business's result or as a promise.
- Explain every term once, with a dollar example, for someone who has never run ads. No long dashes.
- If a script exits 1, report the error text and stop. Do not edit `kpis.json` by hand to make the check pass.
- If you have no shell, print `No tools available: nothing built.` and stop.
