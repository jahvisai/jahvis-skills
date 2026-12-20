# Layouts and fields

Each `creative/<idea>/concept.json` has `layout`, `copy`, an optional `photo`, and an `ad` block for the launch sheet.

Copy fields (all optional except `headline`). Wrap a word in `*stars*` to color it with the accent color.

- `headline`: the promise. Same promise as the primary text.
- `kicker`: a small line above the headline (who it is for, or a date).
- `sub`: one supporting line. In `checklist` it is the last highlighted line.
- `items`: a list of short lines with check marks (`offer`, `checklist`).
- `badge`: `{top, big, bottom}` a price or offer tag (`offer`, `split`).
- `quote_by`, `proof`: for `review`. `headline` is the quote. `proof` is one line from `client.json` `offer.proof`, and the quote must be inside one of those lines too.
- `compare`: `{left_title, right_title, left[], right[]}` (`compare`).
- `cta`, `cta_sub`: the button text and a small line under it (a web address or phone number).
- `footer`: small print. Put required disclaimers here.

Layouts (a style in `styles.md` picks one):

- **photo:** a full photo with a dark fade. With a generated scene the words sit at the top. With no photo it draws a brand-color background.
- **split:** photo on top, a brand-color sheet with the words, a round badge on the seam.
- **offer:** the photo tinted in the brand color (a generated scene keeps the product clear): headline, check list, price tag, button.
- **review:** a quote card and a proof line. Needs `offer.proof` in `client.json`.
- **checklist:** a white card of check items over a washed-out photo.
- **compare:** two columns, "the usual way" against yours, under a photo.
- **stat:** one huge number (`copy.stat`), what it means (`headline`) and the printed source (`copy.source`, `copy.source_url`). Refused without a source.
- **thread:** a drawn phone card with chat bubbles (`copy.thread`: list of `{from: "them"|"us", text}`), always labelled as an illustration. A customer bubble cannot praise you.
- **problemfix:** `copy.problem` and `copy.fix` in two cards with an arrow.
- **native:** a casual phone-photo look: the photo fills the frame, one plain white caption strip with black text, no accent colour, no button.
- **editorial:** a product hero. A serif headline with one italic word, a thin rule and a text link, on a fade over the photo. Plan the bottle in the right third (4:5) or low (9:16). Needs the product box.
- **typeled:** a bold type-led ad. A solid brand-color block with huge condensed capitals and a square button; the photo fills the rest edge to edge (right half in 4:5 and 1:1, the lower 60% in 9:16). Needs the product box.
- **callout:** a light headline plus up to three numbered call-outs (`copy.callouts`: list of `{text, at: [x, y]}`, where `at` is a point inside the product box as a fraction) joined to the product by thin lines with a dot. Needs the product box.
- **founder:** a real photo of a real person, a name card (`person_name`, `person_role`). Needs their written OK.
- **beforeafter:** two real photos side by side. Needs the `before_after` block, a written OK and a policy check. Never made with AI.

`ad` block: `primary_texts[]` (first one 125 characters or less, Instagram cuts after that), `headlines[]` (27 characters or less), `descriptions[]`, `cta` (a Meta button name such as `LEARN_MORE`, `SIGN_UP`, `LEARN_MORE`, `CONTACT_US`, `GET_QUOTE`, `APPLY_NOW`).

Needs-the-box layouts (`editorial`, `typeled`, `callout`) and any AI product picture: run `ads.py box` first. Text that touches the box fails the render.

Photo fields: `photo_focus` (which part of the photo stays in view: `"50% 30%"`, or `"zoom@position@zoom point"`, or one per size), `photo_min` (how much height must stay photo, default 0.44), `photo` (a path inside the client folder), `photo_source` (`client`, `ai` or empty; the script sets `ai` and the picture only renders after a confirmed likeness check), `shot` (the scene, references and person for a generated picture: see `brief-shape.md`), `text_top` (`false` puts the words at the bottom even for a generated scene). `photo_by_size` swaps in another photo for one size when no crop works: `{"9x16": "brand/photos/waiting-room.jpg"}`.
