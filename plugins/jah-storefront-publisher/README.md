# jah-storefront-publisher

Draft a product page on your own store for one finished resource. Free resources get an email gate, paid ones
get checkout, and nothing goes live until you say go.

![Example session: drafting the Invoice Reminder Kit page](assets/demo.svg)

## What it produces

- A draft (hidden) product page on your store: title, description, price, cover, and the file or link.
- An email gate for a free resource, or your store's checkout for a paid one.
- A run note in `~/storefront-runs/` with the platform, price, preview link, status and to-dos.

![Mock of a drafted product page with a price and checkout button](assets/product-page.png)

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Your guide, kit or PDF is finished and people have nowhere to get it.
- You want a free lead magnet behind an email signup.
- You want a paid page drafted so you only check it and say go.

Skip it before the resource exists, and for Skool lessons (use jah-skool-push).

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-storefront-publisher/` | You finish resources in many projects and sell them from one store. |
| Project | `<your-store-project>/.claude/skills/jah-storefront-publisher/` | Your store is a custom site with its own project folder. Commit the folder. |

Recommendation: install it **globally**. One store, fed by resources from every project.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-storefront-publisher skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-storefront-publisher/skills/jah-storefront-publisher) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-storefront-publisher/skills/jah-storefront-publisher ~/.claude/skills/
```

Run it with `/jah-storefront-publisher`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-storefront-publisher@jahvis-skills
```

Run it with `/jah-storefront-publisher:jah-storefront-publisher`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-storefront-publisher`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- Your own store, signed in, in a browser Claude can drive, such as
  [Claude in Chrome](https://code.claude.com/docs/en/chrome). It works with Stan Store, Beacons, Kit, Gumroad,
  Shopify or a custom site.
- A payment account connected to your store, only for paid pages. A custom site uses a
  [Stripe](https://dashboard.stripe.com) Payment Link you make yourself.
- A finished resource: a guide, a kit or a PDF.

On the first run it opens your store, works out the platform, and saves it to `~/.claude/storefront.json`.
That file holds no keys. The skill only runs when you call it by name.

## How to use it

```
/jah-storefront-publisher Draft the product page for my Invoice Reminder Kit at the price I give you: 27. Do not publish. Show me the page and wait for my OK.
```

1. It reads your store settings, or detects the store on the first run.
2. It drafts the page in your store admin and asks you to pick any file in the file window.
3. It shows you the draft: title, copy, price, gate and delivery.
4. You reply `go` to publish, or tell it what to fix.

Other prompts:

- `/jah-storefront-publisher Draft the same page as a free resource with an email gate and no checkout. Do not publish.`
- `/jah-storefront-publisher Draft a free page for my checklist PDF with an email and phone gate.`

## Customize it

Edit `~/.claude/storefront.json`:

- **Your store:** `store_url`, `platform` and `admin_url`.
- **Your gate:** `default_gate` (`email` or `email+phone`).
- **Your upsell:** set `upsell.on` to `true` and add your own `text` and `url` to show an offer after signup
  or checkout. It is off by default.
- **Your run notes:** `runs_folder` (default `~/storefront-runs`).

Edit `SKILL.md` in your copy to add a platform that is not in the table, or to change the steps for yours.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-storefront-publisher` does not appear | Check the folder is `~/.claude/skills/jah-storefront-publisher/SKILL.md`, then run `/reload-skills` or start a new session. |
| It picked the wrong platform | Fix `platform` in `~/.claude/storefront.json`, or delete the file to detect again. |
| It cannot reach the store admin | You are not signed in in the browser Claude controls. Sign in, then run it again. |
| It waits on a file window | Browser tools cannot pick files from your disk. Pick the file it names. |
| Paid page has no checkout | Connect a payment account in your store's settings first, then run it again. |

Limit: it drafts through your browser, so store layout changes can slow it down. It never publishes, deploys or
changes a live price without your go.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
