# Sample output: jah-brain-lint

## The report

```
Wiki health check, 2026-12-09 (full wiki, 48 pages)

Fixed for you
- Added 3 pages missing from wiki/index.md
- Removed 1 index entry for a deleted page

Orphans (flagged, not deleted)
- wiki/sources/old-webinar-notes.md

Worth writing (missing pages linked 3 or more times)
- [[email-deliverability]] (4 links)
- [[referral-program]] (3 links)

Notes left in inbox/agents/ for you
- 2026-12-09-wiki-lint-acme-pricing.md (contradiction)
- 2026-12-09-wiki-lint-tool-prices.md (stale: "as of 2025-11", 13 months old)
```

## A judgment-call note it leaves in the inbox

```markdown
---
author: agent:wiki
source: wiki-lint
created: 2026-12-09
---

# Two prices for Acme Coaching

[[acme-coaching]] says the retainer is 1,500 a month.
[[pricing-for-coaches]] says Acme pays 1,200 a month (as of 2026-06).

Decision needed: which price is current? Tell Claude and it will update both pages.
```
