# Ad styles library

13 static formats, one section each. Run `python3 scripts/ads.py choose` first: it names the style. Then print only that section with `python3 scripts/ads.py styles --id <id>`.

Every word is drawn by code, never by the image model. Every style renders in 1x1, 4x5 and 9x16 with the safe zones kept clear. Example images are in `examples/styles/` (made-up samples).

## Editorial product hero  (`product-hero`)

- **When it wins:** A product people can hold, a higher price, a buyer who is ready or comparing. Best for a calm, premium feel.
- **Why it works:** One product, one promise, lots of quiet space. A calm magazine look signals quality and lets the product do the selling.
- **Layout:** `editorial`. Serif headline, a thin rule, an italic line and a text link in the empty space beside or above the product. The scene is composed so the product is never under the words.
- **Copy pattern:** One short promise, 4 to 8 words. Optional sub line with one true fact. Link text such as 'Shop the bottle'.
- **Shot prompt pattern:** The [product] stands [where] in [place], [light]. Product on the right third (4:5) or low in the frame (9:16), calm space for words. Show the whole product.
- **Picture:** reference scene
- **Needs:** a product reference photo
- **Rules:** the product comes only from a reference and is compared with the real one
- **Backup:** bold-type for a short fact, or product-hero from a plain real photo of the product (no AI).
- **Example:** `examples/styles/product-hero.jpg`

## Bold type-led ad  (`bold-type`)

- **When it wins:** The benefit is one short true fact (a size, a number, a time) and the buyer has not heard of you yet.
- **Why it works:** When the benefit is one short fact, make the fact the picture. Huge condensed type can be read in a glance at arm's length.
- **Layout:** `typeled`. A solid brand-color block with giant condensed capitals and a square button. The scene fills the rest of the frame edge to edge, with the product in the middle of it.
- **Copy pattern:** Giant words, 2 to 5. A kicker with the fact. One line under it.
- **Shot prompt pattern:** The [product] in [real place of use], whole product in the middle of the frame, rest of the frame busy but not over the product.
- **Picture:** reference scene
- **Needs:** a product reference photo; one short true fact about the product
- **Rules:** the product only does what client.json says it does
- **Backup:** product-hero, or a real photo of the product with no AI picture.
- **Example:** `examples/styles/bold-type.jpg`

## Feature call-outs  (`feature-callout`)

- **When it wins:** A product with parts that matter (cap, body, base) and a buyer who is comparing options.
- **Why it works:** Buyers want proof of what they get. Thin lines from three short facts to the exact parts of the product answer 'what is different about this one' without a paragraph.
- **Layout:** `callout`. The scene with the product in the right third. A light headline, three numbered facts and thin pointer lines that end on the cap, the body and the base.
- **Copy pattern:** A light headline and three true facts, each 2 to 5 words, each pointing at a part.
- **Shot prompt pattern:** The [product] in the right third on a plain, calm surface, whole product visible, parts clearly separate. Draw the product box after generating.
- **Picture:** reference scene
- **Needs:** a product reference photo; three true facts that point at parts of the product
- **Rules:** every call-out is a fact from client.json or the fact sheet
- **Backup:** checklist with the same three facts, or product-hero.
- **Example:** `examples/styles/feature-callout.jpg`

## Offer card  (`offer-card`)

- **When it wins:** The offer is stronger than any photo: a true price, deadline or guarantee. Fast to make and easy to test.
- **Why it works:** Fastest to make and easy to test: only words on a brand color. Good when the offer is stronger than any photo.
- **Layout:** `offer`. Brand-color background, big headline, list, price tag and button. No photo at all.
- **Copy pattern:** Headline = the offer in plain words. Two or three short list lines. A price tag with the exact price. A button.
- **Shot prompt pattern:** None. No picture is made. Pure code.
- **Picture:** none
- **Needs:** a true price, deadline or guarantee in client.json
- **Rules:** the offer words come from client.json
- **Backup:** checklist (same words, with a washed photo behind).
- **Example:** `examples/styles/offer-card.jpg`

