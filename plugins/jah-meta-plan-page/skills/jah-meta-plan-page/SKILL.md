---
name: jah-meta-plan-page
description: Build the private plan page a client reads and approves before ads spend money, and put it live behind a password. The client answers questions, says Yes, Change it or No to each ad and approves once; you export their answers. Client-only: for your own business it skips the website and writes one local plan file. Use for "build the plan page", "send the plan for approval", "put the plan online", "export the client's answers", "add the weekly report to the plan page". Not for writing the ads, the KPIs or the research.
---

# Client plan page

Your client approves the plan on a private web page, not in a long email. This skill builds that page from the client folder and puts it live on Vercel. The job is done when the person has a live link that passed a test answer.

**This is a client step.** First check the facts file. When `advertiser.json` says `type: own` (your own business), skip the website: see "Own business" below.

## Own business: one local plan file

```bash
python3 <skill folder>/scripts/build_plan.py --client <folder>
```

On an own-business folder this writes one file, `plan/plan.md` (in a staged folder it lands in the newest `2-creative/<dated batch>/plan/`), from whatever exists: the offer, the targets (`kpis.json`, or the most you can pay from `advertiser.json`), the audit, the research, the picked ads (`picked.md`), the ideas with their status (`brief.json`) and what is still open. A missing input is listed as "not made yet" and never blocks it. No votes, no Still Open website list, no password, no secrets, no deploy and no `plan.config.json`. You approve your own ads. Everything below is for a client.

## What it reads (fixed names)

The names below are the paths in an old flat folder. In a folder with stage folders (`1-research/`, `2-creative/`, `3-launches/`, `4-reports/`) each file is found in its stage, for example `1-research/kpis.json` and `2-creative/<dated batch>/brief.json`. The site itself is always built in `<client folder>/plan/site`, so the link stays the same between batches.

- `advertiser.json` (or an old `client.json`), read through the shared loader in `scripts/advertiser.py`: facts about the business, the offer, the budget, `economics` (for the money math) and `open_items`. Each open item becomes a question card. Add `"section": "funnel"` to an item to choose where it sits. An item whose owner is `you` is the agency's own note and never reaches the page. Owner `us` or `agency` shows as "We are on it".
- `reference/audit-YYYY-MM-DD.md`: the newest one is used.
- `kpis.json`: **required.** Needs `goal_event`, `target_cost_per_result`, `max_cost_per_result`, `benchmarks[]` (each with `metric, value, unit, source, year, kind`) and `rules` (`stop_base_multiple, stop_per_result_multiple, min_days, ignore_recent_days, keep_min_results, keep_multiple, scale_min_results, scale_window_days, scale_step_pct, scale_every_days, fatigue_frequency, fatigue_ctr_drop_pct, fatigue_cost_rise_pct`). A file made before the new stop rule is refused: run `jah-ads-kpis` again. `kind` is `benchmark`, `own` or `estimate`.
- `research.md`, `brief.json` (and the picked ads in `picked.md`, shown as a table in the Research section when present): `brief.json` needs an `ideas` list. This is the shape `jah-ads-brief` writes. Each idea has `id` (lowercase letters, digits, `-`, `_`), `name`, `status`, `format`, `hook`, `main_point`, `learns_from {competitor, link}`, `rule` and `copy {primary_texts, headlines, descriptions, cta, on_image_line}`. The page shows every copy option. It never shows `rule_source`.
- `creative/<idea id>/4x5.png`, `1x1.png`, `9x16.png` (or `.jpg`, `.webp`, `.mp4`): shown on the ad's card when they exist. A picture over 4 MB stops the build. A video over 4 MB is named on the card, not shown.
- `launch-sheet.json` and `launch/ad-package.json`: used when present.
- `reports/latest.json`: the newest weekly ads report, schema `ads-report/1`, as `jah-ads-report` writes it. Used when present. No file means no Weekly report section. Another schema or a broken file stops the build.
- `plan.config.json`: your branding. `title` and `accent` are required. Optional: `ink`, `logo` (png, jpg or svg under 200 KB, path inside the client folder), `people` (names for the answer bar, or the client types one), `agency` (your name, so your own open items show as "We are on it"), `funnel_steps`, `phases`.

