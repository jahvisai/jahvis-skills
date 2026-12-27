# jah-meta-plan-page

Build the private web app where your client reads the ads plan, answers your questions, says Yes, Change it or No to
each ad, and approves. It is built from your client folder and goes live on Vercel. The password is checked on the
server, so the plan text is never in the public page.

This is a **client** step. For your own business there is no website and no votes: the same script writes one local
plan file, `plan/plan.md` (see "Own business" under How to use it).

![Example session: building a plan page](assets/demo.svg)

![The plan page, Creatives section](assets/plan-page.png)

## What it produces

- **A live private link** on Vercel, with 9 sections: Overview, Account Audit, Research, Creatives, Campaigns, Funnel, 30/60/90 Plan, KPIs, Still Open.
- **A Weekly report section**, first in the menu, once the `jah-ads-report` skill has written `reports/latest.json`. The approval stays as it was.
- A download on every section, and the full plan as text or PDF.
- The ad pictures on each ad's card, with **Yes**, **Change it** and **No**.
- Question cards, a feedback box per section, a Still Open list that jumps to each item, and a bar with "2 of 5 answered", Next question and Send.
- KPIs in plain words: what each number means, the target, the average elsewhere, when you step in, the money math, and the rules.
- One **Approve** button that records the typed name and the date.
- `plan/answers.json` and an updated `status` on each idea in `brief.json`, after the client answers.
- Optional: a short notice to your own email or Slack when the client answers.
- For your own business instead: one local file, `plan/plan.md`, with the offer, the targets, the picked ads, the ideas and their status, and what is still open.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have an audit, KPI targets, research and ad ideas for a client and need their yes before you spend.
- You want answers in one place instead of an email thread.

Skip it when the client has not seen the offer yet: fix the offer first. Skip the website for your own business: you
approve your own ads, so the script writes `plan/plan.md` instead.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-meta-plan-page/` | You build plan pages for several clients. |
| Project | `<your-project>/.claude/skills/jah-meta-plan-page/` | One agency project holds all your clients. Commit the folder. |

## Install

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-meta-plan-page skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-meta-plan-page/skills/jah-meta-plan-page) into ~/.claude/skills/
```

