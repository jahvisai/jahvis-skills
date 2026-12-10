# <PROJECT NAME> Agents Facts

Updated: <YYYY-MM-DD>

> Template. /jah-new-project fills every angle-bracket placeholder, keeps exactly ONE profile block and
> deletes this note. Facts only in this file. Keep the finished file under 120 lines.

## Scope

- **What this project IS:** <one sentence>
- **What this project is NOT:** <explicit exclusions, so scope does not creep>
- **North Star:** <the one result that means this project worked>
- **Stage:** <idea | test | active | shipped | paused>, as of <YYYY-MM-DD>.

## Data shape

<!-- Filled by the discovery gate for web-app and python-pipeline. Delete for content-ops and experiment. -->
- **Input:** <shape and source of truth>
- **Output:** <shape and where it lands; the project is done only when it lands there>
- **Integrations:** <outside services, with key status by NAME only>
- **Link check (before any logic):** one tiny script per integration in `tools/`, pass or fail per service.

## Structure

- `tools/` : plain scripts that do the work (API calls, file changes, data jobs). Look for one before writing a new one.
- `.claude/skills/` : repeatable procedures. `.claude/rules/` : rules for one folder or file type. `.claude/agents/` : project helpers.
- `lessons.md` : what went wrong and the fix. Add after any correction; read at session start.
- Every meaningful subfolder can get its own AGENTS.md. Deeper files add detail and never replace the parent.

## Hard rules

<!-- Filled from the interview: what this project must never do, and what needs approval first. -->
- <e.g. never send a message or run a paid generation without an explicit yes>

## Decisions

<!-- Settled calls, dated one-liners, newest first, at most 10: `YYYY-MM-DD - chose X over Y because Z`. -->
- <YYYY-MM-DD> - <filled at scaffold with the profile choice>

## Memory

- `lessons.md` : corrections that must not repeat (read at session start)

## Stack profile

<!-- Keep exactly ONE profile block. Delete the other three, marker comments included. -->

<!-- PROFILE:web-app -->
### Profile: Web app

- Stack facts come from `package.json` and the code, never from this template. Record here: framework and version, styling, database and auth, where it deploys.
- **Gate:** type check, tests (if a test runner exists) and build must pass. Pin the exact command under Commands.
- New API routes and logic get tests that match the risk. Every bug fix gets a test that would have caught it.
- Check all outside input at the edge. Handle errors on purpose; never hide them.
<!-- /PROFILE -->

<!-- PROFILE:python-pipeline -->
### Profile: Python pipeline

- **`workflows/`**: markdown steps (goal, inputs, which tools to run, expected output, edge cases). Never create or overwrite one without asking.
- **`tools/*.py`**: plain scripts do the real work. On failure: read the full error, fix, retest (ask before re-running paid API calls), note the lesson in the workflow.
- **`.tmp/`**: throwaway files only, never committed.
- **Gate:** run the pipeline on real input and read the output. Check empty input, a missing key and a failed step by hand.
<!-- /PROFILE -->

<!-- PROFILE:content-ops -->
### Profile: Content and ops (no app code)

- For content, docs, playbooks and configs. No code gate.
- **Check mechanically:** `python3 -m json.tool` for JSON, `bash -n` for shell scripts, preview the markdown.
- Once a process repeats, write it as a markdown file in `workflows/` and let scripts in `tools/` do the fixed steps.
<!-- /PROFILE -->

<!-- PROFILE:experiment -->
### Profile: Experiment

- Same-day throwaway work. No gate, smallest scaffold (this file, CLAUDE.md, .gitignore).
- When it stops being throwaway, run `/jah-new-project` on this folder again with a real profile.
<!-- /PROFILE -->

## Commands

<dev / test / deploy commands, including the gate. TODO until the stack exists.>

## Secrets

- Keys live in `.env` (or `.env.local`), which is gitignored. A committed `.env.example` lists the key NAMES. Never print a key value.