## The 9 sections

Overview, Account Audit, Research, Creatives, Campaigns, Funnel, 30/60/90 Plan, KPIs, Still Open. Each has a download (text, tables, PDF). Each except Still Open has a feedback box. Still Open lists every ad without a choice and every question, and each line jumps to its place. The bar at the bottom holds the client's name, how many are answered, Next question and Send. An ad choice is saved the moment they press it. Answers and feedback are saved when they press Send.

With a weekly report, **Weekly report** comes first, so the page has 10 sections. It shows the status, the headline, the main numbers, next steps, best and weakest ad, what each number means and the last weeks. A missing number says "no data". It has a download and a feedback box like the others.

The KPIs section explains each number: what it means, our target, the average elsewhere, when we step in, the money math, and the rules for stopping an ad or spending more. It uses only `kpis.json` and the facts file. With no `economics` it asks the client for the 3 numbers instead of guessing.

## Build it and look at it

1. Check the client folder has every file above. Do not invent a missing one: tell the person which skill makes it.
2. Copy `templates/plan.config.json` to the client folder and fill in title and color.
3. Build the review copy. It is the same page with a "Review copy" line on top, and every answer is marked as a test.

   ```bash
   python3 <skill folder>/scripts/build_plan.py --client <client folder> --review
   ```

   It refuses (exit 1) and lists what to fix when: kpis.json is missing or incomplete, an audit or research file is missing, there are 0 ideas, a picture is too big, or the plan text names a tool or has an em-dash. Fix the source file, never the check.
4. Look at it on this computer first, at desktop and phone width:

   ```bash
   node <skill folder>/scripts/dev_server.mjs <client folder>/plan/site
   ```

   Open `http://localhost:8787`. The password is `local-demo-password`.

## Put it live on Vercel

Before step 1, tell the person what will be made (1 project, 1 private Blob store, 2 settings) and that Vercel Hobby is for personal or non-commercial use only [1], so client work needs a paid plan. A Pro developer seat was $20 a month on 2026-12-19 [2]. Wait for a clear yes. Run every command inside `<client folder>/plan/site`, unless it says otherwise.

1. **Sign in.** The person does this in their browser.

   ```bash
   npx vercel@latest login
   ```
2. **Create the project and link this folder to it.** Use a name with no private detail in it, because it becomes part of the web address.

   ```bash
   npx vercel@latest project add <project name>
   npx vercel@latest link --project <project name> --yes
   ```
3. **Make a private Blob store.** `--yes` connects it to the project [3]. Private or public cannot be changed later, so check it says private.

   ```bash
   npx vercel@latest blob create-store <project name>-answers --access private --yes
   ```
4. **Set the password and the secret.** This makes `PLAN_PASSWORD` and `PLAN_SECRET`, keeps them in the client's `.env`, and sets both on Vercel. It prints names only. Never open or print `.env`.

   ```bash
   python3 <skill folder>/scripts/set_secrets.py --client <client folder>
   ```
5. **Deploy the review copy.** Use `--prod`: that address opens without a Vercel sign-in, while other addresses are protected by default [4]. Nobody has the link yet.

   ```bash
   npx vercel@latest deploy --prod
   ```
6. **Send 1 test answer.** The person opens the link in a private window, types the password from `.env`, presses Yes on 1 ad and sees "Saved". Then check it arrived:

   ```bash
   npm install
   npx vercel@latest env pull .env.local --yes
   python3 <skill folder>/scripts/export_answers.py --client <client folder> --from-blob --test
   ```

   It must print `TEST OK`. If not, stop here and fix it. Do not share the link.
