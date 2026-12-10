# Sample output: jah-brain-setup

What your vault looks like after the first run.

## Folders it creates

```
my-vault/
  CLAUDE.md            (settings block added at the end)
  log.md               (vault log, one line per run)
  wiki/
    index.md           (list of every wiki page)
    log.md             (detail log)
    hot.md             (about 500 words of recent context)
    _README.md
    entities/  concepts/  sources/  synthesis/  .locks/
  raw/                 (untouched sources, the queue)
    assets/
  inbox/
    agents/            (notes Claude leaves for you to review)
  daily/
  _templates/
    daily.md  wiki-source.md  wiki-entity.md  wiki-concept.md  wiki-synthesis.md
```

## The status report on a later run

```
Wiki status, 2026-12-09
Pages: 14 entities, 9 concepts, 22 sources, 3 synthesis
Sources waiting in raw/: 2 (supplier-email.md, webinar-notes.md)
Agent drops waiting in inbox/agents/: 1
Last health check: 2026-12-02
Orphans: 1 (wiki/sources/old-webinar-notes.md)
Next: /jah-brain-ingest raw/ to file the 2 waiting sources.
```
