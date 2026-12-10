# jah-brain-setup

Build a linked notes wiki inside your Obsidian vault, then check its health any time with one command.

![Example session: first run builds the wiki folders and settings](assets/demo.svg)

**Part of a set of five.** The second-brain skills share one wiki and one settings block. Install all five in the same vault:

- [jah-brain-ingest](../jah-brain-ingest) files a source into the wiki.
- [jah-brain-ask](../jah-brain-ask) answers questions from the wiki with links.
- [jah-brain-daily](../jah-brain-daily) sorts new drops each morning, you approve.
- [jah-brain-lint](../jah-brain-lint) checks the wiki and fixes safe problems.

## What it produces

- A `wiki/` folder with `entities/`, `concepts/`, `sources/` and `synthesis/` inside it.
- `wiki/index.md` (the list of every page), `wiki/log.md` (a dated log) and `wiki/hot.md` (recent context).
- A `raw/` queue for untouched sources, an `inbox/` for notes to review, and a `daily/` folder.
- Page templates in `_templates/` and a settings block in your vault `CLAUDE.md` that the other four skills read.
- On later runs: a status report with page counts, sources waiting, and the date of the last health check.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You keep notes in Obsidian (or any markdown folder) and want Claude to keep them linked.
- You are starting the second-brain set and need the folders the other four skills expect.
- You want a quick status of how full and healthy the wiki is.

Skip it if you only want Claude to remember a few facts about you. Claude's built-in memory fits that better.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Project: your vault (recommended)** | `<your-vault>/.claude/skills/jah-brain-setup/` | The skill only makes sense inside your notes folder. |
| Global | `~/.claude/skills/jah-brain-setup/` | You keep more than one vault and want it in all of them. |
| Plugin | `/plugin install jah-brain-setup@jahvis-skills` | You want updates and will not edit it. |

Recommendation: install it **in your vault project folder**, next to the other four brain skills. They read and write that folder's files, so they belong with it.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your vault folder and paste:

```
Install the jah-brain-setup skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-brain-setup/skills/jah-brain-setup) into .claude/skills/ in this project
```

Or in a terminal, from your vault folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-brain-setup/skills/jah-brain-setup .claude/skills/
```

To get the whole set at once, run the `cp` line for each of the five folders.

Run it with `/jah-brain-setup`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-brain-setup@jahvis-skills
```

Run it with `/jah-brain-setup:jah-brain-setup`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-brain-setup`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- A notes folder. [Obsidian](https://obsidian.md) is free and shows the links as a graph, but any folder of `.md` files works.
- Open Claude Code inside that folder before you run the skill.

No API keys.

## How to use it

```
/jah-brain-setup
```

1. It checks the folder is your vault and that no wiki exists yet.
2. It creates the wiki folders, index, log, hot cache, templates and the settings block, and lists every path.
3. Run it again later and it gives a status report instead. It never overwrites what is there.

Other prompts that trigger it:

- `brain status`
- `How is my wiki doing?`

## Customize it

Edit `SKILL.md` in your copy, or the settings in your vault:

- **Folder names:** edit the table in the `## Second brain settings` block of your vault `CLAUDE.md` (for example change `daily/` to `10-Daily/`). All five skills read it.
- **Feeders:** add folders you want the morning triage to check (meeting notes, research logs) to the Feeders row.
- **Templates:** edit the files in `_templates/` to add your own frontmatter fields.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-brain-setup` does not appear | Check the folder is `.claude/skills/jah-brain-setup/SKILL.md` in the folder Claude Code is open in, then run `/reload-skills` or start a new session. |
| It says the folder does not look like a vault | Open Claude Code in your vault folder, or tell it the full path when it asks. |
| It reports "kept" for every file | The wiki already exists. That is the status run working as designed. |
| New folders do not show in Obsidian | Obsidian hides empty folders in some views. They appear once a page lands in them. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library", chapter "Memory & Knowledge".

## License

MIT. See [LICENSE](../../LICENSE).
