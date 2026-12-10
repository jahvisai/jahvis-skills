# jah-carousel-prescore

Score a carousel idea before you spend time or credits designing it. It studies what already works, ranks three
versions of your idea, and hands you the winner as a spec, a brief and ready captions.

![Example session: scoring three carousel specs and saving the winner](assets/demo.svg)

## What it produces

![Three scored candidates and the approved slide-by-slide spec](assets/prescore-result.png)

- Three candidate carousel specs, each scored out of 95, with a verdict (Viral Ready, Strong, Needs Improvement,
  Weak).
- An approved `spec.json`: every slide's text, visual idea, color and layout.
- A creative brief `notes.md` for whoever designs the slides.
- `captions.md` with three versions: Instagram, LinkedIn and an X thread, all using the same comment keyword.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Before you design any carousel, so you only build ideas that scored well.
- When you want to remix a carousel that did well for someone else, without copying it.
- When you need captions for three platforms and are tired of rewriting one caption three times.

Skip it when a near-identical idea already scored well. It does not design slides or post anything.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| Global | `~/.claude/skills/jah-carousel-prescore/` | You make carousels from many different folders. |
| **Project (recommended)** | `<your-content-folder>/.claude/skills/jah-carousel-prescore/` | Your brand rules and carousel output live in one content folder. Commit the folder so teammates get it. |

Recommendation: install it **in your content project**. It reads your `brand/` files and saves to that
project's `output/` folder.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your content folder and paste:

```
Install the jah-carousel-prescore skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-carousel-prescore/skills/jah-carousel-prescore) into .claude/skills/ in this project
```

Or in a terminal, from your content folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-carousel-prescore/skills/jah-carousel-prescore .claude/skills/
```

Run it with `/jah-carousel-prescore`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-carousel-prescore@jahvis-skills
```

Run it with `/jah-carousel-prescore:jah-carousel-prescore`. Plugin files are replaced on update, so do not edit
them.

**Check it worked:** type `/skills` and look for `jah-carousel-prescore`.

## Set up

You need [Claude Code](https://code.claude.com/docs/en/overview) and a project folder.

For the automatic competitor scan, connect one scraper (optional):

- [Apify](https://apify.com/) (its MCP server), or
- [Bright Data](https://brightdata.com/) (its MCP server).

Keep their API keys in `.env` by name only. See [jah-secrets-workflow](../jah-secrets-workflow). With no
scraper, add `--scrape-mode manual` and paste 5 to 12 carousel links or screenshots.

Optional brand files in your project:

| File | What to put in it |
|---|---|
| `brand/carousel-rules.md` | Your handle(s), palette hexes, banned words, slide size. |
| `brand/hook-frameworks.md` | Hooks that worked for you (Tier S, A, B) and openers you never use. |
| `brand/VOICE.md` | How you write captions. |
| `brand/AUDIENCE.md` | Who your carousels are for. |

## How to use it

```
/jah-carousel-prescore --topic "Skin care mistakes after a facial" --intent educate
```

1. It scans competitor carousels (or asks for links in manual mode).
2. It scores 3 specs and rewrites weak slides, up to 3 rounds.
3. It saves the spec, brief and captions to `output/<date>-<slug>/`.

Other prompts that trigger it:

- `Score this carousel idea: 5 ways to win back old customers.`
- `/jah-carousel-prescore --topic "Cold email with AI" --platforms linkedin --slide-count 12`
- `Remix this carousel for my audience: <link>`

## Customize it

Edit your copy of the skill:

- **Your pass mark:** change the default `--target-score` (75) in `SKILL.md`.
- **Your hook tiers and banned openers:** put them in `brand/hook-frameworks.md`. They override the defaults in
  `references/scoring-rubric.md`.
- **Your brand gate:** list handles, palette and banned words in `brand/carousel-rules.md`.
- **Your caption rules:** edit lengths and hashtag counts in `references/captions.md`.
- **Where files go:** change `output/<YYYY-MM-DD>-<slug>/` in the "Output" section of `SKILL.md`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-carousel-prescore` does not appear | Check the folder is `.claude/skills/jah-carousel-prescore/SKILL.md` in the project you opened, then run `/reload-skills` or start a new session. |
| Scan finds fewer than 5 carousels | Use `--scrape-mode manual` and paste links, or widen the topic. |
| Apify or Bright Data errors | Type `/mcp` to check the server is connected. A `401` means the key is wrong; replace it in `.env`. |
| Every candidate scores under 75 | Read `run/escalation.md`. Change the angle, paste better examples, or lower `--target-score`. |
| A brand rule blocks the best hook | The skill shows the conflict. Pick: keep the rule or keep the hook. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
