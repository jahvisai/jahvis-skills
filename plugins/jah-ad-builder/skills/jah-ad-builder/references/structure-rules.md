# Where does each ad go?

Run these in order. The first one that fits wins. Write the answer and the reason in `placement` in `ad-package.json`.

Our rules (they are our own working rules, not Meta rules):

1. **Keep a campaign while its goal stays the same.** The goal means the objective, the result you count (for example Lead), and the page people land on. New ideas for the same goal go into the same campaign.
2. **Add the ad to an existing ad set** (`fits_existing_ad_set`) when the audience, the country and the result you count are the same. This keeps what the ad set has already learned.
3. **Make a new ad set** (`new_ad_set`) only when the ad needs a different audience, country or result to count, **and** the budget can pay for about 50 results a week in each ad set. Meta's learning phase needs about 50 results in the week after the last big edit [1]. At less than that you get "learning limited". Splitting into more ad sets makes it worse, not better.
4. **Make a new campaign** (`new_campaign`) only for a different objective, a different result to count, or a different offer or page you want to measure on its own. A second advertiser is a different ad account, not a different campaign.
5. **Never edit a winning ad in place.** Copy it as a new ad with the one change, then pause the old one when the new one has enough results.
6. **Change one thing at a time**, so you know what caused the move. One new idea per week beats five at once.
7. **Add ads in batches**, not one at a time. A new ad can count as a significant edit [1].

## Structure defaults (the sheet check notes them)

- **One ad set per angle**, with 3 to 5 ads in it. An angle is one reason to buy (price, speed, a guarantee, a result). Fewer than 3 or more than 5 ads is a note, not a fail.
- **Budget from what you can afford to lose.** Start from the money the advertiser can lose in a week without harm (`economics.weekly_loss_limit` in the package). Divide it across the ad sets. The check notes a daily budget whose week is over that number.
- **Too many ad sets.** If one ad set's week is under about twice the cost of one result (the target from `kpis.json` when there is one), cut the number of ad sets.
- **Copy a winner by its creative id** (`reuse_creative_id` on the ad). The copy keeps the likes and comments the winner earned.
- **Name countries.** List each country as a 2-letter code. Never worldwide, and never only a list of countries to leave out.
- **Every new ad set has a start time** (`ad_set.start_time`).

## Money check before you decide

Smallest daily budget for one ad set = cost per result x 50 / 7.

Example: a result costs $45, so the ad set needs $45 x 50 / 7 = about $321 a day to leave the learning phase fast. At $100 a day you get about 16 results a week. That is fine for a test, but say so: expect "learning limited" and judge on cost per result, not on the label.

## Budget place

With one ad set, put the budget on the ad set. Meta's campaign budget only helps when there are 2 or more ad sets to share it.

## Flag these in the decision

- Placements: lead ads and most small budgets do best on Feeds, Stories and Reels only. Say so if Audience Network or automatic placements are on and there is no reason for them.
- Minimum age: ad sets for a product for adults say 18 plus only when that is the real audience. Write down why.
- Dynamic creative: leave it off until you have winners to learn from.
- Low price offers with upsells: if every upsell page fires a Purchase, the numbers in Ads Manager are wrong. Fire it once, on the first order.

## Audience

Start broad: location and age only, with Meta's automatic audience on. Narrow only when you have a reason you can write down.

## Always ask

Is this ad about housing, credit, employment, politics, gambling or financial products? If yes, the campaign needs the matching special ad category (EMPLOYMENT, HOUSING, CREDIT, ISSUES_ELECTIONS_POLITICS, ONLINE_GAMBLING_AND_GAMING, FINANCIAL_PRODUCTS_SERVICES). These categories limit targeting. If none, write `[]`.

## Sources

1. Meta Business Help Center, learning phase and significant edits: https://www.facebook.com/business/help/112167992830700 and https://www.facebook.com/business/help/942374239243867 . The pages did not load for our checker, so the 50-results figure comes from search-result text. Open both and confirm the numbers before you rely on them.
