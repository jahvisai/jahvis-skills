# Sample output: jah-competitor-finder

A run for a coach who helps freelance designers. Handles below are made up.

## The dry run table

```
Discovering competitors via 'web' for niche: coaching for freelance designers

5 candidate(s) (deduped against 6 known):

  #  handle                  relation    source why
  1  @studio_pricing_tips    direct      web    pricing coach for freelance designers
  2  @brandbuild_daily       cross_niche web    branding tips, same buyer
  3  @freelance_portfolio    direct      web    portfolio reviews for designers
  4  @clientwins_club        direct      web    client-getting tips for creatives
  5  @figma_shortcuts_hq     cross_niche web    design tool tips, overlapping audience

(dry run. Re-run with --approve h1,h2  or  --approve all  to insert)
```

## After approving 1 and 3

```
   Added @studio_pricing_tips (direct)
   Added @freelance_portfolio (direct)

Added 2 competitor(s) to accounts.
```

## The new rows in your `accounts` table

| handle | platform | account_type | niche_relation | is_active |
|---|---|---|---|---|
| studio_pricing_tips | instagram | competitor | direct | true |
| freelance_portfolio | instagram | competitor | direct | true |

The 6 handles you already tracked were never shown, and nothing was added without your yes.
