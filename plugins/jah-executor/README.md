# jah-executor

A subagent that carries out your written plan exactly, checks each step and reports real output, instead of redesigning the plan.

![Example session: a three-step plan run and checked](assets/demo.svg)

## What it produces

- The changes your plan asks for, and nothing else.
- A short report: each step marked PASS or FAIL, the files it changed, and the real output of every check.
- A clear STOP, with nothing changed, when the plan does not match your files.
- A one-line note about anything it noticed outside the plan, left untouched.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You (or Claude in plan mode) already wrote the plan, and you want it done as written.
- A helper keeps "improving" your plan and you want it to stop.
- You want proof of each step, not "should work".

Skip it when there is no plan yet, or the job is one line. Do those in your own session.

This is a **subagent**, not a skill. Claude hands it a job and it works in its own context, then returns the report. Learn more in the [subagents docs](https://code.claude.com/docs/en/sub-agents).

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/agents/jah-executor.md` | You want it in every project. |
| Project | `<your-project>/.claude/agents/jah-executor.md` | Only one project uses it, or teammates should get it. Commit the file. |

Recommendation: install it **globally**. Carrying out a plan is the same job in every project, and the agent reads each project's own CLAUDE.md for its rules.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-executor subagent from https://github.com/jahvisai/jahvis-skills (file plugins/jah-executor/agents/jah-executor.md) into ~/.claude/agents/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/agents
cp /tmp/jahvis-skills/plugins/jah-executor/agents/jah-executor.md ~/.claude/agents/
```

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-executor@jahvis-skills
```

Plugin files are replaced on update, so do not edit them.

**Check it worked:** start a new session, type `/agents` and look for `jah-executor`.

## Set up

Nothing to set up. You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- A project folder you can safely change, ideally a git repo so you can undo.
- Optional: a `CLAUDE.md` that names your "done" check (for example `npm test`). The agent runs it at the end.

## How to use it

```
Use the jah-executor subagent. The plan: 1. In prices.md, change "Cut and style" from $60 to $65.
2. Add a line "Updated this month" at the bottom. 3. Run cat prices.md and show me the output.
```

1. Claude hands the plan to jah-executor.
2. It reads your CLAUDE.md, then does each step in order and runs each step's check.
3. It returns the PASS or FAIL report with the real output.

Other prompts that trigger it:

- `Plan approved. Have jah-executor implement it.`
- `Use jah-executor to carry out the steps in PLAN.md.`

## Customize it

Edit `jah-executor.md` in your copy:

- **Model:** `model: sonnet` by default. Use `opus` for hard code, `haiku` for simple edits, or `inherit` to match your session.
- **Tools:** remove `Bash` if it should never run commands, or `Write` and `Edit` for a read-only dry run.
- **Rules:** add your own lines under "Never do" (for example "never touch the migrations folder").

## Troubleshooting

| Problem | Fix |
|---|---|
| `/agents` does not list it | Check the file is `~/.claude/agents/jah-executor.md`, then start a new session. |
| Claude does the work itself instead | Say "Use the jah-executor subagent" at the start of your message. |
| It stops at step 1 | The plan does not match your files. Read its STOP line, fix the plan, and run it again. |
| It says "no verification command found" | Add your check to CLAUDE.md, for example "Done means `npm test` passes." |

## Learn it step by step

This subagent has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
