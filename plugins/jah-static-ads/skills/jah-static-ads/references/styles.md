# Ad styles library

24 static formats, one section each, in three routes: photoshoot (an AI or real picture), native (looks like a normal post or screen) and card (a text card, the last choice). Run `python3 scripts/ads.py choose` first: it names the style. Then print only that section with `python3 scripts/ads.py styles --id <id>`.

Every word is drawn by code, never by the image model. Every style renders in 1x1, 4x5 and 9x16 with the safe zones kept clear. Example images are in `examples/styles/` (made-up samples).

## Editorial product hero  (`product-hero`)

- **When it wins:** A product people can hold, a higher price, a buyer who is ready or comparing. Best for a calm, premium feel.
- **Why it works:** One product, one promise, lots of quiet space. A calm magazine look signals quality and lets the product do the selling.
- **Route:** photoshoot
- **Layout:** `editorial`. Serif headline, a thin rule, an italic line and a text link in the empty space beside or above the product. The scene is composed so the product is never under the words.
- **Copy pattern:** One short promise, 4 to 8 words. Optional sub line with one true fact. Link text such as 'Shop the bottle'.
- **Shot prompt pattern:** The [product] stands [where] in [place], [light]. Product on the right third (4:5) or low in the frame (9:16), calm space for words. Show the whole product.
- **Picture:** reference scene
- **Needs:** a product reference photo is best; without one the product is drawn from the scene text, unless your rules.md says product only from a real photo
- **Rules:** the picture is compared with the real product before it is used
- **Backup:** bold-type for a short fact, or product-hero from a plain real photo of the product (no AI).
- **Example:** `examples/styles/product-hero.jpg`

## Bold type-led ad  (`bold-type`)

- **When it wins:** The benefit is one short true fact (a size, a number, a time) and the buyer has not heard of you yet.
- **Why it works:** When the benefit is one short fact, make the fact the picture. Huge condensed type can be read in a glance at arm's length.
- **Route:** photoshoot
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
- **Route:** photoshoot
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
- **Why it works:** Fastest to make and easy to test: only words, no photo. Good when the offer is stronger than any photo.
- **Route:** card
- **Layout:** `offer`. Big headline, list, price tag and button. No photo at all. A light brand gets its brand color as the ground. A dark brand (`brand.design.mode` dark) keeps its own dark background: the headline in the headline color, the highlight color only on the starred words.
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
- **Route:** card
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
- **Route:** card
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
- **Route:** card
- **Layout:** `review`. A quote card over a darkened scene, and a proof line with the rating or source.
- **Copy pattern:** Headline = the quote exactly as written. By-line = who and where. Proof line = rating or source, from client.json.
- **Shot prompt pattern:** Optional. A place or product scene with no person (an AI person can never be the reviewer). Or no picture.
- **Picture:** reference scene (no person) or none
- **Needs:** a REAL review, copied word for word into client.json offer.proof
- **Rules:** REAL review only. The script refuses a quote that is not in client.json; no AI person as the reviewer
- **Backup:** stat (a sourced number) or founder (a real person listed in advertiser.json people).
- **Example:** `examples/styles/review-quote.jpg`

## Native phone photo  (`phone-photo`)

- **When it wins:** A product people use with their hands, and a cold buyer. The ad should look like a friend's post.
- **Why it works:** It looks like a friend's post, not an ad, so people do not scroll past by reflex. Plain black on white stays readable on any photo.
- **Route:** photoshoot
- **Layout:** `native`. A casual hand-held shot with almost no design: no logo, no button. One plain caption in a white strip with black text, like Stories text.
- **Copy pattern:** One plain caption in 3 to 8 words, like story text. No logo, no button.
- **Shot prompt pattern:** Hands only, no face, holding or using the [product] in [everyday place], casual phone-photo look, soft daylight, whole product visible.
- **Picture:** reference scene (hands, no face)
- **Needs:** a product reference photo is best; without one the product is drawn from the scene text, unless your rules.md says product only from a real photo
- **Rules:** a face only of a person listed in advertiser.json people
- **Backup:** product-hero from a real photo, no AI picture.
- **Example:** `examples/styles/phone-photo.jpg`

