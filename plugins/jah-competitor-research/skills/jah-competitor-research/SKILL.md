---
name: jah-competitor-research
description: Deep competitor research in three modes. yt-channels scans tracked YouTube channels with yt-dlp, scores breakout videos against each channel's own median, analyzes title and thumbnail packaging, and builds a self-contained HTML report. ig-competitors reads tracked Instagram accounts' top reels through Claude in Chrome. yt-search explores a keyword with no creator named. Use when the user says "competitor research", "what's breaking out for my competitors", "why did that video blow up", or "/jah-competitor-research".
---

# jah-competitor-research

An on-demand deep dive: which competitor videos or reels are breaking out right now, and why the packaging
(title, thumbnail, hook) worked. The output is a human-readable report, not database rows.

Three modes, one skill. Pick the mode by what's being asked:

| Mode | Use when | Source | Output |
|---|---|---|---|
| **yt-channels** | Track specific YouTube channels already in the accounts table, see their recent breakouts | yt-dlp, no browser | Self-contained HTML report with embedded thumbnails |
| **ig-competitors** | Track specific Instagram accounts already in the accounts table | Chrome (via `mcp__claude-in-chrome__*`) | Markdown report |
| **yt-search** | Explore a topic/keyword, no tracked channel needed, discover fresh creators | yt-dlp, no browser | Markdown report |

If the request names a platform and channels/accounts, pick yt-channels or ig-competitors. If
it names a topic/keyword with no specific creators, pick yt-search. If ambiguous, ask.

## Where the competitor list comes from

Use the first one that exists:

1. **Handles named in the request.** They always win.
2. **A Supabase `accounts` table** (the one jah-competitor-finder builds), read with a REST GET. Needs
   `SUPABASE_PROJECT_URL` and `SUPABASE_SERVICE_ROLE_KEY` in `~/.env`. Load them by name; never echo either value.

```
GET $SUPABASE_PROJECT_URL/accounts?is_active=eq.true&platform=eq.youtube&select=handle
GET $SUPABASE_PROJECT_URL/accounts?is_active=eq.true&platform=eq.instagram&select=handle
```

   Headers: `apikey: $SUPABASE_SERVICE_ROLE_KEY` and `Authorization: Bearer $SUPABASE_SERVICE_ROLE_KEY`.
3. **A `competitors.md` file** in the project, one handle per line under `## YouTube` and `## Instagram` headings.

If none exists, ask the user for handles. This skill only reads the list. It never writes to `accounts`.

Default to the first 5 active YouTube handles (yt-channels) or the first 3 active Instagram handles
(ig-competitors). The user can name handles, or say "all".

## Output locations

All modes write to `research/competitors/` in the project folder (create it if missing):
- yt-channels: `research/competitors/YT-Competitor-Research_<RUN>.html`
- ig-competitors: `research/competitors/IG-Competitor-Research_<DATE>.md`
- yt-search: `research/competitors/YT-Search-Research_<DATE>.md`

---

## MODE: yt-channels (breakout scoring + packaging analysis + HTML report)

Same shape as `ig-competitors`: last-week window, top 3 per channel, pooled ranking,
per-channel breakout. Three phases; scripts own the ranking/scoring/formatting, the
orchestrator stays light.

- **Phase 1, scrape and prep:** yt-dlp pulls each channel's 20 newest upload URLs (a buffer
  covering a week), fetches full metadata for every candidate in parallel, then
  `scripts/yt-channels/rank-and-select.py` enforces the 7-day window, ranks the survivors,
  scores each one's **breakout** (views divided by that channel's weekly median), picks the
  winners, and writes `selection.json` plus each pick's thumbnail URL and description.
- **Phase 2, break down:** one Sonnet subagent per pick downloads its thumbnail, looks at it,
  and writes `<jobdir>/post.json` (the packaging analysis). Thumbnails never touch the
  orchestrator's context.
- **Phase 3, build:** write one `pattern.txt` synthesis line; `scripts/yt-channels/build-report.py`
  assembles `selection.json` plus every `post.json` plus `pattern.txt` into a self-contained
  HTML report and opens it.

