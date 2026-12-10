# jah-resource-hub

Keep one catalog of everything you own, so you never rebuild something you already have. Each item gets a
status and a funnel stage, and the catalog builds into a one-page HTML book.

![Example session: adding the invoice reminder bot to the catalog](assets/demo.svg)

## What it produces

- `catalog.json`: one entry per skill, product, guide, kit, lesson, SOP or plan, with a summary, location,
  status and funnel stage.
- `catalog.html`: a one-page book grouped by category, with counts at the top. It opens in any browser.
- An audit list of gaps: missing summaries, missing locations, live products with no price, stale drafts.

![The catalog book built from six sample items](assets/catalog-book.png)

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You just finished a build, guide or lesson and want to record it.
- You are about to build something and want to check you do not have it already.
- You want one page that shows what is live, what is a draft and what is still an idea.

Skip it if you only have a handful of files you can see in one folder.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-resource-hub/` | You finish things in many projects and want them in one catalog. |
| Project | `<your-project>/.claude/skills/jah-resource-hub/` | Everything you track lives in one business project. Commit the folder. |

Recommendation: install it **globally**. You add items the moment you finish them, from whatever project you
are in.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-resource-hub skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-resource-hub/skills/jah-resource-hub) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-resource-hub/skills/jah-resource-hub ~/.claude/skills/
```

Run it with `/jah-resource-hub`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-resource-hub@jahvis-skills
```

Run it with `/jah-resource-hub:jah-resource-hub`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-resource-hub`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- [Python](https://www.python.org/downloads/) 3.9 or newer. Nothing else to install.

The catalog folder is made the first time you add an item. By default it is `~/resource-hub/`.

## How to use it

```
/jah-resource-hub Add my invoice reminder bot to the catalog with a one-line summary and its funnel stage. Then rebuild the catalog book and show me the new entry.
```

1. It checks the catalog for a close match, so you do not get a duplicate.
2. It adds the item as a draft with its type, category, summary, location and stage.
3. It rebuilds `catalog.html` and tells you where to open it.

Other prompts that trigger it:

- `Do I already have anything for client onboarding?`
- `Set the invoice reminder bot to current and stage live, then rebuild the book.`
- `Audit my catalog and fix the gaps.`

## Customize it

- **Your catalog folder:** set `RESOURCE_HUB_DIR` in your shell profile (for example
  `export RESOURCE_HUB_DIR=~/business/catalog`), or change the default `~/resource-hub` in
  `scripts/catalog.py`.
- **Your types, statuses and stages:** edit the `TYPES`, `STATUSES` and `STAGES` lists at the top of
  `scripts/catalog.py`.
- **When a draft counts as stale:** change `STALE_DAYS` (default 90).
- **How the book looks:** edit the `CSS` block in `scripts/catalog.py` to use your colors.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-resource-hub` does not appear | Check the folder is `~/.claude/skills/jah-resource-hub/SKILL.md`, then run `/reload-skills` or start a new session. |
| `python3: command not found` | Install Python 3.9 or newer from python.org, then run it again. |
| "Already in the catalog" | An item with the same title exists. Ask it to update that item instead. |
| The book does not show a new item | The book was not rebuilt. Ask it to rebuild the catalog book. |
| "status must be one of" | Use one of the listed words, or add your own word to the list in `scripts/catalog.py`. |

Limit: the book is a local file. Sharing it online (a website, a team portal) is up to you.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