**Option B: install as a plugin (best if you want updates and no edits)**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-meta-plan-page@jahvis-skills
```

Run it with `/jah-meta-plan-page:jah-meta-plan-page`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-meta-plan-page`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview), Python 3.9 or newer, and Node 18 or newer.
- A client folder with these files: `advertiser.json` (or an old `client.json`), `reference/audit-YYYY-MM-DD.md`, `kpis.json`, `research.md`, `brief.json`. The other ads skills make them (`jah-meta-client-intake` makes the facts file). A folder with the stage folders (`1-research/`, `2-creative/`) is read too: each file is found in its stage.
- `plan.config.json` in the client folder. Copy `templates/plan.config.json` and set `title` and `accent`.
- A [Vercel](https://vercel.com) account. Vercel's terms allow the free Hobby plan for personal or non-commercial use only, so client work needs a paid plan [1].
- Optional notice: a Slack incoming webhook [4], or a [Resend](https://resend.com) account for email.

## How to use it

```
/jah-meta-plan-page Build the plan page for the client folder here, show it to me on my computer, then put it live on Vercel. Tell me what it creates and costs, and wait for my yes.
```

1. It checks the client folder. It stops and lists what is missing if `kpis.json` is missing or incomplete.
2. It builds a review copy and runs it on your computer (password `local-demo-password`).
3. After your yes it creates the Vercel project and a **private** Blob store, and sets `PLAN_PASSWORD` and `PLAN_SECRET` without printing them.
4. It deploys the review copy. You send 1 test answer, and it checks that the answer arrived.
5. It swaps in the real copy at the same address. You send the link and the password in 2 separate messages.
6. Later: `Export the client's answers.` It writes `plan/answers.json` and updates `brief.json`.
7. After each weekly report: `Add the new weekly report to the plan page and deploy it.` It builds again and deploys to the same link. The page never updates by itself.

The exact commands are in `SKILL.md`, "Put it live on Vercel" [2][3].

### Own business

When `advertiser.json` says `type: own`, the same command writes one local file and nothing else:

```bash
python3 scripts/build_plan.py --client my-business
```

It writes `plan/plan.md` (in a staged folder, inside the newest `2-creative/<dated batch>/plan/`): the offer, the
targets, the picked ads, the ideas with their status, and what is still open. A missing input (no KPIs yet, no audit)
is listed as "not made yet" and never stops it. No website, no votes, no password, no deploy, no plan.config.json.

Other prompts: `Build an offline demo of the plan page.` (1 file, no password, red banner). `Turn on the Slack notice for this client's plan.`

### The notice (optional)

Add these names to the client's `.env`, with your own values. Set one way, both, or none:

| Way | Names |
|---|---|
| Slack | `NOTICE_SLACK_WEBHOOK` |
| Email | `RESEND_API_KEY`, `NOTICE_EMAIL_FROM`, `NOTICE_EMAIL_TO` |

Then run `python3 scripts/set_secrets.py --client <client folder> --notice` and deploy again. The client's answer is always saved first. If the notice fails, the answer is still saved.

## Customize it

Edit your copy of the skill:

- **Your branding:** `plan.config.json` in each client folder: `title`, `accent`, `ink`, `logo`. Any color works: the page darkens or lightens it where text needs it.
- **Names in the answer bar:** `people` in `plan.config.json`, such as `["Dr. Lee"]`. Leave it empty and the client types a name.
- **Where a question sits:** add `"section": "funnel"` to an item in `open_items` in the facts file.
- **When an ad set gets more money:** `scale_min_results` in the `rules` of `kpis.json` (30 results in the last 28 days).
- **Funnel steps:** `funnel_steps` in `plan.config.json`, a list of plain sentences.
- **The 30/60/90 text:** `phases` in `plan.config.json`: a list of `{"days": "...", "do": ["..."]}`.
- **Words the page may not contain:** the `TOOL_NAMES` list in `scripts/build_plan.py`. Add the tools you never want a client to see named.
- **Sign-in length and tries:** `TTL_SECONDS` in `templates/site/api/_lib/auth.js`, `MAX_TRIES` in `templates/site/api/_lib/handlers.js`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `PLAN NOT BUILT` | Read the list. Each line names the file and the missing key. Fix that file and run again. |
| It wrote `plan.md` and no site | The facts file says `type: own`. The website is a client step. Set `type` to `client` only if a client approves this plan. |
| The Weekly report shows an old week, or is missing | Run the weekly report so it writes `reports/latest.json`, build again, deploy again. |
| `this page reads ads-report/1` | The report file comes from another version. Update both skills and run the report again. |
| "Wrong password" for the right password | `PLAN_PASSWORD` is not set on the host, or you set it after deploying. Deploy again. |
| Login says "Not set up" | `PLAN_SECRET` is missing or shorter than 16 characters. |
| `TEST FAILED` | The private store is not connected to the project, or you deployed before you connected it. Connect it, deploy again, send 1 test answer. |
| The link asks for a Vercel sign-in | You opened the address of one deployment. Use the project's main address from `deploy --prod`. |
| `No sign-in for the answers store` | In `plan/site` run `npx vercel@latest env pull .env.local --yes`. It lasts 12 hours. |
| The notice does not arrive | Deploy again after setting the names. Then look in the Vercel logs for "notice failed". The answers are still saved. |
| `0 answers found` | Nobody has answered yet, or you exported the wrong folder. |
| Hobby plan warning | Hobby is for personal use. Use a paid plan for client work, or the offline demo for a demo. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## Sources

1. [Vercel terms](https://vercel.com/legal/terms), the Hobby plan clause.
2. [Vercel Blob private storage](https://vercel.com/docs/vercel-blob/private-storage)
3. [Vercel CLI: env](https://vercel.com/docs/cli/env) and [blob](https://vercel.com/docs/cli/blob)
4. [Slack incoming webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks)

## License

MIT. See [LICENSE](../../LICENSE).
