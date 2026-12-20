# Sample: tracking check for Bright Smile Dental (made-up business)

A failing run (the form's address lost the ad tags):

```
focused_page
  FAIL  tags reach the form  (wrong or missing: utm_campaign, utm_term, utm_content)
  PASS  test lead is in the CRM  (front desk sheet, row 17)
  FAIL  CRM row shows the right ad name  (wrong or empty: campaign, ad_set, ad)
  FAIL  click id saved with the lead  (the test fbclid is not in the CRM row)
  PASS  own thank-you page, no auto-redirect  (its own address, no auto-redirect)
  PASS  Meta counts the event once  (browser and server copy share 1 event id)
  PASS  Meta's Test events tab sees it  (Test events tab, 10:42, one deduplicated Lead)

TRACKING CHECK: FAIL. Ads stay paused. 3 to fix:
 - focused_page: tags reach the form (wrong or missing: utm_campaign, utm_term, utm_content)
 - focused_page: CRM row shows the right ad name (wrong or empty: campaign, ad_set, ad)
 - focused_page: click id saved with the lead (the test fbclid is not in the CRM row)
```

The usual cause: the landing page does not copy its address tags into the form's address. After the fix, run the test again.

A passing run writes `tracking/proof.md`:

```
# Tracking proof: Bright Smile Dental

Result: **PASS**. Checked 2026-12-20T10:55:00+00:00. Paths tested: 1.

## focused_page

- PASS: tags reach the form (all 3 tags on the form address)
- PASS: test lead is in the CRM (found in export.csv)
- PASS: CRM row shows the right ad name (QA-TEST)
- PASS: click id saved with the lead (fbclid found in the CRM row)
- PASS: own thank-you page, no auto-redirect (its own address, no auto-redirect)
- PASS: Meta counts the event once (browser and server copy share 1 event id)
- PASS: Meta's Test events tab sees it (Test events tab, 10:42, one deduplicated Lead)

## Clean-up

- PASS: the person who deletes the test rows is named (Front desk (Sam))
- PASS: the test event code is out of the live sign-up (removed)

Tracking passed. This is one of the two go-ahead checks. The client's yes is the other.
```

Zero paths tested:

```
TRACKING CHECK: FAIL. Ads stay paused. 2 to fix:
 - 0 paths were tested. That is not a pass.
 - focused_page: planned but no test lead was sent
```