**Breakout score = views divided by that channel's weekly median.** Per-channel, so a small
channel's overperformer isn't buried under a big channel's median-level video. Ranking is
still by raw views; breakout is a surfaced signal (a badge on every card), not the sort key.

**Packaging is the unit of analysis.** For long-form, the title IS the hook and the thumbnail
is the other half of the click decision. No video download, no frame extraction, no
transcription; the subagents analyze title plus thumbnail (plus description for context)
only, native multimodal Read, no external vision API.

### Prerequisites
- `yt-dlp` on PATH (update it if it warns about being 90+ days old: `brew upgrade yt-dlp` or `pip install -U yt-dlp`).
- [`uv`](https://docs.astral.sh/uv/) (auto-installs pillow on first run for the report builder). `python3` and `curl`
  assumed present.

### Phase 1 steps (you, the orchestrator)
1. Resolve handles from `accounts` (see above), default first 5 active YouTube handles.
2. Stamp a unique run: `date +%Y-%m-%d_%H%M%S` as `<RUN>`. `<RUN_DIR>` =
   `/tmp/yt-research/<RUN>/`; `mkdir -p "<RUN_DIR>/urls"`. Final report =
   `<PROJECT>/research/competitors/YT-Competitor-Research_<RUN>.html`, where `<PROJECT>` is the full path of the
   project folder (create the folder if missing). Every run is its own isolated dir, so never inspect or reuse a prior run.
   **Shell state does not persist between Bash calls, substitute the literal `<RUN_DIR>` path
   into every command below.**
3. Pull candidate URLs, one Bash call, single-line `for` loop, one operation in the body:
   ```bash
   for h in handle_a handle_b handle_c handle_d handle_e; do yt-dlp --flat-playlist --print url --playlist-end 20 "https://www.youtube.com/@${h}/videos" 2>/dev/null > "<RUN_DIR>/urls/${h}.txt"; done; wc -l "<RUN_DIR>/urls/"*.txt
   ```
   20 newest is a buffer, not the window; the week filter happens in `rank-and-select.py`
   after the metadata fetch. If a handle's URL file is empty, note it and continue.
4. Build the handle+URL TSV with `awk` (never a nested `for ... while read ...` loop, the
   harness silently rejects nested shell loops):
   ```bash
   awk 'FNR==1{h=FILENAME; sub(/.*\//,"",h); sub(/\.txt$/,"",h)} {print h"\t"$0}' "<RUN_DIR>/urls/"*.txt > "<RUN_DIR>/all_urls.tsv" && wc -l "<RUN_DIR>/all_urls.tsv"
   ```
5. Parallel-fetch full metadata, one JSON file per video:
   ```bash
   awk -F'\t' '{print $1, $2}' "<RUN_DIR>/all_urls.tsv" | xargs -P 20 -L 1 sh -c 'h=$1; u=$2; id=$(echo "$u" | grep -oE "v=[^&]+" | cut -d= -f2); mkdir -p "<RUN_DIR>/meta/$h"; yt-dlp -J --skip-download "$u" 2>/dev/null > "<RUN_DIR>/meta/$h/$id.json"' _ ; find "<RUN_DIR>/meta" -name "*.json" | wc -l
   ```
   `-P 20` is the sweet spot (higher risks HTTP 429). Set Bash `timeout: 300000` (5 min).
6. Rank, score, and prep (one script, no in-head sorting):
   ```
   python3 <SKILL_DIR>/scripts/yt-channels/rank-and-select.py "<RUN_DIR>/meta" "<RUN_DIR>" --per-handle 3 --expect "handle_a,handle_b,handle_c,handle_d,handle_e"
   ```
   `<SKILL_DIR>` = this skill's own folder, the "Base directory for this skill" path shown
   when the skill launches (never hardcode). It writes `<RUN_DIR>/selection.json` and scatters
   each pick's `thumburl.txt` + `description.txt` into `<RUN_DIR>/<rank>_<handle>/`. Read its
   stderr for the ranked table and any flagged empty handle.

### Phase 2 (fan out, one subagent per pick)
Read `<RUN_DIR>/selection.json`. For each pick, spawn a **Sonnet subagent** (`Agent` tool,
`subagent_type: "general-purpose"`, `model: "sonnet"`), spawned in parallel (batch the Agent
calls in single messages). Prompt template:

> You are breaking down ONE YouTube video's packaging for a competitor-research report. You
> analyze the title plus thumbnail only, no video download or transcript step.
> Video: rank #<rank>, @<handle>, "<title>", <views> views, <likes> likes, <like_rate> like
> rate, <duration>, posted <date>. URL: <url>. Job dir: <jobdir>
>
> 1. Run exactly: `bash <SKILL_DIR>/scripts/yt-channels/fetch-thumb.sh "<jobdir>"`
> 2. Read `<jobdir>/thumb.jpg` (actually look at it) and `<jobdir>/description.txt`.
> 3. Write `<jobdir>/post.json` (Write tool, valid JSON, exactly these keys): `{"rank": <rank>,
>    "title_archetype": "<the title's hook structure in 2-4 words>", "thumb_breakdown": "<1-2
>    sentences on what's visually on the thumbnail, plus any on-thumb text verbatim in
>    quotes>", "packaging": "<one sentence: how title and thumbnail work together>",
>    "breakdown": "<one sentence: what the video actually is>", "why": "<1-2 sentences on the
>    real packaging mechanic>"}`. If the thumbnail download failed, set "thumb_breakdown" to
>    "(unavailable)" and still write the file.
> 4. Return ONLY one status line: `OK #<rank> @<handle> | archetype: <title_archetype> | why:
>    <why, 18 words or fewer>` (or `FAIL #<rank> @<handle> | <one-line reason>`).

### Phase 3 (build the report)
1. Write the Pattern line: 3-4 short, punchy sentences on what repeats across the pool
   (dominant title archetype, the thumbnail mechanic that recurs, the biggest breakout). One
   `Write` call to `<RUN_DIR>/pattern.txt`.
2. Assemble, render, open:
   ```
   uv run --quiet --with pillow python <SKILL_DIR>/scripts/yt-channels/build-report.py "<RUN_DIR>" "<PROJECT>/research/competitors/YT-Competitor-Research_<RUN>.html" --open
   ```
3. If a pick is flagged missing a `post.json`, re-spawn just that subagent, then re-run the
   build command.
4. Report the file path, the ranked table (with breakout), and the pattern paragraph.

### Rules of thumb
- yt-dlp end to end, free, no browser, no paid scraper. `/videos` is chronological newest-first, no
  cookies, excludes Shorts.
- Scripts own the mechanical work: never sort videos, compute a score, or hand-author a
  manifest in your head.
- Default 5 channels, top 3 each (3 channels gives 9 videos, 5 gives 15).
- Never nest shell loops in one Bash call (`for` containing `while read` gets silently
  rejected). Iterate with `awk` or `find | xargs`. Keep each Bash call atomic, one logical
  step per call.

---

## MODE: ig-competitors (Chrome-driven, top 3 by views per handle)

The orchestrator opens a fresh Chrome tab and hands the tab ID to a Sonnet scraper, which
works through every competitor in sequence using that one tab: navigate to the reels grid,
filter pinned posts via aria-label, pick the top 3 non-pinned reels by view count, visit only
those 3 to capture caption/engagement/date, close the tab. The orchestrator pools the 3 x N
reels, sorts by views high-to-low, tags topic and CTA, and writes the report directly.

### Prerequisites
- The [Claude in Chrome](https://claude.ai/chrome) extension installed and connected.
- macOS launch: `open -a "Google Chrome"` if the extension isn't connected.

### Flow
1. Resolve handles from `accounts` (`platform=eq.instagram`), default first 3 active handles.
2. Compute the output path: `research/competitors/IG-Competitor-Research_<DATE>.md`
   (create the folder if missing; a same-day rerun overwrites via Write, that's fine).
3. Open the Chrome tab: `ToolSearch` with `select:mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__tabs_create_mcp`,
   then `tabs_context_mcp` (launch Chrome first if it isn't running and the group is empty).
   Capture the new tab's ID as `{TAB_ID}`. If the extension isn't connected, STOP and ask the user
   to verify it and that the MCP tab is visible on screen; don't force-focus Chrome yourself.
4. Spawn the scraper subagent (below), `subagent_type: "general-purpose"`, **`model: "sonnet"`
   is mandatory** (omitting it inherits the orchestrator's model and burns roughly 10x the
   budget for a mechanical browser loop).
5. Write the report yourself from the scraper's returned JSON. One `Write` call.
6. Report the file path.

### Scraper agent brief
Substitute `{HANDLES_JSON}` (e.g. `["creator_one","creator_two","creator_three"]`) and
`{TAB_ID}`:

```
You are scraping Instagram competitor reels for content research. The orchestrator already
opened a fresh Chrome tab for you. Use that tab end to end, then close it before returning.

HANDLES: {HANDLES_JSON}
TAB_ID: {TAB_ID}

STEP 0: load Chrome tools via ToolSearch:
select:mcp__claude-in-chrome__navigate,mcp__claude-in-chrome__javascript_tool,mcp__claude-in-chrome__browser_batch,mcp__claude-in-chrome__tabs_context_mcp,mcp__claude-in-chrome__tabs_close_mcp
Do NOT create a new tab. Do NOT force-focus Chrome.

STEP 1 (per handle): navigate to the reels grid, grab the top 3 non-pinned URLs by views. Do
NOT scroll, do NOT resize the window. One browser_batch, 3 actions:
  1. navigate -> https://www.instagram.com/{HANDLE}/reels/
  2. javascript_tool -> wait 8s for hydration: new Promise(r => setTimeout(() => r('w'), 8000))
  3. javascript_tool -> extract URLs sorted by views:
    (() => {
      const parseViews = s => {
        const m = s.match(/(\d+(?:\.\d+)?)([KMB])/i);
        return m ? parseFloat(m[1]) * ({K:1e3, M:1e6, B:1e9}[m[2].toUpperCase()]) : (parseInt(s.replace(/,/g,''), 10) || null);
      };
      const all = [...document.querySelectorAll('a[href*="/reel/"]')];
      const isPinned = a => !!a.querySelector('svg[aria-label="Pinned post icon"]');
      const nonPinned = all.filter(a => !isPinned(a)).map(a => ({ url: a.href, views: parseViews(a.innerText.trim()) }));
      const top3 = [...nonPinned].sort((a,b) => (b.views||0) - (a.views||0)).slice(0,3);
      return { nonPinnedCount: nonPinned.length, top3 };
    })()
  If nonPinnedCount < 3, the tab is hidden/backgrounded. STOP, do not retry. Close the tab and
  return {"error": "hydration_failed", "handle": "<handle>"}.
  Pinned detection is the aria-label only, never an innerText regex (unreliable on hover).

STEP 2 (after all handles scraped): pool all 3 x N URLs, sort globally by views high to low,
visit each to extract caption/likes/comments/date (one browser_batch, navigate then wait 2.5s
then extract, chained per reel):
    (() => {
      const t = document.querySelector('meta[property="og:title"]')?.content || '';
      const d = document.querySelector('meta[property="og:description"]')?.content || '';
      const c = t.match(/: "([\s\S]*)"$/);
      return {
        caption: c ? c[1] : t,
        likes: d.match(/([\d.,]+[KMB]?)\s+likes?/i)?.[1] || null,
        comments: d.match(/([\d.,]+[KMB]?)\s+comments?/i)?.[1] || null,
        date: d.match(/on\s+([A-Z][a-z]+\s+\d{1,2},\s+\d{4})/)?.[1] || null
      };
    })()

STEP 3: build per-handle result objects, 3 reels each sorted by views (highest first).

STEP 4: call tabs_close_mcp on TAB_ID before returning.

STEP 5: return ONLY this JSON (no other prose):
{
  "handles": [
    {"handle": "creator_one", "reels": [
      {"url": "...", "views": 178000, "likes": "6,338", "comments": "94",
       "date": "April 20, 2026", "caption": "<full caption>",
       "hook": "<first line of caption, trimmed, max 120 chars>"}
    ]},
    {"handle": "creator_two", "error": "<short reason if applicable>"}
  ]
}
```

### Report format (you write this directly)
Take the pooled 3 x N reels, sort globally by views high to low. For each reel add a topic
tag (Education / Journey / Hot take / Lifestyle / Behind-the-scenes / Build-in-public / Story
/ Tutorial), a CTA type (Comment-bait / Follow-bait / Save-bait / DM / None), and a one-line
"why it worked." Add a Pattern paragraph at the top (2-3 sentences on what repeats). Format:

```
# Competitor Research: Top Reels

**Generated:** YYYY-MM-DD | **Accounts scraped:** N | **Reels in report:** M

> **Pattern:** <2-3 sentences on dominant themes, hook archetypes, format mechanics>

---

### 1. [<HOOK>](<URL>), @handle

`<views> views · <likes> likes · <comments> comments` · <like%> like rate · posted <date>

**Topic:** <tag> · **CTA:** <type>

**Why it worked:** <one line>

> <full caption, blockquoted, preserve line breaks, don't truncate>

---
[repeat for every reel, view-sorted, no editorial cuts]
```

### Rules of thumb
- Single tab, single agent, no parallelism. Don't force-focus Chrome.
- Hydration failure (grid returns fewer than 3 non-pinned reels) means the tab is
  hidden/backgrounded. Stop immediately, ask the user to make the tab visible.
- No scrolling, no window resize.

---

## MODE: yt-search (topic/keyword, no tracked channel needed)

No browser, no subagent, orchestrator runs the bash directly. Use this instead of yt-channels
when the ask is "what's working on this topic" rather than "how are these specific channels
doing."

### Prerequisites
- `yt-dlp` on PATH, `jq` installed.
- Search terms supplied inline by the user (no `accounts` table lookup for this mode; terms
  are topics/keywords, not tracked handles).

### Flow
1. Resolve search terms from the user's request.
2. Compute paths: report `research/competitors/YT-Search-Research_<DATE>.md`; scratch
   dir `/tmp/yt-search-research-<DATE>/`. Create both if missing (rerun overwrites, that's
   fine).
3. Stage the terms file (`terms.txt`, one per line, via heredoc into the scratch dir).
4. Pull candidate URLs per term with `ytsearch20:<term>` (one Bash call, single `while read`
   loop, one slug-derive plus one yt-dlp plus one printf in the body, no nested loops).
5. Build the slug+URL TSV with `awk` (never a nested loop).
6. Parallel-fetch full metadata with `xargs -P 20` (one JSON file per video).
7. Filter shorts (`duration > 60`), attach term, top 5 per term, dedupe by URL, sort the
   global pool by views (two Bash calls: a per-file `jq` extraction loop, then a `jq -s`
   group/sort/dedupe pass).
8. Tag each video (Topic, CTA type, "why it ranked"), write the report:
   ```
   # YT Search Research: Top Videos By Search Term

   **Generated:** YYYY-MM-DD | **Terms searched:** N | **Videos in report:** M

   > **Pattern:** <2-3 sentences>

   **Search terms:** `<term 1>` · `<term 2>` · `<term 3>` …

   ---

   ### 1. [<TITLE>](<URL>), <CHANNEL>

   `<views> views · <likes> likes` · <like%> like rate · posted <date> · ranked for: `<term>`

   **Topic:** <tag> · **CTA:** <type>

   **Why it ranked:** <one line>

   > <full description, blockquoted, don't truncate>

   ---
   [repeat for every video, view-sorted]
   ```
9. `rm -rf` the scratch dir, report the file path.

### Rules of thumb
- Same bash hygiene as yt-channels: never nest shell loops, `awk`/`xargs` instead, one atomic
  step per Bash call.
- `-P 20` parallelism is plenty; higher risks HTTP 429.
- A term returning fewer than 5 long-form videos after shorts-filtering is fine; niche terms
  just have less coverage.
- Live streams/premieres report `view_count: null` until they end; the `jq` filter drops them.

---

## Files in this skill
- `scripts/yt-channels/rank-and-select.py`: parses raw yt-dlp JSON, enforces the 7-day
  window, ranks, scores breakout, writes `selection.json` plus job dirs. Stdlib only.
- `scripts/yt-channels/fetch-thumb.sh`: downloads one pick's thumbnail for the Phase 2
  subagent to analyze.
- `scripts/yt-channels/build-report.py`: assembles the manifest and renders the final HTML
  report (Pillow downscales and base64-embeds every thumbnail).

No script has a hardcoded path. Each takes the run folder as an argument.
