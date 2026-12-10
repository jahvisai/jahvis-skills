---
name: jah-brain-ask
description: Answer a question from the user's own second-brain wiki, reading the hot cache, then the index, then only the pages it needs. Every claim gets a [[wikilink]] citation, and a durable answer can be saved back as a synthesis page. Use when the user says "ask my brain", "what do I know about X", "check my second brain", or "/jah-brain-ask [question]".
---

# jah-brain-ask: answer from the wiki, with a link for every claim

The vault is the folder Claude Code is open in. Read the `## Second brain settings` block in the vault
`CLAUDE.md` first. If it is missing, tell the user to run `/jah-brain-setup` first. This skill is part of a set
of five (setup, ingest, ask, daily, lint).

## Input

A question, from the arguments or asked directly.

## Reading order (hot, then index, then pages)

1. **`wiki/hot.md` first.** About 500 words of recent context. Often enough to answer, or to know where to look.
2. **`wiki/index.md` next.** The list of every page by type. Use it to pick pages. Do not search the whole wiki
   blind.
3. **The pages themselves.** Open only the ones the index points to. If the index is not enough, search
   `wiki/` for the question's key words.

## Steps

1. Read in the order above.
2. Write the answer. Every claim that comes from the wiki ends with its `[[page-name]]` link. Never present an
   unlinked claim as something the wiki says.
3. If the wiki does not cover the question, say so plainly ("your notes do not cover this"). Do not fill the gap
   with a guess. Suggest a source to ingest instead.
4. If the answer is new and worth keeping (a comparison, a reconciliation, a pattern across pages) and no
   `wiki/synthesis/` page already holds it, ask: "Want me to save this as a synthesis page?" Write only on a yes.
5. **If saving:** lock the new page slug, write `wiki/synthesis/<slug>.md` (`type: synthesis`,
   `author: agent:wiki`, `source:` listing the pages used, `created` and `updated` today, a link to every page
   cited) as a temp file then `mv`, then update `wiki/index.md` and `wiki/hot.md` (lock each first).
6. **Log** one line in `wiki/log.md`: `- YYYY-MM-DD HH:mm | query | <question> | <result>` (for example
   "answered from 3 pages" or "answered and saved synthesis"). Add a line to the vault `log.md` only when a page
   was saved.

## Locking (only when saving)

1. `mkdir "$VAULT/wiki/.locks/<page-slug>.lock"`.
2. Older than 60 seconds: remove it and try once more. Newer: ask the user to try saving again in a moment.
3. Write, then `rmdir` the lock.

## Rules

- Read only from `wiki/` for the answer. Do not use outside knowledge unless the user asks, and then label it
  "not from your notes".
- Never edit anything outside `wiki/`.

## Model choice

Sonnet is enough for most answers. Use a larger model (Opus) only when many pages disagree and need careful
reconciling.
