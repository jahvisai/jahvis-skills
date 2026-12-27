# jah-ads-optimizer

A weekly decision file for your ads, for your own business, a student project or a client. It sorts every ad into keep, fix, stop or too early, finds what broke, and tells you
what to change: the ad, the ad set, the campaign, the page or form, the follow-up, or nothing. It also proposes budget
moves and 2 new ad ideas. It changes nothing itself: every change is a `jah-meta` command you approve.

![Example session: deciding what to keep, fix and stop](assets/demo.svg)

## What it produces

`4-reports/decisions/YYYY-MM-DD.md` (in an old flat folder, `decisions/`) with:

- Every live ad as **keep**, **fix**, **stop** or **too early**, and the number behind the call.
- **What to change, by ad set**: which step broke (price to be seen, link clicks, page opening, form) and which level to
  work on. It shows the learning status, the last big edit, and how much the results can prove.
- **After the lead**: are the leads real buyers, and do they become customers?
- On a sales goal, return on ad spend (sales value divided by ad spend) beside cost per result, or a plain line saying purchase value is missing.
- Budget moves (or the reason each one is held), by the rules in `kpis.json`.
- 2 new ad ideas. Each changes one thing and keeps the rest. A price may be shown unless `rules.md` says `- Price in ideas: no`; the file says which rules it used.
- The `jah-meta` commands to pause or raise, written out but not run.
- A list of which rules are Meta's words and which are yours.

See the full sample: [examples/sample-output.md](examples/sample-output.md). It is a finished result to read. `examples/demo.json` only holds the words
in the picture above. Neither one is input: the script reads the weekly reports in your ads folder.

## When to use it

- Your weekly report is ready and you want to know what to do with it.
- Your cost went up and you do not know if it is the ad, the audience or the page.
- You are tempted to judge an ad after one bad day.
- You want a steady weekly habit: cut the losers, feed the winners, add two tests.

Skip it before you have a weekly report. It needs one report to sort the ads, and two to see what broke.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-ads-optimizer/` | You run ads for more than one business. |
| Project | `<ads-folder>/.claude/skills/jah-ads-optimizer/` | One business per folder. |

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-ads-optimizer skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-ads-optimizer/skills/jah-ads-optimizer) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-ads-optimizer/skills/jah-ads-optimizer ~/.claude/skills/
```

Run it with `/jah-ads-optimizer`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-ads-optimizer@jahvis-skills
```

Run it with `/jah-ads-optimizer:jah-ads-optimizer`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-ads-optimizer`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- Python 3.9 or newer. Nothing else to install. The script never connects to Meta.
- A folder with `advertiser.json` (or an old `client.json`). In a staged folder the reports are in `4-reports/` and `kpis.json` in `1-research/`.
- At least one report in `4-reports/*/numbers.json` (in an old flat folder, `reports/`) from the `jah-ads-report` skill, ending within the last 14 days.
- `kpis.json` with `goal_event`, `target_cost_per_result`, `max_cost_per_result` and `rules` (`stop_base_multiple`, `watch_multiple`, `stop_per_result_multiple`, `min_days`, `ignore_recent_days`, `keep_min_results`, `keep_multiple`, `scale_min_results`, `scale_window_days`, `scale_step_pct`, `scale_every_days`, `fatigue_frequency`, `fatigue_ctr_drop_pct`, `fatigue_cost_rise_pct`).
  A `kpis.json` made before this rule is refused. Run `jah-ads-kpis` again. A starter is in
  `skills/jah-ads-optimizer/templates/kpis.example.json`.
- `change-log.md`: one dated line for every live change, for example `2026-12-10 | Set 1: raised daily budget`. See
  `templates/change-log.example.md`. The script uses it to wait after an edit.
- To change anything in Meta: the `jah-meta` skill (it asks for your click on every change).
- Optional: `brief.md` and `research.md` (Claude reads them to write the ideas), `budget.monthly` in the facts file (caps any raise), `rules.md` (your own rules, for example no price in ideas).

Test it with made-up data first:

```bash
python3 -m unittest discover -s ~/.claude/skills/jah-ads-optimizer/tests
```

## How to use it

```
/jah-ads-optimizer Decide what to keep, fix and stop this week, and tell me what broke. Write the 2 new ideas. Change nothing.
```

1. `scripts/optimize.py` reads the files and writes `4-reports/decisions/YYYY-MM-DD.md`.
2. Claude fills the two idea gaps from `brief.md` and `research.md`, and checks none are left.
3. Claude reads the calls to you. You say yes or no to each command.
4. Each approved command runs through `jah-meta`, which waits for your click. Add a dated line to `change-log.md` after each one.

## Customize it

- Change the rules in `kpis.json` under `rules`. `min_days` is how long an ad runs before it is judged.
- In `scripts/optimize.py`: `MAX_REPORT_AGE_DAYS`. In `scripts/ad_rules.py`: `EDIT_WAIT_DAYS` (days an ad waits after an edit).
- `BROKE_PCT` (how much worse counts as broken) and `BATCH_DAYS` (days between batches of new ads).
- `EDIT_WORDS` and `LAUNCH_WORDS`: the words in `change-log.md` that count as an edit or a launch.
- `VARIABLES`: the things an idea may change (hook, visual, offer line).

## Troubleshooting

| Problem | Fix |
|---|---|
| `No reports found` | Run `jah-ads-report` first. |
| `The newest report ends ... days ago` | Run the weekly report again. Decisions on old numbers are a guess. |
| `kpis.json needs target_cost_per_result and max_cost_per_result` | Add both. Every call compares against them. |
| Everything says too early | The ads are new, were just edited, or are under their stop line. That is the right answer. Wait. |
| A step says "not enough data" | Too few views, clicks or results to compare. It is never blamed. Wait a week. |
| It says start a new campaign | `goal_event` in `kpis.json` is not what the report counted. Fix the file, or build a campaign for the new goal. |
| It says ROAS cannot be read | The reports hold no purchase value. Send value and currency with each Purchase event, then run the report again. |
| A number says "not returned" | Meta did not send it. It is never shown as 0. |
| No budget move was proposed | The reason is under "Held" in the file. A missing `scale_step_pct` also means no move. |
| `--check` finds gaps | Fill every `[[WRITE: ...]]` line, then run `--check` again. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), in the Meta Ads Systems course.

## License

MIT. See [LICENSE](../../LICENSE).
