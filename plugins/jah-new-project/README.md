# jah-new-project

Start every new project from one template, so each one has the same rules, notes and folders.

![Example session: scaffolding a client-portal project](assets/demo.svg)

## What it produces

- A new project folder with `AGENTS.md` (the facts), a thin `CLAUDE.md` that points at it, `lessons.md`,
  `.gitignore`, `.claude/rules`, `.claude/skills`, `.claude/agents` and `tools/`.
- Your answers filled in: what the project is, what it is not, its one goal, and what it must never do.
- For apps and pipelines, a data shape block: input, output and the keys each service needs (by name).
- A self-check report and, if you say yes, a git repo with its first commit.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You start a new client project, app, automation or content system.
- Your past projects are each set up differently and you want one standard.
- You want both Claude Code and other agents (they read `AGENTS.md`) to share one facts file.

Skip it for a folder that already exists and only needs a starter file. Run `/init` there instead.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-new-project/` | You start projects in many places. It has to work before a project exists. |
| Project | `<your-project>/.claude/skills/jah-new-project/` | Rarely useful: the skill makes new projects, so it should not live inside one. |

Recommendation: install it **globally**. A new project has no `.claude` folder yet, so a project-level copy cannot help.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-new-project skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-new-project/skills/jah-new-project) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-new-project/skills/jah-new-project ~/.claude/skills/
```

Run it with `/jah-new-project`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-new-project@jahvis-skills
```

Run it with `/jah-new-project:jah-new-project`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-new-project`.

## Set up

Nothing to set up. You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- [Git](https://git-scm.com/downloads) installed.
- A folder where your projects live.

## How to use it

```
/jah-new-project client portal for booking calls
```

1. It asks a few short questions: folder name, what it is and is not, the one goal, and what it must never do.
2. For an app or pipeline it also asks about services, keys (names only), data and output.
3. It copies the template, fills in your answers and runs its self-check.
4. It asks before running `git init`.

Other prompts that trigger it:

- `Set up a project folder for my newsletter system.`
- `Start a new repo for a quick experiment.`

## Customize it

The template ships inside the skill. Edit your copy:

- **Your template:** change `template/AGENTS.md`, `template/CLAUDE.md`, `template/lessons.md` or
  `template/gitignore`. Every new project picks up the change.
- **Your profiles:** add or rename a `<!-- PROFILE:x -->` block in `template/AGENTS.md`, then add it to the
  list in Step 1 of `SKILL.md`.
- **Your questions:** add a question to Step 1, for example which client the project is for.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-new-project` does not appear | Check the folder is `~/.claude/skills/jah-new-project/SKILL.md`, then run `/reload-skills` or start a new session. |
| It says it cannot find the template | The `template/` folder must sit next to `SKILL.md`. Copy the whole skill folder, not just the file. |
| It stops because the folder is not empty | Pick a new name, or tell it to add only the missing files to that project. |
| A self-check line fails | Let it fix and re-run. It should not say done while a check fails. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
