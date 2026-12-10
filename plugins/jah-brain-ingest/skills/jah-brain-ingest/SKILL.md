---
name: jah-brain-ingest
description: File a source (a file, a pasted blob, a URL, or a whole folder) into the user's second-brain wiki. Saves an untouched copy in raw/, writes a summary page in wiki/sources/, creates or updates pages for the people and ideas in it, and updates the index and hot cache. Use when the user says "ingest this", "add to my brain", "add this to my second brain", or "/jah-brain-ingest [path|url|paste]".
---

# jah-brain-ingest: file one source into the wiki

The vault is the folder Claude Code is open in. Read the `## Second brain settings` block in the vault
`CLAUDE.md` first, every run. It names the folders below. If it is missing, stop and tell the user to run
`/jah-brain-setup` first. This skill is part of a set of five (setup, ingest, ask, daily, lint).

Folder names below are the defaults. Use whatever the settings block says.

## Input

One of: a file in `raw/`, any other file path, a pasted blob of text, a URL, or a folder (batch mode). Take it
from the arguments, or ask.

## How the queue works

`raw/` is the queue. A file there is "waiting" until a `wiki/sources/<slug>.md` page exists whose `source:`
frontmatter points back to it. That back-pointer is the only state. There is no separate tracking file.

## Steps (one source)

1. **Save the source.**
   - A file already in `raw/`: use it as it is. Never edit it.
   - A pasted blob: save it word for word as a new file in `raw/` (temp file, then `mv`), then use that file.
   - A URL: fetch it, save the text as a new file in `raw/`, then use that file.
   - A file elsewhere in the vault (a meeting note, a feeder file): read it where it is. Copy it into `raw/`
     only if the file will keep changing later.
2. **Read the source once.** Do not read it again in this run.
3. **Write `wiki/sources/<slug>.md`**: frontmatter (`type: source`, `author: agent:wiki`, `source:` pointing to
   the raw file, `created` and `updated` set to today), a one-line "For future Claude" summary, the key claims
   (add "as of YYYY-MM" to anything that can change), and `[[wikilinks]]` to the people and ideas it mentions.
4. **Create or update the linked pages.**
   - New person, company or tool: create `wiki/entities/<slug>.md` from `_templates/wiki-entity.md`.
   - New idea or method: create `wiki/concepts/<slug>.md` from `_templates/wiki-concept.md`.
   - Page already exists: lock it, add the new link and any new fact without repeating what is there, bump
     `updated:`, unlock.
5. **Update `wiki/index.md`** with every new or changed page (lock it first).
6. **Refresh `wiki/hot.md`** with a short note of what was just filed (lock it first). Keep it near 500 words.
7. **Log**: one line in `wiki/log.md` (`- YYYY-MM-DD HH:mm | ingest | <title> | <result>`) and one line in the
   vault `log.md`.

Finish with a plain list of every page created or changed, so the user can check the summary once.

## Batch mode (a whole folder, for example all of raw/)

Run the steps above for each waiting source. Subagents may run sources in parallel, but every subagent must
lock a shared page (index, hot cache, or an entity two sources both mention) before writing it. A subagent that
cannot get a lock skips that page; a later pass fills it in. Never block the whole batch on one page.

## Locking

1. `mkdir "$VAULT/wiki/.locks/<page-slug>.lock"` (atomic).
2. Older than 60 seconds: treat it as stale, remove it, try once more.
3. Newer: skip this page this pass.
4. Write (temp file, then `mv`), then `rmdir` the lock.

## Rules

- Only write inside `wiki/` and `raw/`. Never edit the user's own notes, meeting notes or `inbox/`.
- Every write is a temp file then `mv`. Obsidian must never see a half-written page.
- A link to a page that does not exist yet is fine. It means "write this later".
- A pasted secret or key in a source is never copied into the wiki. Replace it with `[removed]`.

## Model choice

Summarizing works well on Sonnet. Use a smaller model (Haiku) only for pure reformatting, such as turning a
pasted blob into clean markdown.
