# Sample output: jah-ads-report

Made-up business: Bright Smile Dental. Made-up numbers. Commands:

```bash
python3 scripts/report.py --folder .
python3 scripts/deliver.py --folder .
```

The first wrote the files in `4-reports/2026-12-14/` (the Monday the week starts; an old folder with no `4-reports` uses `reports/`). The second was a dry run, so nothing was sent.

## The page (report.html, and the PDF made from it)

- **13 leads last week at $76.92 each. Under our $87.50 target.**
- Status: On target
- Spent $1,000, 13 leads, $76.92 per lead against a target of $87.50 and a limit of $175.
- Best ad: Free cleaning offer. 34 leads from $2,240 in the last 4 weeks.
- Weakest ad: Old whitening offer. Spent $480 in the last 4 weeks and brought no leads.
- What we change next week:
  1. Pause "Old whitening offer". It spent $480 and brought no leads.
  2. Keep "Free cleaning offer" running and test one new version of it.
  3. Add new ads once this week, all together, so Meta only has to relearn once.

## report.md

---

# Weekly ads report: Dec 14 to Dec 20 (Bright Smile Dental)

**13 leads this week.** Cost per lead: $76.92 against a $87.50 target.

- Meta counted 13. Your records show 11. Gap: 2.
- Spend: $1,000.00 (week before: $1,000.00).
- Best ad: Free cleaning offer, $65.88 per lead on 34 leads.
- Next week: Pause "Old whitening offer". It spent $480 and brought no leads.
- Counts are full-week totals, so late results may be missing.
- Changed this week: Landing page: shorter form, 5 questions to 3

---

## email-draft.txt

```
DRAFT. NOT SENT. Read it and change any word you like below the subject line.
To: 
Subject: Ads report, Dec 14 to Dec 20

Hi,

13 leads this week. Cost per lead: $76.92 against a $87.50 target.

- Meta counted 13. Your records show 11. Gap: 2.
- Spend: $1,000.00 (week before: $1,000.00).
- Best ad: Free cleaning offer, $65.88 per lead on 34 leads.
- Next week: Pause "Old whitening offer". It spent $480 and brought no leads.
- Counts are full-week totals, so late results may be missing.
- Changed this week: Landing page: shorter form, 5 questions to 3

Thanks,
```

## The dry run

```
Dry run. Nothing is sent. Add --send to send it.
- email 1 of 1: would send ads-report-2026-12-14.pdf
- slack channel C0123456789: would send ads-report-2026-12-14.pdf
```

## numbers.json (part of it)

```json
{
 "week": {
  "start": "2026-12-14",
  "end": "2026-12-20",
  "timezone": "America/New_York"
 },
 "goal": {
  "text": "lead",
  "action_type": "lead",
  "how": "goal event 'lead'"
 },
 "rules": {
  "stop_base_multiple": 5,
  "stop_per_result_multiple": 1.5,
  "watch_multiple": 2,
  "min_days": 3,
  "ignore_recent_days": 2,
  "keep_min_results": 20,
  "keep_multiple": 1.2,
  "scale_min_results": 30,
  "scale_window_days": 28,
  "scale_step_pct": 20,
  "scale_every_days": 7,
  "fatigue_frequency": 3,
  "fatigue_ctr_drop_pct": 20,
  "fatigue_cost_rise_pct": 25,
  "rules_from": {
   "stop_base_multiple": "kpis.json",
   "stop_per_result_multiple": "kpis.json",
   "watch_multiple": "our default (estimate)",
   "min_days": "kpis.json",
   "ignore_recent_days": "kpis.json",
   "keep_min_results": "kpis.json",
   "keep_multiple": "kpis.json",
   "scale_min_results": "kpis.json",
   "scale_window_days": "kpis.json",
   "scale_step_pct": "kpis.json",
   "scale_every_days": "kpis.json",
   "fatigue_frequency": "kpis.json",
   "fatigue_ctr_drop_pct": "kpis.json",
   "fatigue_cost_rise_pct": "kpis.json"
  },
  "target_cost_per_result": 87.5,
  "max_cost_per_result": 175
 },
 "meta": {
  "spend": 1000.0,
  "impressions": 50000.0,
  "link_clicks": 572.0,
  "results": 13.0,
  "landing_page_views": 478.0,
  "video_3s_plays": 3680.0,
  "thruplays": 1100.0,
  "purchase_value": null,
  "video_impressions": 16000.0,
  "cost_per_result": 76.92,
  "cpm": 20.0,
  "link_ctr_pct": 1.14,
  "cost_per_link_click": 1.75,
  "lpv_rate_pct": 83.57,
  "conversion_rate_pct": 2.72,
  "conversion_counted_from": "landing page views",
  "hook_rate_pct": 23.0,
  "hold_rate_pct": 29.89,
  "roas": null,
  "no_delivery": false,
  "reach": 20800.0,
  "frequency": 2.4,
  "verdict": "within target",
  "tracking_warning": null
 },
 "spend_split": {
  "named_countries": [
   "US"
  ],
  "by_country": [
   {
    "country": "US",
    "spend": 1000.0
   }
  ],
  "by_placement": [
   {
    "placement": "facebook feed",
    "spend": 560.0
   },
   {
    "placement": "instagram stories",
    "spend": 290.0
   },
   {
    "placement": "instagram reels",
    "spend": 150.0
   }
  ],
  "outside_named": [],
  "outside_spend": 0.0
 }
}
```
