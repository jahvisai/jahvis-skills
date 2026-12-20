---
name: jah-ads-kpis
description: Set Meta ads KPI targets from the client's own money and real data. Works out the most the client can pay per result (revenue per customer, cost to deliver, close rate), reads their past account numbers first, researches industry benchmarks only from dated published data sets, then writes kpis.json plus a plain kpis.md with stop, wait, scale and tired-ad rules. Use when the user says "set KPIs", "what should a lead cost", "what are good ad benchmarks" or "/jah-ads-kpis".
---

# jah-ads-kpis

Targets come from what the client can afford, then get checked against what others paid. Never the other way round.
A script does the math and shows every step. You write nothing about money from memory.

## Settings

- **Client folder:** the folder with `client.json`. If it is missing, stop and say which file is needed.
- **Scripts:** `scripts/kpis.py` (math, save benchmark, build) and `scripts/validate_kpis.py` (check). Python 3, standard library only.
- **Reads:** `client.json` (`economics`, `goal`, `budget`), `reference/numbers.json` if it exists, `research/benchmarks.json` if it exists.
- **Writes:** `research/benchmarks.json`, `kpis.json`, `kpis.md`. Nothing else. Changes nothing in any ad account.

## Process

1. **Check the inputs.** Open `client.json`. `economics.revenue_per_customer`, `economics.cost_to_deliver` and `economics.close_rate` must all be real numbers from the client. If one is missing, ask for it. Never guess one. Say what each means in one line: revenue per customer is what one customer pays in total; cost to deliver is what it costs the business to serve them; close rate is how many of 100 leads become customers. For a lead goal, also ask: "Out of 100 leads, how many are real buyers for you?" Write it as `economics.qualified_rate`. It counts out of all leads, so it cannot be lower than the close rate. No answer is fine: leave it out, never guess it.
2. **Show the math.** Run `python3 scripts/kpis.py math` in the client folder. Show the printed steps to the user as they are. The script fails on a missing number or a business that loses money on every customer. Report that failure plainly. Do not work around it.
3. **Use the client's own numbers first.** If `reference/numbers.json` exists, `build` reads it. Those numbers are `own` data and beat every benchmark. If the file is missing, say so: the targets rest on the client's money only until ads run.
4. **Research benchmarks.** Read `templates/benchmark-sources.md`. Search the web for the client's industry. Use only a published data set that shows its year and says what it measured and how big its sample was (for example the yearly Facebook ads report from WordStream by LocaliQ). For each number you use, open the page and read it yourself, then save it:
   `python3 scripts/kpis.py add-benchmark --metric cost_per_lead --value 61.56 --unit usd --source <page address> --year 2026 --published 2026-09-14 --segment "<industry>" --measured "<what it measured>" --sample "<how many campaigns>"`
   The script refuses a number with no source address, no year, no measured line or no sample, and warns when the data is over 18 months old or the sample is "not stated". A refusal is the answer: find a better source. Never copy a benchmark table from a blog post, a course or another skill. Never write a number from memory.
5. **Build.** Run `python3 scripts/kpis.py build`. It writes `kpis.json` (contract shape, with extra keys for the profit math) and `kpis.md`, prints the reality check, then runs the validator.
6. **Check and report.** Run `python3 scripts/validate_kpis.py kpis.json` and report its exit code. Then tell the user, in plain words: the most the client can pay per result, the target, the one number to watch, any WARNING from the reality check, and which numbers are client data, benchmark or estimate.

## The one number to watch

- **Goal is leads:** cost per lead. Switch to cost per customer as soon as the client tells you which leads bought.
- **Goal is calls:** cost per booked call. Same switch.
- **Goal is sales:** cost per sale.

Why cost per customer beats cost per lead: a lead is only a name. $10 leads that buy 2 in 100 cost $500 per customer. $40 leads that buy 20 in 100 cost $200 per customer. The cheap lead was the expensive customer.

## Our rules (not Meta's)

`kpis.json` holds `rules`. They are our starting rules, labelled as ours in `kpis.md`:

- **Stop:** `stop_base_multiple` 5 and `stop_per_result_multiple` 1.5. Start with 5 times the target. Add 1.5 times the target for each result so far. If the ad has spent that much, turn it off. At a $20 target that is $100, plus $30 for each result.
- **Wait:** the ad spent less than that, ran for less than `min_days` 3 full days, or was edited in the last 7 days. A new or edited ad waits even when it is over the stop line.
- **Late results:** leave out the last `ignore_recent_days` days, both the spend and the results. It is 2 for leads and calls, and 3 for sales.
- **Keep:** `keep_min_results` 20 or more, at `keep_multiple` 1.2 times the target or less.
- **Scale:** the ad set only. `scale_min_results` 30 or more in `scale_window_days` 28, at or under the target. Raise `scale_step_pct` 20 percent, then wait `scale_every_days` 7.
- **Tired:** all 3 are true. `fatigue_frequency` 3 or more in 7 days, link CTR down `fatigue_ctr_drop_pct` 20 percent or more from the ad's first week, and cost per result up `fatigue_cost_rise_pct` 25 percent or more on the 14 days before. If one number is missing, say "not enough data".

When the budget is on the campaign, judge the whole campaign. Do not stop one ad set because of one row. `max_cost_per_result` is the break-even number you show the client. It does not decide when an ad stops.

The validator refuses a file with the old keys. Run `build` again to write the new ones. Never rename the old keys by hand.

Meta's own numbers: an ad set usually leaves the learning phase after about 50 results in the week after its last significant edit [1]. A new ad in the ad set, or a pause of 7 days or longer, restarts learning [2]. Say whose rule is whose whenever you explain them.

Two more numbers when they apply: `break_even_roas` (revenue divided by profit: the sales each ad dollar must bring in to pay for itself) and `max_cost_per_qualified_lead` (only when the client gave a qualified rate).

Sources: [1] https://www.facebook.com/business/help/112167992830700 [2] https://www.facebook.com/business/help/316478108955072

Change them only when the client's own data says to, and run the validator again.

## Rules for you

- Label every number CLIENT DATA, BENCHMARK or ESTIMATE. A number you did not measure or read from a dated source is an ESTIMATE.
- A benchmark is a guide. Never present it as this client's result or as a promise.
- Explain every term once, with a dollar example, for someone who has never run ads. No long dashes.
- If a script exits 1, report the error text and stop. Do not edit `kpis.json` by hand to make the check pass.
- If you have no shell, print `No tools available: nothing built.` and stop.