## Text-message thread (illustration)  (`text-thread`)

- **When it wins:** The buyer has a real question before booking. A good fit when a doubt (cost, time, insurance) stops people.
- **Why it works:** A question buyers really ask, answered in a few words, removes a doubt before the click.
- **Route:** native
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
- **Route:** card
- **Layout:** `checklist`. A white card with 3 to 5 ticked lines over a washed-out scene.
- **Copy pattern:** Headline: 'What you get' in your words. 3 to 5 items, 2 to 6 words each. One closing line that pays off.
- **Shot prompt pattern:** Optional. A real photo of the place or the work, from brand/ or a reference scene. Or no picture.
- **Picture:** reference scene or none
- **Needs:** 3 to 5 true items
- **Rules:** every item is true today
- **Backup:** offer-card, using the same items.
- **Example:** `examples/styles/checklist.jpg`

## Founder or team photo  (`founder`)

- **When it wins:** A real person the advertiser put forward (listed in advertiser.json people). Best for local services, coaches, creators and communities.
- **Why it works:** A real person with a name builds trust faster than a logo.
- **Route:** photoshoot
- **Layout:** `founder`. The person's photo, a short statement, and a name card (name and role).
- **Copy pattern:** A statement in the person's voice, one or two sentences they would say. Name and role card. Nothing they did not say.
- **Shot prompt pattern:** An AI photoshoot of the listed person from their own reference photos, in two steps: the layout with a described stand-in first, then an edit pass that matches their real photo. Or their real photo as is.
- **Picture:** a real photo of the person, or an AI photoshoot made from their own reference photos
- **Needs:** the person listed in advertiser.json people; their reference photos, or a real photo used as is
- **Rules:** only a person the advertiser put forward is shown, never a stranger or a public figure; an invented AI person is never presented as the founder or staff; a written OK file only when the advertiser's rules.md asks for one
- **Backup:** founder-post, or review-quote with no face.
- **Example:** `examples/styles/founder.jpg`

## One number with a source  (`stat`)

- **When it wins:** A number with a named source and an https link, and a cold or problem-aware buyer.
- **Why it works:** One big number stops the scroll. A named source makes it believable.
- **Route:** card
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
- **Route:** native
- **Layout:** `beforeafter`. Two real photos side by side with Before and After tags and a line saying the photos are real.
- **Copy pattern:** Headline: what changed, in plain words. A line that says the photos are real and when they were taken.
- **Shot prompt pattern:** None. Real photos only. Never made or touched up with AI.
- **Picture:** your two REAL photos
- **Needs:** two real client photos; the client's written OK; a check of Meta's live Health and Wellness policy for your category
- **Rules:** never made with AI; refused for weight loss, wrinkles and fillers; refused if client.json says no before and after
- **Backup:** checklist of what was done, or no ad.
- **Example:** `examples/styles/before-after.jpg`

## Phone notes checklist  (`notes`)

- **When it wins:** Buyers want a quick list of what they get or what to check. Works for any business.
- **Why it works:** It looks like a note someone typed on their phone, so it reads as a tip, not an ad.
- **Route:** native
- **Layout:** `notes`. A notes page in your brand colors: a title, ticked lines and one closing line, with the phone's status bar and toolbar drawn around it.
- **Copy pattern:** A title that names the list. 3 to 5 short lines. One closing line.
- **Shot prompt pattern:** None. Drawn in code.
- **Picture:** none
- **Needs:** 3 or more true lines from your offer, proof or facts
- **Rules:** every line traces to your offer or proof
- **Backup:** checklist, the same lines as a designed card.
- **Example:** `examples/styles/notes.jpg`

## Calendar with a real date  (`calendar`)

