---
name: jah-resource-hub
description: Keep one catalog of everything the user owns (skills, products, guides, kits, lessons, SOPs, plans) with a status and a funnel stage for each, and build it into a one-file HTML book. Use when the user says "add this to the catalog", "add it to my resource hub", "rebuild the catalog", "what do I already have for X", "audit my catalog", or finishes a build worth keeping.
---

# jah-resource-hub

One catalog, so the user never rebuilds something they already have. The data is `catalog.json`. The book is
`catalog.html`, built from it. Both live in the catalog folder.

## Settings

- **Catalog folder:** `$RESOURCE_HUB_DIR` if set, else `~/resource-hub/`. Pass `--dir <folder>` to use another.
- **Script:** `scripts/catalog.py` in this skill's folder. Python 3.9 or newer, no installs.

Find the script path first. It is next to this file: `<this skill folder>/scripts/catalog.py`.

## Add an item

1. Ask only for what is missing: title, type, category, and a one-line summary. Find the location (file path or
   URL) yourself when the user just built it.
2. Search the catalog first (`list`) so you do not add a duplicate. If a close match exists, ask whether to
   update it instead.
3. Run:

```bash
python3 scripts/catalog.py add --title "Invoice reminder bot" --type kit --category "Sales" \
  --summary "Sends polite payment reminders after an invoice is due." \
  --location "projects/invoice-bot/" --audience external --status draft --stage built
```

Choices:

- `--type`: skill, product, guide, kit, lesson, doc, sop, plan, agent, other
- `--audience`: internal (only the user), external (customers or students), both
- `--status`: idea, draft (default), current, retired
- `--stage` (funnel stage): none (default), queued, building, built, live
- `--price`: a number, for things the user sells

## Change an item

```bash
python3 scripts/catalog.py set invoice-reminder-bot status current
python3 scripts/catalog.py set invoice-reminder-bot stage live
```

The item id is the title in lowercase with dashes. `list` shows every id.

## Build the book

```bash
python3 scripts/catalog.py build
```

This writes `catalog.html`: one page, no internet needed, grouped by category, with counts at the top. Rebuild
it after every add or change, then tell the user the file path so they can open it.

## Audit

```bash
python3 scripts/catalog.py audit
```

Exit 0 means no gaps. Exit 1 lists each gap: no summary, no location, a live product with no price, or a draft
not touched in 90 days. Offer to fix each one.

## Answer "do I already have this?"

Read `catalog.json` and match on title, summary and category. Name what exists and where it is before anyone
builds something new.

## Rules

- Never delete an item. Set its status to `retired` instead.
- New items start as `draft`. Set `current` only when the user says the work is done.
- Never put a key, password or private link in the catalog. A location is a file path or a normal URL.
- Rebuild the book after every change, or the book is out of date.
