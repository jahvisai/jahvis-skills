# Sample output: Trailmark (a made-up business)

Everything here is a SAMPLE. Trailmark is a made-up outdoor bottle brand. The bottle photo was itself made with the Codex image tool, then used as the reference for the ads, the same path a real client takes with a real photo. The review text, the 4.8 rating and the stat are made up and every ad says so. The likeness check was done by the builder as a demo: it is not a real owner sign-off.

Four ads, each in 1x1, 4x5 and 9x16, are in this folder: `hero-summit-*.jpg` (editorial product hero), `pack-pocket-*.jpg` (bold type-led ad), `flatlay-kit-*.jpg` (feature call-outs) and `hands-trail-*.jpg` (native phone photo). `styles/` holds one example of each of the 13 styles (the text-led ones were redrawn on 2026-12-20).

```
$ python3 scripts/ads.py choose --idea hero-summit
BEST:      Editorial product hero  (product-hero, layout editorial)
  Editorial product hero fits because a product people can hold sells best when the product is the picture.
RUNNER-UP: Offer card  (offer-card)
Picture: codex first, 2 pictures per ad. Free inside your plan.
  If codex fails, gemini costs $0.10 for 2 pictures and waits for your yes.
Ruled out:
  - Founder or team photo (founder): no written OK saved in brand/references/consent/ for a real person. ...
$ python3 scripts/ads.py generate --idea hero-summit
hero-summit: attempt 1 of 3. Engines: codex. Pictures: 9:16, 4:5
made   creative/hero-summit/source/attempt-1-9x16.png with codex (codex built-in image tool). no extra charge
made   creative/hero-summit/source/attempt-1-4x5.png with codex (codex built-in image tool). no extra charge
open   creative/hero-summit/compare-1.png  (real photos on the left, new pictures on the right)
$ python3 scripts/ads.py likeness --idea hero-summit --attempt 1 --pass --na hands,face
$ python3 scripts/ads.py likeness --idea hero-summit --attempt 1 --confirm "Owner Name"
$ python3 scripts/ads.py box --idea hero-summit --size 4x5 --box 0.635,0.215,0.902,0.878
saved the 4x5 product box. Open creative/hero-summit/box-2-4x5.png and check the frame
$ python3 scripts/ads.py box --idea hero-summit --size 9x16 --box 0.36,0.45,0.64,0.922
$ python3 scripts/ads.py render --idea hero-summit
ok     hero-summit/1x1.png  1440x1440  text fits: True  outside safe box: 0  on product: 0  text clashes: 0  contrast fails: 0
ok     hero-summit/4x5.png  1440x1800  text fits: True  outside safe box: 0  on product: 0  text clashes: 0  contrast fails: 0
ok     hero-summit/9x16.png  1440x2560  text fits: True  outside safe box: 0  on product: 0  text clashes: 0  contrast fails: 0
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
  "ai": {"generated": true, "engine": "codex", "people": "none", "likeness_confirmed_by": "Owner Name",
         "references": ["brand/references/bottle-front.jpg"], "note": "Made with an AI image tool from a real reference photo. Keep Meta's AI info label on."},
  "approved": false
}
```
