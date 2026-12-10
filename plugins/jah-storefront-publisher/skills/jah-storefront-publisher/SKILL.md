---
name: jah-storefront-publisher
description: Draft a product page on the user's own storefront for one finished resource, with an email gate for a free resource or checkout for a paid one. Detects the store platform on first run and saves it. Nothing goes live until the user says go. Use when the user says "create a product page", "add this to my store", "set up an email gate for this resource", or names their storefront.
disable-model-invocation: true
---

# jah-storefront-publisher

Draft one product page on the user's store. Free resources get an email gate. Paid resources get the store's
checkout. The page stays a draft (or hidden) until the user reads it and says go.

## Settings

Read `~/.claude/storefront.json`. If it is missing, run "Detect the store" below, then save it. It holds no
secrets:

```json
{
  "store_url": "https://your-store.example.com",
  "platform": "stan | beacons | kit | gumroad | shopify | custom",
  "admin_url": "https://the-page-where-you-add-products",
  "default_gate": "email",
  "upsell": { "on": false, "text": "", "url": "" },
  "runs_folder": "~/storefront-runs"
}
```

- `upsell`: an optional offer of the user's own shown after signup or checkout. Off by default.
- If the platform needs an API key (only the Shopify API route below), refer to it by name, for example
  `SHOPIFY_ADMIN_TOKEN`, stored in a `.env` file the user fills in. Never ask for the value in chat. See
  jah-secrets-workflow.

## Inputs

Ask only for what is missing:

- Title and a short description (two or three sentences).
- The resource: a file path, a PDF, or a link to where it is hosted.
- Price: `0` or `free` for a free resource, else a number.
- Cover image (optional). Never use a real person's face without permission.
- Gate: email (default) or email plus phone, for free resources.

## Detect the store (first run only)

1. Open `store_url` in the user's signed-in browser (for example with
   [Claude in Chrome](https://code.claude.com/docs/en/chrome)).
2. Look for the platform's signs: page scripts, the footer, and the address pattern.
3. If it is not clear, ask the user which platform it is. Save the answer.

## Draft the page, by platform

The default route for every platform is the user's own browser, signed in to the store's admin. Take a
screenshot and find each control by its label, since layouts change.

| Platform | Route |
|---|---|
| Stan Store | Admin, add a product, choose a digital download or lead magnet, fill the form, save without publishing. |
| Beacons | Store, add a product or a lead magnet block, fill it, keep it hidden. |
| Kit | Products, new product, fill it, keep it unpublished. A free resource can be an incentive form instead. |
| Gumroad | New product, fill it, leave it unpublished. |
| Shopify | Products, add a digital product as a draft. Or the Shopify Admin API with `SHOPIFY_ADMIN_TOKEN`. |
| Custom site | Work in the site's own project folder: add the page or content file, run it locally, show the preview. Do not deploy. |

Rules for every route:

- **Free:** turn on the platform's email capture. Add phone only if the user asked.
- **Paid:** use the platform's own checkout. For a custom site, ask the user to create a Stripe Payment Link
  in the [Stripe dashboard](https://dashboard.stripe.com) (test mode first) and paste the link, not a key.
- **Delivery:** use the platform's own delivery email. If it has none, tell the user which email tool step
  they need to add, and list it as a to-do.
- **Upsell:** add the upsell text and link only if `upsell.on` is true.
- File uploads: most browser tools cannot pick files from the user's disk. Name the exact file and wait while
  the user picks it.

## Show it and wait

Show the user: the preview link or a screenshot, title, description, price, gate, delivery, upsell. Then ask:
"Reply go to publish this page." Do not publish, change visibility, or deploy until the user says go.

## Save a run note

Write `<runs_folder>/<date>-<slug>.md` with: platform, page title, price, gate, preview link, status
(draft or live) and any to-dos.

## Rules

- One page per run.
- Never publish, deploy or change a live price without the user's go.
- Never print a key, a payment secret or a customer's data.
- Never edit or delete an existing product unless the user names it.
