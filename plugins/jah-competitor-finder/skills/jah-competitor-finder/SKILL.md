---
name: jah-competitor-finder
description: Set up and run a competitor finder that discovers NEW Instagram competitors in the user's niche, drops the ones already in their Supabase accounts table, lets the user approve who gets added, then inserts them. Use when the user says "/jah-competitor-finder", "set up the competitor finder", "find competitors", or "find new creators in my niche".
---

# jah-competitor-finder: setup and run

You set up and run the finder in the user's OWN Supabase project, with THEIR own keys. Work in phases and stop for
a yes after each one.

`<skill-dir>` below means the folder this SKILL.md is in (for a global copy, `~/.claude/skills/jah-competitor-finder/`).
It holds `src/finder.py` and `supabase/schema.sql`. Use the real path in every command.

## Golden rules

- NEVER print, echo or log a key, project ref or project URL. Confirm with yes or no and counts only
  ("project selected: yes", "schema applied: yes", "rows: 12").
- The user supplies every key. Nothing is bundled.
- Stop after each phase for a yes before going on.
- A human approves every handle before it is inserted. No silent inserts.

## Phase 0: check the basics

- `python3 --version` is 3.9 or newer.
- `~/.env` exists and holds these key NAMES (check presence only, never print a value): `SUPABASE_PROJECT_URL`
  (the project URL ending in `/rest/v1`) and `SUPABASE_SERVICE_ROLE_KEY`. If one is missing, tell the user which
  NAME to add and point them to the jah-secrets-workflow skill. Never ask them to paste a key into chat.
- Optional keys for more results: `TAVILY_API_KEY` or `SERPAPI_KEY` (web search), `SCRAPECREATORS_API_KEY`
  (Instagram suggested profiles).

## Phase 1: apply the schema

The finder needs an `accounts` table with a `niche_relation` column.

- If the Supabase MCP is connected: call `list_projects`, show the projects by NAME only, ask which one, then call
  `apply_migration` with the contents of `<skill-dir>/supabase/schema.sql` (safe to re-run). Confirm:
  "schema applied: yes".
- If the MCP is not connected: tell the user to open the SQL Editor in their Supabase dashboard, paste the
  contents of `<skill-dir>/supabase/schema.sql`, and click Run. It is safe to run again.

The schema turns row level security on with no public policies, so only the service role key can read or write.

## Phase 2: pick a discovery source

Ask which source to use:

- `web` (default, no extra key): you run WebSearch on the niche, or the script uses `TAVILY_API_KEY` or
  `SERPAPI_KEY` if present. With no search key the script prints its search queries; run them with WebSearch,
  pull out the handles, drop any already tracked, show the list, and on approval insert through the Supabase MCP
  (the script's own `--approve` inserts only when a search key is set).
- `ig`: suggested and related profiles for each seed. Needs `SCRAPECREATORS_API_KEY`. Finds AND inserts with
  `--approve`.
- `coc` (competitor of competitor): pulls @mentions from captions already stored in a `competitor_content`
  table. Only works if the user already scrapes posts into that table.

Confirm the source and the seeds: 1 to 3 handles the user already watches.

## Phase 3: dry run (find, never write)

```bash
python3 <skill-dir>/src/finder.py --niche "<niche>" --seeds "<a,b>" --dry-run
```

Show the numbered table: handle, niche_relation (`direct` = same niche, `cross_niche` = nearby audience), and
why. Everything shown is already checked against the accounts table.

## Phase 4: approve and insert

Ask which handles to add (by number or name), then run:

```bash
python3 <skill-dir>/src/finder.py --niche "<niche>" --seeds "<a,b>" --approve <h1,h2,...>
```

Use `--approve all` only if the user clearly says to add them all. Report the count added, never a key.

## Done

The accounts table now holds the approved competitors, each tagged `direct` or `cross_niche`. Any scraper or
the jah-competitor-research skill can read it to know who to watch. Remind the user never to commit `.env`.

To pause the finder without uninstalling it, set `COMPETITOR_FINDER_DISABLED=1` in the environment.
