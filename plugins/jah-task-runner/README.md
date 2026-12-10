# jah-task-runner

Finish every build task the same way: plan, build, check by looking, save to git, then a fixed report.

![Example session: adding a services page with a plan, a check and a commit](assets/demo.svg)

## What it produces

- A one-sentence goal and 3 to 6 acceptance criteria you can check, written before any change.
- The work itself, reusing tools and code you already have.
- Checks run for real, with the real output copied into the report.
- A git commit for the finished work.
- A fixed-format report: outcome, what changed, checks, commits, not done, contradictions, needs you.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Any build task bigger than a one-line fix.
- Claude keeps stopping halfway or saying "done" without proof.
- You run Claude headless (`claude -p`) and need a report you can read later.

Skip it for a single-file typo or a plain question.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-task-runner/` | You want the same finish line in every project. |
| Project | `<your-project>/.claude/skills/jah-task-runner/` | A team repo where every agent run must end the same way. Commit the folder. |

Recommendation: install it **globally**. A standard for finishing work belongs in every project.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-task-runner skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-task-runner/skills/jah-task-runner) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-task-runner/skills/jah-task-runner ~/.claude/skills/
```

Run it with `/jah-task-runner`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-task-runner@jahvis-skills
```

Run it with `/jah-task-runner:jah-task-runner`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-task-runner`.

## Set up

Nothing to set up. You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- A project in [git](https://git-scm.com/downloads).
- Best: a check command named in your `CLAUDE.md` (for example `npm run build`).

## How to use it

```
/jah-task-runner Add a services page to my cleaning company site.
```

1. It writes the goal and the acceptance criteria first.
2. It looks for code and tools you already have.
3. It builds, then runs the checks itself.
4. It commits and ends with the report.

Other prompts that trigger it:

- `Build this: a contact form that emails me.`
- `Run this plan: notes.md step 3.`

## Customize it

Edit your copy:

- **Your checks:** put your real commands in the Step 3 table of `SKILL.md`, for example `npm run lint && npm test`.
- **Push or not:** change Step 5 if you always push, or never do.
- **Your report:** add or remove sections in `references/report-template.md`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-task-runner` does not appear | Check the folder is `~/.claude/skills/jah-task-runner/SKILL.md`, then run `/reload-skills` or start a new session. |
| No commit was made | The folder is not a git repo. Run `git init` first, or ask it to. |
| The report has no check output | Name a check command in `CLAUDE.md`, then run the task again. |
| It stopped and said the premise is wrong | That is on purpose. Read why, fix the task, and run it again. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
