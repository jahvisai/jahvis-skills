---
name: jah-goal
description: Turn a raw or vague ask into a written, checkable goal contract (.planning/GOAL-<slug>.md) before doing the work, then execute against it and record the result. Use for ambiguous or multi-session asks, when the user says "/jah-goal", "write a goal for this", "make this checkable", or "plan this properly before you start". Skips itself for small asks.
argument-hint: [the raw ask, or blank to use the previous message]
disable-model-invocation: true
---

# jah-goal

Turn the request into a written, checkable GOAL CONTRACT before doing the work. The contract is a file on disk,
not a paragraph in chat, so it survives `/clear` and can be checked at the end.

Raw ask: $ARGUMENTS (if blank, use the user's previous message)

## Step 0: Is a contract worth it?

This is for vague or multi-session asks. If the ask takes under about three steps, or is a one-file fix, do NOT
write a contract: say "small ask, no contract" in one line and do the work. Size decides, not habit.

## Step 1: Check it was not already decided

Before writing, look for the same goal. A match changes the work: reuse it, extend it, or say why this ask is
different.

- `.planning/` in the project (earlier contracts and their `## Result`).
- The project's `HANDOFF.md`, `lessons.md`, `notes.md`, and the Decisions section of `AGENTS.md` or
  `CLAUDE.md`, if they exist.

Say in one line what you found, with the file path, or "no earlier decision found".

If the ask says "etc" or "including but not limited to", treat the user's list as a start. The Done rows cover
the full, improved list, not only their items.

## Step 2: Write the contract

Create `.planning/GOAL-<slug>.md` in the project (`<slug>` is a short lowercase-with-hyphens name; create the
folder if needed). It has five fields. A field you cannot fill is a question for the user, not a field to skip.

1. **Goal.** One sentence: what is true when it is done, from the user's point of view. If it has "and also",
   it is two goals: split it or pick one.
2. **Done rows.** A table: unit, deliverable, and the CHECK that proves it. Every check must be able to fail.
   "Looks good" is not a check. Add one last row for the whole thing.
3. **Non-goals.** What this will not do. Not optional: it is what keeps the scope fixed.
4. **Decisions for the user.** Only money, scope, anything a customer sees, and anything that cannot be undone.
   Decide everything else yourself and report it.
5. **Open questions.** Anything that would change the work, each with the DEFAULT you will use if no one
   answers.

Then add a short plan table, one row per Done row: step, model, where it runs, why.

- **Model:** the cheapest model that can do the step well (for example a smaller model for bulk reading).
- **Where it runs:** here in this session for a short step; a subagent for a bounded read or build; a separate
  session for a unit big enough to commit on its own. Units that edit the same files run one after another,
  never at the same time.
- **Extra review:** name it only for a big or risky change (over about 400 lines, payments, keys, production
  deploys, or a claimed security feature). Otherwise write "project checks only".

Check the contract before starting: every Done row has a check that can fail, there is at least one non-goal,
and someone with zero context could do the work from this file alone.

## Step 3: Show it

Show the user the contract (open the file or print it). Put the decisions that are theirs in one question,
with your default named. If nothing is theirs, do not wait: start.

## Step 4: Run it

1. **Gather.** Read only what the work needs. Send bounded reads to subagents that return short answers, not
   file dumps.
2. **Build.** Work the plan table in order. Split work across sessions only when units touch different files
   and can each be committed on their own.
3. **Verify.** Walk the Done rows and run each check yourself: PASS, FAIL or NOT RUN. Never report NOT RUN as
   done. A helper's report is not proof; re-run its check.
4. **Record.** Add `## Result` to the contract with the date and one verdict per row. The contract plus its
   result is the handoff for the next session.

## Contract shape

```markdown
# GOAL: <slug>

## Goal
<one sentence>

## Done rows
| # | Unit | Deliverable | Check |
|---|---|---|---|
| 1 | ... | ... | <a command or observation that can fail> |
| 2 | Whole thing | ... | ... |

## Non-goals
- ...

## Decisions for the user
- ... (default: ...)

## Open questions
- ... (default: ...)

## Plan
| Step | Model | Where it runs | Why |
|---|---|---|---|
```
