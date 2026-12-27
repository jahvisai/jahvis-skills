# Sample output: jah-ads-audit

Made-up business: Bright Smile Dental. Made-up numbers. This is the file `1-research/account/audit-2026-12-19.md`, written by `scripts/audit.py`. The second file, `1-research/account/numbers.json`, holds the same numbers as data. An old folder with no `1-research` gets both in `reference/`.

Command:

```bash
python3 scripts/audit.py --folder .
```

It prints:

```
Wrote 1-research/account/audit-2026-12-19.md and 1-research/account/numbers.json (10 fixes). Sections: {'setup': 'minor items only', 'tracking': 'no problems found', 'structure': 'needs fixing', 'spend': 'needs fixing', 'fatigue': 'minor items only', 'delivery': 'needs fixing'}
```

The audit file:

---

# Ad account audit, 2026-12-19

Account: Bright Smile Dental (act_1). Time zone: America/New_York. Window: 2026-11-19 to 2026-12-18.

Read this first: **no data** means the audit could not see it. It never means zero. An ad that is under its stop line gets **wait**, not a verdict.

Result counted: **lead** (goal event 'lead').

Rules used in this audit (**our starting rules, not Meta's**): stop an ad when it spent 5 x the target plus 1.5 x the target for each result. Wait until it ran 3 days, and 7 days after an edit. Keep it at 20 results or more, at 1.2 x the target or less. Raise an ad set at 30 results in 28 days, at or under target.

The audit uses totals for the window, so late results may be missing.

## Status by section

- **Setup:** minor items only
- **Tracking:** no problems found
- **Structure:** needs fixing
- **Spend with no results:** needs fixing
- **Ad fatigue:** minor items only
- **Delivery limits:** needs fixing

## 1. Setup

- Status: active
- Payment method listed: True
- Spending limit: none set; spent so far: 5,000.00 USD
- Pages available to advertise from: 1
- Changes in the account history, last 30 days: 1

## 2. Tracking

- Pixel Main pixel: last fired 2026-12-18T10:00:00+0000
- Events seen in the last 7 days: PageView 900, Lead 14
- Event the ad sets optimize for: LEAD
- Attribution settings stored on ad sets: not returned. Confirm in Ads Manager.

## 3. Structure

- Campaigns: 2, ad sets: 1, ads: 4
- Campaign status: ACTIVE 2
- Objectives: OUTCOME_LEADS 2
- Newest ad made: 2026-12-01
- Campaigns aimed at the goal: 2
- Retired interests in use: none
- Audiences: 1 custom, 0 lookalike, 0 saved; 0 ad set(s) leave someone out

## 4. Spend with no results

- Total spend in the window: 3,200.00 USD; results counted: 36
- Spent on ads with no results: 480.00 USD (real spend; each ad spent at least 437.5, which is 5 x target_cost_per_result in kpis.json)
- Free cleaning offer: spend 2,400.00, results 34, **keep** ($70.59 per result on 34 results, at or under the keep line of $105.00)
- Old whitening offer: spend 480.00, results 0, **stop** ($480.00 spent on 0 results, at or over the stop line of $437.50)
- Meet the dentist: spend 200.00, results 0, **wait** ($200.00 spent on 0 results, under the stop line of $437.50. Watch it: over 2 x target with no result yet. Keep needs 20 results at $105.00 or less)
- Family plan carousel: spend 120.00, results 2, **wait** ($60.00 per result on 2 results, under the stop line of $700.00. Keep needs 20 results at $105.00 or less)

## 5. Ad fatigue

Rule: an ad is tired when all 3 are true. Frequency of 3 or more in the last 7 days (kpis.json), link CTR down 20% or more from its first week, and cost per result up 25% or more on the 14 days before. The audit does not read the first week, so it never calls an ad tired by itself.
- Free cleaning offer: frequency 3.4 in 7 days, not enough data to call it tired (missing: link CTR since the first week)

## 6. Delivery limits

- Learning limited ad sets: Families near the clinic
- Ads disapproved or with issues: 1
- Budget for 50 results a week, Families near the clinic: too small
- Planned budget, Families near the clinic: 120 a day, too small

## 7. Spend by country and placement

- Spend by country: US 2,950.00 USD, CA 250.00 USD.
- WARNING: 250.00 USD (8% of spend) went to countries you did not name (CA). Check the ad sets' locations.
- Spend by placement: facebook feed 1,900.00 USD, instagram stories 800.00 USD, instagram reels 500.00 USD.

## Ranked fix list

Minutes are our estimates for one person who knows the account.

1. **1 ad(s) spent 480.00 USD with no results** (high). Evidence: each spent at least 437.5 (5 x target_cost_per_result in kpis.json); window 2026-11-19 to 2026-12-18; late results may be missing. Fix: Pause these after checking tracking works (see Tracking). Do not delete them: keep the record. Owner: You. About 15 minutes (estimate).
2. **1 ad(s) are disapproved or have issues** (high). Evidence: Old whitening offer (DISAPPROVED). Fix: Open the ad in Ads Manager, read Meta's reason, edit or replace it. Owner: You. About 20 minutes (estimate).
3. **Spend went to countries you did not name** (medium). Evidence: CA 250.00 USD. Fix: Open each ad set's Locations and remove the countries you do not sell to. Owner: You. About 10 minutes (estimate).
4. **1 active campaign(s) delivered nothing in the window** (medium). Evidence: Idle campaign. Fix: Check start dates, budgets and approval. Pause the ones you no longer want. Owner: You. About 15 minutes (estimate).
5. **1 ad set(s) are learning limited** (medium). Evidence: Families near the clinic. Fix: Meta says an ad set is learning limited when it is unlikely to get about 50 results in the week after its last significant edit, and that this is not a penalty. Fewer ad sets, a bigger budget, a wider audience or an event that happens more often help. Owner: You. About 30 minutes (estimate).
6. **1 ad set(s) have a daily budget too small for about 50 results a week** (medium). Evidence: at a target of 87.5 per result you need about 625 a day; Families near the clinic: 120 a day. Fix: Our math: target x 50 / 7. Raise the budget, or put the money into fewer ad sets. Owner: Client. About 10 minutes (estimate).
7. **No account spending limit is set** (low). Evidence: spend_cap is 0 or empty. Fix: Optional safety net: set a lifetime limit in Billing settings. Owner: You. About 5 minutes (estimate).
8. **1 active ad set(s) have only one live ad** (low). Evidence: Families near the clinic. Fix: Our rule of thumb: give Meta a few different ads to choose from (a new angle, not a small tweak). Owner: You. About 30 minutes (estimate).
9. **1 ad(s) may be getting tired. There is not enough data to say** (low). Evidence: Free cleaning offer: frequency 3.4 in the last 7 days. Fix: Save the weekly report each week. The weekly decisions then compare the link CTR with the ad's first week. Owner: You. About 10 minutes (estimate).
10. **1 ad set budget(s) are too small to reach 50 results a week** (low). Evidence: Families near the clinic: 120.0 a day, needs 634.92. Fix: Our math: cost per result x 50 / 7. Raise the budget, or run fewer ad sets. Owner: Client. About 10 minutes (estimate).

## What this audit cannot see

- Whether the leads or sales are real: only your own customer records show that.
- Your website and landing page: speed, wording, whether the form works. A tracking test covers the form path.
- Whether the Conversions API (the server copy of your events) is sending: check Events Manager.
- Event match quality and domain verification: both live in Events Manager and Business Settings.
- Who has access to the account, and what Account Quality says about policy problems: check Business Settings.
- Which attribution setting Meta counts results with: the audit lists what each ad set stores. Confirm it in Ads Manager.
- Anything older than 37 months, and anything the access key is not allowed to read (listed under Read errors).
- Creative quality: whether an ad is good. The audit only sees how it delivered.

---

## An account with no spend

An account with old campaigns and nothing spent in the window still gets these checks. This is the fix list from a second made-up account:

- **0 of 12 campaigns use the OUTCOME_LEADS objective, the one that fits the goal** (high)
- **4 ad set(s) target interests Meta has retired** (medium)
- **No custom, lookalike or saved audiences in the account** (medium)
- **4 ad set(s) have a daily budget too small for about 50 results a week** (medium)
- **No account spending limit is set** (low)