## Problem and fix  (`problem-fix`)

- **When it wins:** The buyer knows the pain and you can say it in their words. Best for services and software.
- **Why it works:** Naming the pain first stops the right buyer. The fix sits right under it, so the whole story reads in three seconds.
- **Layout:** `problemfix`. A headline, a grey 'problem' card, an arrow, then a brand-color 'fix' card.
- **Copy pattern:** Headline names the situation. Problem: one plain sentence the buyer says. Fix: one sentence that claims only what you really do.
- **Shot prompt pattern:** Optional. A calm place scene with no people and no product, for example: an empty kitchen at dawn. Or no picture.
- **Picture:** none or scene
- **Needs:** a pain your buyers really say, from your research
- **Rules:** the fix claims only what the product really does
- **Backup:** text-thread (the same pain as a question) or checklist.
- **Example:** `examples/styles/problem-fix.jpg`

## Us versus them  (`us-vs-them`)

- **When it wins:** The buyer is comparing options, and you have 2 to 4 differences you can prove.
- **Why it works:** Buyers compare anyway. You do it for them, with differences you can prove, in two short lists.
- **Layout:** `compare`. Two columns: 'the usual way' in grey, yours in brand color, under a faded scene.
- **Copy pattern:** Headline: a plain claim of difference. Left column 'The usual way' 2 to 4 short lines, right column yours, the same count. Never name a competitor.
- **Shot prompt pattern:** Optional. A calm place scene or no picture. Never a competitor's product.
- **Picture:** none or scene
- **Needs:** true differences only
- **Rules:** never name or mock a competitor; compare with 'the usual way'
- **Backup:** checklist of the right-hand column only.
- **Example:** `examples/styles/us-vs-them.jpg`

## Review quote  (`review-quote`)

- **When it wins:** A real review exists, copied word for word, with its source. Best when buyers are comparing or ready.
- **Why it works:** Strangers trust other customers more than they trust you. A real quote with its source is proof.
- **Layout:** `review`. A quote card over a darkened scene, and a proof line with the rating or source.
- **Copy pattern:** Headline = the quote exactly as written. By-line = who and where. Proof line = rating or source, from client.json.
- **Shot prompt pattern:** Optional. A place or product scene with no person (an AI person can never be the reviewer). Or no picture.
- **Picture:** reference scene (no person) or none
- **Needs:** a REAL review, copied word for word into client.json offer.proof
- **Rules:** REAL review only. The script refuses a quote that is not in client.json; no AI person as the reviewer
- **Backup:** stat (a sourced number) or founder (a real person with written OK).
- **Example:** `examples/styles/review-quote.jpg`

## Native phone photo  (`phone-photo`)

- **When it wins:** A product people use with their hands, and a cold buyer. The ad should look like a friend's post.
- **Why it works:** It looks like a friend's post, not an ad, so people do not scroll past by reflex. Plain black on white stays readable on any photo.
- **Layout:** `native`. A casual hand-held shot with almost no design: no logo, no button. One plain caption in a white strip with black text, like Stories text.
- **Copy pattern:** One plain caption in 3 to 8 words, like story text. No logo, no button.
- **Shot prompt pattern:** Hands only, no face, holding or using the [product] in [everyday place], casual phone-photo look, soft daylight, whole product visible.
- **Picture:** reference scene (hands, no face)
- **Needs:** a product reference photo
- **Rules:** no face unless that person gave written OK
- **Backup:** product-hero from a real photo, no AI picture.
- **Example:** `examples/styles/phone-photo.jpg`

## Text-message thread (illustration)  (`text-thread`)

