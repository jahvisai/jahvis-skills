# jah-ads-research

Find the ads your client's competitors keep running, and the exact words their buyers use. It pulls every active ad
from each competitor's Facebook Page, ranks them by days running and copies, and writes `research.md`. If the main source cannot
finish, an optional backup takes over with a spending cap. It also has a free way that needs no key.

![Example session: researching competitor ads for a dental office](assets/demo.svg)

## What it produces

- `research/ads-raw.json`: every ad it pulled, with its text, format, start date, copies, and the picture and video links, including those inside carousel cards.
- `research/ranked.json`: the same ads ranked by days running, then copies.
- `research.md`: the ranked list, 5 to 8 breakdowns (one from outside the industry) and the buyer words, with every claim marked VERIFIED or ESTIMATE.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You are about to write ads for a client and have not looked at what their market already runs.
- You want ideas that come from ads that stayed live for months, not from your own head.
- You want the real words buyers use for their problem, to use in your headlines.

Skip it for a client in a market with no competitor ads at all. Then use the buyer-words step on its own.

## Where to install it

- **Global (recommended):** `~/.claude/skills/jah-ads-research/`. Every client project can use it.
- **Project:** `<your-project>/.claude/skills/jah-ads-research/`. Commit the folder with the rest of the project.

Recommendation: install it **globally**.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-ads-research skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-ads-research/skills/jah-ads-research) into ~/.claude/skills/
```

Run it with `/jah-ads-research`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-ads-research@jahvis-skills
```

Run it with `/jah-ads-research:jah-ads-research`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-ads-research`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) and Python 3 (no packages to install).
- A client folder with `client.json`.
- **Paid way:** a [ScrapeCreators](https://scrapecreators.com/) account. Their pricing page lists 100 free credits to start, then paid packs. A call costs 1 credit and returns up to about 30 ads. Some calls come back empty, and that is normal. Put the key in the client folder's `.env` as one line, with your key after the equals sign:

```
SCRAPECREATORS_API_KEY=
```

  Check `.gitignore` lists `.env`. Never paste the key in chat.
- **Backup (optional):** an [Apify](https://apify.com/) account. It runs only when ScrapeCreators cannot finish: no credits, a refused key, 3 failed tries, 3 empty pages in a row, 0 ads, or too many ads with missing dates or content. The Apify actor was listed at $0.75 per 1,000 ads [1], and one run can never cost more than $0.25. Apify's free plan includes $5 of use a month [2]. Copy your API token from your Apify account into the same `.env`:

```
APIFY_API_TOKEN=
```

- **Free way:** a Facebook or Instagram login is not needed. You open the [Meta Ad Library](https://www.facebook.com/ads/library/) in your browser.

## How to use it

```
/jah-ads-research Research competitor ads for this client. Page cap 5. Show me the credit cost and wait for my yes before you pull.
```

1. It builds `research/competitors.json` with you: 5 to 10 competitors and their page IDs.
2. It runs `plan`: the most credits the pull can use, and your balance.
3. After your yes it pulls, saving after every call. It resumes if it stops.
4. It ranks the ads, then writes `research.md` and checks it.

Run the scripts yourself from the client folder if you like. Each has `--help`:

```bash
python3 ~/.claude/skills/jah-ads-research/scripts/adlib.py plan --max-pages 5
python3 ~/.claude/skills/jah-ads-research/scripts/adlib.py pull --max-pages 5 --confirm 20
python3 ~/.claude/skills/jah-ads-research/scripts/adlib.py rank --top 12
python3 ~/.claude/skills/jah-ads-research/scripts/check_research.py research.md --ads research/ads-raw.json
```

Free way: `adlib.py paste-sheet`, fill the sheet by hand (see `templates/paste-sheet-guide.md`), `adlib.py import-manual`, then `rank`.

Run the tests: `cd ~/.claude/skills/jah-ads-research && python3 -m unittest discover -s tests`.

## Customize it

Edit `SKILL.md` and `scripts/adlib.py` in your copy:

- **Page cap:** `DEFAULT_MAX_PAGES = 5` in `adlib.py`, or pass `--max-pages`.
- **Backup spending cap:** `BACKUP_MAX_USD = 0.25`, for one run. One run covers one competitor. `--no-backup` switches it off.
- **When the backup starts:** `MAX_EMPTY_PAGES = 3` and `MAX_BAD_SHARE = 0.2`.
- **Credit reserve:** `DEFAULT_RESERVE = 20`. The pull never takes the balance below this.
- **Country and status:** `--country US`, `--status ACTIVE` (or `INACTIVE`, `ALL`).
- **Number of breakdowns and buyer quotes:** `MIN_BREAKDOWNS`, `MAX_BREAKDOWNS`, `MIN_BUYER_QUOTES` in `check_research.py`.
- **Another data source:** if you use a different Ad Library tool, change the `normalize` function so it fills the same fields. The rank and check steps do not change.

## Troubleshooting

- **`/jah-ads-research` does not appear:** check the folder is `~/.claude/skills/jah-ads-research/SKILL.md`, then run `/reload-skills` or start a new session.
- **`SCRAPECREATORS_API_KEY was not found`:** add the line to the client's `.env`, or use the free way.
- **`ScrapeCreators refused the key (401)`:** the key is wrong or revoked. Copy a fresh one from your ScrapeCreators dashboard into `.env`.
- **`out of credits (402)`:** buy credits, or note that a key can have its own limit. Progress is saved. Run the same pull again to resume.
- **`PARTIAL RESULT` (exit code 3):** the ads it got are saved, but some are missing. Read the NOTE line. Raise `--max-pages`, add credits or add the backup token, then run `plan` and `pull` again.
- **`No APIFY_API_TOKEN in .env`:** you have no backup. That is fine. Add the token only if you want one.
- **`CONFIRM STEP`:** that is the safety stop. Run `plan`, then pass the number it prints to `--confirm`.
- **0 ads for a competitor:** check the page ID and the country. A page can have no active ads in that country.
- **`ranked line ... says N days but ads-raw.json gives M`:** fix the number in `research.md` to match the data.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## Sources

1. [The Apify actor and its price](https://apify.com/curious_coder/facebook-ads-library-scraper)
2. [Apify pricing](https://apify.com/pricing)

## License

MIT. See [LICENSE](../../LICENSE).
