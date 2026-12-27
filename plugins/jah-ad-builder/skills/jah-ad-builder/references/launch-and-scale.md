# Launch and scale

## Before anything is switched on

1. Every draft is PAUSED. Read each one back and confirm the status.
2. Tracking passes (the funnel tracking check writes `3-launches/tracking/proof.json`, or `tracking/proof.json` in an old flat folder).
3. The approver said yes to each ad. On your own business that is you, in this chat. For a client, the plan page records it. Switching on is its own named yes.
4. A spending limit is set on the ad account in Meta, as a second lock.

Turning ads on is a different step: it goes through the `jah-meta` skill, and the person clicks Approve.

## First week

- Do not edit anything for the first 3 days. Edits restart learning.
- Judge an ad only after it ran `min_days` (3) full days. Wait 7 days after an edit.
- Stop line: start with 5 times the target (`stop_base_multiple`). Add 1.5 times the target (`stop_per_result_multiple`) for each result so far. If the ad has spent that much, turn it off. At a $20 target that is $100, plus $30 for each result.
- Under that line, wait. With no result at 2 times the target (`watch_multiple`), watch it and get a new ad ready. Do not turn it off yet. Leave out the last `ignore_recent_days` (2, or 3 for sales), because some results show up late.
- Keep an ad with `keep_min_results` (20) or more at `keep_multiple` (1.2) times the target or less.

## Scaling (our own rules of thumb, not Meta rules)

- Raise an ad set after `scale_min_results` (30) or more in 28 days, at or under the target. Raise it 20 percent, then wait 7 days. Meta does not publish a percentage for a big budget edit, so this is our own rule: check results after each step.
- Add budget to a winner. Do not edit the winner: copy it and change one thing.
- Replace an ad when all 3 are true: each person saw it `fatigue_frequency` (3) times in 7 days, link CTR is down 20 percent or more from its first week, and the cost per result is up 25 percent or more on the 14 days before.
- When the budget is on the campaign, judge the whole campaign. Do not stop one ad set because of one row.
- To cut spend, cut the weakest ads first, then lower the budget.

## Where each number comes from

Targets live in `kpis.json`. Every benchmark there carries a source and a year. A number you measured yourself says `own`. A guess says `estimate`.
