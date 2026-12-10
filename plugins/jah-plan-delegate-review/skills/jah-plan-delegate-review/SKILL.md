---
name: jah-plan-delegate-review
description: Plan an implementation task at full model strength, delegate the mechanical work to the jah-executor subagent, then review the result against the plan and run the project's check command. Use for any non-trivial coding task.
argument-hint: [task description]
disable-model-invocation: true
---

# jah-plan-delegate-review

## Step 0: Make sure the helper agent exists

This skill hands the building to a subagent named `jah-executor`. Check for it in `.claude/agents/` and
`~/.claude/agents/`. If it is missing, copy `references/jah-executor.md` (next to this SKILL.md) to
`~/.claude/agents/jah-executor.md`, tell the user, and note that a new agent loads in a new session (or after
`/agents` shows it).

## Step 1: Plan

Write a detailed implementation plan for: $ARGUMENTS

Do not write or edit any code yet. Name exact files, functions and steps, specific enough that someone who
does not know the reasoning could carry it out correctly. Follow the conventions and limits in the project's
`CLAUDE.md` (and `AGENTS.md` if it has one). Name the check command that proves it works.

The plan runs at full strength (the session's own model). The `jah-executor` subagent runs on Sonnet, set in
its own frontmatter, whatever model is planning.

## Step 2: Delegate

Hand the plan to the `jah-executor` subagent to carry out, step by step, exactly as written.

## Step 3: Review

When the helper finishes, review its work yourself against the plan. Read the diff. Fix anything it missed,
got wrong or did differently. Reviewing and fixing is your job, not the helper's.

## Step 4: Check

Run the project's check command (the one named in `CLAUDE.md`, for example `npm test` or `pytest -q`)
yourself and read the real output. If the project has none, say so plainly.

## Step 5: Report

- What was planned.
- What the helper did.
- What you fixed in review (or "nothing").
- The check command and its real result.
