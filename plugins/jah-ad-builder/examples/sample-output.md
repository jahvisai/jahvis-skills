# Sample: draft for Bright Smile Dental (made-up business)

`launch/ad-package.json` decision (from the skill):

```
placement: new_campaign
reason: No campaign for this goal exists yet. The 3 old campaigns are paused and had a different goal.
```

Validate:

```
WARN  at $100 a day and $45 a result you get about 16 results a week. Meta wants about 50 for the learning phase, so expect 'learning limited'. Do not split into more ad sets to fix it
AD PACKAGE: PASS
```

Commands written to `launch/draft-commands.md` (every create has `--status PAUSED`):

```
jah-meta campaign create --name 'Whitening | Leads | 2026-12' --objective OUTCOME_LEADS --status PAUSED
jah-meta adset create --campaign-id <CAMPAIGN_ID> --name 'Broad US | Lead | 2026-12' --optimization-goal OFFSITE_CONVERSIONS --billing-event IMPRESSIONS --daily-budget 10000 --pixel-id 200000000000002 --custom-event-type LEAD --targeting-countries US --advantage-audience --status PAUSED
jah-meta creative create --name 'i01 | static | v1' --image creative/i01/4x5.png --page-id 100000000000001 ... --status PAUSED
jah-meta ad create --adset-id <ADSET_ID> --name 'i01 | static | v1' --creative-id <CREATIVE_ID> --conversion-domain brightsmile.example.com --pixel-id 200000000000002 --status PAUSED
jah-meta ad list <ADSET_ID>
```

The skill runs them one at a time, copies each new ID into the next command, then reads the ads back.

Do these in Ads Manager (the CLI cannot):

- `i01 | static | v1`: upload the 9x16 and 1x1 pictures under **Placement asset customization**.
- `i01 | static | v1`: add the second primary text as a text option.

A refused package looks like this:

```
AD PACKAGE: FAIL (1 to fix)
 - special_ad_categories is missing. Ask the person: is this ad about housing, credit, employment, politics, gambling or financial products? Write [] for none
```
