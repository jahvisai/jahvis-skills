# How to judge a page

The script measures what a script can measure. You decide the rest, by looking. Open the 4 screenshots and `page-text.txt` first.

## For each check in judged.json

- `points`: 0 to `of`. Full points only when you can point at it on the page.
- `why`: 1 plain sentence.
- `quote`: the exact words from `page-text.txt`. Leave it empty when the item is missing.
- `screenshot`: the file name, when the proof is in a picture.
- `hard_fail`: true or false, on the checks that have it.
- `fix`: needed when points were lost. `now` is the exact line. `change_to` is the finished new line, not advice. `where` is the place in plain words. Give 2 faults in 1 place the same `where`, and they become 1 fix. `effort`: `small` (a few words), `medium` (an hour), `large` (a day).

To join a fix to one the script found, copy its `where` from `measured.json`, for example `The main headline, at the top`.

## What to ask

**same_promise (6).** Put the ad and the page side by side. Same offer, price, end date, city? A different price or a new condition is a hard fail.

**same_look (6).** Cover the logo. Would a person who tapped the ad still know it is the right page? Same picture or subject: 3. Same words at the top: 3.

**clear_result (5).** Look at the first phone screen for 5 seconds. Can you say what the person gets? "World-class solutions" is 0. "Teeth whitening in 1 visit" is 5.

**clear_price (4).** Read `price_rule` in `measured.json`: it depends on the offer type (see the table below). Default: a price, an honest "from" price, or "free" is easy to find. If the business cannot show a price, "free quote in 1 day" counts.

**low_risk (3).** A refund, a guarantee, "no payment today" or "cancel any time", near the button.

**reason_now (3).** A true date or a true limit. None at all is 1, not 0: no reason is better than a false one.

**specific_proof (6).** Names, numbers, dates, photos of real work. "Our customers love us" is 0.

**proof_near_form (5).** On the phone, is proof above the form or right beside the button?

**proof_checkable (4).** Could a visitor check it? A link to the reviews, a license number, a street address.

**only_needed (4).** For each question ask "do they need this to call back?" Take 1 point off for each one they do not.

**claims_backed (4).** Health, money and legal promises. "Cures", "guaranteed income" or "you will win" with no proof is a hard fail. Read the advertiser's `rules.md` and `rules` in `advertiser.json` (or an old `client.json`) too. You are not a lawyer: for a regulated business, say "ask your lawyer".

**honest_urgency (3).** Compare dates and "spots left" with `advertiser.json` (or an old `client.json`). If you cannot tell, take points off, do not call it a hard fail, and add a question for the owner to `could_not_check`.

## The last 2 lists

- `ruled_out`: things you suspected and checked, that are fine.
- `could_not_check`: things only the owner knows, such as "are these reviews real?"

## Where the rules come from

- Meta's ad review can include the ad's landing page, and the products in the ad must match the products on the page [1].
- Good speed: the biggest item in view within 2.5 seconds, and a jump score of 0.1 or less [2]. Google counts real visits. This skill does 1 lab run on a slow phone line, with Lighthouse's numbers: 150 ms delay and 1.6 Mbps [3].
- Text contrast: 4.5 to 1, or 3 to 1 for large text [4]. Buttons: 44 by 44 pixels [5].
- Fields: Baymard found an average of 11.3 form fields in online checkouts in 2024, and says most sites need only 8 [6]. That is checkout, not lead forms. Our limit of 5 for a lead form is our own rule.
- The points, the 80 pass mark and the 1,500 KB page limit are our own rules too.

1. [Meta: Ad Standards](https://transparency.meta.com/policies/ad-standards/) (read December 2026)
2. [Google: Web Vitals](https://web.dev/articles/vitals)
3. [Lighthouse: throttling](https://github.com/GoogleChrome/lighthouse/blob/main/docs/throttling.md)
4. [W3C: contrast, WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html)
5. [W3C: target size, WCAG 2.2](https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html)
6. [Baymard: checkout form fields, 2024](https://baymard.com/blog/checkout-flow-average-form-fields)


## Offer type changes two rules

Set it with `--offer-type`, `offer_type` in `ad.json`, or `offer.type` in `advertiser.json` (or an old `client.json`). Default `lead`. `measured.json` holds `offer_type`, `max_fields` and `price_rule`. The points never change (field_count 3, clear_price 4); only what counts as full points.

| Type | Most fields before points come off | clear_price means |
|---|---|---|
| lead | 5 | a price, a "from" price, "free", or "free quote in 1 day" |
| newsletter | 2 | it says it is free |
| waitlist | 3 | what joining costs, or "free" |
| trial | 4 | what happens after the trial (price, or no card) |
| consult | 6 | "free consultation" or a price range |
| checkout | 12 | total price and fees visible before paying |
| donation | 6 | gift amounts and what each does |
| event | 5 | ticket price or "free", with the date |

Each field over the limit costs a quarter of the field_count points.
