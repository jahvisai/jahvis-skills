# jah-ads-research

Find the ads your competitors keep running, and the exact words their buyers use. It works for your own business, a student
project or a client. It pulls every active ad from each competitor's Facebook Page, ranks image ads and video ads apart by days
running and copies, builds a picture board of the winners, and ends when you pick the ads you want yours to be like. If the main
source cannot finish, it saves what it has, says why, and you can resume it or use the free way, which needs no key.

![Example session: researching competitor ads for a dental office](assets/demo.svg)

## What it produces

Files go in `1-research/` in a new ads folder, or in `research/` next to `client.json` in an old one.

- `ads-raw.json`: every ad it pulled, with its text, format, start date, copies, and the picture and video links, including those inside carousel cards.
- `ranked.json`: the same ads ranked by days running, then copies, with the image ads and video ads listed apart.
- `board.html` and `board.md`: the winning image ads, top 3 per competitor, as picture cards (advertiser, days running, copies, the start of the post text, the Ad Library link). Near-identical copies are grouped, and ads under 14 days old are listed apart as too new. `board --video` makes the same board for video ads.
- `picked.md`: the ads you picked, each with why you picked it, what the picture is, what must not be copied, and the picture saved in the folder. The brief skill writes ideas from these.
- `research.md`: the image and video ads ranked apart, 5 to 8 breakdowns (one from another market), the buyer words and the picks, with every claim marked VERIFIED or ESTIMATE.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You are about to write ads (for your own business, a student project or a client) and have not looked at what the market already runs.
- You want to choose, with your own eyes, the winning ads you want yours to be like.
- You want the real words buyers use for their problem, to use in your headlines.

Skip it in a market with no competitor ads at all. Then use the buyer-words step on its own, and pick one of your own past winners with `pick --own`.

## Where to install it

- **Global (recommended):** `~/.claude/skills/jah-ads-research/`. Every project can use it.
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
- An ads folder with `advertiser.json` (or an old `client.json`). Make one with `python3 scripts/advertiser.py init --folder . --type own --name "Your Business"`.
- **Paid way:** a [ScrapeCreators](https://scrapecreators.com/) account. Their pricing page lists 100 free credits to start, then paid packs. A call costs 1 credit and returns up to about 30 ads. Some calls come back empty, and that is normal. Put the key in the ads folder's `.env` as one line, with your key after the equals sign:

```
SCRAPECREATORS_API_KEY=
```

  Check `.gitignore` lists `.env`. Never paste the key in chat.
- **Free way:** a Facebook or Instagram login is not needed. You open the [Meta Ad Library](https://www.facebook.com/ads/library/) in your browser.

## How to use it

```
/jah-ads-research Research competitor ads for my business. Page cap 5. Show me the credit cost and wait for my yes before you pull.
```

1. It builds the competitor list with you: 5 to 10 competitors and their page IDs. A competitor is anyone your buyer could pay instead, or anyone running ads to the same buyer.
2. It runs `plan`: the most credits the pull can use, and your balance.
3. After your yes it pulls, saving after every call. It resumes if it stops.
4. It ranks the image ads and video ads apart and builds the picture board.
5. It shows you the board and asks which ads you want yours to be like, and why. It saves each pick to `picked.md`.
6. It writes `research.md` and checks it. The check fails until there is at least one pick.

Run the scripts yourself from the ads folder if you like. Each has `--help`:

```bash
python3 ~/.claude/skills/jah-ads-research/scripts/adlib.py plan --max-pages 5
python3 ~/.claude/skills/jah-ads-research/scripts/adlib.py pull --max-pages 5 --confirm 20
python3 ~/.claude/skills/jah-ads-research/scripts/adlib.py rank --top 12
python3 ~/.claude/skills/jah-ads-research/scripts/adlib.py board
python3 ~/.claude/skills/jah-ads-research/scripts/adlib.py pick --ad 9001 --why "Price up top, plain photo" --look "A smiling patient in a bright room"
python3 ~/.claude/skills/jah-ads-research/scripts/check_research.py research.md --ads research/ads-raw.json
```

Free way: `adlib.py paste-sheet`, fill the sheet by hand (see `templates/paste-sheet-guide.md`), `adlib.py import-manual`, then `rank` and `board`.

Run the tests: `cd ~/.claude/skills/jah-ads-research && python3 -m unittest discover -s tests`.

## Customize it

Edit `SKILL.md`, `scripts/adlib.py` and `scripts/board.py` in your copy:

- **Page cap:** `DEFAULT_MAX_PAGES = 5` in `adlib.py`, or pass `--max-pages`.
- **When a pull stops short:** `MAX_EMPTY_PAGES = 3` and `MAX_BAD_SHARE = 0.2`.
- **Credit reserve:** `DEFAULT_RESERVE = 20`. The pull never takes the balance below this.
- **Country and status:** `--country US`, `--status ACTIVE` (or `INACTIVE`, `ALL`).
- **The board:** `TOP_PER_COMPETITOR = 3`, `MIN_DAYS = 14` (the "too new" line), `MAX_CARDS = 30` and `NEAR_SAME` (how alike two ads must be to count as copies) in `board.py`, or pass `--top` and `--max-cards`.
- **Number of breakdowns and buyer quotes:** `MIN_BREAKDOWNS`, `MAX_BREAKDOWNS`, `MIN_BUYER_QUOTES` in `check_research.py`.
- **Another data source:** if you use a different Ad Library tool, change the `normalize` function so it fills the same fields. The rank and check steps do not change.

## Troubleshooting

- **`/jah-ads-research` does not appear:** check the folder is `~/.claude/skills/jah-ads-research/SKILL.md`, then run `/reload-skills` or start a new session.
- **`SCRAPECREATORS_API_KEY was not found`:** add the line to the ads folder's `.env`, or use the free way.
- **`ScrapeCreators refused the key (401)`:** the key is wrong or revoked. Copy a fresh one from your ScrapeCreators dashboard into `.env`.
- **`out of credits (402)`:** buy credits, or note that a key can have its own limit. Progress is saved. Run the same pull again to resume.
- **`PARTIAL RESULT` (exit code 3):** the ads it got are saved, but some are missing. Read the NOTE line. Raise `--max-pages` or add credits, then run `plan` and `pull` again.
- **`CONFIRM STEP`:** that is the safety stop. Run `plan`, then pass the number it prints to `--confirm`.
- **0 ads for a competitor:** check the page ID and the country. A page can have no active ads in that country.
- **`ranked line ... says N days but ads-raw.json gives M`:** fix the number in `research.md` to match the data.
- **`0 image ads`:** the competitors run only videos in this pull. Add image ads by hand with the paste sheet, or run `board --video`.
- **`could not save the picture`:** Meta's picture links expire. Open the Ad Library link, save a screenshot into the research folder, and put its path in `picked.md`.
- **`no picks in picked.md`:** research is not done. Open the board, pick the ads you want yours to be like, and save each with `pick`.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE).
