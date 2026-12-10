# jah-competitor-research

Find this week's breakout competitor videos and reels, score each against its channel's own median, and explain
what the title and thumbnail did. Builds an HTML report for YouTube.

![Example session: a YouTube competitor scan](assets/demo.svg)

## What it produces

A sample of the YouTube report (made-up channels):

![Sample HTML report with ranked breakout videos](assets/report-sample.png)

- **yt-channels:** one HTML file with the week's top videos from each tracked channel, ranked by views, each with
  a breakout score, its thumbnail, the title type, and a "why it worked" line. A pattern summary sits on top.
- **ig-competitors:** a markdown report of each tracked Instagram account's top 3 reels, with full captions,
  likes, comments, a topic tag, a call-to-action type, and why it worked.
- **yt-search:** a markdown report of the top videos for any keyword, no tracked channel needed.

All reports land in `research/competitors/` in your project.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- A rival's video got far more views than usual and you want to know why.
- You want a weekly look at what is working for the channels you track.
- You want to see what ranks for a keyword before you make a video on it.

Skip it when you have no competitor list yet. Build one with [jah-competitor-finder](../jah-competitor-finder)
first, or name handles in the request.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-competitor-research/` | You research from more than one project. Keys come from one `~/.env`. |
| Project | `<your-project>/.claude/skills/jah-competitor-research/` | Only one content project uses it, or teammates should get it from git. |
| Plugin | `/plugin install jah-competitor-research@jahvis-skills` | You want updates and will not edit it. |

Recommendation: install it **globally**. It is a research tool, and each report is saved in whatever project you
run it from.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-competitor-research skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-competitor-research/skills/jah-competitor-research) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-competitor-research/skills/jah-competitor-research ~/.claude/skills/
```

Run it with `/jah-competitor-research`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-competitor-research@jahvis-skills
```

Run it with `/jah-competitor-research:jah-competitor-research`. Plugin files are replaced on update, so do not
edit them.

**Check it worked:** type `/skills` and look for `jah-competitor-research`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview).
- For YouTube modes: [yt-dlp](https://github.com/yt-dlp/yt-dlp) and [jq](https://jqlang.org) on your PATH, and
  [uv](https://docs.astral.sh/uv/) for the report builder. On a Mac: `brew install yt-dlp jq uv`.
- For Instagram mode: the [Claude in Chrome](https://claude.ai/chrome) extension, connected.
- A competitor list, one of these:
  - A Supabase `accounts` table (made by jah-competitor-finder), with `SUPABASE_PROJECT_URL` and
    `SUPABASE_SERVICE_ROLE_KEY` in `~/.env`. Add them by name with
    [jah-secrets-workflow](../jah-secrets-workflow).
  - A `competitors.md` file in your project, with handles under `## YouTube` and `## Instagram` headings.
  - Or just name the handles when you run it.

Check the database key works. This prints a status code, never the key:

```bash
set -a; source ~/.env; set +a
curl -s -o /dev/null -w "%{http_code}\n" -H "apikey: $SUPABASE_SERVICE_ROLE_KEY" "$SUPABASE_PROJECT_URL/accounts?select=handle&limit=1"
```

You should see `200`.

## How to use it

```
/jah-competitor-research yt-channels
```

1. It reads your tracked YouTube channels (first 5 by default) and pulls each one's newest uploads with yt-dlp.
2. A script keeps the last 7 days, ranks by views, and scores breakout against each channel's median.
3. One small subagent per pick reads the thumbnail and writes the packaging breakdown. Then it builds and opens
   the HTML report.

Other prompts that trigger it:

- `/jah-competitor-research ig-competitors`
- `What's working on YouTube for "emergency plumber tips"?` (yt-search mode)
- `Why did @plumbpro_tips's last video blow up?`

## Customize it

Edit `SKILL.md` in your copy:

- **How many channels and picks:** change the default 5 channels and `--per-handle 3`.
- **Time window:** `rank-and-select.py` takes `--days` (default 7).
- **Where reports go:** change `research/competitors/` in the Output locations section.
- **Your list file:** rename `competitors.md` in "Where the competitor list comes from".
- **Report tags:** edit the topic and call-to-action tag lists in the ig-competitors report format.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-competitor-research` does not appear | Check the folder is `~/.claude/skills/jah-competitor-research/SKILL.md`, then run `/reload-skills` or start a new session. |
| yt-dlp warns it is old, or returns nothing | Update it: `brew upgrade yt-dlp` or `pip install -U yt-dlp`. |
| `HTTP 429` from YouTube | Too many requests at once. Lower `-P 20` to `-P 8` in the metadata step. |
| Instagram mode stops with `hydration_failed` | The Chrome tab was hidden. Keep the tab visible on screen and run it again. |
| A card says "breakdown unavailable" | One subagent failed. Ask it to re-run that rank, then rebuild the report. |
| Status check gives `401` | Wrong key. Use the `service_role` key from Supabase, not the `anon` key. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library", chapter "Research".

## License

MIT. See [LICENSE](../../LICENSE).
