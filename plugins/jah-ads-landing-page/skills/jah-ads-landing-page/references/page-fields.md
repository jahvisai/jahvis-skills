# page.json fields

`landing/page.json` in the ads folder (in a staged folder: `2-creative/<dated batch>/landing/`). Start from `build_page.py init`. Plain JSON.

| Key | Meaning |
|---|---|
| `template`, `style` | one of the eleven ids (quote, visit, quiz, trial, consult, product, saas, event, voucher, donate, app), and `a` or `b` |
| `sample` | `true` only for library samples. A real build with `true` stops. |
| `meta` | `title`, `description` |
| `brand` | `name`, `phone`, `privacy_url`, `address` (advertiser.json, or an old client.json, fills gaps) |
| `sticky` | `{"mode": "phone"|"cta"|"both", "label": "..."}` |
| `flow` | `layout` (`inline` or `steps`), `steps` (list), `contact` (title, button, consent text) |
| `routing` | `default`, `rules` (see below). `require_phone` makes the phone required. |
| `thank_you` | `default` and one entry per thank-you page key (`urgent`, ...): `headline`, `text`, `steps` |
| `sections` | list of components, first is `hero.*` (see `library/components.md`) |

Steps: `{id, type: choice|text|select, q, options: [{v, l, sub}], show_if: {q, eq|in|not_in}, error}`.

Routing rule: `{name, if: [{q, eq|in|not_in}], route: {redirect, inbox, lead_event}}`. `redirect` is a path on your site (`/thank-you/urgent`) or an `https://` address. The first matching rule wins. Questions and options named in a rule must exist (checked). `lead_event: false` saves the lead and sends no Lead.

Images: `{"file": "brand/photos/hero.jpg", "alt": "...", "focus": "50% 40%"}` for the advertiser's own file, or `{"name": "visit-hero"}` for a library sample (samples only).

Proof (reviews, stats, badges) needs a `source` on a real build. No source, no proof.

## Added fields

| Key | Meaning |
|---|---|
| `event` | `{name, value, currency, amount_param}`. `name` must be one the template allows (see its `template.json`). `Purchase`, `Donate`, `Subscribe`, `AddPaymentInfo` stop the build. `value` is a number you really know; for `donate` the amounts come from the amount step. |
| `theme` | `{accent, accent_ink, bg, ink, ...}` as `#rrggbb`. Wins over the brand colors. Contrast is still checked. |
| `use_brand_colors` | `false` keeps the template palette. |
| `flow.contact.sms_consent` | `true` or your own wording. Needs a phone field and the words STOP. Never pre-ticked, never required. |
| `checkout_url` | `product`: https link for the buy button (browser click event only). |
| `stores` / hero `stores` | `app`: store buttons, `https://` only. |
| funds section | `donate`: items with `pct` that add to 100 and a named `source`. |

Brand design: `advertiser.json` `brand.design` first (`palette` by job, `mode` light or dark, `fonts` by job), then `brand/brand.json`, then `brand.colors` as `["#primary", "#accent"]` (or `{primary, accent, ink, bg}`) in advertiser.json or an old client.json. Design brief: `landing/design-brief.json` with `audience`, `feeling` (calm, bold, warm, precise, playful, serious), `signature {kind: promise|number|quote, text, source}`, `must_be_real` (photo, price, reviews, address, phone).
