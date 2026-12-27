# jah-ads-kpis

Set Meta ads targets from the business's own money, not from a guess. It works for your own business, a student project
or a client. It works out the most you can pay for one result (for a lead business, a store or one-time product, or a
monthly membership), uses past account numbers first, checks dated published benchmarks, and writes the stop, wait,
scale and tired-ad rules with the reason for each.

![Example session: setting KPI targets for a dental office](assets/demo.svg)

## What it produces

- `kpis.json`: goal, target and maximum cost per result, every number's source and year, and the rules. A script checks it.
- `kpis.md`: the same targets in plain words for someone who has never run ads, each number with a dollar example and a label: ACCOUNT DATA, BENCHMARK or ESTIMATE.
- In a staged folder (`1-research/`, `2-creative/`, `3-launches/`, `4-reports/`) all three files go in `1-research/`.
- `research/benchmarks.json`: each benchmark you saved, with its source address, year, what it measured and its sample.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You are about to plan ads and need a target cost per lead, call, sale or paid join that the business can afford.
- You (or your client) ask "what is a good cost per lead for us?" and want an answer with a source.
- You want rules for when to stop, wait, scale and refresh an ad before spending anything.

Skip it when the money numbers are unknown (price, cost to deliver, and the close rate for a lead business or months kept for a membership). Get them first.

## Where to install it

- **Global (recommended):** `~/.claude/skills/jah-ads-kpis/`. Every ads folder can use it.
- **Project:** `<your-project>/.claude/skills/jah-ads-kpis/`. Commit the folder with the rest of the project.

Recommendation: install it **globally**.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-ads-kpis skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-ads-kpis/skills/jah-ads-kpis) into ~/.claude/skills/
```

Run it with `/jah-ads-kpis`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-ads-kpis@jahvis-skills
```

Run it with `/jah-ads-kpis:jah-ads-kpis`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-ads-kpis`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) and Python 3 (no packages to install).
- A folder with `advertiser.json` (or an old `client.json`). Which keys it needs depends on the kind of business:
  - Lead business: `economics.revenue_per_customer`, `economics.cost_to_deliver`, `economics.close_rate`.
  - Store or one-time product: `offer.price` (or `economics.revenue_per_customer`) and `economics.cost_to_deliver`. No close rate.
  - Monthly membership: `offer.billing: "monthly"`, `economics.price_per_month`, `economics.months_kept` (never guessed), and optional `economics.cost_to_deliver` a month. No close rate for a paid join; `economics.trial_to_paid_rate` when a free trial comes first.
  - Any kind: `economics.max_cost_per_result` (optional) is shown beside the math and the lower one is used. `goal.result`, `goal.monthly_target` and `budget.monthly` are used when present.
- Optional: `reference/numbers.json` with the account's past numbers. The script reads these keys, at the top or up to 3 levels down: `cost_per_result`, `link_ctr_pct`, `cost_per_link_click`, `cpm`, `frequency`, `click_to_result_pct`, plus `spend`, `results`, `impressions`, `link_clicks` and `period_end`. Your own cost per result is the whole account's spend divided by its results. An account total is used when there is one. A list of ads or campaigns is added up first. If spend or results are missing, it says "not returned".

Smallest `advertiser.json` for a lead business:

```json
{"type": "own", "name": "My Business",
 "goal": {"result": "leads", "monthly_target": 30},
 "budget": {"monthly": 3000},
 "economics": {"revenue_per_customer": 1200, "cost_to_deliver": 500, "close_rate": 0.25}}
```

And for a $25 a month membership kept 6 months (worth $150 a member):

```json
{"type": "own", "name": "My Community", "goal": {"result": "paid joins"},
 "offer": {"price": "$25 a month", "billing": "monthly"},
 "economics": {"price_per_month": 25, "months_kept": 6}}
```

## How to use it

```
/jah-ads-kpis Set KPI targets for my ads. Use my own numbers first, then dated industry benchmarks.
```

1. It picks the kind of business and shows the math for the most you can pay, step by step.
2. It reads `reference/numbers.json` if there is one.
3. It searches for your industry's benchmarks and saves only ones with a source address, a year, what they measured and a sample.
4. It writes `kpis.json` and `kpis.md`, then checks them and reports the result.

You can also run the scripts yourself from the ads folder (or pass `--folder`). Each has `--help`:

```bash
python3 ~/.claude/skills/jah-ads-kpis/scripts/kpis.py math
python3 ~/.claude/skills/jah-ads-kpis/scripts/kpis.py build
python3 ~/.claude/skills/jah-ads-kpis/scripts/validate_kpis.py kpis.json
```

Run the tests: `cd ~/.claude/skills/jah-ads-kpis && python3 -m unittest discover -s tests`.

## Customize it

Edit `SKILL.md` and `scripts/kpis.py` in your copy:

- **Target share:** `TARGET_SHARE = 0.5` in `kpis.py` sets the target at half of the most you can pay. Or pass `--target-share 0.4`.
- **Our rules:** change any number in the `rules` block of your `kpis.json`, or the starting numbers in `DEFAULT_RULES` (`stop_base_multiple`, `watch_multiple`, `stop_per_result_multiple`, `min_days`, `ignore_recent_days`, `keep_min_results`, `keep_multiple`, `scale_min_results`, `scale_window_days`, `scale_step_pct`, `scale_every_days`, `fatigue_frequency`, `fatigue_ctr_drop_pct`, `fatigue_cost_rise_pct`). A new build keeps each number you changed in `kpis.json` and names it. `build --reset-rules` goes back to the starting numbers. Use it too after you edit `DEFAULT_RULES`, so an older `kpis.json` picks up your new numbers.
- **Stale limit:** `MAX_AGE_MONTHS = 18` in `validate_kpis.py`.
- **Where to look for benchmarks:** edit the list in `templates/benchmark-sources.md`.
- **Payback:** the math breaks even on the first sale. If your customers buy again, raise `economics.revenue_per_customer` to what one customer is worth in the payback window you accept, and say so in `kpis.md`.

## Troubleshooting

- **`/jah-ads-kpis` does not appear:** check the folder is `~/.claude/skills/jah-ads-kpis/SKILL.md`, then run `/reload-skills` or start a new session.
- **`qualified_rate is lower than close_rate`:** both count out of all leads. Every customer was a qualified lead first, so check both numbers again.
- **A `kpis.json` from version 1.0.0:** it still passes. The check warns if `scale_every_days` is under 7. Run `build --reset-rules` to get the new rules.
- **`economics.close_rate is missing`:** a lead business needs it. Ask how many of 100 leads become customers and write it in `advertiser.json` (or an old `client.json`).
- **`economics.months_kept is blank`:** ask how long a member stays on average. To see a first look, add `--one-month-floor` (marked ESTIMATE).
- **`profit per customer is $0 or less`:** the price is below the cost to deliver. No ad cost works. Fix the price or the cost first.
- **`REFUSED ... no source`:** the benchmark has no web address or year. Find the original published report.
- **`about N months old`:** the data is over 18 months old. Look for a newer edition. Keep the old one only if there is none, and say so in the report.
- **`cannot tell if the goal is leads, calls or sales`:** add `--goal-event lead` (or `call`, `sale`).

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE).