7. **Swap in the real copy.** Build again without `--review`, then deploy again. The address stays the same.

   ```bash
   python3 <skill folder>/scripts/build_plan.py --client <client folder>
   npx vercel@latest deploy --prod
   ```
8. **Check it once more in a private window:** no "Review copy" line, a sign-in box first, no plan text before the password. Give the person the live link. They send the link and the password in 2 separate messages. Never send anything yourself.

## Get a notice when the client answers (optional)

A short message to the person's own inbox or Slack when the client approves, sends answers, or votes Change it or No. A plain Yes sends nothing, so 8 ads never mean 8 messages. The answer is saved first. A notice that fails never changes what the client sees. The person adds the names below to the client's `.env` themselves, then you run step 4 again with `--notice`, and deploy again.

- Slack: `NOTICE_SLACK_WEBHOOK`, an incoming webhook address [5].
- Email: `RESEND_API_KEY`, `NOTICE_EMAIL_FROM`, `NOTICE_EMAIL_TO`. Resend's test sender, `onboarding@resend.dev`, only reaches the email on your own Resend account [6].

## Show the weekly report

Do this after each weekly report. The page does not update by itself: it shows the report that was there when you built it.

1. Check that `reports/latest.json` is the new week. Show the person its week and headline, and wait for a yes to publish it.
2. Build the real copy again (no `--review`), then deploy from `<client folder>/plan/site`. The link and the password stay the same.

   ```bash
   python3 <skill folder>/scripts/build_plan.py --client <client folder>
   npx vercel@latest deploy --prod
   ```

Keep `title` in `plan.config.json` the same. The client's device stores their choices and "Plan approved" under that title. A new report changes no answer and no approval, and the client does not approve again to read it. If the build names a tool or an em-dash in the report, an ad name often has it: rename the ad, then run the report again.

## Export the answers

```bash
npx vercel@latest env pull .env.local --yes
python3 <skill folder>/scripts/export_answers.py --client <client folder> --from-blob
```

The sign-in that `env pull` brings lasts 12 hours [7]. The export writes `plan/answers.json` and sets each idea's `status` in `brief.json` (`approved`, `change`, `dropped`). Test answers are skipped. Finding 0 answers is a failure. Tell the person which ideas changed, what each "Change it" note says, and each answered question. Do not edit approved ideas: make a new one.

## With no hosting

`build_plan.py --client <folder> --offline` makes 1 file. It has **no password** and a red banner says so. Use it for a demo, never for a client. Its answers come back with `export_answers.py --from-file answers-offline.json`.

## Good to know

- Blob on Hobby includes 1 GB storage, 10,000 simple and 2,000 advanced operations a month. Going over cuts off Blob for 30 days and charges nothing [8].
- The password is checked in `api/login.js`. The plan and the ad pictures come back only with a valid sign-in cookie. After 8 wrong tries from 1 address the login blocks that address for 10 minutes (best effort: each server instance counts on its own).
- Never say the page is "secure against everything": it is a password page for a plan, not a bank.

## Say plainly what is not tested

The build, the server rules, the page in a browser, the notice (with a fake sender) and the export (with a fake store) are tested on this computer. The real deploy and the real store are tested by step 6, with the person's own account. Never call the page live before `TEST OK`.

## Sources

1. https://vercel.com/legal/terms
2. https://vercel.com/docs/plans/hobby
3. https://vercel.com/docs/cli/blob
4. https://vercel.com/docs/deployment-protection
5. https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks
6. https://resend.com/docs/knowledge-base/403-error-resend-dev-domain
7. https://vercel.com/docs/vercel-blob/using-blob-sdk
8. https://vercel.com/docs/vercel-blob/usage-and-pricing

## Tests

```bash
python3 -m unittest discover -s <skill folder>/tests
node --test <skill folder>/tests/*.test.mjs
```
