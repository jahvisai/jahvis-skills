# jah-brain-daily

Morning triage for your second brain: today's note, what landed overnight, and a filing plan you approve.

![Example session: morning triage proposing a batch to file](assets/demo.svg)

**Part of a set of five.** The second-brain skills share one wiki and one settings block. Install all five in the same vault:

- [jah-brain-setup](../jah-brain-setup) builds the wiki and reports its status.
- [jah-brain-ingest](../jah-brain-ingest) files a source into the wiki.
- [jah-brain-ask](../jah-brain-ask) answers questions from the wiki with links.
- [jah-brain-lint](../jah-brain-lint) checks the wiki and fixes safe problems.

## What it produces

- Today's daily note in `daily/`, made from your template if it was missing.
- A morning brief appended under `## Agent activity` in that note.
- A proposed ingest batch (raw clips and feeder files) and a filing plan for agent drops.
- After your yes: the approved items filed by jah-brain-ingest, and a log line.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You save clips, transcripts and notes all week and want one short list each morning.
- You want new sources filed, but only after you look at them.
- You keep a daily note and want a brief added to it.

Skip it when you have just one source in hand. Run jah-brain-ingest on it directly.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Project: your vault (recommended)** | `<your-vault>/.claude/skills/jah-brain-daily/` | The skill only makes sense inside your notes folder. |
| Global | `~/.claude/skills/jah-brain-daily/` | You keep more than one vault and want it in all of them. |
| Plugin | `/plugin install jah-brain-daily@jahvis-skills` | You want updates and will not edit it. |

Recommendation: install it **in your vault project folder**, next to the other four brain skills. They read and write that folder's files, so they belong with it.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your vault folder and paste:

```
Install the jah-brain-daily skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-brain-daily/skills/jah-brain-daily) into .claude/skills/ in this project
```

Or in a terminal, from your vault folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-brain-daily/skills/jah-brain-daily .claude/skills/
```

To get the whole set at once, run the `cp` line for each of the five folders.

Run it with `/jah-brain-daily`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-brain-daily@jahvis-skills
```

Run it with `/jah-brain-daily:jah-brain-daily`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-brain-daily`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview).
- The wiki from jah-brain-setup, and jah-brain-ingest installed (it does the filing).
- Open Claude Code inside your vault folder.

No API keys.

## How to use it

```
/jah-brain-daily
```

1. It makes today's note if it is missing.
2. It lists new agent drops, waiting `raw/` files and new feeder files, then writes the brief into today's note.
3. It asks which items to file. Only the ones you approve go to jah-brain-ingest.

Other prompts that trigger it:

- `morning triage`
- `What's new in my brain?`

## Customize it

Edit `SKILL.md` in your copy, or the settings in your vault:

- **Daily folder and template:** change `daily/` in the settings block, and edit `_templates/daily.md`.
- **Feeders:** add folders (meeting notes, research logs, a web clipper folder) to the Feeders row of the settings block.
- **Brief shape:** edit Step 4 in `SKILL.md` to change what the brief lists.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-brain-daily` does not appear | Check the folder is `.claude/skills/jah-brain-daily/SKILL.md` in the folder Claude Code is open in, then run `/reload-skills` or start a new session. |
| It says to run jah-brain-setup first | The settings block is missing from your vault `CLAUDE.md`. Run `/jah-brain-setup`. |
| It stops after the brief | jah-brain-ingest is not installed. Install it from this repo, then approve again. |
| It lists the same items every day | They were never approved, so they are still waiting. Approve them, or move them out of `raw/`. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library", chapter "Memory & Knowledge".

## License

MIT. See [LICENSE](../../LICENSE).
