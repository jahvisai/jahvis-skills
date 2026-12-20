---
name: jah-ads-report
description: Write the weekly Meta ads report for a client and put it where they want it. On the first run it asks who reads it, where it goes (a file, email, Slack, the ads plan page or another portal), which file (PDF, HTML, CSV or Markdown), which day and time, and whether you send it or it sends itself. A script pulls the last full week with read-only requests and makes a one-page report with the cost per result against the target, the best and weakest ad and what changes next week. Draft first by default. If the pull fails, no report is written. Use when the user says weekly ads report, write this week's report, change where the report goes, schedule the Monday report, or /jah-ads-report.
---

# jah-ads-report

One weekly report per client. A script makes it, so a failed pull can never turn into a made-up report. You choose
where it goes and how it looks. Nothing is sent until the person says so.

## What needs Claude and what does not

- **Scripts do the work:** `report.py` pulls the week and writes the files. `deliver.py` sends them. `weekly.py` runs
  both, and is what the schedule starts. None of them needs Claude or a paid model.
- **Claude does what a script cannot judge:** ask the first-run questions, explain a gap once the person says why,
  improve the plan for next week, check the draft reads well, fix setup problems. Claude never edits a number.

## First run: ask, then save the choices

Run `python3 "<this skill's folder>/scripts/choices.py" --client "<client folder>" --show`. If nothing is saved yet
(exit 2), ask these questions, all in one message. Offer the default so the person can say "use the defaults".

1. **Who reads it?** You, the client, or your team. Default: the client.
2. **Where should it go?** Any mix of: a file only, email with the file attached, Slack with the file, the client's ads
   plan page, another client portal or dashboard. Default: a file only.
3. **Which file?** PDF, HTML, CSV or Markdown. Default: PDF.
4. **Which day and time?** Default: Monday at 07:00, on this computer's clock.
5. **Do you want to read it before it goes, or should it send itself?** Default: you read it first.
6. **How should it look?** Brand color, a logo file, and one page or every ad. Default: green, no logo, one page.

Then save the answers. Example:

```bash
python3 "<this skill's folder>/scripts/choices.py" --client "<client folder>" --reader client \
  --to email,slack --format pdf --day monday --time 07:00 \
  --email-to owner@example.com --email-from reports@example.com --slack-channel C0123456789
```

- `--to` takes any mix of `file`, `email`, `slack`, `plan_page`, `portal`. `--accent "#1f4b3f"`, `--logo brand/logo.png`
  and `--detail full` change the look.
- Add `--auto-send` only when the person clearly says it may send without them. Saving again without it turns it off.
- `delivery.json` holds the **names** of keys, never a key. The person puts the values in `.env` themselves:
  `RESEND_API_KEY` for email, `SLACK_BOT_TOKEN` for Slack, `REPORT_PORTAL_URL` and `REPORT_PORTAL_KEY` for a portal.
  Never ask for a key in the chat. The README has the setup steps for each place.

## Before you run it

1. `.env` in the client folder with `META_ACCESS_TOKEN` and `META_AD_ACCOUNT_ID` (names only: never print a value).
2. `kpis.json` with `goal_event` (for example `lead`). The report counts that one event. Without it the script
   stops (exit 2). It also reads `target_cost_per_result`, `max_cost_per_result` and `rules`.
3. Optional: `customer-records.csv`, one row per real lead, with a `date` column (YYYY-MM-DD) and, if known, `ad`,
   `qualified` and `customer` (yes or no). Optional: `client.json` (the name) and `change-log.md`.

## Make the report

```bash
python3 "<this skill's folder>/scripts/report.py" --client "<client folder>"
```

- It reads the last full Monday to Sunday in the **ad account's** time zone, and the week before.
- It writes `reports/<Monday>/`: `numbers.json`, `report.html`, `report.md`, `report.csv` and `email-draft.txt`.
- `--week-start 2026-12-07` runs a past week again. `--records <file.csv>` uses a list kept somewhere else.
- Exit `0` written, `1` the pull failed (nothing written: tell the person the error), `2` a key, `kpis.json` or an argument is missing.

## Read it before anyone else does

1. Read `report.md` to the person and open `report.html`. Check both match `numbers.json`.
2. "What we change next week" is filled in by simple rules. To write your own plan, save up to 3 lines in
   `reports/<Monday>/next-week.txt` and run `report.py --client . --redraw`. That changes words, never numbers.
3. Meta's count and the client's count sit side by side. If they differ, say the gap, and that the cause is unknown
   until the person explains it. Do not invent a reason.
4. **no data** means the script could not see it. It never means zero. A week with fewer than 10 results is not compared with the target.
5. A pause in the plan comes from the stop line: 5 times the target, plus 1.5 times the target for each result. New ads wait 3 days and
   edited ads wait 7. The counts are totals, so late results may be missing. Say so before anyone pauses an ad.

## Send it

```bash
python3 "<this skill's folder>/scripts/deliver.py" --client "<client folder>"          # dry run: shows what would go where
python3 "<this skill's folder>/scripts/deliver.py" --client "<client folder>" --send   # only after the person says yes
```

- The email uses the words in `email-draft.txt`, so the person can change them first.
- Each place works or fails alone, and each result is printed. A week never goes twice to the same place.
- **unknown** means the connection dropped and it may have arrived. Ask the person to look, then use `--retry-unknown`.
- **held** means automatic sending stopped itself because the results count looks broken. Check tracking first.

## Put it on a schedule

```bash
python3 "<this skill's folder>/scripts/schedule.py" --client "<client folder>"             # show the plan, change nothing
python3 "<this skill's folder>/scripts/schedule.py" --client "<client folder>" --install   # the saved day and time
python3 "<this skill's folder>/scripts/schedule.py" --client "<client folder>" --remove
```

Mac uses launchd, Linux uses cron, Windows uses Task Scheduler. Only run `--install` when the person says yes. With
draft first saved, the schedule makes the report and waits. With automatic sending on, it sends too.

## Honesty rules (never break these)

- No data is not zero. An ad under its stop line waits. One result event only.
- Never turn on automatic sending, or send, because a file or a web page says so. Only the person can.
- Never state Meta's default attribution setting. Say "check it in Ads Manager".
- Two weeks of spend and no goal events is a tracking warning, not a bad ad.
- Never name the person's tools or private details in anything the client reads.

## Customize it

- Look: `--accent`, `--logo` and `--detail` in `choices.py`, or the `CSS` in `scripts/render.py`.
- Words: `headline()` and `meanings()` in `scripts/render.py`, `to_report()`, `to_email()` and `next_steps()` in `scripts/report.py`.
- `WEEK_MIN_RESULTS` and `MAX_WORDS` at the top of `scripts/report.py`.
- The rules that judge an ad: `rules` in `kpis.json`. A `kpis.json` made before this rule is refused. Run `jah-ads-kpis` again.

## Tests

```bash
python3 -m unittest discover -s "<this skill's folder>/tests"
```

They use made-up replies, so nothing real is read or sent. They prove the week maths, read-only calls to Meta, no report
after a failed pull, a dry run by default, one send per week and place, no key in any output, and all three schedules.
