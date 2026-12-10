# Sample output: jah-resource-hub

What the catalog folder holds after a few adds, and what the audit tells you.

## Files in `~/resource-hub/`

| File | What it is |
|---|---|
| `catalog.json` | The data. One entry per item. |
| `catalog.html` | The book. One page, grouped by category, opens in any browser. |

## One entry in `catalog.json`

```json
{
  "id": "invoice-reminder-bot",
  "title": "Invoice reminder bot",
  "type": "kit",
  "category": "Sales",
  "summary": "Sends polite payment reminders 3, 7 and 14 days after an invoice is due.",
  "location": "projects/invoice-bot/",
  "audience": "external",
  "status": "current",
  "stage": "built",
  "price": 27.0,
  "added": "2026-12-09",
  "updated": "2026-12-09"
}
```

## The book

![The catalog book built from six sample items](../assets/catalog-book.png)

## `catalog.py list`

```
connect-your-tools                       lesson   current  live      Connect Your Tools
client-onboarding-sop                    sop      draft    none      Client onboarding SOP
meeting-notes-sorter                     skill    current  live      Meeting notes sorter
weekly-report-builder                    product  idea     queued    Weekly report builder
invoice-reminder-bot                     kit      current  built     Invoice reminder bot
lead-magnet-5-ai-prompts-for-sales       guide    current  live      Lead magnet: 5 AI prompts for sales
```

## `catalog.py audit`

```
GAP weekly-report-builder: no location (path or URL)
1 gap(s)
```
