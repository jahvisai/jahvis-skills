# Sample output: Oto Coffee Gear (a made-up business)

The product is a made-up pour-over kettle. Its reference photo, the four scene pictures and the voice are all made without a real client, so it costs nothing to run: the stills were made with Codex from the reference photo, the motion is code, the voice is a computer placeholder, the music is a bed made in code.

Folder: `skills/jah-video-ads/example/oto-kettle/`. Previews (small, placeholder voice): the product ad [oto-kettle-h1-9x16-preview.mp4](oto-kettle-h1-9x16-preview.mp4) and the people-led presenter ad [oto-presenter-9x16-preview.mp4](oto-presenter-9x16-preview.mp4). Frames: [../assets/example-video.png](../assets/example-video.png).

## 1. Plan and cost

```
python3 scripts/video_ads.py plan brief.json --idea kettle-pour --format product-demo --length 15 --hooks 2
wrote video.json: product-demo, 15s, 5 scenes (2.5, 4.0, 3.0, 3.0, 2.5), 2 hook(s).

python3 scripts/video_ads.py cost video.json
  stills     $  0.00   0 x $0.15 (fal-ai/nano-banana-pro/edit)
  AI clips   $  0.00   0s x $0.112 (fal-ai/kling-video/v3/pro/image-to-video, default)
  voice      $  0.00   voice_placeholder: free
  expected $0.00   worst case with redos $0.00   spend cap $5.00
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
  PASS size: 1080x1920, wanted 1080x1920
  PASS length: 15.00s (a 15 second ad runs 13 to 17s, planned 15s)
  PASS frame rate: 30 fps
  PASS captions: caption text found in all 8 lines
  PASS first second: hook words on screen at 0.1s and 0.9s, picture not black
  PASS loudness: -16.4 LUFS, peak -1.5 dBFS (aim -20 to -10 LUFS, peak under -1)
  PASS black frames: none
  PASS frozen frames: none
  PASS glitch frames: no jump outside the planned cuts
  PASS longest hold: longest scene 3.5s, every long scene moves, the first second moves
  PASS caption overlap: no caption on a headline or on a marked key part (from the planned boxes; you still read the frames)
  PASS end card: button color found, end card runs 2.7s
  PASS text spelling: 61 words checked
  PASS AI label in file: AI note is in the file's comment tag
```

Files:

```
creative/kettle-pour-h1/  9x16.mp4  4x5.mp4  1x1.mp4  qc-*.json
creative/kettle-pour-h2/  9x16.mp4  4x5.mp4  1x1.mp4  qc-*.json
voice/kettle-pour-h1/     voice.wav  timing.json   (placeholder)
```

## 4. Launch rows (not approved, not sent)

```
python3 scripts/video_ads.py launch video.json --client .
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
