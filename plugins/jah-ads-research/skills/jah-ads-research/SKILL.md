---
name: jah-ads-research
description: Find the Meta ads your competitors keep running, for your own business, a student project or a client. Pulls their active ads (paid way with a credit check, or a free paste sheet), ranks image and video ads apart by days running and copies, builds a picture board of the winners, and ends when you pick the ads you want yours to be like. Writes research.md with buyer words, every claim marked VERIFIED or ESTIMATE. Use for "research competitor ads", "find winning ads" or "/jah-ads-research". Not for writing the ads.
---

# jah-ads-research

Learn what the market already runs and how buyers talk, then pick the ads you want yours to be like.
Learn the structure of an ad. Never copy its words, its picture, its logo or its people.

## Settings

- **Ads folder:** the folder with `advertiser.json` (or an old `client.json`). Work from there, or pass `--folder` (old `--dir` and `--client` still work). New folders keep research in `1-research/`; old flat folders keep it in `research/` and `research.md`. The scripts find the right place themselves. When `ads-raw.json` is not there, `rank`, `board` and `pick` use the newest dated pull folder inside it that holds the file (for example `1-research/2026-01-31-competitor-pulls/ads-raw.json`) and print which file they used.
- **Scripts:** `scripts/adlib.py` (pull, rank, board, pick, paste sheet) and `scripts/check_research.py` (checks the write-up and the picks). Python 3, standard library only.
- **Reads:** `advertiser.json` or `client.json` (`competitors` first), `research/competitors.json`, `.env` (`SCRAPECREATORS_API_KEY` for the paid way).
- **Writes:** `ads-raw.json`, `ranked.json`, `.pull-state.json`, `board.html`, `board.md`, `board.json`, the saved pictures in `board/` and `picked/`, `picked.md` and `research.md`. Nothing in any ad account.
- **Key rule:** the key is read from `.env` in the folder you pass, the ads folder or the work folder above it (the same places the audit skill looks). Never print it, never put it in a web address, never ask the user to paste it in chat.

## Two words used below

- **Days running:** how long the advertiser has kept paying to show the ad. An ad that started 120 days ago and is still on has 120 days running.
- **Copies:** how many ads use the same picture and text. Meta shows "4 ads use this creative and text". Near-identical copies count too: an advertiser who makes 4 versions of one ad is backing it.

Days running and copies are the VERIFIED sign an ad is worth studying: you can see them in the Ad Library. "It makes money" is always an ESTIMATE: an advertiser can leave an ad on for many reasons.

## Process

1. **List competitors.** Start with `competitors` in `advertiser.json`. Add more from the website and a web search, 5 to 10 in all. A competitor is anyone the buyer could pay instead, or anyone running ads to the same buyer:
   - a local business (a plumber, a dentist, a bakery): the same service in the same area;
   - an online business, creator, community, membership or software tool: the same promise to the same audience, wherever they are.
   Mark each `direct` (same offer), `adjacent` (same buyer, different offer) or `outside` (1 or 2 strong advertisers from another market). Save them in `research/competitors.json`: `[{"name": "...", "page_id": "...", "tier": "direct|adjacent|outside"}]`. The page ID is the number after `view_all_page_id=` in the Meta Ad Library address. Keyword search misses brands, so use page IDs. A page address in `advertiser.json` is read for its page ID.
