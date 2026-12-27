# Sample output: jah-ads-optimizer

Made-up business: Bright Smile Dental. Made-up numbers. Command:

```bash
python3 scripts/optimize.py --folder .
```

It prints:

```
Families near the clinic: leave it
Wrote 2026-12-21.md: {'keep': 1, 'fix': 1, 'stop': 1, 'too early': 1}, 1 budget move(s). Ideas still need their words: Claude fills the [[WRITE: ...]] gaps.
Price in ideas: allowed (the skill defaults (ad_defaults.json), no changes in rules.md).
```

The script wrote the file with gaps for the two ideas. Claude filled them from `brief.md` and `research.md`, then `--check` printed `2026-12-21.md: 0 gap(s) left`. This is `4-reports/decisions/2026-12-21.md` (an old folder with no `4-reports` uses `decisions/`). It has one ad for each call: keep, fix, stop, and too early with the "Watch it" note.

---

# Decisions, 2026-12-21

Based on 4 weekly report(s), newest week 2026-12-14 to 2026-12-20; kpis.json; 4 change-log line(s). Result counted: **lead**.

## Last week

- Spend $1,000.00, results 13, cost per result $76.92 (within target).

## Ad calls

Each call uses the numbers added up over the reports above. **Too early** means wait: the ad is under its stop line, or too new to judge. **Change** names the level to work on.

The reports hold week totals, so late results may be missing. Check the newest days before you stop an ad.

### Keep (1)

- **Free cleaning offer** (ad set Families near the clinic): $65.88 per result on 34 results, at or under the keep line of $105.00.

### Fix (1)

- **Smile check video** (ad set Families near the clinic): tired: each person saw it 3.1 times in 7 days, link CTR fell from 1.26% to 0.9%, and cost per result rose from $80.00 to $106.67.
  - Change: **change the ad**. Why: people have seen it too often.

### Stop (1)

- **Old whitening offer** (ad set Families near the clinic): $480.00 spent on 0 results, at or over the stop line of $437.50.
  - Change: **change the ad**. Why: link clicks (link CTR) went from 1.26% to 0.967%.

### Too early (1)

- **Meet the dentist** (ad set Families near the clinic): $200.00 spent on 0 results, under the stop line of $437.50. Watch it: over 2 x target with no result yet. Keep needs 20 results at $105.00 or less.

## What to change, by ad set

Compares last week with the weeks before, one step at a time. A step broke when it got at least 25% worse (our rule).

- **Families near the clinic:** **leave it**. $76.92 per result last week, at or under the target of $87.50.
  - Learning: out of learning. 13 results last week. Meta's line is about 50 in the week after the last big edit.
  - Last big edit: 2026-12-08.
  - Proof: 48 results in 4 week(s), enough to scale.
  - Price to be seen (CPM): $20.00, before $20.00 (fine)
  - Link clicks (link CTR): 1.14%, before 1.26% (fine)
  - Page opening (landing page view rate): 83.6%, before 83.5% (fine)
  - Page or form (conversion rate): 2.72%, before 2.22% (fine)
- **After the lead:** **leave it**. 24 of 40 leads were real buyers ($166.67 each); 10 of 40 leads became customers ($400.00 each). No problem found here yet.

## Budget moves

- **Families near the clinic:** raise the daily budget from $150.00 to $180.00 (+20%, our rule from kpis.json). cost per result $83.33 is within the target of $87.50 on 48 results in 4 week(s); last change was 2026-12-08.

## 2 new ad ideas

Base: **Free cleaning offer** ($65.88 per result on 34 results). Each idea changes one thing and keeps the rest the same.

Add both on the same day, as this week's one batch. Meta lists a new ad in an ad set as an edit that restarts learning [3], so 2 ads together cost one restart and 2 ads on 2 days cost two. If a budget goes up this week, do it the same day.

Price in ideas: allowed. Rules used: the skill defaults (ad_defaults.json), no changes in rules.md.

1. Changes only: hook (the first line the person reads)
   - New version: Is a free cleaning really free? Yes. Here is how it works.
   - Same as the base: everything else.
   - Why this test: Buyers in research.md ask whether the offer is a catch.

2. Changes only: visual (the picture, or the first 3 seconds of video)
   - New version: Open on the dentist smiling at the camera, not on the waiting room.
   - Same as the base: everything else.
   - Why this test: The three longest-running ads in research.md open on a face.

## Commands for you to approve

Nothing below has been run. Who approves: Dr. Lee. Each change asks for a click in the jah-meta pop-up. Pausing runs straight away, so check each line first.

```
jah-meta ad update 120000000013 --status PAUSED
jah-meta adset update 120000000003 --daily-budget 18000
```

Budgets are in cents: 6000 means 60.00 a day in a currency with 100 cents. Check yours. Add a line to change-log.md after each change.

## Which rules are whose

- **Meta says:** an ad set usually leaves the learning phase after about 50 results in the week after its last significant edit [1]. Learning limited means it is unlikely to get there, and it is not a penalty [2]. These edits restart learning: a change to targeting, creative, optimization event or bid strategy, a new ad in the ad set, or a pause of 7 days or longer. A budget change may, depending on its size. Meta publishes no percentage [3].
- **Our starting rules, from kpis.json, not Meta's:** stop an ad when it spent 5 times the target plus 1.5 times the target for each result. Wait until it ran 3 days. Keep it at 20 results or more, at 1.2 times the target or less. Raise an ad set at 30 results in 28 days, at or under target: 20%, then wait 7 days. An ad is tired when all 3 are true: seen 3 times in 7 days, link CTR down 20% from its first week, and cost per result up 25% on the 14 days before. Not in your kpis.json, so our default was used: watch_multiple.
- **Your stop line in money:** $437.50 with 0 results, plus $131.25 for each result. At 2 results that is $700.00.
- **Ours, built in:** wait 7 days after an edit before judging; one batch of new ads a week; a step broke at 25% worse; a raise stays inside budget.monthly in advertiser.json (or an old client.json) when one is set.

Sources: [1] https://www.facebook.com/business/help/112167992830700 [2] https://www.facebook.com/business/help/269269737396981 [3] https://www.facebook.com/business/help/316478108955072

## What this cannot see

- Whether the results are real customers: check the report's records count.
- Edits made in Ads Manager and never written in change-log.md.
- Ad copy and pictures: ideas need brief.md and research.md, which only Claude reads.

---

# Second sample: a store that counts sales

Made-up business: Rye Bakery Shop. `goal_event` is `sale` in `kpis.json`, so the file also shows return on ad spend (ROAS). These are 2 parts of its decisions file (fix, stop and too early were empty). Both ads have a fine cost per sale, but Single rolls brings back less than it costs.

### Last week

- Spend $1,000.00, results 45, cost per result $22.22 (within target).
- Return on ad spend (ROAS: sales value divided by ad spend) over 1 report(s): 1.37.
- Break-even ROAS from kpis.json is 1.71: under it, the sales do not yet pay for the ads, whatever the cost per result says.

### Ad calls

Each call uses the numbers added up over the reports above. **Too early** means wait: the ad is under its stop line, or too new to judge. **Change** names the level to work on.

The reports hold week totals, so late results may be missing. Check the newest days before you stop an ad.

#### Keep (2)

- **Sourdough box** (ad set Bread lovers): $24.00 per result on 25 results, at or under the keep line of $30.00. ROAS 1.83 (break-even 1.71).
- **Single rolls** (ad set Bread lovers): $20.00 per result on 20 results, at or under the keep line of $30.00. ROAS 0.68, under the break-even of 1.71: the sales do not pay for this ad yet.
