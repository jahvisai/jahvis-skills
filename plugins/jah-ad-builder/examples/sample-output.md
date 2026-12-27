# Sample: draft for Bright Smile Dental (made-up business)

Made-up ids and prices. Every block after step 1 is a command or what the script printed. Repeated notes are left out. Nobody ran the `jah-meta` commands in Meta.

## 1. The decision

From `3-launches/ad-package.json` (an old folder with no `3-launches` uses `launch/`), written by the skill:

```
placement: new_campaign
reason: No campaign for this goal exists yet. The 3 old campaigns are paused and had a different goal.
```

## 2. Put the approved ideas in the package

```
python3 scripts/ad_package.py fill-ads 3-launches/ad-package.json --folder . --url https://brightsmile.example.com/whitening --campaign-slug whitening-leads --adset-slug broad-us
```

```
FILL-ADS: 3 approved ideas written to 3-launches/ad-package.json
```

## 3. Check the package

```
python3 scripts/ad_package.py validate 3-launches/ad-package.json --folder .
```

```
Facts: advertiser.json. Approver: Dr. Lee.
Defaults used: the skill defaults (ad_defaults.json), no changes in rules.md
WARN  at $100 a day and $45 a result you get about 16 results a week. Meta wants about 50 for the learning phase, so expect 'learning limited'. Do not split into more ad sets to fix it
AD PACKAGE: PASS
```

## 4. Write the commands

```
python3 scripts/ad_package.py commands 3-launches/ad-package.json --folder .
```

```
AD PACKAGE: PASS. 9 commands, all PAUSED, written to 3-launches/draft-commands.md
```

These are the 9 commands in `3-launches/draft-commands.md`. Each one names the ad account with `--account`, and every create has `--status PAUSED`:

```
jah-meta --account act_300000000000003 campaign create --name 'Whitening | Leads | 2026-12' --objective OUTCOME_LEADS --status PAUSED
jah-meta --account act_300000000000003 adset create --campaign-id <CAMPAIGN_ID> --name 'Broad US | Lead | 2026-12' --optimization-goal OFFSITE_CONVERSIONS --billing-event IMPRESSIONS --daily-budget 10000 --pixel-id 200000000000002 --custom-event-type LEAD --targeting-countries US --start-time 2026-12-22T09:00:00-05:00 --advantage-audience --status PAUSED
jah-meta --account act_300000000000003 creative create --name 'i01 | static | v1' --image 2-creative/2026-12-19-whitening/drafts/i01/4x5.png --page-id 100000000000001 --body 'Booked by January 31: professional whitening, 1 visit, $199 (normally $320). Not happy? We refund you in full.' --title 'Whitening $199, 1 visit' --description 'Book online in 1 minute' --link-url https://brightsmile.example.com/whitening --call-to-action BOOK_TRAVEL --url-tags 'utm_source=meta&utm_medium=paid&utm_campaign=whitening-leads&utm_term=broad-us&utm_content=i01' --status PAUSED
jah-meta --account act_300000000000003 ad create --adset-id <ADSET_ID> --name 'i01 | static | v1' --creative-id <CREATIVE_ID> --conversion-domain brightsmile.example.com --pixel-id 200000000000002 --status PAUSED
jah-meta --account act_300000000000003 creative create --name 'i02 | static | v1' --image 2-creative/2026-12-19-whitening/drafts/i02/4x5.png --page-id 100000000000001 --body '212 patients rated us 4.9 stars. Not happy after your whitening visit? We refund you.' --title 'Refund if not happy' --description 'Book online in 1 minute' --link-url https://brightsmile.example.com/whitening --call-to-action BOOK_TRAVEL --url-tags 'utm_source=meta&utm_medium=paid&utm_campaign=whitening-leads&utm_term=broad-us&utm_content=i02' --status PAUSED
jah-meta --account act_300000000000003 ad create --adset-id <ADSET_ID> --name 'i02 | static | v1' --creative-id <CREATIVE_ID> --conversion-domain brightsmile.example.com --pixel-id 200000000000002 --status PAUSED
jah-meta --account act_300000000000003 creative create --name 'i04 | static | v1' --image 2-creative/2026-12-19-whitening/drafts/i04/4x5.png --page-id 100000000000001 --body 'Need whiter teeth before an event? We have openings now for 1-visit whitening.' --title 'Openings now' --description 'Book online' --link-url https://brightsmile.example.com/whitening --call-to-action BOOK_TRAVEL --url-tags 'utm_source=meta&utm_medium=paid&utm_campaign=whitening-leads&utm_term=broad-us&utm_content=i04' --status PAUSED
jah-meta --account act_300000000000003 ad create --adset-id <ADSET_ID> --name 'i04 | static | v1' --creative-id <CREATIVE_ID> --conversion-domain brightsmile.example.com --pixel-id 200000000000002 --status PAUSED
jah-meta --account act_300000000000003 ad list <ADSET_ID>
```

