# The three routes

Every idea is built one of three ways, saved as `static_design.route`. `choose` names the route from the pick first, the reference pack second, and the points table only to break a tie.

| Route | When | What makes the picture |
|---|---|---|
| `photoshoot` | The default for any ad with a person, a product or a scene | A realistic, studio-quality picture made by AI from your reference images. Words are set in code on top. |
| `native` | The pick reads as a normal post or screen | A notes list, calendar, message thread, lock screen, pinned post, founder post, dashboard or member win, drawn in code with your brand. |
| `card` | Last choice: only when the pick is itself a text card, or you ask for one | Words on brand colors. Needs `route_reason`. |

Nothing real on file never drops an idea to a card: the picture is generated.

## Photoshoot

### 1. Write the winner in words (the spec)

Before any prompt, write a short spec of the picked ad in `static_design.spec`: the subject, the framing, the light, where the words sit and what makes it work. The competitor's picture itself is never sent to an image model, and the script refuses a reference from the research folder. Build a new prompt with your own colors, words, offer and photos. Never carry over their logo, name, faces, exact words, numbers, claims or product shots.

### 2. The prompt recipe (the script builds it the same way every time)

1. The shape named at the start ("Shape: 4:5.") and again at the end.
2. A constraints block: render only what is described.
3. Every word allowed in the picture in quotes (`shot.words`). Usually none: the ad's words are set in code.
4. The layout in thirds: where the subject sits and which third stays clear for the words.
5. One corner kept empty: the real logo is placed there in code. A logo is never generated.
6. A symbol named as a symbol ("a checkmark, drawn as a shape"), never as a word.
7. The guard list: no words or logos drawn by the model, no extra fingers or warped hands, no invented brand marks, keep the person's likeness from the reference photos, keep the product's shape and label.

### 3. Master, then variants

`generate --master` makes ONE picture. Check it, word by word if it has any words. After a yes, `generate --variants` makes the other shapes from that master. An approved picture is never made again.

### 4. Words in the picture

Every picture is checked letter by letter before anyone sees it (`likeness --fail words`). After two failed tries on words, the picture is made with no words and code sets them. The count is kept in the idea's `likeness.json` (`text_fails`).

### 5. A real person, in two steps

1. **Design.** The first picture uses a described stand-in (`shot.person.stand_in`). The person says yes to the design from the preview, not from the bare picture. After `likeness --pass`, run `ads.py render --idea <id> --preview`: it draws the stand-in inside the layout with the words, stamps PREVIEW, STAND-IN across the picture and saves it as `<size>.preview.png`. A preview is only for looking. The launch step and the check take only `<size>.png` from a real render, so a preview is never launched (a preview file that was renamed is refused too: it carries the PREVIEW mark inside). The person picks the design they like; their yes is `likeness --confirm "Their Name"`.
2. **Person pass.** `generate --person-pass --photo-ok "Their Name"` sends two pictures in this order: the picked design, then the person's real reference photo, with the instruction to match the photo exactly. Two tries at most.

Ask once before a person's photo is sent to an image service (`--photo-ok`). Only that person judges their likeness (`likeness --confirm "Their Name"`). Anyone else's face needs that person's own yes. A real photo can be composited in instead when exact likeness matters: that is your choice, not a rule.

### 6. Hook tests are edits

A hook test keeps the approved picture and changes one thing: a variant with `edit.keep` (what must stay exactly) and `edit.change`. It sends one reference (version 1), and version 1 stays untouched. An angle test is a new idea with its own pick.

### 7. Compare with the real thing

Open `compare-N.png` (your reference photos on the left, the new picture on the right) and record pass or fail. A missing real photo does not block a picture; it just means there is nothing to compare the product against, so look harder.

## Native looks

All drawn in code with your brand colors and fonts. The backgrounds run the full height of 9:16; the words stay in the safe box.

| Layout | Fields | Notes |
|---|---|---|
| `notes` | headline, `items`, `sub` | A phone notes page with a checklist. |
| `calendar` | headline, `calendar` `{year, month, day}`, `sub` | The day must be a real date from `offer.deadline` or `reason_to_act`. |
| `pinned` | headline, `photo`, `pins`, `kicker`, `sub` | A photo with a pinned label and a post card. |
| `messages` | headline, `thread` `[{from: them or us, text}]`, `thread_title` | A message thread, exact words set in code. Marked as an illustration, never a real customer. |
| `lockscreen` | headline, `notifications` `[{app, title, text}]` | A phone lock screen with notifications set in code. |
| `founder-post` | headline, `post` (long first-person text), `photo` or a photoshoot of the listed founder | The founder must be listed in `people`. |
| `dashboard` | headline, `photo` (a real screenshot), `kicker`, `sub`, the button | The screenshot must be real (kind screenshot), never AI. The whole screenshot shows in a window frame under the words; the logo and the button sit in a row under the frame. `photo_focus` crops it, only when you set it. A render fails if the logo or any words sit on the screenshot. |
| `screens-row` | headline, `screens` (2 to 5 real screenshot files), `kicker`, `sub`, the button | Real screenshots only (each listed in the pack as kind screenshot or result), side by side, the middle one largest. |
| `labelled-screens` | headline, `screens` (2 or 3 of `{"file", "label"}`), `kicker`, `sub`, the button | Real screenshots only (each listed in the pack as kind screenshot or result). Each label is one or two short words, and its words must be in your offer or proof, like a list line. |
| `member-win` | headline, `quote`, `person_name` | The quote is copied from proof word for word; the name only if the proof line has it. |

The `compare` look from older add-ons was not ported: the existing `compare` layout already shows the usual way against yours.

## The band under the 9:16 safe box

Reels covers the bottom 35% of a 9:16 ad, so nothing a person must read goes there. It is never left flat either. The render adds a decorative band: your own photo (a place, product, service or team photo from the photos folder, with no named person) faded into the color the card ends with, or, with no photo, the brand's own background carried down with one soft glow in the primary color. No shapes are drawn there, because a ring or a dot in the accent color reads as clip art on most brands. A brand that wants the drawn pattern (an accent ring and dot, and a large outline echo of the price, stat, quote mark or highlighted word) asks for it with `brand.design.pattern: "rings"` in `advertiser.json`. A photo layout or a native screen that already runs the full height counts as its own band. A 9:16 render without a band fails with "9x16: the band under the safe box is empty". 1x1 and 4x5 have no band.
