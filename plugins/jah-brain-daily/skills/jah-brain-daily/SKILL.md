---
name: jah-brain-daily
description: Morning triage for the user's second brain. Makes sure today's daily note exists, lists what landed since the last run (agent drops, new raw sources, feeder folders), proposes an ingest batch and a filing plan, and writes a short morning brief. Nothing is filed until the user approves. Use when the user says "my brain daily", "morning triage", "what's new in my brain", or "/jah-brain-daily".
---

# jah-brain-daily: daily note and inbox triage, you approve

The vault is the folder Claude Code is open in. Read the `## Second brain settings` block in the vault
`CLAUDE.md` first. It names the daily, inbox, raw and feeder folders. If it is missing, tell the user to run
`/jah-brain-setup` first. This skill is part of a set of five (setup, ingest, ask, daily, lint). It hands every
approved source to jah-brain-ingest.

Nothing here files, moves or rewrites anything without the user's yes.

## Step 1: make sure today's daily note exists

```bash
VAULT="$(pwd)"
test -f "$VAULT/daily/$(date +%Y-%m-%d).md" && echo EXISTS || echo MISSING
```

If missing, create it from `_templates/daily.md` (or a plain note with today's date as the title if there is
no template).

## Step 2: list what landed since the last run

List only. Do not touch anything yet. "Since the last run" means newer than the last `daily-triage` line in
`wiki/log.md`, or the last 24 hours on a first run.

1. New notes in `inbox/agents/`.
2. New files in `raw/` with no `wiki/sources/*.md` page pointing back to them (web clips, manual drops).
3. New files in each feeder folder named in the settings block (for example a meeting-notes folder or a
   research-logs folder). If the row says "none yet", skip this.

## Step 3: propose a batch and a filing plan

- **Ingest batch:** list the raw and feeder files worth filing, with one line each on why. Leave out obvious
  noise and say what you left out.
- **Filing plan for `inbox/agents/`:** suggest where each note belongs in the user's own folders. Do not move
  it. Human and agent inbox notes are only ever proposed, never moved by this skill.

## Step 4: write the morning brief

Append a short brief to today's daily note under `## Agent activity` (append only, never change the user's
text):

- What is new (counts and a one-line summary of each item).
- What the wiki learned lately (one or two lines from `wiki/hot.md` or recent `wiki/log.md` lines).
- The proposed batch and filing plan from Step 3.

Then show the batch in chat and ask which items to file.

## Step 5: on approval, ingest

For each approved item, run `/jah-brain-ingest` (batch mode for more than one). It handles locking, atomic
writes and logging. If jah-brain-ingest is not installed, say so and stop here.

## Step 6: log

One line in `wiki/log.md`: `- YYYY-MM-DD HH:mm | ingest | daily-triage | <result>` (for example "4 inbox drops,
2 raw clips, proposed 3, user approved 2"), and one line in the vault `log.md`. Log the sweep even when nothing
was approved.

## Rules

- Propose, never auto-file. The user approves every batch, every time.
- Only write to today's daily note (append under `## Agent activity`). All wiki writes go through
  jah-brain-ingest.
- Never edit meeting notes, the user's own folders, or `inbox/` notes.
