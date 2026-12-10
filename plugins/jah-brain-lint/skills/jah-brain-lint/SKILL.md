---
name: jah-brain-lint
description: Health-check the user's second-brain wiki. A mechanical pass (index against real pages, links, orphans) then a reading pass (contradictions, stale claims, coverage gaps). Fixes the safe problems itself and puts judgment calls in a note in the inbox. Use when the user says "lint my brain", "check the wiki", "audit my second brain", or "/jah-brain-lint".
---

# jah-brain-lint: check the wiki, fix the safe things, list the rest

The vault is the folder Claude Code is open in. Read the `## Second brain settings` block in the vault
`CLAUDE.md` first. If it is missing, tell the user to run `/jah-brain-setup` first. This skill is part of a set
of five (setup, ingest, ask, daily, lint).

Run it after about every 10 ingests, or once a week.

## Step 1: mechanical pass

1. **Index against pages.** Compare the pages listed in `wiki/index.md` with the real files in
   `wiki/entities/`, `wiki/concepts/`, `wiki/sources/`, `wiki/synthesis/`. Add missing pages to the index.
   Remove entries for pages that no longer exist. This is a safe fix.
2. **Links.** Scan every page for `[[wikilinks]]`. A link to a page that does not exist yet is allowed: it
   means "write this later". Do not delete it. Count how often each missing page is linked. Any missing page
   linked from 3 or more pages goes in the report as "worth writing".
3. **Orphans.** Find pages that no other page links to and the index does not list. Flag them. Do not delete
   them.

## Step 2: reading pass

Read the page content, starting with pages changed since the last lint (see `wiki/log.md`). Look for:

1. **Contradictions:** two pages that say different things about the same person, tool or idea.
2. **Stale claims:** "as of YYYY-MM" dates old enough that the fact may have changed. Say how old. Do not guess
   the new value.
3. **Coverage gaps:** a person or idea mentioned across many sources with no page of its own.

## Step 3: apply fixes

- **Safe fixes** (index repairs, a missing cross-link that is clearly right): apply them, with locking and atomic
  writes.
- **Judgment calls** (a real contradiction, a stale fact only the user can confirm, an unclear gap): do not
  rewrite the wiki. Write a note to `inbox/agents/YYYY-MM-DD-wiki-lint-<slug>.md` (`author: agent:wiki`,
  `source: wiki-lint`) that names the pages, quotes the conflict, and says what decision would settle it.

## Step 4: refresh and log

1. Update `wiki/index.md` and `wiki/hot.md` with anything that changed (lock each first).
2. One line in `wiki/log.md`: `- YYYY-MM-DD HH:mm | lint | <scope> | <result>` (for example "3 index repairs,
   2 notes to inbox"), and one line in the vault `log.md`. Log it even when nothing was found.

Report to the user: what was fixed, the orphans, the pages worth writing, and the inbox notes made.

## Locking

1. `mkdir "$VAULT/wiki/.locks/<page-slug>.lock"` before editing a shared page.
2. Older than 60 seconds: remove and try once more. Newer: skip this page this run.
3. Write (temp file, then `mv`), then `rmdir` the lock.

## Rules

- Only write inside `wiki/` (fixes) and `inbox/agents/` (notes for the user).
- Every edited page keeps `type`, `author: agent:wiki`, `source`, and gets a new `updated:` date.
- Never touch the user's own notes or meeting notes.

## Model choice

The mechanical pass works on any model (Haiku is fine). The reading pass needs careful judgment, so use the
strongest model you have (Opus) for it.
