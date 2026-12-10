---
name: jah-task-runner
description: A standard for finishing a build task end to end: plan with observable acceptance criteria, reuse existing tools, handle keys by name, test to the right level, verify by running it, commit, and end with a fixed-format report. Use for any non-trivial build task, including headless runs. Trigger phrases: "execute this task", "build this", "run this plan", "complete the task". Skip for a single-file typo fix or a pure question.
---

# jah-task-runner

Every task follows the same path, so work is planned, reuses what exists, is checked by looking, lands in git,
and ends with a report the user can act on.

## Step 0: Plan first

Before touching anything, write a one-sentence goal and 3 to 6 acceptance criteria. Each one must be
OBSERVABLE: a command and its expected output, a file or row that must exist, a page that must show a thing.
Bigger work gets a plan file in the project (for example `notes.md`).

Push back: if the task's premise is wrong (the file does not exist, the bug is somewhere else, the approach
breaks a project rule), STOP and say so instead of building against a wrong premise.

## Step 1: Look for what already exists

- Check the user's installed skills (`~/.claude/skills/`, `.claude/skills/`), MCP servers (`claude mcp list`)
  and the project's `tools/` or `scripts/` folder for something that already does the job.
- Check the service's own CLI or API before assuming something cannot be done.
- If a credible outside option exists, compare it with what the user has in one paragraph and say which wins.
- Never build a second thing that does what an existing skill or script already does. Improve the existing one.

## Step 2: Keys

Handle every key by NAME only. Keys live in `.env` (gitignored). Never print a value. Never say a key is
missing without checking `.env` for the name first. If the jah-secrets-workflow skill is installed, use it.

## Step 3: Build and test to the right level

| Level | What it is | Check |
|---|---|---|
| 1 | A live app or product | The project's full check (type check, tests, build) passes, plus a test for every bug fixed |
| 2 | A script or automation | Run it on real input, read the output, try empty input and a missing key by hand |
| 3 | Content, docs or config | Mechanical check: `python3 -m json.tool`, `bash -n`, preview the markdown |

Name the level in the report.

## Step 4: Verify by looking

Re-run the checks yourself and copy the real numbers into the report. Never accept a helper agent's claim of
success, or your own earlier one, without re-running it. If a check disagrees with an earlier claim, find out
why FIRST.

## Step 5: Save it in git

Commit each finished unit with a real message (`<type>: <what changed>`). Push if the project has a remote and
the user's rules say to push, or the user asks. If the project uses branches and pull requests, work on a
branch and open a pull request instead of pushing to `main`. Name every repo you touched and show it is clean
(`git status`).

## Step 6: Report in this fixed format

Use `references/report-template.md` next to this file. In short: OUTCOME, WHAT CHANGED (paths, one line of
why each), LEVEL AND CHECKS (exact commands with real output), COMMITS, NOT DONE, CONTRADICTIONS (anything
that disagreed with the task), NEEDS YOU (only things that spend money, reach a customer, change production,
or need a login only the user has, each with the exact step).

## Rules

- Never print a key value or private detail. Names only.
- Never delete something you did not create without asking. Prefer moving it to the Trash.
- In a headless run (`claude -p`) you cannot answer a permission prompt. If a tool call is denied, report it
  and stop instead of looping. Your final message IS the report.
