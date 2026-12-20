# What the skill reads from brief.json

The brief skill writes `brief.json`. This skill reads these keys from each idea:

```json
{"ideas": [{"id": "hero-summit", "name": "Summit hero", "status": "approved", "format": "static",
  "hook": "One bottle. Every trail.", "main_point": "",
  "copy": {"primary_texts": ["..."], "headlines": ["27 characters or fewer"], "descriptions": ["..."],
           "cta": "Shop Now", "on_image_line": "One bottle. Every *trail*."}}]}
```

An idea is used only when `status` is `approved` and `format` is `static`. The `id` becomes the folder name under `creative/`.
The words on the image come from `copy.on_image_line` (or `hook`). The button label in `copy.cta` is turned into Meta's button name (Book Now becomes BOOK_TRAVEL, Learn More becomes LEARN_MORE).

The brief does not say how an ad should look. Add an optional `static_design` object to an idea:

```json
"static_design": {
  "style": "product-hero",
  "sub": "750 ml insulated steel. 30-day returns.",
  "shot": {"type": "hero", "scene": "The bottle stands on a granite ledge at sunrise.",
           "refs": ["brand/references/bottle-front.jpg"], "needs_product": true,
           "person": {"type": "none"}}
}
```

- `style`: one of the ids in `styles.json` (run `python3 scripts/ads.py styles`). It picks the layout.
- `shot.type`: `hero`, `in_use`, `on_location`, `hands`, `team_at_work`, `flat_lay`, `seasonal` or `scene` (no product).
- `shot.compose`: where the product sits so the words have room. One of `right`, `low`, `high`, `centre`, or per size `{"4x5": "right", "9x16": "low"}`. Each layout has a sensible default.
- `shot.closeup`: true for a planned close-up. The whole-product rule and the cut-off check are skipped.
- `shot.use_tall`: true to make only the tall 9:16 picture and use it for every size (for a layout that crops hard).
- `shot.scene`: one plain sentence for the scene. Never ask for words, results, customers or a before and after.
- `shot.refs`: the reference photos (from `brand/references/pack.json`) the picture is made from.
- `shot.needs_product`: true when the product is in the picture. Then a product reference is required.
- `shot.person`: `{"type": "none"}`, `{"type": "ai", "role": "hiker"}` (a made-up person, never your customer or staff) or `{"type": "real", "name": "...", "role": "..."}` (needs a written OK in `brand/references/consent/`).
- Other copy fields: `kicker`, `sub`, `items`, `badge`, `compare`, `cta_sub`, `footer`, `proof`, `quote_by`, `stat`, `source`, `source_url`, `thread`, `problem`, `fix`.
- `photo`: use a real client photo as is, with `"photo_source": "client"` (no picture is generated).
- `before_after`: `{before, after, who, date, consent, policy_checked}` for the before-after style. Real photos only.
