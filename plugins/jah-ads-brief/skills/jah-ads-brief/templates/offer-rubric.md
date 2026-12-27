# Offer score: four parts, 1 to 5

An offer is what the buyer gets and what it takes to say yes. Score each part from the facts on file: the offer and proof in
`advertiser.json` (or an old `client.json`) plus the offer and proof sheets (`reference/offer.md`, a brand folder's `OFFER.md` and
`PROOF.md`). Read those sheets before you score. If a fact is in none of them, the score reflects that. Never invent one.

## 1. A clear result

- **1:** the buyer cannot say what they get.
- **3:** the result is named but vague ("better bread", "feel healthier").
- **5:** the buyer can say it in one line, with what is included and the price ("weekly live bake-along and recipe library for $25 a month").

## 2. Proof

- **1:** nothing on file.
- **3:** one weak item (a general claim, years in business).
- **5:** two or more real items the buyer can check (a review count with the platform, a member or customer count with a date, a result the advertiser can show).

## 3. Low risk

- **1:** the buyer pays first and has no way out.
- **3:** an easy first step (a free call, a free lesson, a small first price).
- **5:** a clear guarantee or a first step that costs nothing, stated plainly.

## 4. A true reason to act now

Choose the kind of reason by the kind of business: proof, curiosity, a free resource, or a REAL event or date.
A local service may have a real opening this week; a membership may have a free look inside or a real live event; a software tool
may have a free trial. Any kind of business the user names is used as written.

- **1:** nothing true on file: `offer.deadline` and `offer.reason_to_act` are blank and no sheet names one.
- **3:** a real but soft reason (a free resource, a busy season, the next opening is two weeks out).
- **5:** a real deadline or limit the advertiser will keep (a price that really ends on a date, a real cap on seats, a real event date).
- A reason that is not true stays at 1. We never invent one. With no true reason the ideas lead with proof or the result,
  and the low score is reported as a fact. A fix may ask the advertiser whether a real one exists.

## The score sheet

Total is the four scores added: 4 to 20. The weakest part is the lowest score. Write 3 fixes for it. Each fix says what the
advertiser must give, if anything, in `needs_from_advertiser`.
