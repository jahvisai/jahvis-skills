# Sample output: jah-new-project

What one run makes for a `client-portal` web app.

## The folder

```
client-portal/
  AGENTS.md          the project facts (scope, rules, decisions, profile)
  CLAUDE.md          one-line wrapper: @AGENTS.md
  lessons.md         corrections, read at session start
  .gitignore         keeps .env and temp files out of git
  .claude/
    rules/  skills/  agents/
  tools/
```

## AGENTS.md (top part)

```markdown
# client-portal Agents Facts

Updated: 2026-12-09

## Scope

- **What this project IS:** A web page where clients book and change calls.
- **What this project is NOT:** Not a CRM, no payments, no email marketing.
- **North Star:** A client books a call in under 1 minute without messaging us.
- **Stage:** active, as of 2026-12-09.

## Data shape

- **Input:** open time slots from the booking service.
- **Output:** a confirmed booking saved in the database and shown on the page.
- **Integrations:** booking service (BOOKING_API_KEY present), database (DATABASE_URL missing).
- **Link check (before any logic):** one tiny script per integration in `tools/`.

## Hard rules

- Never email a client without an explicit yes.

## Decisions

- 2026-12-09 - scaffolded as web-app because clients use it in a browser.
```

## CLAUDE.md

```markdown
@AGENTS.md

- Corrections go into `./lessons.md`. Read it at the start of each session.
```

## Self-check report

```
AGENTS.md: 64 lines (under 120)
CLAUDE.md: 3 lines, first line @AGENTS.md
Placeholders left: 0
Profile headings: 1 (web-app)
git: initialized, 1 commit
```
