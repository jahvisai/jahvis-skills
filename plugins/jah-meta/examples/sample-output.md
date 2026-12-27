# Sample output: Bright Smile Dental (made-up business)

All names, numbers and IDs are invented.

## `jah-meta check`

```
OK  Meta ads CLI: meta, version 1.3.1
OK  Key: found (not shown)
OK  Ad accounts this key can reach: 1
      act_1234567890  Bright Smile Dental
```

## `jah-meta campaign list`

Meta's CLI prints the list as data. Claude reads it and tells you in plain words.

```
[
  {"id": "120200000000001", "name": "Spring Special", "status": "ACTIVE", "daily_budget": "2000"},
  {"id": "120200000000002", "name": "Retargeting", "status": "PAUSED", "daily_budget": "1000"}
]
```

Budgets are in cents: `2000` is $20.00 a day.

## A change that needs a person

Claude runs `jah-meta campaign update 120200000000001 --daily-budget 10000`. A pop-up opens on the Mac. It shows the ad
account, the campaign, what it is doing now, and the change:

```
Ad account: Bright Smile Dental
Campaign: Spring Special
Now: ACTIVE
Budget now: $20.00 a day
Action: update campaign
  daily budget: $100.00
```

Turning a campaign on shows `Action: TURN ON (this can spend money)`.

Click **Approve** and it runs. Close the pop-up, or wait 100 seconds, and Claude gets "Not approved. Nothing was changed." and stops.

## The approval log

One line per answer, in `~/.jah-meta/approvals.jsonl`. The key is never in it.
