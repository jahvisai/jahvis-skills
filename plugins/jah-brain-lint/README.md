# jah-brain-lint

Health-check your second-brain wiki: fix index and link problems, flag contradictions and stale claims.

![Example session: a lint run fixing the index and flagging a contradiction](assets/demo.svg)

**Part of a set of five.** The second-brain skills share one wiki and one settings block. Install all five in the same vault:

- [jah-brain-setup](../jah-brain-setup) builds the wiki and reports its status.
- [jah-brain-ingest](../jah-brain-ingest) files a source into the wiki.
- [jah-brain-ask](../jah-brain-ask) answers questions from the wiki with links.
- [jah-brain-daily](../jah-brain-daily) sorts new drops each morning, you approve.

## What it produces

- Index repairs made for you: missing pages added, dead entries removed.
- A list of orphan pages and of missing pages worth writing.
- A note in `inbox/agents/` for each judgment call (a contradiction or a stale fact) for you to decide.
- A refreshed index and hot cache, and a log line, even when nothing was wrong.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have filed about ten sources since the last check.
- Answers from jah-brain-ask seem to miss pages.
- You suspect two pages disagree.

Skip it on a brand new wiki with only one or two pages.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Project: your vault (recommended)** | `<your-vault>/.claude/skills/jah-brain-lint/` | The skill only makes sense inside your notes folder. |
| Global | `~/.claude/skills/jah-brain-lint/` | You keep more than one vault and want it in all of them. |
| Plugin | `/plugin install jah-brain-lint@jahvis-skills` | You want updates and will not edit it. |

Recommendation: install it **in your vault project folder**, next to the other four brain skills. They read and write that folder's files, so they belong with it.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your vault folder and paste:

```
Install the jah-brain-lint skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-brain-lint/skills/jah-brain-lint) into .claude/skills/ in this project
```

Or in a terminal, from your vault folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-brain-lint/skills/jah-brain-lint .claude/skills/
```

To get the whole set at once, run the `cp` line for each of the five folders.

Run it with `/jah-brain-lint`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-brain-lint@jahvis-skills
```

Run it with `/jah-brain-lint:jah-brain-lint`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-brain-lint`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview).
- A wiki with about ten sources (jah-brain-setup, then jah-brain-ingest).
- Open Claude Code inside your vault folder.

No API keys.

## How to use it

```
/jah-brain-lint
```

1. Mechanical pass: it compares the index to the real pages, counts missing links, and finds orphans.
2. Reading pass: it looks for contradictions, old dated claims and gaps.
3. It fixes the safe problems and writes a note to `inbox/agents/` for anything that needs your call.

Other prompts that trigger it:

- `check the wiki`
- `Audit my second brain.`

## Customize it

Edit `SKILL.md` in your copy, or the settings in your vault:

- **How often:** change "about every 10 ingests" in `SKILL.md`, or run it on a weekly schedule.
- **Stale age:** add a line to `SKILL.md` such as "flag any claim older than 6 months".
- **Where notes go:** change the agent drops folder in the settings block of your vault `CLAUDE.md`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-brain-lint` does not appear | Check the folder is `.claude/skills/jah-brain-lint/SKILL.md` in the folder Claude Code is open in, then run `/reload-skills` or start a new session. |
| It says to run jah-brain-setup first | The settings block is missing from your vault `CLAUDE.md`. Run `/jah-brain-setup`. |
| It wants to delete a link to a missing page | It should not. A link to a missing page means "write this later". Tell it to keep the link. |
| A page was skipped | Another run held its lock. Run it again. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library", chapter "Memory & Knowledge".

## License

MIT. See [LICENSE](../../LICENSE).
