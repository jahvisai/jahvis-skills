# Sample output: Bright Smile Dental (made-up business)

All names, numbers and IDs are invented.

## `jah-meta check`

```
OK  Meta ads CLI: meta, version 1.3.1
OK  default account: act_1234567890  Bright Smile Dental
```

## `jah-meta campaign list`

```
Spring Special   ACTIVE   $20.00 a day
Retargeting      PAUSED   $10.00 a day
```

## A change that needs a person

Claude runs `jah-meta campaign update 120200000000001 --daily-budget 10000`. A pop-up opens on the Mac with the ad
account, the campaign, its current status and budget, and the change:

```
Account: Bright Smile Dental (act_1234567890)
Campaign: Spring Special (ACTIVE), now $20.00 a day
Change: daily budget to $100.00 a day
This can spend money.
```

Click **Approve** and it runs. Close the pop-up, or wait 100 seconds, and Claude gets "Not approved" and stops.

## The approval log

One line per answer, in `~/.jah-meta/approvals.jsonl`. The key is never in it.
