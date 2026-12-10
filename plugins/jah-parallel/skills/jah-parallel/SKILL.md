---
name: jah-parallel
description: Run several Claude Code sessions on the SAME project folder at the same time without them overwriting each other, then merge every piece of work back into the folder the user actually opens. Use when a project has 2 or more independent jobs to do at once, when the user says "run these in parallel", "do these at the same time", "three sessions on this", "work on both of these", or asks where work from a parallel session went. Also use before a multi-part build on one repo, to decide between parallel sessions and subagents.
---

# jah-parallel

Run several Claude sessions on one project at once, safely, and get all of the work back into the folder the
user actually opens.

The commands are in `scripts/jah-parallel.sh` next to this SKILL.md. Run it as
`bash "<this skill's base directory>/scripts/jah-parallel.sh" <command>` from inside the project. If the user
made a `jah-parallel` alias, use that.

## The one thing that goes wrong, and what prevents it

Two Claude sessions in the same folder overwrite each other's edits. There is no file locking between them.
The fix is a **git worktree**: a second private copy of the project on its own branch, sharing the same
history. Claude Code makes these itself with `claude --worktree`.

The second thing that goes wrong looks like data loss: **work finished in a worktree lives on a branch.** The
folder the user opens in their editor is the main copy. Until something merges, the work is invisible there.
`land` closes that gap, and it is the reason this skill exists on top of what Claude Code already ships.

## Decide first: parallel sessions or subagents?

Do not reach for this by default. Most "do several things" asks want subagents.

| Use | When |
|---|---|
| **Subagents** (the Agent tool) | The work folds back into one answer: research, searching many files, reviews, bulk edits. Cheapest, and the default. |
| **jah-parallel** | 2 or more jobs that each **write different files** in the same repo and each need their own long session. A feature in one, a bug fix in another. |
| **Neither** | The jobs touch the same files, or one needs the other's output. Do them in order, in one session. |

**Different files are safe in parallel. Same files are always one after another.**

## Commands

```bash
jah-parallel start "fix the signup bug" "write the pricing page"
jah-parallel status
jah-parallel land task1-fix-the-signup-bug
jah-parallel clean
```

- **start** opens one isolated session per task. Run it from inside the project.
- **status** shows every open session, how many commits it has, and whether anything is still unsaved.
- **land** merges one session's work into the main folder. It runs the project's own checks first
  (`npm run gate` if `package.json` has a `gate` script, else `npx tsc --noEmit` if there is a
  `tsconfig.json`, else `tools/gate.sh`), **refuses to merge if they fail**, and refuses if that session
  has uncommitted files. After merging it pushes if the project has an `origin` remote.
- **clean** removes leftover copies whose work has landed. It never removes one that still has work in it.

## Rules

1. **Always `land` before calling the work done.** A branch that was never merged is work the user cannot see.
2. **`start` needs at least one commit.** Worktrees branch from history.
3. **Gitignored files do not follow into a worktree.** If a session needs `.env`, add a `.worktreeinclude`
   file at the project root that lists it (gitignore syntax). Claude Code copies those files in.
4. **Never run more sessions than there are truly independent jobs.** Each one is a full session on the same
   usage limit.
5. **A failing check is the tool working.** When `land` refuses, fix it in that session. Never skip the check.

## When the user asks "where did my work go?"

Run `jah-parallel status` from inside the project. A session with commits is safe and needs `land`. A session
with unsaved files must commit them first, or they are lost on cleanup.