2. **Find missing page IDs (paid way, 1 credit each).** `python3 scripts/adlib.py find-page --query "<brand>"`. Show the matches to the user and check each by eye: a name can match the wrong company.
3. **Choose the way.** Key in `.env`: paid way, steps 4 to 6. No key: free way, step 7.
4. **Plan and check credits.** `python3 scripts/adlib.py plan --max-pages 5`. It prints the read cap, the most calls the pull can make (1 credit each, up to about 30 ads per call) and the balance. Read them to the user.
5. **Confirm, then pull.** Ask a clear yes or no with the credit number. Only after a yes: `python3 scripts/adlib.py pull --max-pages 5 --confirm <the number plan printed>`. Without the exact number it refuses (exit 2). It saves after every call. **Exit 0** is complete. **Exit 3** is a partial result: the ads are saved, some are missing, and a NOTE line says why. Tell the user, and never read a missing ad as "they turned it off". Run `plan` and `pull` again to resume, or use the free way for the missing competitors. A competitor with more ads than the cap is reported with its total: offer a higher cap, with the new credit cost, before raising it.
6. **Rank.** `python3 scripts/adlib.py rank --top 12`. It ranks image ads and video ads apart, so an image winner is never buried under videos. Treat ads whose text is `{{product.name}}` as catalog templates and open them in the Ad Library before you break one down.
7. **Free way.** `python3 scripts/adlib.py paste-sheet` makes `manual-ads.csv`. Follow `templates/paste-sheet-guide.md` to fill one row per ad from the Meta Ad Library by hand, then `python3 scripts/adlib.py import-manual`, then rank. It feeds the same board. If a paid pull is already saved, the pasted ads are added to it: every pulled ad stays, a pasted ad that is already in the pull is not added twice, a competitor the pull marked not complete stays marked that way, and the saved place to resume from is kept. Ads pasted earlier stay too; `--drop-old-pasted` drops the ones not in this sheet. `--replace` starts over with only the pasted ads. A paid pull that found 0 ads stays not complete even when pasted ads exist for that competitor, and a pulled ad replaces a pasted copy with the same ID.
8. **Build the board.** `python3 scripts/adlib.py board`. It takes IMAGE ads only (a carousel counts by its first card), groups near-identical copies into one card, keeps the top 3 per competitor by days running (ties: more copies), saves each picture into the research folder and writes `board.html` (one page with every card: picture, advertiser, days running, copies, the first 300 characters of the post text and the Ad Library link) and `board.md` (the same list in text). Ads running under 14 days go in a separate "too new" list. A picture that cannot be saved is listed with its link and the board still finishes. For the video ads skill, also run `board --video` (thumbnails or links).
9. **Show the board and ask.** Open `board.html` for the user (or show `board.md` when you cannot open a page). Ask: "Which of these do you want yours to be like, and why?" Never pick for the user without showing the board. Open each picture you talk about and say what is in it.
10. **Save each pick.** `python3 scripts/adlib.py pick --ad <ID> --why "<the user's reason>" --look "<what the picture is, in plain words>"`. It writes a block to `picked.md` (`pick-1`, `pick-2`, ...), saves the picture into the research folder (Meta's picture links expire) and adds a `do_not_copy` line (their logo, name, faces, exact words, numbers, claims and product shots; pass `--do-not-copy` to say more). It refuses an ad already picked. An advertiser can also pick one of their own past winners: `pick --own "what it was" --why "..."`. `pick --list` shows the picks. A WARN about a missing picture means: save a screenshot of the ad in the research folder and put its path in `picked.md`.
11. **Write `research.md`** from `templates/research-template.md`: the image ads and the video ads ranked in two lists, 5 to 8 breakdowns (at least 1 marked outside), the buyer words and the picks. For buyer words, search public reviews, Reddit and comments about the advertiser and the competitors. Quote exact words for the problem and for the result the buyer wants. Each quote carries the link where you read it. For a video ad you did not watch, write `WATCH: hook needed` instead of a guessed hook.
12. **Check.** `python3 scripts/check_research.py research.md --ads research/ads-raw.json` (in a new folder: `1-research/research.md --ads 1-research/ads-raw.json`). Report the exit code. Fix every ERROR and run it again. Research is not done until `picked.md` holds at least one pick: the check fails without one. The next step is the brief skill (`jah-ads-brief`), which writes ideas from the picks.

## When a pull stops short

The script never guesses. It saves what it has, prints a NOTE line for each competitor, and exits 3. The reasons are saved in `ads-raw.json` (`competitors[].why_not_complete`).

| What happens | What the script does |
|---|---|
| Credits at or under the reserve, before or during the pull | Refuses to start, or keeps the ads it has and stops. Add credits or lower `--max-pages` |
| Key refused or blocked, or out of credits (401, 402, 403) | Keeps what it has and says why |
| Too many requests, server error or no answer (429, 5xx) | Tries 3 times, then stops with a partial result |
| 3 empty pages in a row while more are promised | Stops with a partial result. 1 or 2 empty pages are normal, so it keeps going |
| 0 ads found | A failure (exit 1). Check the page ID and the country |
| Over 20% of the ads have no start date, or no text and no media | Partial result. Open a few in the Ad Library |
| Wrong page ID (400) | Stops. Fix the ID |
| Your own page cap | Partial result. Raise `--max-pages` |

Then run `plan` and `pull` again, or fill the gap by hand with the free way (step 7).

## Labels

- **VERIFIED:** you saw it in `ads-raw.json` or on the page you opened. Days running and copies are VERIFIED.
- **ESTIMATE:** a reading, a guess, or a reason an ad may work. Whether the ad makes money is always an ESTIMATE. Write "kept running for N days", never "this ad works" or "this ad is profitable".

## Rules for you

- A credit is real money. Never run `pull` without the exact `--confirm` number, and never above the user's yes. The yes covers credits only: this skill spends nothing else.
- The user picks. You show the board, explain what each card shows, and save the picks they make with their reasons.
- If a script exits 1, report its error text. Do not patch the data to make a check pass.
- 0 ads is a failure, not a pass. Say so and find out why (wrong page ID, wrong country).
- Copyright and identity: describe the structure (hook type, offer, proof, layout). Do not paste a competitor's full ad copy. Their saved pictures are for study only: never reuse them, and never send them to an image tool as a reference. Short quotes of a hook line are fine.
- No long dashes. Plain words. Explain "days running" and "copies" once, with an example.
- If you have no shell, print `No tools available: nothing run.` and stop.

## Customize it

- **Competitors:** `competitors` in `advertiser.json`, or `research/competitors.json` (name, page ID, tier).
- **Country, status and page cap:** `--country CA`, `--status ALL`, `--max-pages 3`, or change `DEFAULT_MAX_PAGES` in `scripts/adlib.py`.
- **Credit reserve:** `--reserve 50`, or change `DEFAULT_RESERVE`. The pull never takes your balance below it.
- **Board:** `--top 5` for more cards per competitor, `--max-cards`, or change `TOP_PER_COMPETITOR`, `MIN_DAYS` (14), `MAX_CARDS` and `NEAR_SAME` in `scripts/board.py`.
- **Another source:** the pull saves one row per ad in `ads-raw.json` with a `source` field. You can add rows from your own tool in the same shape. `rank`, `board` and `check_research.py` read the file whatever its source.
- **Report shape:** edit `templates/research-template.md`.
