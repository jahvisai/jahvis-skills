---
name: jah-systems-audit
description: Start or audit a topic's rules folder (system/ with research/, rules.md and lessons.md), or lint the CLAUDE.md and AGENTS.md files in a workspace. Reviews research and lessons against the current rules and proposes updates for approval. Use when the user says "audit my <topic> system", "set up a systems folder for <topic>", "review my <topic> research", "lint my context files", or "/jah-systems-audit".
---

# jah-systems-audit

Two modes. With a topic name: review or create that topic's rules folder. With "lint": check the context
files (`CLAUDE.md`, `AGENTS.md`) in the current workspace and report problems.

A topic system is a `system/` folder inside the area that owns the topic, for example
`client-onboarding/system/`. It has three parts:

- `research/` holds ideas not decided yet (downloaded SOPs, prompts, options tried and rejected).
- `rules.md` holds the finished rules every future job on this topic reads and follows.
- `lessons.md` holds new findings until they are reviewed.

## Input

A **topic name**, for example `client-onboarding`, `meta-ads` or `webdesign`. Ask for one if it was not given
and the user did not ask for lint.

## Step 0: Find the folder

Search the current workspace before touching anything:

```bash
find . -maxdepth 4 -type d -path "*<topic>/system" -not -path "*/node_modules/*" -not -path "*/.git/*" 2>/dev/null
```

If nothing matches, the topic has no system folder yet (Case A). Propose a location that fits how the
workspace is already organized and confirm it with the user before creating anything. Use the path as
`$SYSDIR` below.

## Step 1: Check what exists

```bash
ls -la "$SYSDIR" 2>&1
cat "$SYSDIR/lessons.md" 2>&1
```

Work out which case you are in before writing anything.

### Case A: no folder yet

Ask first: "`$SYSDIR` does not exist yet. Want me to set up `research/`, a starter `rules.md`, and
`lessons.md`?" Only on a yes, create:

- `$SYSDIR/research/README.md` with one line: "Undecided ideas only: downloaded SOPs, scraped prompts,
  options considered and rejected (with why). Nothing here is decided yet."
- `$SYSDIR/rules.md`, a short stub, never an invented ruleset:
  ```
  # rules.md: <Topic> (not yet decided)

  No finished rules yet. Drop ideas into `research/`, then run
  `/jah-systems-audit <topic>` again once there is something to compare and decide.
  ```
- `$SYSDIR/lessons.md`:
  ```
  # lessons.md

  Findings and tips for this topic. Add them here first; review and fold them
  into rules.md with `/jah-systems-audit <topic>`.
  ```

### Case B: folder exists, nothing new

`research/` is empty or missing and every `lessons.md` entry already has a "merged into rules.md vN" mark.
Say so plainly and STOP: "`$SYSDIR` has nothing new to review yet. Nothing written." Create, move or touch
nothing.

### Case C: folder exists, new material to review

Read every file in `research/`, every `lessons.md` entry without a "merged into rules.md vN" mark, and the
current `rules.md`. Then:

1. **Inventory.** List every idea or finding with a one-line summary and its source.
2. **Sort each one:**
   - Keep: already in `rules.md`, no change.
   - Replace: supersedes a rule. Drop the old one, add the new one.
   - Edit: narrows or improves a rule.
   - New: a rule not covered yet.
   - Reject: declined. Say why, so it is not argued again next audit.
3. **Propose the `rules.md` change.** Show the diff. Do not apply it until the user approves.
4. **On approval:** apply it, bump the version line in `rules.md`, and mark the folded-in `lessons.md`
   entries "merged into rules.md vN" (never delete them, they are history). Tell the user which
   `research/` files are now safe to archive. Do not archive them without a yes.

## Lint mode

Report only. Never edit, move or delete. Print a table (path, finding, suggested fix). Run from the
workspace root and skip `node_modules`, `.git`, `.next` and `.claude/worktrees`.

```bash
PRUNE='( -name node_modules -o -name .git -o -name .next -o -name worktrees ) -prune'
# 1. Size: AGENTS.md over 120 lines, a CLAUDE.md wrapper over 30, anything over 200
find . $PRUNE -o -type f \( -name AGENTS.md -o -name CLAUDE.md \) -print0 |
while IFS= read -r -d '' f; do
  n=$(wc -l < "$f"); b=$(basename "$f")
  [ "$b" = AGENTS.md ] && [ "$n" -gt 120 ] && echo "AGENTS.md over 120 lines ($n): $f"
  [ "$b" = CLAUDE.md ] && [ -f "$(dirname "$f")/AGENTS.md" ] && [ "$n" -gt 30 ] && echo "wrapper over 30 lines ($n): $f"
  [ "$n" -gt 200 ] && echo "over 200 lines ($n): $f"
done
# 2. Pairs: a CLAUDE.md next to an AGENTS.md should start with @AGENTS.md and not be a copy
find . -maxdepth 3 $PRUNE -o -type d -print0 | while IFS= read -r -d '' d; do
  if [ -f "$d/CLAUDE.md" ] && [ -f "$d/AGENTS.md" ] && [ ! -L "$d/CLAUDE.md" ]; then
    [ "$(head -1 "$d/CLAUDE.md")" = "@AGENTS.md" ] || echo "wrapper first line is not @AGENTS.md: $d/CLAUDE.md"
    cmp -s "$d/AGENTS.md" "$d/CLAUDE.md" && echo "CLAUDE.md is a copy of AGENTS.md: $d"
  fi
done
# 3. Context files inside a temp folder
find . $PRUNE -o -path "*/.tmp/*" -type f \( -name AGENTS.md -o -name CLAUDE.md \) -print
```

A lonely `CLAUDE.md` deep inside a project can be fine. Flag the workspace and project roots hard, subfolders
softly. Change the line limits above to match the user's own rules if they have them.

## Rules

- Never invent a ruleset from nothing. This skill builds rules FROM real research and findings.
- Never create or move files in an existing folder that has nothing new (Case B). Confirm before Case A too.
- Lint mode is report only.
- If `research/` holds a key, password or private detail, never print it. Refer to it by name only.
