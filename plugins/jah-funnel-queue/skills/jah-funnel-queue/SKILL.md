---
name: jah-funnel-queue
description: Process the user's product queue so no finished build is lost when a session is cleared. Reads the queue file, picks the oldest QUEUED row (or a named one, like "funnel #14"), runs the build-to-funnel skill's ground and produce stages on it, then marks the row BUILT with a to-do list. It never publishes, prices, takes payments or deploys. Use when the user says "run the funnel queue", "process funnel candidates", "funnel #N" or "/jah-funnel-queue".
---

# jah-funnel-queue

The queue is a markdown file of finished builds that could become products, lessons or freebies. This skill
picks one, turns it into drafted materials with the `build-to-funnel` skill, and stops. It runs the steps;
`build-to-funnel` defines what the materials are. Do not redefine them here.

## Settings

- **Queue file:** the path the user names, else `funnel-queue.md` in the current project root if it exists,
  else `~/funnel-queue.md`. If none exists, offer to create it from the template below and stop.
- **Needs:** the `build-to-funnel` skill installed. If it is missing, say so and stop.

## Queue file format

```markdown
# Funnel queue

| # | Build | Source | Status | Added | Notes |
|---|---|---|---|---|---|
| 1 | Invoice reminder bot | projects/invoice-bot/ | QUEUED | 2026-11-02 | |
```

Status values: `NOT-READY` (still being built), `QUEUED`, `BUILDING`, `BUILT`, `DECLINED`.

## Process (one row per run unless the user names more)

1. **Select.** Read the queue. Take the row the user named, else the oldest `QUEUED` row. If no row is
   `QUEUED`, report the counts by status and stop. Never pick a `NOT-READY` row.
2. **Claim it.** Change the row to `BUILDING` and add today's date in Notes, so another session does not take
   it too. Skip rows already `BUILDING`. If one has been `BUILDING` for more than 2 days, report it as
   possibly stuck instead of restarting it.
3. **Ground it.** Follow the first stage of `build-to-funnel` yourself, in order: read the build in the row's
   Source path, frame the offer, and scaffold the output folders.
4. **Produce it.** Follow the produce stage of `build-to-funnel`: one deliverable at a time, or one subagent
   per deliverable when subagents are available and each writes to its own files. Brief each subagent with
   exact paths, the matching `build-to-funnel` section, and "do not report a pass you did not re-run".
5. **Check it yourself.** Re-run the `build-to-funnel` checks that apply to drafted materials (for example: no
   long dashes, no real keys or IDs, files open, zips unpack). Never accept a subagent's own pass. Send a
   failure back to be fixed before reporting.
6. **Mark it BUILT.** Change the row to `BUILT` and add a to-do list in Notes: everything that waits for the
   user (store page, price, payment setup, publishing, recording). Report the output paths, the check results
   and that to-do list.

If the user says stop or skip, set the row to `DECLINED` with a one-line reason and stop.

## Hard stop at BUILT

This skill never does any of the following. Each waits for the user's own OK in a later step:

- Publishing anything public (store page, lesson, post, page).
- Setting a price or touching a payment account.
- Deploying, pushing to a main branch, or sending anything to customers.

## Rules

- Draft materials only. Use placeholders, never real keys, IDs or customer data.
- Never delete a queue row. `DECLINED` replaces deletion.
- One `BUILDING` row per session.
- If there is no file or shell access, print `No tools available: nothing processed.` and stop.
