# jah-ads-database

One Postgres database that keeps the ads history of your own business, or of every business you run ads for: targets, daily numbers, ideas, reports, decisions and lead tags. The ads folder (with `advertiser.json`, or an old `client.json`) stays the working copy the other skills use. If the database is down, nothing else stops.

![Example session: saving an advertiser's history and asking which ads spent money for 0 results](assets/demo.svg)

## What it produces

- Twelve tables in your own Postgres database, every row filed under the advertiser's key (`key` in `advertiser.json`, or `client_key` in an old `client.json`).
- A saved history: each target change as a dated row, each ad's spend and results for each day, each weekly report, each decision.
- Answers to questions in plain text, from four ready questions or any read-only SQL.
- A check (`validate`) and a file export (`bundle`: one JSON and one CSV per table) of an ads folder (old flat or staged) that need no database.
- A CSV export of one advertiser from the database, and a delete of one advertiser, each on request.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You want the history of your ads, or of every business you run ads for, in one place you can ask questions of.
- You want to ask "which ads spent money and got 0 results" across weeks, not week by week.
- You want to keep Meta's daily numbers yourself, because Meta changes recent days and keeps limited history.

Skip it for one small account you look at once a month: the ads folder and the weekly reports are enough.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-ads-database/` | One database holds every advertiser. |
| Project | `<your-project>/.claude/skills/jah-ads-database/` | One business folder holds all your ads folders. |

Recommendation: install it **globally**, by copying it in. The skill needs `npm install` once, and a plugin update replaces its folder.

## Install

**Option A: copy it in (recommended)**

Open Claude Code in any folder and paste:

```
Install the jah-ads-database skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-ads-database/skills/jah-ads-database) into ~/.claude/skills/ and then run npm install inside the installed folder.
```

**Option B: install as a plugin**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-ads-database@jahvis-skills
```

Then ask Claude: `Find the jah-ads-database skill folder and run npm install in it.`

**Check it worked:** type `/skills` and look for `jah-ads-database`. Then run the tests, which need no cloud account:

```bash
cd ~/.claude/skills/jah-ads-database && npm test
```

## Set up

You need:

- [Node.js](https://nodejs.org/) 20 or newer (Node 24 was used for the tests).
- A Postgres database and its address in `DATABASE_URL`. The recommended one is Neon added from your [Vercel](https://vercel.com/) project: `vercel integration add neon --plan free_v3 -m auth=false --name ads-database` in a folder linked to a Vercel project, which writes `DATABASE_URL` to `.env.local`. Supabase or any Postgres also works: put its address in `DATABASE_URL`.
- For `pull-days`: `META_ACCESS_TOKEN` and `META_AD_ACCOUNT_ID` in the ads folder's `.env` (the same file the other ads skills use).

Vercel's Hobby plan is for personal, non-commercial use under Vercel's terms. Commercial use (your own business or paying clients) needs the Pro plan.

Make the tables once:

```bash
node ~/.claude/skills/jah-ads-database/scripts/ads_db.mjs init
```

## How to use it

```
/jah-ads-database Save this week's ads history from my ads folder, pull the last 28 days from Meta, then tell me which ads spent money and got 0 results.
```

0. Optional, no database needed: `node scripts/ads_db.mjs validate --folder <folder>` checks the files and counts rows. `bundle --folder <folder> --out <folder>` writes them as JSON and CSV.
1. `sync` saves the ads folder's files. Run it twice and it adds 0 rows.
2. `pull-days` reads Meta (GET only) and saves one row per ad per day.
3. `leads` saves a lead's record id, date, ad tags, status and sale amount from a CSV. It refuses names, emails and phone numbers.
4. `query` answers a question in read-only SQL. `query --list-questions` shows the four ready ones.

Other prompts that trigger it:

- `Export everything for bright-smile as CSV.`
- `Delete bright-smile from the database. The key is bright-smile.`

## Customize it

Edit `scripts/ads_db.mjs` and `templates/questions.sql` in your copy:

- **A new column:** add a line to `MY_CHANGES`, then run `init`. `sync` never overwrites columns it does not know.
- **A new host:** change `DATABASE_URL`, run `init`, then `sync`, `pull-days` and `leads` again.
- **A new ready question:** add a block that starts with `-- name:` and `-- ask:` to `templates/questions.sql`.
- **The Meta API version:** `DEFAULT_GRAPH_VERSION` in the script, or `META_API_VERSION` in the ads folder's `.env`.
- **Optional:** [templates/save-to-ads-db.example.mjs](skills/jah-ads-database/templates/save-to-ads-db.example.mjs) shows how a landing page's save function can write lead tags to the same database.

## Troubleshooting

| Problem | Fix |
|---|---|
| `DATABASE_URL was not found` | Put it in `.env.local` or `.env` in the folder you run from, the ads folder, or `~/ads-database`. With Neon through Vercel, run `vercel env pull` in the linked folder. |
| `The pg package is not installed` | Run `npm install` once inside the skill folder. |
| `Could not connect to the database` | The address changed or the database was removed. Pull it again with `vercel env pull`. A Neon database that sleeps wakes in a moment: run it again. |
| `Meta returned 0 rows ... Nothing was written` | No ads delivered in that window yet, or the ad account is wrong. A new advertiser shows an empty result until ads have run. |
| `Refused: the CSV has column(s) that look like a person's details` | Delete those columns from a copy of the file. Names, emails and phone numbers stay in the business's own CRM. |
| `"x" is not in the database yet` | Run `sync --folder <folder>` first. |
| `No advertiser.json (or old client.json)` | Make one with the `jah-meta-client-intake` skill (it sets up your own business too), or pass `--key <key>`. |
| `/jah-ads-database` does not appear | Check the folder is `~/.claude/skills/jah-ads-database/SKILL.md`, then run `/reload-skills`. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE).
