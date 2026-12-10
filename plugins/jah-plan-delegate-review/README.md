# jah-plan-delegate-review

Plan a coding task first, let a cheaper helper agent build it, then review the result against the plan.

![Example session: plan, delegate, review and test](assets/demo.svg)

## What it produces

- A written plan that names exact files, functions and steps, before any code changes.
- The building done by a helper agent (`jah-executor`, on the Sonnet model).
- A review of the helper's diff against the plan, with fixes for anything it missed.
- A short report: planned, done by the helper, fixed in review, and the real check result.
- The `jah-executor` helper agent itself, created on first run if you do not have it.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- A task touches more than one file and you want a plan before code.
- You want the careful thinking from your main model and the typing from a cheaper one.
- You want every change checked against what was agreed.

Skip it for a one-line change. The planning costs more than the edit.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-plan-delegate-review/` | You build in many projects and want the same plan, build, review loop in each. |
| Project | `<your-project>/.claude/skills/jah-plan-delegate-review/` | A team repo where everyone should work this way. Commit the folder and `.claude/agents/jah-executor.md`. |

Recommendation: install it **globally**. It works in any project that has a check command.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-plan-delegate-review skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-plan-delegate-review/skills/jah-plan-delegate-review) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills ~/.claude/agents
cp -R /tmp/jahvis-skills/plugins/jah-plan-delegate-review/skills/jah-plan-delegate-review ~/.claude/skills/
cp /tmp/jahvis-skills/plugins/jah-plan-delegate-review/skills/jah-plan-delegate-review/references/jah-executor.md ~/.claude/agents/
```

Run it with `/jah-plan-delegate-review`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-plan-delegate-review@jahvis-skills
```

Run it with `/jah-plan-delegate-review:jah-plan-delegate-review`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-plan-delegate-review`.

## Set up

1. Make sure your project's `CLAUDE.md` names a check command, for example `npm test` or `pytest -q`.
2. The helper agent: the first run copies `jah-executor` into `~/.claude/agents/` if it is missing. Type
   `/agents` to see it.

You need [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal) and a project with code.

## How to use it

```
/jah-plan-delegate-review Add a reschedule link to the booking confirmation email.
```

1. It writes the plan and no code.
2. It hands the plan to `jah-executor`.
3. It reads the diff, compares it with the plan and fixes gaps.
4. It runs your check command and reports.

This skill only runs when you type it (it is not picked automatically), because a plan costs time.

## Customize it

Edit your copies:

- **Helper model:** change `model: sonnet` in `~/.claude/agents/jah-executor.md` (for example to `haiku` for
  simple work).
- **Helper tools:** remove `Bash` from the agent's `tools:` line if it should not run commands.
- **Plan rules:** add your house rules to Step 1 of `SKILL.md`, for example "every plan lists the tests to add".

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-plan-delegate-review` does not appear | Check the folder is `~/.claude/skills/jah-plan-delegate-review/SKILL.md`, then run `/reload-skills` or start a new session. |
| "No subagent named jah-executor" | Copy `references/jah-executor.md` to `~/.claude/agents/`, then start a new session. |
| Report says "no verification command found" | Add a line to `CLAUDE.md` such as `Check command: npm test`. |
| The helper changed things outside the plan | Say so. The review step should undo it; read the diff yourself too. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
