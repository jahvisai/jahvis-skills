# Sample output: jah-brain-ingest

One run that files an article about pricing.

## Pages it touched

| Page | What happened |
|---|---|
| `raw/2026-12-09-pricing-for-coaches.md` | New, untouched copy of the article |
| `wiki/sources/pricing-for-coaches.md` | New summary page |
| `wiki/concepts/value-based-pricing.md` | New concept page |
| `wiki/entities/acme-coaching.md` | Existing page, one link added |
| `wiki/index.md`, `wiki/hot.md`, both logs | Updated |

## The summary page it wrote

```markdown
---
type: source
author: agent:wiki
source: raw/2026-12-09-pricing-for-coaches.md
created: 2026-12-09
updated: 2026-12-09
tags: [pricing, coaching]
---

For future Claude: an article arguing coaches should price by outcome, not by hour.

## Key claims
- Hourly billing caps income at the hours in a week.
- A flat monthly retainer is easier to sell than a package of sessions (as of 2026-12).
- Raise prices for new clients first, then for current ones at renewal.

## Related
- [[value-based-pricing]]
- [[acme-coaching]]
- [[retainer-offers]]
```

The `[[retainer-offers]]` page does not exist yet. That is fine: it means "write this later".
