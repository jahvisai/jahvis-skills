# Sample output: jah-ads-research

`research.md` for a made-up business, Bright Smile Dental. The competitors, ads and buyer quotes are invented. A real run fills the same shape from the Meta Ad Library.

The ranking step prints this before you write anything:

```
Ranked 7 ads (of 7 pulled; 0 had no start date). Formats: {'static': 4, 'video': 2, 'carousel': 1}
 1.  292 days | 6 copies | static   | Lakeside Family Dental | ID 9001 | Exam, X-rays, cleaning: $79
 2.  254 days | 5 copies | static   | Peak Physio | ID 9007 | First visit $49 plus a plan
 3.  213 days | 4 copies | static   | Maple Street Smiles | ID 9003 | Pain today? Seen today
```

When ScrapeCreators cannot finish and there is no backup token, the pull ends like this (exit code 3):

```
PARTIAL RESULT: the ads above are saved, but some are missing. Never read a missing ad as "they turned it off".
NOTE Maple Street Smiles: ScrapeCreators answered HTTP 503 3 times. No APIFY_API_TOKEN in .env, so there was no backup.
```

---

# Competitor ad research: Bright Smile Dental

Date: 2026-12-19. Source: ScrapeCreators pull on 2026-12-19. Ads pulled: 7. Competitors: 4 (3 in dentistry, 1 outside the industry).

Label every claim. VERIFIED means you saw it in the data or on the page. ESTIMATE means it is a guess or a reading. Days running is VERIFIED. That an ad makes money is never VERIFIED.

## Ranked ads

1. Lakeside Family Dental | static | 292 days | 6 copies | ID 9001 | "Exam, X-rays, cleaning: $79" | https://www.facebook.com/ads/library/?id=9001 [VERIFIED]
2. Peak Physio | static | 254 days | 5 copies | ID 9007 | "First visit $49 plus a plan" | https://www.facebook.com/ads/library/?id=9007 [VERIFIED]
3. Maple Street Smiles | static | 213 days | 4 copies | ID 9003 | "Pain today? Seen today" | https://www.facebook.com/ads/library/?id=9003 [VERIFIED]
4. Northgate Dental Group | static | 191 days | 2 copies | ID 9005 | "Free smile preview" | https://www.facebook.com/ads/library/?id=9005 [VERIFIED]
5. Lakeside Family Dental | video | 127 days | 3 copies | ID 9002 | "Dental fear? You set the pace" | https://www.facebook.com/ads/library/?id=9002 [VERIFIED]

Days running shows the advertiser kept paying. It does not show the ad made money. [ESTIMATE]

## Breakdowns

### B1. Lakeside Family Dental (direct)
- Hook: leads with a price and a bundle: exam, X-rays and cleaning for $79. [VERIFIED]
- Offer: one low-price first visit, no insurance needed. [VERIFIED]
- Reason to act now: none shown. [VERIFIED]
- Format: single image, price in the headline. [VERIFIED]
- Why it may work: the price answers the first question a new patient has. [ESTIMATE]
- What to learn: bundle the first visit into one named price. Do not copy the words. [ESTIMATE]
- Link: https://www.facebook.com/ads/library/?id=9001

### B2. Lakeside Family Dental (direct)
- Hook: names the fear first: "Scared of the dentist?" [VERIFIED]
- Offer: meet the dentist, go at your pace. [VERIFIED]
- Reason to act now: none shown. [VERIFIED]
- Format: video, hook not watched. [VERIFIED]
- Why it may work: the first buyer quote below describes the same fear. [ESTIMATE]
- What to learn: open on the buyer's worry, not on the service. [ESTIMATE]
- Link: https://www.facebook.com/ads/library/?id=9002

### B3. Maple Street Smiles (direct)
- Hook: a speed promise: seen today. [VERIFIED]
- Offer: same-day appointment if you call before noon. [VERIFIED]
- Reason to act now: the noon cutoff. [VERIFIED]
- Format: single image. [VERIFIED]
- Why it may work: it speaks to people in pain who cannot wait. [ESTIMATE]
- What to learn: a real cutoff gives a true reason to act now. Only use one the office keeps. [ESTIMATE]
- Link: https://www.facebook.com/ads/library/?id=9003

### B4. Northgate Dental Group (adjacent)
- Hook: "See your new smile before you start." [VERIFIED]
- Offer: free consult with a preview. [VERIFIED]
- Reason to act now: "this month". [VERIFIED]
- Format: single image. [VERIFIED]
- Why it may work: it lowers the risk of a big purchase. [ESTIMATE]
- What to learn: a free preview step removes risk. [ESTIMATE]
- Link: https://www.facebook.com/ads/library/?id=9005

### B5. Peak Physio (outside industry)
- Hook: a pain plus a price: back pain, first visit $49. [VERIFIED]
- Offer: first visit plus a written plan. [VERIFIED]
- Reason to act now: none shown. [VERIFIED]
- Format: single image. [VERIFIED]
- Why it may work: the plan makes the visit feel like a result, not a cost. [ESTIMATE]
- What to learn: promise a take-home result from the first visit. [ESTIMATE]
- Link: https://www.facebook.com/ads/library/?id=9007

## Buyer words

- "I put it off for four years because I was scared of the drill" (made-up example thread, https://example.com/thread/1) [VERIFIED]
- "I just want a price up front before I sit down" (made-up example review, https://example.com/review/2) [VERIFIED]
- "Nobody could fit me in until next month" (made-up example thread, https://example.com/thread/3) [VERIFIED]

## Limits of this research

- The 2 video hooks were not watched. Only the ad text was read. [VERIFIED]
- Only active US ads were pulled. [VERIFIED]
