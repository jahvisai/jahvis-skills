---
name: jah-ads-research
description: Research a client's competitor ads and buyers for Meta ads. Pulls every active ad from each competitor's Facebook Page through ScrapeCreators (with a credit check, a confirm step, page caps and resume), or from a free paste sheet filled by hand from the Meta Ad Library. A script ranks ads by days running and copies, then writes research.md with breakdowns and buyer words, every claim marked VERIFIED or ESTIMATE. Use when the user says "research competitor ads", "pull competitor ads" or "/jah-ads-research".
---

# jah-ads-research

Learn what the market already runs and how buyers talk. Learn the structure of an ad. Never copy its words or its picture.

## Settings

- **Client folder:** the folder with `client.json`. Work from there.
- **Scripts:** `scripts/adlib.py` (pull, rank, paste sheet) and `scripts/check_research.py` (check the write-up). Python 3, standard library only.
- **Reads:** `client.json`, `research/competitors.json`, `.env` (`SCRAPECREATORS_API_KEY` for the paid way).
- **Writes:** `research/ads-raw.json`, `research/ranked.json`, `research/.pull-state.json`, `research.md`. Nothing in any ad account.
- **Key rule:** the key is read from `.env`. Never print it, never put it in a web address, never ask the user to paste it in chat.

## Process

1. **List competitors.** From the client's website and a web search, find 5 to 10: direct (same service, same area), adjacent (same buyer, different service) and 1 or 2 outside the industry that run strong ads. Write `research/competitors.json`: `[{"name": "...", "page_id": "...", "tier": "direct|adjacent|outside"}]`. The page ID is the number after `view_all_page_id=` in the Meta Ad Library address for that advertiser. Keyword search misses brands, so use page IDs.
2. **Find missing page IDs (paid way, 1 credit each).** `python3 scripts/adlib.py find-page --query "<brand>"`. It lists matches. Show them to the user and check each by eye: a name can match the wrong company.
3. **Choose the way.** Key in `.env`: paid way, steps 4 to 6. No key: free way, step 7.
4. **Plan and check credits.** `python3 scripts/adlib.py plan --max-pages 5`. It prints the most calls the pull can make (1 credit each, up to about 30 ads per call) and the balance. Read both to the user.
5. **Confirm, then pull.** Ask the user a clear yes or no with the credit number. Only after a yes: `python3 scripts/adlib.py pull --max-pages 5 --confirm <the number plan printed>`. Without the exact number it refuses (exit 2). It saves after every call. **Exit 0** is complete. **Exit 3** is a partial result: the ads are saved, some are missing, and a NOTE line says why for each competitor. Tell the user, and never read a missing ad as "they turned it off". Run `plan` and `pull` again to resume from the saved place, or use the free way (step 7) for the missing competitors. A competitor with more ads than the cap is reported with its total: tell the user and offer a higher cap, with the new credit cost, before raising it.
6. **Rank.** `python3 scripts/adlib.py rank --top 12`. Ads running 60 days or more are the first to read. Treat ads whose text is `{{product.name}}` as catalog templates and open them in the Ad Library before you break one down.
7. **Free way.** `python3 scripts/adlib.py paste-sheet` makes `research/manual-ads.csv`. Follow `templates/paste-sheet-guide.md` to fill one row per ad from the Meta Ad Library by hand, then `python3 scripts/adlib.py import-manual`, then rank. It is slower and caps out where the user's patience does.
8. **Write `research.md`** from `templates/research-template.md`: the ranked list, 5 to 8 breakdowns (at least 1 from outside the client's industry), and the buyer words. For buyer words, search public reviews, Reddit and comments about the client and competitors. Quote exact words for the problem and for the wish. Each quote carries the link where you read it. For a video ad you did not watch, write `WATCH: hook needed` instead of a guessed hook.
9. **Check.** `python3 scripts/check_research.py research.md --ads research/ads-raw.json`. Report the exit code. Fix every ERROR and run it again.

## When a pull stops short

The script never guesses. It saves what it has, prints a NOTE line for each competitor, and exits 3. The reasons are saved in `research/ads-raw.json` (`competitors[].why_not_complete`).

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

- **VERIFIED:** you saw it in `ads-raw.json` or on the page you opened.
- **ESTIMATE:** a reading, a guess, or a reason an ad may work.
- Days running and copies are VERIFIED. Whether the ad makes money is never VERIFIED. Write "kept running for N days", never "this ad works" or "this ad is profitable". An advertiser can leave an ad on for many reasons.

## Rules for you

- A credit is real money. Never run `pull` without the exact `--confirm` number, and never above the user's yes. The yes covers credits only: this skill spends nothing else.
- If a script exits 1, report its error text. Do not patch the data to make a check pass.
- 0 ads is a failure, not a pass. Say so and find out why (wrong page ID, wrong country).
- Copyright: describe the structure (hook type, offer, proof, layout). Do not paste a competitor's full ad copy or reuse its images. Short quotes of a hook line are fine.
- No long dashes. Plain words. Explain "days running" and "copies" once, with an example.
- If you have no shell, print `No tools available: nothing run.` and stop.

## Customize it

- **Competitors:** edit `research/competitors.json` (name, page ID, tier).
- **Country, status and page cap:** `--country CA`, `--status ALL`, `--max-pages 3`, or change `DEFAULT_MAX_PAGES` in `scripts/adlib.py`.
- **Credit reserve:** `--reserve 50`, or change `DEFAULT_RESERVE`. The pull never takes your balance below it.
- **Another source:** the pull saves one row per ad in `research/ads-raw.json` with a `source` field. You can add rows from your own tool in the same shape. `rank` and `check_research.py` read the file whatever its source.
- **Report shape:** edit `templates/research-template.md`.
