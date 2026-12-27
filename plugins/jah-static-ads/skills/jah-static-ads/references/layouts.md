# Layouts and fields

Each `creative/<idea>/concept.json` has `layout`, `copy`, an optional `photo`, and an `ad` block for the launch sheet.

Copy fields (all optional except `headline`). Wrap a word in `*stars*` to color it with the accent color.

- `headline`: the promise. Same promise as the primary text.
- `kicker`: a small line above the headline (who it is for, or a date).
- `sub`: one supporting line, drawn only when you write it. In `checklist` it is the last highlighted line. A planning note (`main_point`) is never drawn.
- `logo`: `false` leaves the logo off this ad.
- `items`: a list of short lines with check marks (`offer`, `checklist`).
- `badge`: `{top, big, bottom}` a price or offer tag (`offer`, `split`).
- `quote_by`, `proof`: for `review`. `headline` is the quote. `proof` is one line from `client.json` `offer.proof`, and the quote must be inside one of those lines too.
- `compare`: `{left_title, right_title, left[], right[]}` (`compare`).
- `cta`, `cta_sub`: the button text and a small line under it (a web address or phone number).
- `footer`: small print. Put required disclaimers here.

Layouts (a style in `styles.md` picks one):

- **photo:** a full photo with a dark fade. With a generated scene the words sit at the top. With no photo it draws a brand-color background.
- **split:** photo on top, a brand-color sheet with the words, a round badge on the seam.
- **offer:** the photo tinted in the brand color (a generated scene keeps the product clear): headline, check list, price tag, button. With no photo it is a plain card: the brand color on a light brand, the brand's own dark background on a dark brand.
- **sentence:** one centred sentence on the brand background. `sub`, a button (`button_text` in the idea's copy) and the logo (`logo: true`) are drawn only when asked for.
- **review:** a quote card and a proof line. Needs `offer.proof` in `client.json`.
- **checklist:** a white card of check items over a washed-out photo.
- **compare:** two columns, "the usual way" against yours, under a photo.
- **stat:** one huge number (`copy.stat`), what it means (`headline`) and the printed source (`copy.source`, `copy.source_url`). Refused without a source, and the number must also be in your offer, proof or facts.
- **thread:** a drawn phone card with chat bubbles (`copy.thread`: list of `{from: "them"|"us", text}`), always labelled as an illustration. A customer bubble cannot praise you.
- **problemfix:** `copy.problem` and `copy.fix` in two cards with an arrow.
- **native:** a casual phone-photo look: the photo fills the frame, one plain white caption strip with black text, no accent colour, no button.
- **editorial:** a product hero. A serif headline with one italic word, a thin rule and a text link, on a fade over the photo. Plan the bottle in the right third (4:5) or low (9:16). Needs the product box.
- **typeled:** a bold type-led ad. A solid brand-color block with huge condensed capitals and a square button; the photo fills the rest edge to edge (right half in 4:5 and 1:1, the lower 60% in 9:16). Needs the product box.
- **callout:** a light headline plus up to three numbered call-outs (`copy.callouts`: list of `{text, at: [x, y]}`, where `at` is a point inside the product box as a fraction) joined to the product by thin lines with a dot. Needs the product box. Until a picture has its box (no picture yet, or nobody ran `ads.py box`), the same facts are drawn as a numbered list under the headline, with no lines.
- **founder:** a real photo of a real person. Needs their written OK. The name card (name and role) is drawn only when the idea asks for it: `static_design.name_card: true`. It is off by default.
- **beforeafter:** two real photos side by side. Needs the `before_after` block, a written OK and a policy check. Never made with AI.

`ad` block: `primary_texts[]` (first one 125 characters or less, Instagram cuts after that), `headlines[]` (27 characters or less), `descriptions[]`, `cta` (a Meta button name such as `LEARN_MORE`, `SIGN_UP`, `CONTACT_US`, `GET_QUOTE`, `APPLY_NOW`).

Needs-the-box layouts (`editorial`, `typeled`, `callout`) and any AI product picture: run `ads.py box` first. Text that touches the box fails the render.

## Words beside a person

A generated picture of a person under the `photo`, `offer` or `founder` layout needs to know where the person is. `generate` guesses it when the background is plain. Check the guess, or mark it yourself:

- `ads.py box --idea <id> --size 4x5 --auto` guesses the boxes and saves `box-N-4x5.png`. Open it: the pink frames must cover the head, face, hands and body, and the product when the person holds one.
- `ads.py box --idea <id> --size 4x5 --box 0.1,0.2,0.45,0.6;0.05,0.6,0.5,1` gives the boxes by hand, as fractions of the picture, with `;` between boxes. Use this on a busy background, or to mark only the face and hands so words may sit on a plain shirt.
- `likeness --pass` and a real render both stop until every picture of that attempt has its boxes.

The render then puts the whole text block in the largest empty space beside the person. It prefers the side the shot was planned for: `spec.words_at` first, then the opposite of `shot.compose`. It works out the crop for each shape, so the head is never cut and the empty side stays in the frame. Under the words it lays a soft dark panel. The rest of the picture, and the person, keep their full brightness. The offer look draws no color band over a photo on a dark brand.

When the empty space is a band above or under the person (a person who fills the top of a tall picture, for example), the logo moves beside the button so the headline keeps its normal size. If the band is still too short, the render stops with one line that says how tall the band has to be and where the person has to end. In 9:16 the app covers everything below 65% of the height, so the person has to end well above that: the image prompt now says so.

Before `generate --variants`, the 1x1 and 4x5 shapes are cut from the tall master. A preview picks the cut that keeps the head and the empty space. When no cut can, that shape is skipped with one line ("needs its own picture"), not failed: make the other shapes with `generate --variants` after the person's yes.

In a narrow column beside a person the headline gives up some size to sit on two lines instead of three.

A size fails when the words touch a box, when the frame would cut the head, or when there is no empty space big enough ("there is no empty space beside the person"). The fix is a picture made for that shape (`generate --variants`), fewer words, or a new picture with more empty space. A real photo with no boxes keeps the old behavior: the whole picture is darkened a step when the words are hard to read.

Photo fields: `photo_focus` (which part of the photo stays in view: `"50% 30%"`, or `"zoom@position@zoom point"`, or one per size), `photo_min` (how much height must stay photo, default 0.44), `photo` (a path inside the client folder), `photo_source` (`client`, `ai` or empty; the script sets `ai` and the picture only renders after a confirmed likeness check), `shot` (the scene, references and person for a generated picture: see `brief-shape.md`), `text_top` (`false` puts the words at the bottom even for a generated scene). `photo_by_size` swaps in another photo for one size when no crop works: `{"9x16": "brand/photos/waiting-room.jpg"}`.
