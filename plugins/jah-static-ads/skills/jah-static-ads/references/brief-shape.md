# What the skill reads from brief.json

The brief skill writes `brief.json`. This skill reads these keys from each idea:

```json
{"ideas": [{"id": "hero-summit", "name": "Summit hero", "status": "approved", "format": "static",
  "hook": "One bottle. Every trail.", "main_point": "",
  "copy": {"primary_texts": ["..."], "headlines": ["27 characters or fewer"], "descriptions": ["..."],
           "cta": "Shop Now", "on_image_line": "One bottle. Every *trail*."}}]}
```

An idea is used only when `status` is `approved` and `format` is `static`, and only when `learns_from` names a pick in `picked.md`
(`{"pick": "<pick id>"}`, or the pick's `ad_id`). An empty or unknown `learns_from` stops plan, choose and render. The `id` becomes the
folder name under the creative folder (a staged folder: `2-creative/<batch>/drafts/<id>/`).

The batch says what it tests, at the top of `brief.json`: `"test": "hook"` (same picture, new words) or `"test": "angle"` (a new idea).

The words on the image come from `copy.on_image_line` (or `hook`). `copy.button_text` is the words on the picture's button
(for example "Join the sprint"); `copy.cta` is Meta's button name (Book Now becomes BOOK_TRAVEL, Learn More becomes LEARN_MORE).
When `button_text` is blank, the picture shows the `cta` words. Headline length: warn and fail limits come from the defaults
(`headline_warn_chars`, `headline_max_chars`; `rules.md` can change them).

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
- `name_card`: `true` draws the name and role card on the `founder` layout. Left out, no card is drawn.
- `shot.compose`: where the product or the person sits so the words have room. One of `right`, `left`, `low`, `high`, `centre`, or per size `{"4x5": "right", "9x16": "low"}`. Each layout has a sensible default. For a person the prompt names the part of the frame that must stay empty (in 9:16 that part sits between 12% and 66% of the height, because the app covers the rest), and the render puts the words there.
- `shot.closeup`: true for a planned close-up. The whole-product rule and the cut-off check are skipped.
- `shot.use_tall`: true to make only the tall 9:16 picture and use it for every size (for a layout that crops hard).
- `shot.scene`: one plain sentence for the scene. Never ask for words, results, customers or a before and after.
- `shot.refs`: the reference photos (from `brand/references/pack.json`) the picture is made from.
- `shot.needs_product`: true when the product is in the picture. Then a product reference is required.
- `shot.person`: `{"type": "none"}`, `{"type": "ai", "role": "hiker"}` (a made-up person, never your customer, reviewer, founder or staff) or `{"type": "real", "name": "...", "role": "..."}`: a real person listed in advertiser.json `people`, made from their own reference photos. A written OK in the photos folder's `consent/` is needed only when `rules.md` switches it on, and then on top of the list, never in place of it. `"stand_in": "a woman in her forties at a desk"` makes step one a described stand-in; step two (`generate --person-pass`) puts the real person in.
- `shot.words`: words that may appear inside the picture (a mug print, a sign), each one quoted in the prompt. Leave it empty: the ad's words are set in code.
- `shot.symbols`: shapes to draw (`"a checkmark"`), named as symbols, never as words. `shot.logo_corner`: the corner kept empty for the real logo (default `top-left`).
- `needs_product` with no product photo is allowed: the product is drawn from the scene text, unless `rules.md` says "Product only from a real photo of it: yes".
- `sub`: the one supporting line. It is drawn only when you write it here or in `copy.sub`. The idea's `main_point`, hook notes and rule text are planning notes and are never drawn on the ad.
- `button`: `false` leaves the button off this ad (looks that have a button row).
- `logo`: `false` leaves the logo off this ad. The `sentence-card` style shows the logo only when this is `true`.
- `screens`: for the `screens-row` and `labelled-screens` styles, the real screenshots to show: `["brand/references/a.png", ...]` or `[{"file": "brand/references/a.png", "label": "Classroom"}, ...]`.
- `route`: `photoshoot` (default for a person, product or scene), `native` or `card`. `route_reason`: required for `card` unless the pick is a text card. See `routes.md`.
- `spec`: the picked winner in words, for the photoshoot route: `{"subject", "framing", "light", "words_at", "why_it_works"}`. Never the winner's picture.
- `variants`: a list of overrides, each `{"id": "b", "copy": {...}, "layout": "...", "edit": {"keep": [...], "change": "..."}}`. Each becomes its own concept (`<id>--b`) that reuses the master picture; `edit` makes a hook test edit of the approved picture. `ads.py sheet --variants <id>` shows them side by side.
- Other copy fields: `kicker`, `sub` (drawn in every layout), `items`, `item_sources` (an item mapped to a line of your offer or proof, word for word), `badge`, `compare`, `cta_sub`, `footer`, `proof`, `quote_by`, `stat`, `stat_label`, `source`, `source_url`, `thread`, `problem`, `fix`, `pins`, `notifications`, `post`, `quote`, `person_name`, `calendar` (`{"year", "month", "day"}`).
- Every number, price, percent, count or date on the picture (button and both compare columns too) must be in one line of your offer, proof or facts, with the same unit and the same word after it ("212 members", not "212 writers"). Every checklist or feature line must use words from them or map to one in `item_sources`.
- `photo`: use a real client photo as is, with `"photo_source": "client"` (no picture is generated).
- `before_after`: `{before, after, who, date, consent, policy_checked}` for the before-after style. Real photos only.