- **When it wins:** There is a real date: a launch, a doors-close day, an event. Never without one.
- **Why it works:** A ringed date on a month page says 'this is happening' faster than any words.
- **Route:** native
- **Layout:** `calendar`. A month page with the real date ringed in your accent color, a headline above it and one line under it.
- **Copy pattern:** What happens on the date. One line on why it matters.
- **Shot prompt pattern:** None. Drawn in code.
- **Picture:** none
- **Needs:** a real date in offer.deadline or offer.reason_to_act
- **Rules:** only a true date: never an invented date or event
- **Backup:** offer-card with the same true date.
- **Example:** `examples/styles/calendar.jpg`

## Pinned place photo  (`pinned`)

- **When it wins:** The place matters: a local business, an event, a studio.
- **Why it works:** Place tags on a photo read like a post from someone who was there.
- **Route:** photoshoot
- **Layout:** `pinned`. A full photo with place tags at the top and a card at the bottom with the headline, one line and the button.
- **Copy pattern:** Tags with real place names. A headline and one line in the card.
- **Shot prompt pattern:** [place], [light], calm top area for the tags, calm bottom area for the card.
- **Picture:** photo or AI photoshoot
- **Needs:** a photo of the place, or a scene to make
- **Rules:** tags name real places from your facts
- **Backup:** phone-photo with one caption.
- **Example:** `examples/styles/pinned.jpg`

## Phone message thread  (`messages`)

- **When it wins:** Buyers ask the same question before they buy.
- **Why it works:** A real buyer question answered in a chat feels personal and answers the doubt.
- **Route:** native
- **Layout:** `messages`. A phone message screen in your colors: the headline, the bubbles with exact words set in code, a keyboard drawn below.
- **Copy pattern:** The real question, your true answer, one follow-up at most.
- **Shot prompt pattern:** None. Drawn in code.
- **Picture:** none
- **Needs:** a question buyers really ask and the true answer
- **Rules:** the customer side asks or books, it never praises you; marked as an illustration
- **Backup:** text-thread, the designed version.
- **Example:** `examples/styles/messages.jpg`

## Lock screen notifications  (`lockscreen`)

- **When it wins:** Your product sends something people want: a booking, a delivery, a result.
- **Why it works:** Notifications look like something that just happened on the viewer's own phone.
- **Route:** native
- **Layout:** `lockscreen`. A lock screen with your brand wallpaper or photo, the headline, and notification cards with exact words set in code.
- **Copy pattern:** 1 to 3 notifications, each a title and a short line you really send.
- **Shot prompt pattern:** Optional wallpaper: a calm scene with no words.
- **Picture:** optional wallpaper
- **Needs:** true notification lines (an order, a booking, a reminder you really send)
- **Rules:** notifications show things your business really sends, never a made-up customer message
- **Backup:** messages.
- **Example:** `examples/styles/lockscreen.jpg`

## Founder story post  (`founder-post`)

- **When it wins:** A personal brand, creator, coach, community or small business where the owner is the reason people buy.
- **Why it works:** A first-person story from the real founder feels like a post, not an ad, and builds trust for personal brands.
- **Route:** native
- **Layout:** `founder-post`. A social post: the founder's photo and name, a bold first line, a long first-person text, and their photo below.
- **Copy pattern:** A first line that stops the scroll. 2 to 4 short first-person sentences. Every number traces to proof.
- **Shot prompt pattern:** [the founder] at work in [place], natural light, looking at the camera, room below the face for the crop.
- **Picture:** a real photo or an AI photoshoot of the listed founder
- **Needs:** the founder listed in advertiser.json people; their reference photos or a real photo
- **Rules:** only the listed founder, in their own words; no invented results or numbers in the story
- **Backup:** founder, the photo with a name card.
- **Example:** `examples/styles/founder-post.jpg`

## Real screenshot  (`dashboard`)

- **When it wins:** Software, a course, a community or any business with a screen or a result to show.
- **Why it works:** A real screen of the product or the numbers is proof people can see.
- **Route:** native
- **Layout:** `dashboard`. A headline and one line, then the whole real screenshot in a window frame, then the logo and the button in a row under it. Nothing covers the screenshot, and the render fails if the logo or any words sit on it. The whole screenshot shows; set `photo_focus` only when you want a crop.
- **Copy pattern:** One line that says what the screen shows. One short line under it.
- **Shot prompt pattern:** None. Your real screenshot, framed in code.
- **Picture:** a real screenshot
- **Needs:** a real screenshot (kind screenshot or result in the photos folder)
- **Rules:** the screenshot is real, listed in the reference pack as a screenshot or result, never made with AI; numbers in the words trace to proof
- **Backup:** stat, with the number written out.
- **Example:** `examples/styles/dashboard.jpg`

