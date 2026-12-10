---
name: jah-brain-setup
description: Build or check a linked notes wiki inside the user's Obsidian vault (or any markdown folder). First run creates the wiki folders, index, log, hot cache, templates and a settings block in the vault CLAUDE.md. Later runs report status (page counts, sources waiting, last health check). Use when the user says "set up my second brain wiki", "brain status", "how is my wiki doing", or "/jah-brain-setup".
---

# jah-brain-setup: build or check the second-brain wiki

The vault is the folder Claude Code is open in, unless the user names another path. This skill is part of a
set of five: jah-brain-setup, jah-brain-ingest, jah-brain-ask, jah-brain-daily, jah-brain-lint. They all read the
same settings block in the vault `CLAUDE.md`, so this skill writes it first.

One skill, two modes, picked by what already exists.

## Step 1: find the vault and check its state

```bash
VAULT="$(pwd)"
ls -la "$VAULT" | head -40
test -f "$VAULT/wiki/index.md" && echo "SCAFFOLDED" || echo "NOT-SCAFFOLDED"
```

If the folder does not look like a notes vault (no `.obsidian/` folder and no `.md` files), ask the user to
confirm the path before writing anything. If `wiki/index.md` is missing, run Step 2. If it exists, run Step 3.
Never scaffold over an existing tree. This skill must be safe to run again and again.

## Step 2: first run (only if not already set up)

Create these, each with an atomic write (write a temp file, then `mv` it into place):

1. Folders: `wiki/entities/`, `wiki/concepts/`, `wiki/sources/`, `wiki/synthesis/`, `wiki/.locks/`.
2. The source queue: `raw/` and `raw/assets/` (untouched copies of every source).
3. The human inbox: `inbox/` and `inbox/agents/` (notes other agents drop for the user to review).
4. The daily notes folder: `daily/`, plus `_templates/daily.md` if no daily template exists.
5. `wiki/index.md`: frontmatter (`type: moc`, `author: agent:wiki`, `source: setup`) plus a title and empty
   sections for Entities, Concepts, Sources and Synthesis.
6. `wiki/log.md`: frontmatter, a line explaining the format
   (`- YYYY-MM-DD HH:mm | ingest|query|lint | <title or target> | <result>`), and one `wiki-init` line.
7. `wiki/hot.md`: frontmatter and a note that it holds about 500 words of the most recent wiki context, refreshed
   on every wiki operation. Empty for now.
8. `wiki/_README.md`: "This wiki is written by Claude. Rules are in the vault CLAUDE.md. Do not hand-edit pages
   here; put your own notes in inbox/ instead."
9. `_templates/wiki-source.md`, `wiki-entity.md`, `wiki-concept.md`, `wiki-synthesis.md`: frontmatter
   (`type`, `status`, `created`, `updated`, `source`, `author: agent:wiki`, `tags`), a "For future Claude"
   opening line, and a `## Related` section for `[[wikilinks]]`.
10. In the vault `CLAUDE.md` (create it if missing), add ONE block between `<!-- brain:start -->` and
    `<!-- brain:end -->`. Read the file first and add the block at the end. Never change text outside the block.

```markdown
<!-- brain:start -->
## Second brain settings (used by the jah-brain-* skills)

| Setting | Folder |
|---|---|
| Wiki | wiki/ |
| Source queue (never edit these files) | raw/ |
| Human inbox | inbox/ |
| Agent drops for review | inbox/agents/ |
| Daily notes | daily/ |
| Templates | _templates/ |
| Feeders (extra folders daily triage checks) | none yet |

Wiki rules:
- Claude owns wiki/. The user writes in inbox/ and their own folders. Claude never edits the user's notes.
- Files in raw/ are untouched originals. Never edit them.
- Every wiki page has `type`, `author: agent:wiki`, `source`, `created`, `updated` in its frontmatter.
- Links use [[wikilinks]]. A link to a page that does not exist yet is fine: it means "write this later".
- Every write is a temp file then `mv`. Shared pages are locked first (see the jah-brain skills).
<!-- brain:end -->
```

11. If the vault has a root `index.md` home page, add a `## Wiki` block inside its own
    `<!-- agent:start -->` / `<!-- agent:end -->` markers linking `[[wiki/index|Wiki index]]` and
    `[[wiki/hot|Hot cache]]`. Do not touch the user's text.
12. Append one line to the vault `log.md` (create it if missing):
    `- YYYY-MM-DD HH:mm | agent:wiki | wiki-setup | <paths created> | ok`, and one line to `wiki/log.md`.

Print a plain list of every path created. If a file already existed, list it as "kept" and do not overwrite it.

## Step 3: status run (already set up)

No writes, except an optional refresh of `wiki/hot.md` (lock it first). Read the settings block in `CLAUDE.md`
for folder names, then report:

- Page counts per type: `find "$VAULT/wiki/<type>" -name '*.md' | wc -l` for entities, concepts, sources,
  synthesis.
- Sources waiting: files in `raw/` with no `wiki/sources/*.md` page whose `source:` points back to them.
  List the file names.
- Agent drops waiting in `inbox/agents/`.
- Last health check: the newest `| lint |` line in `wiki/log.md`, or "never checked".
- Orphans: wiki pages nothing links to and the index does not list. Flag them only. jah-brain-lint fixes them.

Report those five things and nothing else. Suggest the next skill: jah-brain-ingest if sources are waiting,
jah-brain-lint if there are orphans or no check in the last 10 ingests.

## Locking (shared by all jah-brain skills)

Before writing a shared page (`wiki/index.md`, `wiki/hot.md`, or any page another run might touch):

1. `mkdir "$VAULT/wiki/.locks/<page-slug>.lock"` (mkdir is atomic, so it works as a lock).
2. If it fails and the lock is older than 60 seconds, remove the stale lock and try once more. If it is newer,
   skip that page this time. Never wait.
3. Write the page (temp file, then `mv`), then `rmdir` the lock.
4. One lock per page, never held across two writes.

## Model choice

This skill is mostly file setup. If you hand the file writes to a subagent, a smaller model (Sonnet or Haiku)
is enough.
