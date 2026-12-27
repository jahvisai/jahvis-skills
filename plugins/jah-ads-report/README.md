# jah-ads-report

A one-page weekly ads report for your own business, a student project or a client, sent where it should go (to you, on your own business). You pick who reads it, where it goes, the file type, the
day, and whether you read it first. A script pulls last week from Meta (read only) and makes the page. If the pull
fails, it writes nothing.

![Example session: writing the weekly report](assets/demo.svg)

## What it produces

In `4-reports/YYYY-MM-DD/` (the date is the Monday the week starts; an old flat folder uses `reports/`):

- `report.html`, and a PDF when you choose it: one page with a plain headline, spend, results, cost per result against
  your target, best and weakest ad, what you change next week, and the last weeks side by side.
- `report.md`: the same in under 150 words. `report.csv`: one row per ad.
- `email-draft.txt`: the words of the email, yours to change before it goes.
- `numbers.json`: every number, with anything it could not see as `null` (never 0).

It can send the file by email or Slack, show it on a client's ads plan page, or post it to another portal.

See the full sample: [examples/sample-output.md](examples/sample-output.md). It is a finished result to read. `examples/demo.json` only holds the words
in the picture above. Neither one is input: the script pulls the numbers from Meta.

## When to use it

- You report on your ads every week (to yourself, your team or a client) and keep running late.
- Meta's numbers and your own count disagree and you want both on the page, with the gap.
- You want to know if money went to countries or placements you did not plan for.
- You want the report ready before you open your laptop on Monday.

Skip it for a one-off number. Ask Claude to read Ads Manager instead.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-ads-report/` | You report for more than one business, each with its own folder and `.env`. |
| Project | `<ads-folder>/.claude/skills/jah-ads-report/` | One business per folder. |

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-ads-report skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-ads-report/skills/jah-ads-report) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-ads-report/skills/jah-ads-report ~/.claude/skills/
```

Run it with `/jah-ads-report`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-ads-report@jahvis-skills
```

Run it with `/jah-ads-report:jah-ads-report`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-ads-report`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- Python 3.9 or newer (`python3 --version`). Nothing else to install.
- In the ads folder (or the work folder above it), a `.env` file with `META_ACCESS_TOKEN` (the `ads_read` permission is enough) and
  `META_AD_ACCOUNT_ID` (starts with `act_`). Keep `.env` in `.gitignore`.
- `kpis.json` with `goal_event` (for example `lead`), `target_cost_per_result` and `max_cost_per_result`. A starter
  is in `skills/jah-ads-report/templates/kpis.example.json`.
- Optional: `customer-records.csv`, one row per real lead, with a `date` column, and `ad`, `qualified` and `customer`
  (yes or no) when you know them (see `templates/customer-records.example.csv`). Ask for it every Sunday night.
- Optional: `change-log.md`, one dated line per live change (see `templates/change-log.example.md`).
- Optional: `advertiser.json` (or an old `client.json`) for the name and the type. `type: own` makes you the reader by default.
- Optional in `kpis.json`: `countries` (for example `["US"]`, spend elsewhere is flagged) and `my_weekly_counts` (your own count per week, by its Monday). Or pass `--my-count 11`.
- Reports go in `4-reports/` and `kpis.json` is read from `1-research/`. An old flat folder works too: it uses `reports/` and keeps `kpis.json` beside the facts file.

- For a PDF: Google Chrome, Microsoft Edge or Chromium on the computer. Without one you get the HTML page instead.
- On Windows only: `python -m pip install tzdata`, so Python knows your ad account's time zone.

**Choose where it goes.** Claude asks you on the first run and saves `delivery.json`. Set up only the places you pick:

