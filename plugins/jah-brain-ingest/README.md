# jah-brain-ingest

File any article, transcript, link or pasted text into your second-brain wiki as linked pages.

![Example session: filing an article into the wiki](assets/demo.svg)

**Part of a set of five.** The second-brain skills share one wiki and one settings block. Install all five in the same vault:

- [jah-brain-setup](../jah-brain-setup) builds the wiki and reports its status.
- [jah-brain-ask](../jah-brain-ask) answers questions from the wiki with links.
- [jah-brain-daily](../jah-brain-daily) sorts new drops each morning, you approve.
- [jah-brain-lint](../jah-brain-lint) checks the wiki and fixes safe problems.

## What it produces

- An untouched copy of the source in `raw/`.
- A summary page in `wiki/sources/` with the key claims and a link back to the raw file.
- New or updated pages in `wiki/entities/` (people, companies, tools) and `wiki/concepts/` (ideas, methods), all linked.
- An updated `wiki/index.md`, a refreshed `wiki/hot.md`, and a line in each log.
- A list of every page it created or changed, so you can check it once.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You read an article, finish a call, or save a clip you want to find again later.
- Your `raw/` folder has sources waiting (batch mode files them all).
- You want Claude to link a new source to what you already know.

Skip it for a quick fact you will not need again.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Project: your vault (recommended)** | `<your-vault>/.claude/skills/jah-brain-ingest/` | The skill only makes sense inside your notes folder. |
| Global | `~/.claude/skills/jah-brain-ingest/` | You keep more than one vault and want it in all of them. |
| Plugin | `/plugin install jah-brain-ingest@jahvis-skills` | You want updates and will not edit it. |

Recommendation: install it **in your vault project folder**, next to the other four brain skills. They read and write that folder's files, so they belong with it.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your vault folder and paste:

```
Install the jah-brain-ingest skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-brain-ingest/skills/jah-brain-ingest) into .claude/skills/ in this project
```

Or in a terminal, from your vault folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-brain-ingest/skills/jah-brain-ingest .claude/skills/
```

To get the whole set at once, run the `cp` line for each of the five folders.

Run it with `/jah-brain-ingest`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-brain-ingest@jahvis-skills
```

Run it with `/jah-brain-ingest:jah-brain-ingest`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-brain-ingest`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview).
- The wiki from jah-brain-setup. Run `/jah-brain-setup` once first.
- One article, transcript, link or blob of text to file.

No API keys.

## How to use it

```
/jah-brain-ingest https://example.com/my-article
```

1. It saves the page text as an untouched file in `raw/`.
2. It writes a summary page in `wiki/sources/` and pages for the people and ideas it finds.
3. It updates the index and hot cache, logs the run, and lists every page it touched.

Other prompts that trigger it:

- `/jah-brain-ingest raw/` (files every waiting source)
- `Add this call transcript to my second brain.` then paste the text

## Customize it

Edit `SKILL.md` in your copy, or the settings in your vault:

- **Folders:** change them in the `## Second brain settings` block of your vault `CLAUDE.md`.
- **Page shape:** edit `_templates/wiki-source.md`, `wiki-entity.md` and `wiki-concept.md` in your vault.
- **What counts as an entity:** add a line to `SKILL.md` in your copy, for example "make a page for every client and every tool".

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-brain-ingest` does not appear | Check the folder is `.claude/skills/jah-brain-ingest/SKILL.md` in the folder Claude Code is open in, then run `/reload-skills` or start a new session. |
| It says to run jah-brain-setup first | The settings block is missing from your vault `CLAUDE.md`. Run `/jah-brain-setup`. |
| A page was skipped in batch mode | Another run held its lock. Run the skill again and it fills the page in. |
| A URL saves an empty file | The site blocks plain fetches. Save the page with a web clipper into `raw/`, then ingest that file. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library", chapter "Memory & Knowledge".

## License

MIT. See [LICENSE](../../LICENSE).
