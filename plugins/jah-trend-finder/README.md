# jah-trend-finder

Search GitHub Trending, the news and X live, score every result against 8 viral content types, and get a ranked
Top 10 of topics to post today. No paid keys.

![Example session: a morning scan for a fitness niche](assets/demo.svg)

## What it produces

- A ranked list of up to 10 fresh topics in your niche. Each one has a score out of 10, a content type (for
  example "Free Tool" or "Company Dropped X"), the real source link, and a suggested angle.
- A verdict on each: MAKE (7 or more), MAYBE (5 to 6), or SKIP.
- A research log in `research-logs/YYYY-MM-DD.md` with the list, the near misses, and which sources worked.
  Tomorrow's run reads it so you never get the same topic twice in a row.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Every morning, to answer "what should I post today?"
- You want topics with a reason attached, not a raw feed.
- You want it free: it uses only the web search and fetch tools built into Claude Code.

Skip it when you need deep research on one topic. Use a research agent such as jah-researcher for that.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Project: your content folder (recommended)** | `<your-content-folder>/.claude/skills/jah-trend-finder/` | You run it from the same folder each day, so its logs and repeat checks stay together. |
| Global | `~/.claude/skills/jah-trend-finder/` | You want it in every project. Run it from one folder anyway, or the repeat check breaks. |
| Plugin | `/plugin install jah-trend-finder@jahvis-skills` | You want updates and will not edit it. |

Recommendation: install it **in your content project folder**. It saves `research-logs/` where you run it, and
it needs yesterday's log to skip repeats.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your content folder and paste:

```
Install the jah-trend-finder skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-trend-finder/skills/jah-trend-finder) into .claude/skills/ in this project
```

Or in a terminal, from your content folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-trend-finder/skills/jah-trend-finder .claude/skills/
```

Run it with `/jah-trend-finder`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-trend-finder@jahvis-skills
```

Run it with `/jah-trend-finder:jah-trend-finder`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-trend-finder`.

## Set up

Nothing to connect. You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- A folder for your content work.
- Optional: the `last30days` skill, which adds Reddit as a fourth source. Without it, Reddit is skipped quietly.

## How to use it

```
/jah-trend-finder
```

1. It reads the last 2 days of `research-logs/` so it can skip repeats.
2. It asks your niche once (or reads it from your project `CLAUDE.md`), then searches GitHub Trending, the news
   and X.
3. It reads every result, scores it, and shows the Top list. Then it saves the log.

Other prompts that trigger it:

- `What should I film today?`
- `Find today's trends in fitness coaching.`

## Customize it

Edit the files in your copy:

- **Your niche:** add a line like `My content niche: fitness for busy parents` to your project `CLAUDE.md`, so
  it never asks.
- **The content types and scoring:** edit `reference/viral-content-patterns.md` (the 8 types, the weights, and
  the 7 and 5 cut-offs).
- **Sources:** add or remove searches in Step 2 of `SKILL.md`, for example a news site in your trade.
- **Where logs go:** change `research-logs/` in Steps 0 and 5 of `SKILL.md`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-trend-finder` does not appear | Check the folder is `.claude/skills/jah-trend-finder/SKILL.md` in the folder Claude Code is open in, then run `/reload-skills` or start a new session. |
| Fewer than 10 topics | That is on purpose. Ten is a ceiling, not a quota. A thin day gives a short list. |
| Same topics as yesterday | You ran it from a different folder, so it could not see yesterday's log. Run it from one folder. |
| No Reddit results | Reddit only works through the `last30days` skill. Claude Code cannot fetch Reddit directly. |
| A source came back empty | It notes the failure in the log and keeps going with the others. Run it again later. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library", chapter "Research".

## License

MIT. See [LICENSE](../../LICENSE).