- **When it wins:** The buyer has a real question before booking. A good fit when a doubt (cost, time, insurance) stops people.
- **Why it works:** A question buyers really ask, answered in a few words, removes a doubt before the click.
- **Layout:** `thread`. A drawn phone card with 2 to 4 chat bubbles, and a line that says it is an illustration.
- **Copy pattern:** Headline names the question. 2 to 4 bubbles: the buyer asks, you answer in few words. The answer must be true today.
- **Shot prompt pattern:** None. A drawn chat card, always labelled as an illustration.
- **Picture:** none
- **Needs:** a real question your buyers ask, from your research
- **Rules:** always labelled as an illustration; a customer bubble can ask, never praise you
- **Backup:** problem-fix, with the question as the problem.
- **Example:** `examples/styles/text-thread.jpg`

## Checklist  (`checklist`)

- **When it wins:** The offer is a bundle of true things: what is in the visit, the box or the package. Works for almost any service.
- **Why it works:** A short list of what you get is easy to skim and to compare with other ads.
- **Layout:** `checklist`. A white card with 3 to 5 ticked lines over a washed-out scene.
- **Copy pattern:** Headline: 'What you get' in your words. 3 to 5 items, 2 to 6 words each. One closing line that pays off.
- **Shot prompt pattern:** Optional. A real photo of the place or the work, from brand/ or a reference scene. Or no picture.
- **Picture:** reference scene or none
- **Needs:** 3 to 5 true items
- **Rules:** every item is true today
- **Backup:** offer-card, using the same items.
- **Example:** `examples/styles/checklist.jpg`

## Founder or team photo  (`founder`)

- **When it wins:** A real person with a name and written OK. Best for local services, coaches and cause work.
- **Why it works:** A real person with a name builds trust faster than a logo, especially for local services.
- **Layout:** `founder`. The person's photo, a short statement, and a white name card (name and role).
- **Copy pattern:** A statement in the person's voice, one or two sentences they would say. Name and role card. Nothing they did not say.
- **Shot prompt pattern:** None. It uses the real photo as is. Never an AI picture, never an AI person.
- **Picture:** your real photo of the person
- **Needs:** a real photo of the person; their written OK in brand/references/consent/
- **Rules:** a real face needs written OK, saved in the folder; an AI person can never be the founder or staff
- **Backup:** review-quote, or checklist with no face.
- **Example:** `examples/styles/founder.jpg`

## One number with a source  (`stat`)

- **When it wins:** A number with a named source and an https link, and a cold or problem-aware buyer.
- **Why it works:** One big number stops the scroll. A named source makes it believable.
- **Layout:** `stat`. A huge number, a one-line meaning, and 'Source: ...' printed on the ad.
- **Copy pattern:** The number as written in the source. One line for what it means. 'Source: name, year' is printed on the ad.
- **Shot prompt pattern:** Optional. A calm scene, shown in one colour print behind the number, or no picture.
- **Picture:** none or scene
- **Needs:** a number from a named source and its https link
- **Rules:** the script refuses a stat with no source and link
- **Backup:** problem-fix, saying the same thing in words.
- **Example:** `examples/styles/stat.jpg`

## Before and after (only real, only where allowed)  (`before-after`)

- **When it wins:** Two real photos from a real job, with the client's written OK, in a category where it is allowed (cleaning, repair, landscaping).
- **Why it works:** A real, honest change is the strongest proof there is. A made-up one is a lie.
- **Layout:** `beforeafter`. Two real photos side by side with Before and After tags and a line saying the photos are real.
- **Copy pattern:** Headline: what changed, in plain words. A line that says the photos are real and when they were taken.
- **Shot prompt pattern:** None. Real photos only. Never made or touched up with AI.
- **Picture:** your two REAL photos
- **Needs:** two real client photos; the client's written OK; a check of Meta's live Health and Wellness policy for your category
- **Rules:** never made with AI; refused for weight loss, wrinkles and fillers; refused if client.json says no before and after
- **Backup:** checklist of what was done, or no ad.
- **Example:** `examples/styles/before-after.jpg`
