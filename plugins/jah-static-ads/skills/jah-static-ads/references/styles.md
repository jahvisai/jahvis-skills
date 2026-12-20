# Ad styles library

13 static formats. Each has a reason it works, a layout and an example image (`examples/styles/`, all made-up samples). Words are always drawn by code, never by the image model. Every style renders in 1x1, 4x5 and 9x16 with the safe zones kept clear.

Set a style in `brief.json` under `static_design.style`, or in `concept.json`. `python3 scripts/ads.py styles` prints this list.

## Editorial product hero  (`product-hero`)

- **Why it works:** One product, one promise, lots of quiet space. A calm magazine look signals quality and lets the product do the selling.
- **Layout:** `editorial`. Serif headline, a thin rule, an italic line and a text link in the empty space beside or above the product. The scene is composed so the product is never under the words.
- **Picture:** reference scene
- **Needs:** a product reference photo
- **Rules:** the product comes only from a reference and is compared with the real one
- **Example:** `examples/styles/product-hero.jpg`

## Bold type-led ad  (`bold-type`)

- **Why it works:** When the benefit is one short fact, make the fact the picture. Huge condensed type can be read in a glance at arm's length.
- **Layout:** `typeled`. A solid brand-color block with giant condensed capitals and a square button. The scene fills the rest of the frame edge to edge, with the product in the middle of it.
- **Picture:** reference scene
- **Needs:** a product reference photo; one short true fact about the product
- **Rules:** the product only does what client.json says it does
- **Example:** `examples/styles/bold-type.jpg`

## Feature call-outs  (`feature-callout`)

- **Why it works:** Buyers want proof of what they get. Thin lines from three short facts to the exact parts of the product answer 'what is different about this one' without a paragraph.
- **Layout:** `callout`. The scene with the product in the right third. A light headline, three numbered facts and thin pointer lines that end on the cap, the body and the base.
- **Picture:** reference scene
- **Needs:** a product reference photo; three true facts that point at parts of the product
- **Rules:** every call-out is a fact from client.json or the fact sheet
- **Example:** `examples/styles/feature-callout.jpg`

## Offer card  (`offer-card`)

- **Why it works:** Fastest to make and easy to test: only words on a brand color. Good when the offer is stronger than any photo.
- **Layout:** `offer`. Brand-color background, big headline, list, price tag and button. No photo at all.
- **Picture:** none
- **Needs:** a true price, deadline or guarantee in client.json
- **Rules:** the offer words come from client.json
- **Example:** `examples/styles/offer-card.jpg`

## Problem and fix  (`problem-fix`)

- **Why it works:** Naming the pain first stops the right buyer. The fix sits right under it, so the whole story reads in three seconds.
- **Layout:** `problemfix`. A headline, a grey 'problem' card, an arrow, then a brand-color 'fix' card.
- **Picture:** none or scene
- **Needs:** a pain your buyers really say, from your research
- **Rules:** the fix claims only what the product really does
- **Example:** `examples/styles/problem-fix.jpg`

## Us versus them  (`us-vs-them`)

- **Why it works:** Buyers compare anyway. You do it for them, with differences you can prove, in two short lists.
- **Layout:** `compare`. Two columns: 'the usual way' in grey, yours in brand color, under a faded scene.
- **Picture:** none or scene
- **Needs:** true differences only
- **Rules:** never name or mock a competitor; compare with 'the usual way'
- **Example:** `examples/styles/us-vs-them.jpg`

## Review quote  (`review-quote`)

- **Why it works:** Strangers trust other customers more than they trust you. A real quote with its source is proof.
- **Layout:** `review`. A quote card over a darkened scene, and a proof line with the rating or source.
- **Picture:** reference scene (no person) or none
- **Needs:** a REAL review, copied word for word into client.json offer.proof
- **Rules:** REAL review only. The script refuses a quote that is not in client.json; no AI person as the reviewer
- **Example:** `examples/styles/review-quote.jpg`

## Native phone photo  (`phone-photo`)

- **Why it works:** It looks like a friend's post, not an ad, so people do not scroll past by reflex. Plain black on white stays readable on any photo.
- **Layout:** `native`. A casual hand-held shot with almost no design: no logo, no button. One plain caption in a white strip with black text, like Stories text.
- **Picture:** reference scene (hands, no face)
- **Needs:** a product reference photo
- **Rules:** no face unless that person gave written OK
- **Example:** `examples/styles/phone-photo.jpg`

## Text-message thread (illustration)  (`text-thread`)

- **Why it works:** A question buyers really ask, answered in a few words, removes a doubt before the click.
- **Layout:** `thread`. A drawn phone card with 2 to 4 chat bubbles, and a line that says it is an illustration.
- **Picture:** none
- **Needs:** a real question your buyers ask, from your research
- **Rules:** always labelled as an illustration; a customer bubble can ask, never praise you
- **Example:** `examples/styles/text-thread.jpg`

## Checklist  (`checklist`)

- **Why it works:** A short list of what you get is easy to skim and to compare with other ads.
- **Layout:** `checklist`. A white card with 3 to 5 ticked lines over a washed-out scene.
- **Picture:** reference scene or none
- **Needs:** 3 to 5 true items
- **Rules:** every item is true today
- **Example:** `examples/styles/checklist.jpg`

## Founder or team photo  (`founder`)

- **Why it works:** A real person with a name builds trust faster than a logo, especially for local services.
- **Layout:** `founder`. The person's photo, a short statement, and a white name card (name and role).
- **Picture:** your real photo of the person
- **Needs:** a real photo of the person; their written OK in brand/references/consent/
- **Rules:** a real face needs written OK, saved in the folder; an AI person can never be the founder or staff
- **Example:** `examples/styles/founder.jpg`

## One number with a source  (`stat`)

- **Why it works:** One big number stops the scroll. A named source makes it believable.
- **Layout:** `stat`. A huge number, a one-line meaning, and 'Source: ...' printed on the ad.
- **Picture:** none or scene
- **Needs:** a number from a named source and its https link
- **Rules:** the script refuses a stat with no source and link
- **Example:** `examples/styles/stat.jpg`

## Before and after (only real, only where allowed)  (`before-after`)

- **Why it works:** A real, honest change is the strongest proof there is. A made-up one is a lie.
- **Layout:** `beforeafter`. Two real photos side by side with Before and After tags and a line saying the photos are real.
- **Picture:** your two REAL photos
- **Needs:** two real client photos; the client's written OK; a check of Meta's live Health and Wellness policy for your category
- **Rules:** never made with AI; refused for weight loss, wrinkles and fillers; refused if client.json says no before and after
- **Example:** `examples/styles/before-after.jpg`
