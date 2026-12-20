---
name: jah-ads-research
description: Research a client's competitor ads and buyers for Meta ads. Pulls every active ad from each competitor's Facebook Page through ScrapeCreators (with a credit check, a confirm step, page caps and resume), with Apify as an optional backup that runs only when ScrapeCreators cannot finish, or from a free paste sheet filled by hand from the Meta Ad Library. A script ranks ads by days running and copies, then writes research.md with breakdowns and buyer words, every claim marked VERIFIED or ESTIMATE. Use when the user says "research competitor ads", "pull competitor ads" or "/jah-ads-research".
---

# jah-ads-research

Learn what the market already runs and how buyers talk. Learn the structure of an ad. Never copy its words or its picture.

## Settings

- **Client folder:** the folder with `client.json`. Work from there.
- **Scripts:** `scripts/adlib.py` (pull, rank, paste sheet) and `scripts/check_research.py` (check the write-up). Python 3, standard library only.
- **Reads:** `client.json`, `research/competitors.json`, `.env` (`SCRAPECREATORS_API_KEY` for the paid way, `APIFY_API_TOKEN` for the optional backup).
- **Writes:** `research/ads-raw.json`, `research/ranked.json`, `research/.pull-state.json`, `research.md`. Nothing in any ad account.
- **Key rule:** the key is read from `.env`. Never print it, never put it in a web address, never ask the user to paste it in chat.

## Process

1. **List competitors.** From the client's website and a web search, find 5 to 10: direct (same service, same area), adjacent (same buyer, different service) and 1 or 2 outside the industry that run strong ads. Write `research/competitors.json`: `[{"name": "...", "page_id": "...", "tier": "direct|adjacent|outside"}]`. The page ID is the number after `view_all_page_id=` in the Meta Ad Library address for that advertiser. Keyword search misses brands, so use page IDs.
2. **Find missing page IDs (paid way, 1 credit each).** `python3 scripts/adlib.py find-page --query "<brand>"`. It lists matches. Show them to the user and check each by eye: a name can match the wrong company.
3. **Choose the way.** Key in `.env`: paid way, steps 4 to 6. No key: free way, step 7.
4. **Plan and check credits.** `python3 scripts/adlib.py plan --max-pages 5`. It prints the most calls the pull can make (1 credit each, up to about 30 ads per call), the balance, and the most the backup could cost ($0.25 for each competitor). Read all three to the user.
5. **Confirm, then pull.** Ask the user a clear yes or no with the credit number. Only after a yes: `python3 scripts/adlib.py pull --max-pages 5 --confirm <the number plan printed>`. Without the exact number it refuses (exit 2). It saves after every call. **Exit 0** is complete. **Exit 3** is a partial result: the ads are saved, some are missing, and a NOTE line says why for each competitor. Tell the user, and never read a missing ad as "they turned it off". Run `plan` and `pull` again to resume from the saved place. A competitor with more ads than the cap is reported with its total: tell the user and offer a higher cap, with the new credit cost, before raising it.
6. **Rank.** `python3 scripts/adlib.py rank --top 12`. Ads running 60 days or more are the first to read. Treat ads whose text is `{{product.name}}` as catalog templates and open them in the Ad Library before you break one down.
7. **Free way.** `python3 scripts/adlib.py paste-sheet` makes `research/manual-ads.csv`. Follow `templates/paste-sheet-guide.md` to fill one row per ad from the Meta Ad Library by hand, then `python3 scripts/adlib.py import-manual`, then rank. It is slower and caps out where the user's patience does.
8. **Write `research.md`** from `templates/research-template.md`: the ranked list, 5 to 8 breakdowns (at least 1 from outside the client's industry), and the buyer words. For buyer words, search public reviews, Reddit and comments about the client and competitors. Quote exact words for the problem and for the wish. Each quote carries the link where you read it. For a video ad you did not watch, write `WATCH: hook needed` instead of a guessed hook.
9. **Check.** `python3 scripts/check_research.py research.md --ads research/ads-raw.json`. Report the exit code. Fix every ERROR and run it again.

## When the backup runs

The script decides. Do not start Apify by hand. It needs `APIFY_API_TOKEN` in `.env`. With no token the pull still works and says what is missing.

| What happens | What the script does |
|---|---|
| ScrapeCreators credits at or under the reserve, before or during the pull | Keeps the ads it has, gets the rest from Apify, joins them by ad ID |
| Key refused or blocked, or out of credits (401, 402, 403) | Apify |
| Too many requests, server error or no answer (429, 5xx) | Tries 3 times, then Apify |
| 3 empty pages in a row while more are promised | Apify. 1 or 2 empty pages are normal, so it keeps going |
| 0 ads found | Checks once with Apify. 0 from both is a real 0, if the page ID is right |
| Over 20% of the ads have no start date, or no text and no media | Apify, and the better row wins |
| Wrong page ID (400) | Stops. No backup, because it would fail too |
| Your own page cap | Stops. No backup. Raise `--max-pages` |

One backup run is capped at $0.25 (`BACKUP_MAX_USD`). The actor was listed at $0.75 per 1,000 ads on 2026-12-19. `--no-backup` switches it off for one pull.

## Labels

- **VERIFIED:** you saw it in `ads-raw.json` or on the page you opened.
- **ESTIMATE:** a reading, a guess, or a reason an ad may work.
- Days running and copies are VERIFIED. Whether the ad makes money is never VERIFIED. Write "kept running for N days", never "this ad works" or "this ad is profitable". An advertiser can leave an ad on for many reasons.

## Rules for you

- A credit is real money. Never run `pull` without the exact `--confirm` number, and never above the user's yes. The yes must cover the backup money too when a token is set.
- If a script exits 1, report its error text. Do not patch the data to make a check pass.
- 0 ads is a failure, not a pass. Say so and find out why (wrong page ID, wrong country).
- Copyright: describe the structure (hook type, offer, proof, layout). Do not paste a competitor's full ad copy or reuse its images. Short quotes of a hook line are fine.
- No long dashes. Plain words. Explain "days running" and "copies" once, with an example.
- If you have no shell, print `No tools available: nothing run.` and stop.
