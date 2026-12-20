# Sample output: jah-ads-database

Made-up business: Bright Smile Dental. Made-up numbers. The database was a local test Postgres, so no cloud account was used.
Each block is a command and what it printed. The script folder is `scripts/`.

## 1. Make the tables (safe to run twice)

```bash
node scripts/ads_db.mjs init
```

```
Created 12 table(s): kpi_targets, ad_days, ad_ideas, launch_ads, competitor_ads, audits, reports, decisions, change_log, tracking_checks, leads, clients.
```

Run again and it says `All tables were already there. Nothing was changed.`

## 2. Save the client folder

```bash
node scripts/ads_db.mjs sync --client ../clients/bright-smile
```

```
Synced client "bright-smile" from bright-smile.
  clients: 1 read, 1 added
  kpi_targets: 1 read, 1 added (first targets saved)
  audits: 1 read, 1 added
  competitor_ads: 2 read, 2 added
  ad_ideas: 6 read, 6 added
  launch_ads: 2 read, 2 added
  tracking_checks: 1 read, 1 added
  reports: 2 read, 2 added
  decisions: 6 read, 6 added
  change_log: 2 read, 2 added
Added 24 new row(s) in all. Running this again with the same files adds 0.
```

A file that is not in the folder is listed like this, and its table is left as it is:

```
No data (file not found, so those tables were left as they are): kpis.json, reports/*/numbers.json
```

## 3. Pull Meta's daily numbers (GET only)

```bash
node scripts/ads_db.mjs pull-days --client ../clients/bright-smile --days 28
```

```
Pulled 6 ad-day row(s) for "bright-smile": 2026-12-07 to 2026-12-20, 4 day(s) with delivery. Currency USD, account time zone America/New_York.
Replaced 0 row(s) already saved for those days (Meta keeps adjusting recent days). Result counted: lead.
```

## 4. Save a lead file (no names, emails or phone numbers)

```bash
node scripts/ads_db.mjs leads --client ../clients/bright-smile --csv leads.csv
```

```
Saved 2 lead record(s) for "bright-smile": 2 new, 0 updated (status and sale amount are refreshed).
```

A file with an `email` column is refused, and nothing is written:

```
ERROR Refused: the CSV has column(s) that look like a person's details: "email". People's names, emails and phone numbers stay in the client's own CRM. Delete those column(s) from a copy of the file and run it again. Nothing was written.
```

## 5. Ask questions (read only)

```bash
node scripts/ads_db.mjs query --question cost_per_result_by_week
```

```
client_key    week_start  result_event  currency  spend   results  cost_per_result  target  maximum  against_target  rows_with_no_result_data
------------  ----------  ------------  --------  ------  -------  ---------------  ------  -------  --------------  ------------------------
bright-smile  2026-12-07  lead          USD       260.00  10       26.00            25      40       above target    0
bright-smile  2026-12-14  lead          USD       350.00  10       35.00            25      40       above target    0
```

```bash
node scripts/ads_db.mjs query --question spend_with_no_results
```

```
client_key    ad_name                      currency  spend   results  first_day   last_day    days_with_no_result_data
------------  ---------------------------  --------  ------  -------  ----------  ----------  ------------------------
bright-smile  saturday-open | static | v1  USD       110.00  0        2026-12-08  2026-12-15  0
```

A write is refused:

```bash
node scripts/ads_db.mjs query --sql "delete from leads"
```

```
ERROR Only a read is allowed here: the SQL must start with SELECT or WITH. Nothing was run.
```
