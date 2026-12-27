# Sample output: Oto Coffee Gear (a made-up business)

The product is a made-up pour-over kettle. Its reference photo, the four scene pictures and the voice are all made without a real client, so it costs nothing to run: the stills were made with Codex from the reference photo, the motion is code, there is no voice, the music is a bed made in code.

Folder: `skills/jah-video-ads/example/oto-kettle/`. Previews (small, music and captions, no voice): the product ad [oto-kettle-h1-9x16-preview.mp4](oto-kettle-h1-9x16-preview.mp4) and the people-led presenter ad [oto-presenter-9x16-preview.mp4](oto-presenter-9x16-preview.mp4). Frames: [../assets/example-video.png](../assets/example-video.png).

## 0. The picked winner, then the ad type

The idea in `brief.json` learns from one picked video ad in `research/picked.md` (made up here): `"learns_from": {"pick": "slow-pour-closeup"}`. Its look is the first signal, the photos on file the second, and the points table only breaks a tie. With no picked video winner, `choose` and `plan` stop and say to pick winners with the research skill first.

```
python3 scripts/video_ads.py choose --idea kettle-pour --folder . --no product-photos --no customer-proof --no talking-clip

LEARNS FROM: the picked ad 'slow-pour-closeup' (A made-up coffee gear shop). Look: a hand holds the kettle in hand and pours in a thin stream, close up, bright kitchen, bold words on screen. Why it works: Opens on a question about the pour, then one close shot of the product doing the one thing it does best
BEST AD TYPE: Problem then fix
  Why: The buyer already feels this problem, so the ad opens on it and shows the way out. Also: the approved hook is already a question about the problem.
  Tool: 8s of minimax/h3-max/image-to-video at $0.08 a second + 4 stills at $0.12
  Price: about $1.12 for one version, before redos, extra hooks and voice
  Next: open references/recipes/problem-fix.md, then plan with --format problem-fix
RUNNER-UP: Talking presenter, about $1.08
  Why: A person explains one problem and one answer, and no one from the business wants to be on camera.
Business: ecommerce (guessed from the words: kettle, gear). Audience: new (assumed: people who do not know the business yet. Pass --audience knows-us for past visitors).
CAREFUL: The picked ad looks like Product in hand, but it is ruled out: you do not have 2 or more clean photos of the real product
Ruled out: product-in-hand (you do not have 2 or more clean photos of the real product); product-demo (...); product-film (the product costs $64, and this shot pays off from about $150); founder-team (...); service-walkthrough (not a fit for this kind of business); real-customer (...); app-demo (not a fit for this kind of business)
Prices checked 2026-12-20. Nothing was bought.
```

The picked ad looks like a product in hand ad, and with 2 or more product photos (`--have product-photos`) that is the pick. The made-up brand has 1 product photo, so the answer here was "no more photos". The sample below is not the top pick: it shows the free version, a product demo with stills and motion in code, so you can run it yourself for $0. The script still opens on the problem, like the pick says.

## 1. Plan and cost

```
python3 scripts/video_ads.py plan brief.json --idea kettle-pour --format product-demo --length 15 --hooks 2
wrote video.json: product-demo, 15s, 5 scenes (2.5, 4.0, 3.0, 3.0, 2.5), 2 hook(s).
Learns from the picked ad 'slow-pour-closeup' (A made-up coffee gear shop): ... Copy its structure in words only, never its picture, words, logo or claims.
Defaults used: the skill defaults (ad_defaults.json), no changes in rules.md

python3 scripts/video_ads.py cost video.json
Cost estimate for kettle-pour (default tier). Nothing is bought by this command.
  stills     $  0.00   0 x $0.12 (fal-ai/nano-banana-2/edit)
  AI clips   $  0.00   none
  voice      $  0.00   none: free
  expected $0.00   worst case with redos $0.00   spend cap $5.00
Prices come from settings.json (checked 2026-12-20). Each paid command shows its price again and waits for --yes.
```

## 2. Stills, checked by a person

```
still add --id hero --file stills/hero.png --ref brand/photos/kettle-ref.jpg --route still_free
registered still 'hero', attempt 2 of 3.    (attempt 1 put the kettle under the title, so it was made again with a caption-safe composition)
still check --id hero      -> stills/checks/hero-likeness.png (reference left, new still right)
still approve --id hero --by "<a person>" --all-pass
```

## 3. Render and checks (one hook, 9:16)

```
checks for 9x16.mp4
  pass size: 1080x1920, wanted 1080x1920
  pass length: 15.00s (a 15 second ad runs 13 to 17s, planned 15s)
  pass frame rate: 30 fps
  pass captions: caption text found in all 11 lines
  pass first second: hook words on screen at 0.1s and 0.9s, picture not black
  pass loudness: -15.7 LUFS, peak -7.4 dBFS (aim -20 to -10 LUFS, peak under -1)
  pass black frames: none
  pass frozen frames: none
  pass glitch frames: no jump outside the planned cuts
  pass longest hold: longest scene 3.5s, every long scene moves, the first second moves
  pass caption overlap: no caption on a headline or on a marked key part (from the planned boxes; you still read the frames)
  pass end card: button color found, end card runs 3.5s
  pass text spelling: 44 words checked
  pass AI label in file: AI note is in the file's comment tag
```

Files:

```
creative/kettle-pour-h1/  9x16.mp4  4x5.mp4  1x1.mp4  qc-*.json
creative/kettle-pour-h2/  9x16.mp4  4x5.mp4  1x1.mp4  qc-*.json
```

## 4. Launch rows (not approved, not sent)

```
python3 scripts/video_ads.py launch video.json --folder .
wrote launch-sheet.json row: kettle-pour | video | h1 (approved: false)
wrote launch-sheet.json row: kettle-pour | video | h2 (approved: false)
```

Each row has `files` for `9x16`, `4x5`, `1x1` and `video` (the 4:5 file), an `ai_labels` note and a `test` note (variable: hook, same body). The ad-builder skill drafts them paused.

## What a failing check looks like

```
  FAIL text spelling: not in the dictionary: Wlanut. Fix, or add to spell_ok if it is a brand word
  FAIL glitch frames: unplanned jumps at 3.00s
```

## The people-led example

`example/oto-kettle/presenter.json` is a 14.5 second `ugc-presenter` ad: one made-up woman (labeled AI-generated, speaking for the business with "we", never as a customer) in 5 Codex stills made from the kettle photo. Without a paid lip-sync clip it reads as a storyboard with a voice-over. The talking version costs $0.15 a second at 720p on the `presenter` route (about $2.18 for 14.5 s), after you approve the presenter still and record or buy the voice.
