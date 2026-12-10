# jah-competitor-finder

Find new Instagram competitors in your niche, skip the ones you already track, and add only the ones you approve
to your Supabase watchlist.

![Example session: finding and approving new competitors](assets/demo.svg)

## What it produces

- A numbered list of new Instagram handles in your niche, each with a reason, already checked against the
  accounts you track.
- A tag on each one: `direct` (same niche as you) or `cross_niche` (nearby audience).
- New rows in an `accounts` table in your own [Supabase](https://supabase.com) project, only for the handles you
  approve.
- The `accounts` table itself, created on first run with safe security settings (no public access).

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You track a few rivals but suspect others are growing fast.
- You are starting a competitor watchlist and want a list to approve, not a blank sheet.
- You want a database list that other tools (like jah-competitor-research) can read.

Skip it if your watchlist already covers everyone worth watching.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-competitor-finder/` | You run research from many folders. Keys come from one `~/.env`. |
| Project | `<your-project>/.claude/skills/jah-competitor-finder/` | Only one project does competitor work, or teammates should get it from git. |
| Plugin | `/plugin install jah-competitor-finder@jahvis-skills` | You want updates and will not edit it. |

Recommendation: install it **globally**. It is a research tool that reads keys from `~/.env`, not from one
project's files.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-competitor-finder skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-competitor-finder/skills/jah-competitor-finder) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-competitor-finder/skills/jah-competitor-finder ~/.claude/skills/
```

Run it with `/jah-competitor-finder`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-competitor-finder@jahvis-skills
```

Run it with `/jah-competitor-finder:jah-competitor-finder`. Plugin files are replaced on update, so do not edit
them.

**Check it worked:** type `/skills` and look for `jah-competitor-finder`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) and Python 3.9 or newer.
- A [Supabase](https://supabase.com) project (the free tier works).
- Two keys in `~/.env`, by name: `SUPABASE_PROJECT_URL` (your project URL ending in `/rest/v1`) and
  `SUPABASE_SERVICE_ROLE_KEY`. Find both in Supabase under **Project Settings**, then **API**.

Add keys without showing them on screen with the [jah-secrets-workflow](../jah-secrets-workflow) skill. Never
paste a key into chat.

Check the keys work. This prints a status code, never the key:

```bash
set -a; source ~/.env; set +a
curl -s -o /dev/null -w "%{http_code}\n" -H "apikey: $SUPABASE_SERVICE_ROLE_KEY" "$SUPABASE_PROJECT_URL/accounts?select=handle&limit=1"
```

`200` means it works. `404` means the `accounts` table is not there yet; the skill creates it in its first phase.

Optional keys for more results: `TAVILY_API_KEY` or `SERPAPI_KEY` (web search), `SCRAPECREATORS_API_KEY`
(Instagram suggested profiles).

## How to use it

```
/jah-competitor-finder
```

1. It checks your keys by name and creates or updates the `accounts` table.
2. It asks your niche, 1 to 3 handles you already watch, and a source (`web` needs no extra key).
3. It shows a dry run: new handles only, with reasons. Tell it which to add. Nothing is added before that.

Other prompts that trigger it:

- `Find new competitors in my niche.`
- `Set up the competitor finder.`

## Customize it

Edit the files in your copy:

- **Search queries:** edit the query list in `src/finder.py` (search for `influencers instagram`) to match how
  people in your niche describe themselves.
- **How many results:** pass `--max-candidates 30` in the Phase 3 command in `SKILL.md`.
- **Table columns:** add columns to `supabase/schema.sql` (for example `notes` on why you track someone).
- **Pause it:** set `COMPETITOR_FINDER_DISABLED=1` and the script exits without doing anything.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-competitor-finder` does not appear | Check the folder is `~/.claude/skills/jah-competitor-finder/SKILL.md`, then run `/reload-skills` or start a new session. |
| `Missing SUPABASE_PROJECT_URL` | Add the key name and value to `~/.env` as `NAME=value`, no spaces around `=`. |
| Status check gives `401` | Wrong key. Use the `service_role` key, not the `anon` key. |
| Web source prints queries instead of results | No search key is set. Claude runs the queries with its own web search instead. That is normal. |
| `No new candidates found` | Add more seed handles, or try the `ig` source. |
| You pasted a key in chat | Rotate it in Supabase now, then add the new one to `~/.env`. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library", chapter "Research".

## License

MIT. See [LICENSE](../../LICENSE).
