---
name: jah-new-project
description: Scaffold a new project in one command from the template shipped with this skill. Asks a short interview (and, for apps and pipelines, a discovery gate on goal, integrations, source of truth and output), then writes AGENTS.md (the facts file, readable by Claude Code, Codex and other agents), a thin CLAUDE.md wrapper, .claude/rules, .claude/skills, .claude/agents, tools/, lessons.md and .gitignore, and offers git init. Four profiles: web-app, python-pipeline, content-ops, experiment. Use when the user says "new project", "set up a project folder", "scaffold a project", "start a new repo", or "/jah-new-project".
---

# jah-new-project

Build every new project from the template in the `template/` folder next to this SKILL.md (use the skill's
base directory that Claude Code shows when the skill loads). Always read the template files fresh. Never write
AGENTS.md or CLAUDE.md from memory, so a change to the template reaches every new project.

Every project gets BOTH context files: `AGENTS.md` (the facts; Claude Code, Codex and other agents read it)
and `CLAUDE.md` (a thin wrapper whose first line is `@AGENTS.md`).

## Step 1: Gather inputs (ask only what is missing)

1. **Project name**: lowercase with hyphens, used as the folder name.
2. **What it IS** (one sentence), **what it is NOT** (clear exclusions), and its **North Star** (one sentence:
   the result that means the project worked).
3. **Location**: suggest a folder next to the user's other projects. Confirm before creating.
4. **Profile**: guess from the description, then CONFIRM with the user. Never default silently.
   - `web-app`: any web app, SaaS, dashboard, store or landing page.
   - `python-pipeline`: a data or automation pipeline made of plain Python scripts.
   - `content-ops`: content, docs, playbooks or configs; no app code.
   - `experiment`: a throwaway test; smallest scaffold, no gates.
5. **Never-do rules**: what must this project never do, and what needs the user's approval before it runs
   (sending messages, paid generation, deleting data, production deploys)? "None" is a valid answer and is
   written down as exactly that.

## Step 2: Discovery gate (web-app and python-pipeline only)

Skip it for `content-ops` and `experiment`. For the other two, ask one at a time and wait for each answer.
Do not scaffold until all are answered and the data shape is confirmed.

1. **North Star**: confirm or sharpen the one result that means it worked.
2. **Integrations**: which outside services it needs, and whether the keys are ready. Check the project or
   home `.env` for key NAMES only (never values) and report which are present and which are missing.
3. **Source of truth**: where the main data lives.
4. **Output**: what the final result is and where it must land. The project is done only when it lands there.
5. **Data shape**: restate the input and the output in one short block and get a yes.

Write the answers into AGENTS.md (Scope and Data shape). For these profiles the FIRST build task is a link
check: one tiny test script per integration in `tools/`, all passing before any real logic.

## Step 3: Create the folder and copy the scaffold

If the target folder exists and is not empty, STOP and report what is in it, unless the user asked to add the
missing files to an existing project.

```bash
TEMPLATE="<this skill's base directory>/template"
TARGET="<absolute target path>"
mkdir -p "$TARGET"
cp "$TEMPLATE/gitignore" "$TARGET/.gitignore"
# every profile except experiment:
mkdir -p "$TARGET/.claude/rules" "$TARGET/.claude/skills" "$TARGET/.claude/agents" "$TARGET/tools"
touch "$TARGET/.claude/rules/.gitkeep" "$TARGET/.claude/skills/.gitkeep" "$TARGET/.claude/agents/.gitkeep" "$TARGET/tools/.gitkeep"
cp "$TEMPLATE/lessons.md" "$TARGET/lessons.md"
```

`python-pipeline` also gets `workflows/.gitkeep`. `experiment` gets only `.gitignore` plus the two context
files below.

## Step 4: Write AGENTS.md, then CLAUDE.md

Read `$TEMPLATE/AGENTS.md` and write `$TARGET/AGENTS.md`:

1. Delete the template note (the `>` lines under the title).
2. Fill Scope (IS, is NOT, North Star, Stage with today's date) and the `Updated:` date. For `web-app` and
   `python-pipeline` fill Data shape from Step 2; for the others delete that section.
3. Fill `## Hard rules` from the never-do answer (or write "None beyond the global rules").
4. Start `## Decisions` with one real line: `<today> - scaffolded as <profile> because <one reason>`.
5. Keep ONLY the chosen `<!-- PROFILE:x -->` block. Delete the other three, remove the marker lines of the
   one you keep, and delete the "Keep exactly ONE profile" comment.
6. Commands: fill real commands if the stack exists; otherwise leave the TODO line.

Read `$TEMPLATE/CLAUDE.md` and write `$TARGET/CLAUDE.md`. Delete the template note line. The first line must
be `@AGENTS.md`.

## Step 5: Self-check (never report done with a failing check)

```bash
wc -l "$TARGET/AGENTS.md"                 # under 120
wc -l "$TARGET/CLAUDE.md"                 # under 30
head -1 "$TARGET/CLAUDE.md"               # exactly @AGENTS.md
grep -c "PROFILE" "$TARGET/AGENTS.md"     # 0
grep -n "<PROJECT NAME>\|<one sentence>\|<explicit exclusions\|<shape\|<YYYY-MM-DD\|<e.g. \|<today>" "$TARGET/AGENTS.md"   # empty
grep -c "^Updated: " "$TARGET/AGENTS.md"  # 1
grep -c "## Hard rules" "$TARGET/AGENTS.md"   # 1
```

Exactly one `### Profile:` heading must remain and match the choice. If any check fails, fix it and run all
checks again.

## Step 6: Offer git init

Ask first. On a yes:

```bash
git init "$TARGET" && git -C "$TARGET" add -A && git -C "$TARGET" commit -m "chore: scaffold project (<profile>)"
```

Never create a GitHub remote or push unless the user asks.

## Step 7: Report

Path, profile, line counts of both files, git status, the discovery answers (gated profiles), and the next
step: build the app (`web-app`), run the link check (`python-pipeline`), or start the first task.
