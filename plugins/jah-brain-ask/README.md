# jah-brain-ask

Ask questions of your own second-brain wiki and get answers with a link to the page behind every claim.

![Example session: answering a pricing question from the wiki](assets/demo.svg)

**Part of a set of five.** The second-brain skills share one wiki and one settings block. Install all five in the same vault:

- [jah-brain-setup](../jah-brain-setup) builds the wiki and reports its status.
- [jah-brain-ingest](../jah-brain-ingest) files a source into the wiki.
- [jah-brain-daily](../jah-brain-daily) sorts new drops each morning, you approve.
- [jah-brain-lint](../jah-brain-lint) checks the wiki and fixes safe problems.

## What it produces

- An answer built only from your wiki, with a `[[page-name]]` link after every claim.
- A plain "your notes do not cover this" when the wiki has no answer, instead of a guess.
- On your yes: a new `wiki/synthesis/` page holding the answer, added to the index.
- A line in `wiki/log.md` for every question asked.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You need something you already wrote down, such as a decision, a client detail, or a note from a call.
- You want to check a claim by clicking through to its page.
- You want to save a good answer so the next question is faster.

Skip it for facts from the open web. Use a research tool for that.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Project: your vault (recommended)** | `<your-vault>/.claude/skills/jah-brain-ask/` | The skill only makes sense inside your notes folder. |
| Global | `~/.claude/skills/jah-brain-ask/` | You keep more than one vault and want it in all of them. |
| Plugin | `/plugin install jah-brain-ask@jahvis-skills` | You want updates and will not edit it. |

Recommendation: install it **in your vault project folder**, next to the other four brain skills. They read and write that folder's files, so they belong with it.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your vault folder and paste:

```
Install the jah-brain-ask skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-brain-ask/skills/jah-brain-ask) into .claude/skills/ in this project
```

Or in a terminal, from your vault folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-brain-ask/skills/jah-brain-ask .claude/skills/
```

To get the whole set at once, run the `cp` line for each of the five folders.

Run it with `/jah-brain-ask`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-brain-ask@jahvis-skills
```

Run it with `/jah-brain-ask:jah-brain-ask`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-brain-ask`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview).
- A wiki with some pages (run jah-brain-setup, then jah-brain-ingest a few sources).
- Open Claude Code inside your vault folder.

No API keys.

## How to use it

```
/jah-brain-ask What did I decide about pricing for my coaching clients?
```

1. It reads `wiki/hot.md`, then `wiki/index.md`, then only the pages it needs.
2. It answers with a `[[page-name]]` link after each claim.
3. If the answer is new and worth keeping, it asks before saving it as a synthesis page.

Other prompts that trigger it:

- `What do I know about Acme Supply?`
- `Check my second brain: which tools have I compared for email?`

## Customize it

Edit `SKILL.md` in your copy, or the settings in your vault:

- **Folders:** change them in the `## Second brain settings` block of your vault `CLAUDE.md`.
- **Auto-save:** change step 4 in `SKILL.md` if you want every answer saved without asking.
- **Outside knowledge:** by default it uses only your notes. Edit the Rules section to allow labeled outside facts.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-brain-ask` does not appear | Check the folder is `.claude/skills/jah-brain-ask/SKILL.md` in the folder Claude Code is open in, then run `/reload-skills` or start a new session. |
| It says to run jah-brain-setup first | The settings block is missing from your vault `CLAUDE.md`. Run `/jah-brain-setup`. |
| Answers miss pages you know exist | The index is out of date. Run `/jah-brain-lint` to repair it. |
| Links do not open in Obsidian | Turn on wikilinks in Obsidian: Settings, Files and links, Use [[Wikilinks]]. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library", chapter "Memory & Knowledge".

## License

MIT. See [LICENSE](../../LICENSE).
