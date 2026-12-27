# Sample output: jah-ads-kpis

This is `kpis.md` for a made-up business, Bright Smile Dental. The benchmark lines are read from the published WordStream by LocaliQ 2026 report. The client numbers are invented.

---

# KPI targets for Bright Smile Dental

Built 2026-12-19. A KPI is a number you check to know if your ads are working. Every number below says where it came from: **ACCOUNT DATA** (measured in your own ad account), **BENCHMARK** (published by someone else, with a year) or **ESTIMATE** (our math or our rule, not measured).

## 1. The most you can pay for a result

Start with the business's own money, not an industry average. Averages tell you what others pay. They do not tell you what this business can afford. This is a lead business: a lead or a call comes first, and only some become customers, so the close rate matters.

- Revenue per customer $1,200 minus cost to deliver $500 = profit per customer $700.
- The most you can pay to win one customer and break even: $700.
- Our target is 50 percent of that: $350 per customer.
- Only 25 of every 100 leads become paying customers (close rate 25%).
- So the most you can pay per lead = $700 x 0.25 = $175.
- Target per lead = $350 x 0.25 = $87.50.
- Break-even ROAS = $1,200 / $700 = 1.71. Each $1 of ads must bring in $1.71 of sales just to pay for itself.
- 60 of every 100 leads are qualified (a real buyer, by the business's own test). So the most you can pay per qualified lead = $175 / 0.6 = $291.67.

Example: you spend $1,750 and get 10 leads at exactly the most you can pay ($175 each). That brings in 2.5 paying customers and $1,750 of profit before ad costs. The ads cost $1,750. At the most you can pay you break even or better. Any cheaper is profit. [ESTIMATE: our math from your figures]

## 2. The one number to watch

Goal: leads. Watch **cost per lead**: target $87.50, most $175. Once you know which leads became customers, switch to cost per customer (target $350, most $700).

Why cost per customer beats cost per lead: a lead is only a name. Ad A brings leads at $10 each, but 2 in 100 buy. That is $500 per customer. Ad B brings leads at $40 each, but 20 in 100 buy. That is $200 per customer. Ad A looks cheaper and costs more. (Example numbers, not yours.)

## 3. The other numbers, in plain words

These explain why the one number moves. Do not chase them on their own.

- **CTR (click-through rate):** the share of people who saw the ad and tapped it. 1,000 people see it, 20 tap, CTR is 2%. Low CTR means the ad does not stop the scroll.
- **CPC (cost per click):** what one tap costs. You spend $40, get 20 taps, CPC is $2.
- **CPM (cost per 1,000 views):** what Meta charges to show the ad 1,000 times. $15 CPM means 1,000 views cost $15. High CPM means a crowded or poorly matched audience.
- **Click-to-result rate:** of the people who tap, the share who send the form or book. 20 taps and 2 leads is 10%. Low means the page or form is the problem, not the ad.
- **Frequency:** how many times the average person saw the ad. 3.0 means three times. Rising frequency with a rising cost means the ad is wearing out.
- **ROAS (return on ad spend):** sales divided by ad spend. Spend $100, sell $300, ROAS is 3. This business breaks even at **1.71**. [ESTIMATE: our math]
- **Cost per qualified lead:** spend divided by the leads who pass your own test for a real buyer. Target $145.83, most $291.67. [ESTIMATE: our math from your figures]

Meta publishes no good or bad line for CPM, frequency, hook rate, hold rate or landing page views. Compare the account with its own last 28 days.

What your own account showed:

- **ACCOUNT DATA** cost per result: $58.54 (reference/numbers.json, 2026, 41 results in the period)
- **ACCOUNT DATA** link ctr: 1.4% (reference/numbers.json, 2026, 41 results in the period)
- **ACCOUNT DATA** cost per link click: $2.35 (reference/numbers.json, 2026, 41 results in the period)
- **ACCOUNT DATA** cpm: $32.90 (reference/numbers.json, 2026, 41 results in the period)
- **ACCOUNT DATA** frequency: 2.1 (reference/numbers.json, 2026, 41 results in the period)
- **ACCOUNT DATA** click to result rate: 6.1% (reference/numbers.json, 2026, 41 results in the period)

What others paid (published data sets):

- **BENCHMARK** cost per lead: $61.56, Dentists & Dental Services. Measured: Median cost per lead, Facebook leads campaigns, dentists, US, USD. Sample: 452 US leads campaigns, Apr 2025 to Jun 2026; at least 4 campaigns per industry. https://www.wordstream.com/blog/facebook-ads-benchmarks-2026 (2026)
- **BENCHMARK** cost per lead: $27.39, All industries. Measured: Median cost per lead, Facebook leads campaigns, all industries, US, USD. Sample: 452 US leads campaigns, Apr 2025 to Jun 2026. https://www.wordstream.com/blog/facebook-ads-benchmarks-2026 (2026)

A benchmark is a median or an average of other advertisers. Use it as a starting guess. Replace it with your own numbers after about 30 days of ads.

## 4. Rules for stop, wait, scale and tired ads

These are **our starting rules**, not Meta's. We chose them to protect the ad money. You can change any of them in `kpis.json` (the `rules` block) when your own data says so. [ESTIMATE]

- **Stop:** start with 5 times your target, which is $437.50. Add 1.5 times your target, $131.25, for each lead so far. If the ad has spent that much, turn it off. Example: 2 leads gives $437.50 + $262.50 = $700. An ad that truly hits the target would spend $437.50 with 0 leads only 0.67% of the time (our math).
- **Watch:** 0 leads after 2 times your target ($175), but under the stop line. Still a wait. Watch it and get a new ad ready.
- **Wait:** the ad spent less than the stop line, or ran for less than 3 full days, or was edited in the last 7 days. A cheap start can be luck.
- **Promising:** 3 leads or more in 7 days at $87.50 each or less. Leave it alone. It is not a winner until it reaches the keep line below.
- **Count late results fairly:** leave out the last 2 days, both the spend and the leads. Some leads show up late.
- **Keep:** 20 leads or more, at $105 each or less (1.2 times the target).
- **Scale:** raise an ad set's budget by 20 percent when it has 30 leads or more in the last 28 days, at $87.50 each or less. Then wait 7 days. Meta says a large budget change may restart learning. It publishes no percentage.
- **Tired ad:** all 3 are true. Each person saw it 3 times or more in 7 days. Link CTR is down 20 percent or more from its first week. The cost per lead is up 25 percent or more on the 14 days before. Then make a new version (copy the ad, change one thing). Never edit the winning ad in place.
- **Budget on the campaign?** Judge the whole campaign. Do not stop one ad set because of one row.
- **New ads:** add them in one batch a week. Meta lists a new ad in an ad set as an edit that restarts learning.

**Meta's own number:** an ad set usually leaves the learning phase after about 50 results in the week after its last significant edit. A pause of 7 days or longer also restarts learning.

Why each rule is set where it is. You can change any number in kpis.json (the rules block):

- `stop_base_multiple` = 5: Stop an ad at 5 times the target with 0 results. In our simulation (200,000 ads per case, checked daily for 28 days) this line wrongly stopped 4.5% of good ads and caught 79% of ads that really cost double. Stopping at 2 times wrongly stopped 13.6% of good ads; at 3 times, 5.0%, and it caught only 22% of the bad ones.
- `stop_per_result_multiple` = 1.5: Each result buys the ad more room: 1.5 times the target on top of the stop line for every result, so an ad that is getting results is not cut too soon.
- `min_days` = 3: Never judge an ad that has run under 3 full days. Meta shows it to different people on different days, so a good or bad start can be luck.
- `ignore_recent_days` = 2: Leave the newest 2 days out of spend and results (3 for sales), because some results show up late. So a verdict is never made on today.
- `keep_min_results` = 20: Keep an ad for good once it has 20 results ...
- `keep_multiple` = 1.2: ... at 1.2 times the target or less. A little over the target is fine while it proves itself.
- `scale_min_results` = 30: Raise an ad set's budget only after 30 results in 28 days at or under the target.
- `scale_window_days` = 28: 28 days is long enough to see a real pattern, short enough to still be true.
- `scale_step_pct` = 20: Raise a budget 20 percent at most at a time. A big jump can send Meta back to learning.
- `scale_every_days` = 7: Wait 7 days between raises, so each raise is judged on a full week.
- `fatigue_frequency` = 3: A tired ad shows all 3 signs: people saw it 3 times or more in 7 days ...
- `fatigue_ctr_drop_pct` = 20: ... its link click rate is down 20 percent or more from its first week ...
- `fatigue_cost_rise_pct` = 25: ... and its cost per result is up 25 percent or more on the 14 days before.
- `watch_multiple` = 2: An ad with 0 results that has spent 2 times the target is still a wait, under the stop line, but watch it and get a new ad ready.

## 5. Reality check

- OK: the most you can pay per lead ($175) is above what similar advertisers paid ($61.56, Dentists & Dental Services, 2026). There is room.
- OK: the most you can pay per lead ($175) is above what similar advertisers paid ($27.39, All industries, 2026). There is room.
- Your own cost per result was $58.54: at or below the target ($87.50).
- At the target cost, a budget of $3,000 a month buys about 34 leads a month (estimate).
- Meta's learning phase needs about 50 results in a week. This budget gives about 8 (estimate). Run one ad set, not several. Meta may call it learning limited. Meta says that is not a penalty.

## 6. Sources

- Meta's learning phase (about 50 results in the week after the last significant edit): https://www.facebook.com/business/help/112167992830700 (page read 2026-12-19)
- Meta's list of edits that restart learning: https://www.facebook.com/business/help/316478108955072 (page read 2026-12-19)
- Targets: your own money figures in advertiser.json (or an old client.json). [ESTIMATE until real customers are counted]
- https://www.wordstream.com/blog/facebook-ads-benchmarks-2026 (2026): Median cost per lead, Facebook leads campaigns, dentists, US, USD
- https://www.wordstream.com/blog/facebook-ads-benchmarks-2026 (2026): Median cost per lead, Facebook leads campaigns, all industries, US, USD
- Note: 6 account numbers used
