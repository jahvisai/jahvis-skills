# Sample output: Trailmark (a made-up business)

Everything here is a SAMPLE. Trailmark is a made-up outdoor bottle brand. The bottle photo was itself made with the Codex image tool, then used as the reference for the ads, the same path a real client takes with a real photo. The review text, the 4.8 rating and the stat are made up and every ad says so. The likeness check was done by the builder as a demo: it is not a real owner sign-off.

Four ads, each in 1x1, 4x5 and 9x16, are in this folder: `hero-summit-*.jpg` (editorial product hero), `pack-pocket-*.jpg` (bold type-led ad), `flatlay-kit-*.jpg` (feature call-outs) and `hands-trail-*.jpg` (native phone photo). `styles/` holds one example of each of the 21 styles (the 8 native looks were drawn on 2026-12-23 for a made-up writing community).

Each idea names the picked ad it learns from (`learns_from` in `brief.json`, the picks in `research/picked.md`).

```
$ python3 scripts/ads.py winners
4 picked ad(s) in research/picked.md:
  product-on-a-ledge  (image, 64 days running)
    why:     one product, one promise, lots of calm space; ran for two months
    look:    product photo on a rock at sunrise, studio quality, words in the empty sky
$ python3 scripts/ads.py choose --idea hero-summit
Learns from: product-on-a-ledge
ROUTE:     photoshoot
BEST:      Editorial product hero  (product-hero, layout editorial)
  Because your picked ad 'product-on-a-ledge' is product photo on a rock at sunrise, ..., the closest look is Editorial product hero.
RUNNER-UP: Feature call-outs  (feature-callout, photoshoot)
Picture: codex first, 2 pictures per ad. Free inside your plan.
$ python3 scripts/ads.py generate --idea hero-summit --master
$ python3 scripts/ads.py likeness --idea hero-summit --attempt 1 --pass --na hands,face
$ python3 scripts/ads.py likeness --idea hero-summit --attempt 1 --confirm "Owner Name"
$ python3 scripts/ads.py generate --idea hero-summit --variants
$ python3 scripts/ads.py render --idea hero-summit
ok     hero-summit/4x5.png  1440x1800  text fits: True  outside safe box: 0  on product: 0  text clashes: 0  contrast fails: 0  brand: 0
brand check: no design rules in advertiser.json brand.design, so only the colors and font were used.
```

`creative/` after a run:

```
creative/
  hero-summit/   1x1.png 4x5.png 9x16.png concept.json likeness.json compare-1.png source/ (the untouched AI pictures)
  contact-sheet.png
  spend.json     what was spent (Codex: $0)
```

One row of `launch-sheet.json`:

```json
{
  "ad_name": "hero-summit | static | v1",
  "files": {"1x1": "creative/hero-summit/1x1.png", "4x5": "creative/hero-summit/4x5.png", "9x16": "creative/hero-summit/9x16.png"},
  "ai": {"generated": true, "engine": "codex", "people": "none", "learns_from": "product-on-a-ledge", "route": "photoshoot", "likeness_confirmed_by": "Owner Name",
         "references": ["brand/references/bottle-front.jpg"], "note": "Made with an AI image tool from a real reference photo. Keep Meta's AI info label on."},
  "approved": false
}
```
