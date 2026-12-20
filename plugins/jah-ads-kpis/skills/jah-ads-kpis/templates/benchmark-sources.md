# Where benchmarks come from, and which ones to refuse

A benchmark is what other advertisers paid. It is a rough guide. The client's own money and own numbers come first.

## Accept a number only when all five are true

1. It sits on a page you opened and read yourself, not a search snippet.
2. The page shows a year, and ideally a publish date.
3. It says what it measured (for example "median cost per lead, Facebook leads campaigns, dentists, US").
4. It says how big the sample was, or you record "not stated" and the script warns.
5. It is a data set, not an opinion: no "good CTR is 1 percent" with no source.

## Where to look

- **WordStream by LocaliQ, yearly Facebook ads benchmarks.** Click-through rate, cost per click, conversion rate and cost per lead by industry. Read the "About the data" part at the bottom for the sample.
- **Other yearly ad reports** that publish the numbers and the method (an ad platform partner, a trade body, a large agency study). Open the report, do not trust a news story about it.
- **Meta itself** publishes no industry cost-per-lead table. It only defines the metrics. Do not write "Meta says a good cost per lead is..." anywhere.
- **Stop looking for these:** we found no dated public data set with a good or bad line for CPM, frequency, landing page view rate, hook rate, hold rate, cost per qualified lead or ROAS (checked 2026-12-19). Use the client's own last 28 days. For ROAS use `break_even_roas` in `kpis.json`.

## Refuse

- A number with no year, no address, or no sample line.
- A table copied into a course, a PDF with no author or date, a forum post, a "guru" thread.
- Data older than 18 months when a newer edition exists. The script warns at 18 months.
- Another skill's benchmark table. Look up the source yourself.

## Read the page for traps

- The page may say "average" but state in "About the data" that figures are medians. Record what the page's method says.
- Medians do not multiply out. Cost per click divided by conversion rate will not equal the published cost per lead. Do not "fix" one number from the others.
- Some industry rows rest on only a few campaigns. Record the minimum if the page says it.
- Different campaign types (traffic and leads) have different numbers. Use the one that matches the client's goal.