## 5. Check the account before the first create

```
python3 scripts/ad_package.py account-check 3-launches/ad-package.json --folder . --account act_300000000000003
```

```
ACCOUNT CHECK: OK. act_300000000000003 is the account in the package and in advertiser.json
```

The skill then runs the commands one at a time and saves each new id before the next one:

```
python3 scripts/ad_package.py record 3-launches/ad-package.json --folder . --level campaign --name 'Whitening | Leads | 2026-12' --id 120000000000101
```

```
RECORD: campaign 'Whitening | Leads | 2026-12' = 120000000000101, saved in 3-launches/build-record.json
```

At the end it reads the ads back. Every ad must say PAUSED.

## 6. Do these in Ads Manager (the CLI cannot)

- i01 | static | v1: the CLI sends one image per creative (the 4x5). To use the 9x16 for Stories and Reels (and the 1x1 where you want it), open the ad in Ads Manager, Edit, then Placement asset customization, and upload each size.
- i01 | static | v1: the CLI sets 1 primary text, 1 headline and 1 description. The other options are in ad-package.json. In Ads Manager, open the ad, Edit, and add them as text options (up to 5 each).
- i02 | static | v1: the CLI sends one image per creative (the 4x5). To use the 9x16 for Stories and Reels (and the 1x1 where you want it), open the ad in Ads Manager, Edit, then Placement asset customization, and upload each size.
- i02 | static | v1: the CLI sets 1 primary text, 1 headline and 1 description. The other options are in ad-package.json. In Ads Manager, open the ad, Edit, and add them as text options (up to 5 each).
- i04 | static | v1: the CLI sends one image per creative (the 4x5). To use the 9x16 for Stories and Reels (and the 1x1 where you want it), open the ad in Ads Manager, Edit, then Placement asset customization, and upload each size.
- i04 | static | v1: the CLI sets 1 primary text, 1 headline and 1 description. The other options are in ad-package.json. In Ads Manager, open the ad, Edit, and add them as text options (up to 5 each).
- In Ads Manager, open the campaign and confirm: status Paused, budget, the special ad category answer, the pixel on the ad set, and the preview of each ad.

## When it refuses

A package with no special category answer:

```
AD PACKAGE: FAIL (1 to fix)
 - special_ad_categories is missing. Ask the person: is this ad about housing, credit, employment, politics, gambling or financial products? Write [] for none
```

Asking for the commands again before every id is saved (the first item it lists):

```
AD PACKAGE: STOP. 7 item(s) were sent before and no id was recorded. No create is printed until each one is looked up in Meta:
- ad_set named exactly 'Broad US | Lead | 2026-12' was sent, but no id was recorded. Look it up:
    jah-meta --account act_300000000000003 adset list --fields id,name,status
  Find the row with that exact name. Then record what you found, one of:
    python3 ad_package.py record 3-launches/ad-package.json --folder . --level ad_set --name 'Broad US | Lead | 2026-12' --id <the id>
    python3 ad_package.py record 3-launches/ad-package.json --folder . --level ad_set --name 'Broad US | Lead | 2026-12' --not-created
```