## Member or customer win  (`member-win`)

- **When it wins:** A community, membership, course or service with real wins on file.
- **Why it works:** A real win in a member's own words is social proof that does not sound like you.
- **Route:** native
- **Layout:** `member-win`. A community post card: the member's name only if proof has it, a 'Win' tag and their words copied from proof.
- **Copy pattern:** A headline about the win. The member's own words, copied from proof.
- **Shot prompt pattern:** None. Drawn in code.
- **Picture:** none
- **Needs:** a win in offer.proof, word for word
- **Rules:** the words are copied from proof word for word; a name only if the proof line has it
- **Backup:** review-quote.
- **Example:** `examples/styles/member-win.jpg`

## Row of real screens  (`screens-row`)

- **When it wins:** The picked ad shows several screens side by side, and you have real screenshots of what is inside.
- **Why it works:** Several real screens side by side show how much is inside at one look.
- **Route:** native
- **Layout:** `screens-row`. 2 to 5 real screenshots in window frames in one row, the middle one largest, with the headline, one line and the button under them.
- **Copy pattern:** A headline about what is inside. One short line under it.
- **Shot prompt pattern:** None. Your real screenshots, framed in code.
- **Picture:** 2 to 5 real screenshots, listed in `static_design.screens`
- **Needs:** 2 to 5 real screenshots (kind screenshot or result in the photos folder)
- **Rules:** every screen is a real file of yours, listed in the reference pack as a screenshot or result, never made with AI and never from the research folder; the whole of each screenshot shows, nothing covers it
- **Backup:** dashboard, with the one strongest screenshot.
- **Example:** `examples/styles/screens-row.jpg`

## Labelled screens  (`labelled-screens`)

- **When it wins:** The picked ad shows two or three screens with a word over each, and each of your screens stands for one part of the offer.
- **Why it works:** A short label over each real screen names the parts of the offer without a list.
- **Route:** native
- **Layout:** `labelled-screens`. 2 or 3 real screenshots in window frames, a one or two word label above each, with the headline, one line and the button under them.
- **Copy pattern:** A headline that ties the parts together. One label per screen, one or two short words.
- **Shot prompt pattern:** None. Your real screenshots, framed in code.
- **Picture:** 2 or 3 real screenshots, listed in `static_design.screens` as `{"file": ..., "label": ...}`
- **Needs:** 2 or 3 real screenshots (kind screenshot or result in the photos folder), a label for each
- **Rules:** every screen is a real file of yours, listed in the reference pack as a screenshot or result, never made with AI and never from the research folder; each label is one or two short words, true of that screen, and its words are in your offer or proof
- **Backup:** screens-row, with no labels.
- **Example:** `examples/styles/labelled-screens.jpg`

## One sentence card  (`sentence-card`)

- **When it wins:** The picked ad is one plain sentence on a quiet ground, with nothing else.
- **Why it works:** One plain sentence on a quiet ground reads like a thought, not an ad, so people stop to finish it.
- **Route:** card
- **Layout:** `sentence`. One centred sentence on the brand's own background with a soft glow. A second line (`sub`), a button (`copy.button_text`) and the logo (`logo: true`) are each drawn only when you ask for them.
- **Copy pattern:** One sentence the buyer would say yes to. Star the two or three words that carry it.
- **Shot prompt pattern:** None. No picture is made. Pure code.
- **Picture:** none
- **Needs:** one sentence that is true of your offer
- **Rules:** the ground is the brand background, never a loud color; the highlight color is only on the starred words
- **Backup:** bold-type, when you have a photo to set the words on.
- **Example:** `examples/styles/sentence-card.jpg`
