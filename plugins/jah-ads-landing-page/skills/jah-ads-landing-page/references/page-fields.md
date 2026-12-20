# page.json fields

`landing/page.json` in the client folder. Start from `build_page.py init`. Plain JSON.

| Key | Meaning |
|---|---|
| `template`, `style` | one of the nine ids, and `a` or `b` |
| `sample` | `true` only for library samples. A real build with `true` stops. |
| `meta` | `title`, `description` |
| `brand` | `name`, `phone`, `privacy_url`, `address` (client.json fills gaps) |
| `sticky` | `{"mode": "phone"|"cta"|"both", "label": "..."}` |
| `flow` | `layout` (`inline` or `steps`), `steps` (list), `contact` (title, button, consent text) |
| `routing` | `default`, `rules` (see below). `require_phone` makes the phone required. |
| `thank_you` | `default` and one entry per thank-you page key (`urgent`, ...): `headline`, `text`, `steps` |
| `sections` | list of components, first is `hero.*` (see `library/components.md`) |

Steps: `{id, type: choice|text|select, q, options: [{v, l, sub}], show_if: {q, eq|in|not_in}, error}`.

Routing rule: `{name, if: [{q, eq|in|not_in}], route: {redirect, inbox, lead_event}}`. `redirect` is a path on your site (`/thank-you/urgent`) or an `https://` address. The first matching rule wins. Questions and options named in a rule must exist (checked). `lead_event: false` saves the lead and sends no Lead.

Images: `{"file": "brand/photos/hero.jpg", "alt": "...", "focus": "50% 40%"}` for the client's own file, or `{"name": "visit-hero"}` for a library sample (samples only).

Proof (reviews, stats, badges) needs a `source` on a real build. No source, no proof.
