# Sample output: jah-storefront-publisher

What one run leaves behind: the saved store settings, the draft page and the run note.

## `~/.claude/storefront.json` (saved on first run)

```json
{
  "store_url": "https://your-store.example.com",
  "platform": "stan",
  "admin_url": "https://the-page-where-you-add-products",
  "default_gate": "email",
  "upsell": { "on": false, "text": "", "url": "" },
  "runs_folder": "~/storefront-runs"
}
```

## The draft it shows you before anything goes live

![Mock of a drafted product page with a price and checkout button](../assets/product-page.png)

| Part | Draft |
|---|---|
| Title | Invoice Reminder Kit |
| Description | Get paid on time without awkward emails. Three ready-made reminders and a one-command setup. |
| Price | $27, store checkout |
| Gate | none (paid) |
| Delivery | store delivery email with the download |
| Upsell | off |
| Status | draft, not visible |

```
Reply go to publish this page.
```

## `~/storefront-runs/2026-12-09-invoice-reminder-kit.md`

```markdown
# Invoice Reminder Kit
- Platform: Stan Store
- Price: $27 (store checkout)
- Gate: none
- Preview: (draft link from your store admin)
- Status: draft
- To do: add a cover image, reply go to publish
```
