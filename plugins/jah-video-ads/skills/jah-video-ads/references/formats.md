# Formats, beat sheets and shot lists

The choose step names the format. Pick the length. `plan` builds the beats from `formats.json`. Every format ends on an end card (the cta scene, at least 2 seconds) and every scene has a caption.

| Format | Use it when | Needs | Never |
|---|---|---|---|
| ugc-presenter | A person-to-camera feel, phone style | A presenter still (made-up person, or a real person listed in advertiser.json people) and the product reference photos | Pose the presenter as a customer, or say "I used it" |
| product-demo | A physical product or app with real features | 2 to 4 product photos and a list of product facts | Show the product doing something not in the facts |
| problem-fix | The buyer's pain is the strongest hook | The pain in the buyer's own words (research.md) | Invent numbers or show a before and after of a body |
| founder-talk | The owner or team is the proof | The listed person's own phone clips, or an AI photoshoot made from their reference photos | Pose an invented person as the founder |
| how-it-works | A service with steps | The real steps and the real end result | Skip a step the business really does |
| offer | A real price, date or limit | The offer exactly as in advertiser.json (or an old client.json) | A deadline that is not real |
| unboxing | A product people hold | Photos of the real box and contents | Show contents that are not in the box |
| before-after | Only where policy allows | A real pair from the advertiser, with permission from the person shown | Generate either side. Weight-loss, wrinkle, filler: not allowed |
| product-in-hand | People want to see size and feel | 2 to 4 product photos and one true action | Let the hand do something the product cannot do |
| product-film | The look sells it and the price is about $150 or more | 3 or more sharp studio photos | List features |
| service-walkthrough | The real job can be filmed | 4 to 6 upright phone clips and a written OK | Fill gaps with AI pictures of the work |
| real-customer | A real customer agreed to be in an ad | Their clip or exact words, a proof file and a permission file | Use AI for the person, the voice or the words |
| app-demo | You sell software | A screen recording with sample data | Show an AI-drawn screen |
| text-motion | Cheapest: no AI video | A clean studio photo (for the cut-out), colors, font | A claim not in the brief |

## Beat sheet by length

Every format keeps the order: hook, the middle beats, end card. What changes is how many middle beats fit.

| Length | Beats | Seconds, for example (product-demo) |
|---|---|---|
| 6 s | hook, one point, end card | 2 / 2 / 2 |
| 15 s | hook, 2 or 3 points, offer, end card | 3 / 3.5 / 3 / 2.5 / 3 |
| 30 s | hook, 4 or 5 points, setting or proof, offer, end card | 3 / 4 / 4 / 4 / 4 / 4 / 4 / 3 |

A scene runs 1 to 8 seconds. In a 30 second ad change the picture or the motion at least every 4 seconds.

## Shot list

`plan` writes one row per scene into `video.json`: the id, the words (`title`, `spoken`, `caption`), the still prompt, the motion, the seconds. Add `claim` to each scene that shows the product (one of the product facts) and `media` once the still is approved. Print the shot list for the advertiser by reading `video.json`; the shot list has no hidden parts.

## Prompt patterns

**Still (from references).** Say what to keep, then what is new, then the frame:

`Use the attached photos as the reference: keep the exact same <product> (<color>, <material>, <the one detail people notice>, no logo, no text). Scene: <where, light, action>. Composition: vertical 9:16, the product in the upper middle (center about 38 percent down), calm empty space in the lower third because captions sit there. Natural light, no text, no logos, no watermark, no faces.`

Rules: describe the scene, never re-describe the product (the reference does that); state clothing for any person; name no brand you do not mean (a brand word makes models draw its logo); hands without faces are safer than faces; keep the product in the upper middle so the words never cover it.

**Motion (from an approved still).** One beat per clip, in this order: camera, subject action, light, then what must not change:

`Slow push in, the kettle stays still, a thin curl of steam rises from the spout, warm window light. Keep the product shape, color and details exactly as in the picture. No cuts, no text.`

**Presenter line.** `Medium close-up, <presenter> looks at the camera and says: "<line>". Phone selfie framing, natural light, same look as the still.` The line is exact and short (under 8 words a second beat).

## Format notes

- **ugc-presenter:** the presenter is labeled on screen the whole time. They speak for the business ("we", "our", "this"). A made-up presenter must not look like a real, named person.
- **founder-talk:** cut the person's own clips to the captions; AI is only b-roll of the product, labeled.
- **before-after:** `shows: result` scenes need `result_proof` (the advertiser's real file) and a `category` that is allowed.
- **text-motion:** a `cutout` scene pops the real product in over brand color with a shadow; no AI picture needed.
