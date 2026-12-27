# The free way: copy ads by hand from the Meta Ad Library

No key, no cost. About 3 minutes per ad.

1. Run `python3 scripts/adlib.py paste-sheet`. It makes `manual-ads.csv` in the research folder with one header row.
2. Open the Meta Ad Library: https://www.facebook.com/ads/library/. Pick your country and **All ads**.
3. Search the competitor's Page name and click the Page in the results. The address now holds `view_all_page_id=` and a number. That number is the page ID.
4. Under the Page, set **Active status** to **Active**. Scroll to load the ads. Note the total the page shows ("about 240 results" or similar): it tells you how many ads exist.
5. For each ad worth reading (start with the ones that started longest ago), add one row to the sheet:
   - **advertiser:** the Page name.
   - **ad_library_id:** the number next to "Library ID" on the ad. This lets the check compare your write-up with your data.
   - **start_date:** from "Started running on". Write it as `YYYY-MM-DD`.
   - **format:** `static`, `video` or `carousel`.
   - **primary_text, headline, cta, landing_url:** what the ad shows.
   - **copies:** if the ad says that several ads use the same creative and text, write that number. Otherwise write 1. Meta shows this on only one ad in each group, so a missing number does not mean 1 for sure.
   - **ad_library_url:** the address of the ad's detail view.
   - **tier:** `direct`, `adjacent` or `outside`.
6. Save the file. Run `python3 scripts/adlib.py import-manual`. It lists every row it could not read. If you already pulled ads the paid way, your pasted ads are added to them and nothing is lost. Ads you pasted before stay as well; add `--drop-old-pasted` to drop the ones that are not in this sheet. To start over with only the pasted ads, add `--replace`.
7. Run `python3 scripts/adlib.py rank`, then `python3 scripts/adlib.py board`, and continue with the same steps as the paid way. To keep a picture with a pick, save a screenshot of the ad into the research folder and pass it with `pick --picture <path>`.

Labels in the Ad Library can change. If a label differs from the ones above, copy the equivalent field.

You cannot see spend, targeting or sales for ordinary ads in the Ad Library. Days running and copies are the VERIFIED public sign of how long an advertiser kept paying for an ad. That it makes money is only an ESTIMATE.