- **Email (Resend):** make a free account at [resend.com](https://resend.com), add your domain and wait for it to show
  as verified, then make an API key with sending access. Add the line `RESEND_API_KEY=` and your key to `.env`.
- **Slack:** at [api.slack.com/apps](https://api.slack.com/apps) make an app, add the bot permission `files:write`,
  install it, and put the bot token in `.env` as `SLACK_BOT_TOKEN`. In the channel type `/invite @your-app`. Copy the
  channel ID from the bottom of the channel's details. It starts with C.
- **Ads plan page:** nothing to set up here. The skill writes `4-reports/latest.json`, and the `jah-meta-plan-page` skill
  shows it the next time you build the page.
- **Another portal:** put its address in `.env` as `REPORT_PORTAL_URL` (it must start with https) and its key as
  `REPORT_PORTAL_KEY`. See "What a portal receives" below.

Keys stay in `.env`. `delivery.json` only holds their names.

Test it with made-up data first:

```bash
python3 -m unittest discover -s ~/.claude/skills/jah-ads-report/tests
```

## How to use it

```
/jah-ads-report Run the weekly report for my ads. Ask me where it should go and how it should look. Show me a dry run before anything is sent.
```

1. Claude asks who reads it, where it goes, which file, which day, and whether you read it first.
2. `scripts/report.py` reads the last full Monday to Sunday and the week before, then writes the files.
3. Claude reads the report to you. Change the plan for next week if you want to.
4. `scripts/deliver.py` shows what would go where. Say yes, and it runs again with `--send`.

**Draft first or automatic?** Draft first is the default: nothing goes out until you say so. To let the schedule send
by itself, tell Claude "turn on automatic sending". It still holds the report when the results count looks broken.

**Never twice.** What was sent is saved in `4-reports/YYYY-MM-DD/deliveries.json`. Running it again skips places that
already got that week. If one place fails, the others still go.

**Put it on a schedule** (no Claude is needed for the weekly run):

```bash
python3 ~/.claude/skills/jah-ads-report/scripts/schedule.py --folder .             # shows the plan, changes nothing
python3 ~/.claude/skills/jah-ads-report/scripts/schedule.py --folder . --install   # your saved day and time
python3 ~/.claude/skills/jah-ads-report/scripts/schedule.py --folder . --remove
```

- **Mac (launchd):** if the Mac is asleep at the set time, it runs when the Mac wakes.
- **Linux (cron):** the run is skipped if the computer is off.
- **Windows (Task Scheduler):** use `python` in place of `python3`, and `%USERPROFILE%\.claude\skills` in place of
  `~/.claude/skills`. The script adds the task and a small `run-weekly-report.cmd`. It runs while you are signed in. To
  catch a missed run, open Task Scheduler, open the task, go to Settings and tick "Run task as soon as possible after a
  scheduled start is missed".

## What a portal receives

A `POST` in JSON: `{"type": "weekly_ads_report", "report": {...}}`. The key goes in the `Authorization: Bearer` header.
Any 2xx reply counts as received. `report` is the same object as `4-reports/latest.json`. A full example is in
`templates/latest.example.json`. A missing number is `null`, never 0. The fields:

- `schema` is `ads-report/1`. It changes if a field is ever renamed or removed.
- `client_name`, `generated`, `currency`, `week` (`start`, `end`, `label`), `result_word` (`one`, `many`).
- `status` and `status_label`, and `headline`, one plain sentence.
- `numbers`: spend, results and cost per result (each with a `_before`), `target_cost`, `max_cost`, the rates, and the
  advertiser's own counts (`your_count`, `gap`, `qualified`, `customers`).
- `meanings`: a list of numbers with a plain explanation.
- `best_ad`, `worst_ad` (`name`, `spend`, `results`, `cost_per_result`, `why`), or `null`.
- `next_steps`, `changed_this_week`, `history` (one row per week) and `ads` (one row per ad).

It holds no keys, account numbers or customer names. It does hold spend, so show it only after a sign-in.

## Customize it

- The look: ask Claude for another color, your logo, or every ad instead of one page. Or edit the `CSS` in `scripts/render.py`.
- The words: `headline()` and `meanings()` in `scripts/render.py`.

Or edit `scripts/report.py` in your copy:

- `WEEK_MIN_RESULTS`: results a week needs before its cost is compared with the target (10).
- The rules that pause or keep an ad live in `kpis.json` under `rules`. A `kpis.json` made before this rule is refused. Run `jah-ads-kpis` again.
- `MAX_WORDS`: the length cap (150).
- The lines inside `to_report()`: what the report says.
- The first line and sign-off in `to_email()`.
- `--day friday --time 06:30` on `schedule.py` for another start time.
- `DEFAULT_VERSION` in `scripts/metaapi.py`: the Meta API version.

## Troubleshooting

| Problem | Fix |
|---|---|
| `kpis.json has no goal_event` | Add `"goal_event": "lead"` (or your result) to `kpis.json`. The report counts one result only. |
| `READ FAILED ...` and no report | Meta refused a read (key expired, wrong account, or a missing permission). Nothing was written. Fix the key and run again. |
| `Your records: no data` | No records file, or its newest date is before the week. Send an up to date CSV, or give your own count with `--my-count 11`. |
| A number says `not returned` | Meta did not send it. It is never shown as 0. |
| `went to countries you did not name` | Add the countries you sell to as `"countries": ["US"]` in `kpis.json`, then check each ad set's Locations. |
| Meta's count and your count differ | Normal. The report shows the gap. Find the reason (with your client, if it is a client's account) before you explain it. |
| The warning about no events in two weeks | Tracking may be off. Check it before you judge any ad. |
| `RESEND_API_KEY is not set` | Add the line to `.env` in the ads folder. The name must match. |
| Resend says the domain is not verified | Finish the DNS steps in Resend, and send from an address on that domain. |
| Slack says `not_in_channel` | In the channel, type `/invite @your-app`, then send again. Only Slack is tried again. |
| A place says **unknown** | The connection dropped. Look if it arrived. If it did not, run `deliver.py --send --retry-unknown`. |
| You asked for a PDF and got HTML | No Chrome, Edge or Chromium was found. Install one and run it again. |
| It says **held** | Automatic sending stopped because the results count looks broken. Check tracking, then send by hand. |
| The schedule did not run | On Linux the computer was off or asleep. On a Mac check `logs/ads-report.log` in the ads folder. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), in the Meta Ads Systems course.

## License

MIT. See [LICENSE](../../LICENSE).
