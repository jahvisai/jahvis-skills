# Edit and checks

## The edit

HyperFrames builds each cut as a web page and renders it frame by frame, so every render is the same. `build` writes one project per hook and size in `video/<idea>-<hook>/hf-<size>/` (open one with `npx hyperframes preview` to edit by hand). `render` renders it silent, then ffmpeg mixes the sound and writes `creative/<idea>-<hook>/<size>.mp4`. You can also assemble with ffmpeg alone if you prefer: the checks work on any finished mp4.

Sizes: 9:16 is 1080x1920, 4:5 is 1080x1350, 1:1 is 1080x1080.

Safe zones (only TEXT stays inside; the picture fills the whole frame, including the zones): 9:16 keeps the top 14%, the bottom 35% and 6% each side free of words (Meta's Reels guide); 4:5 keeps 6%; 1:1 keeps 7% (our rule of thumb). The wide crops of a 9:16 still keep its top, because stills are planned with the product in the upper middle.

Built in: hook words on screen from the first frame; slow motion on every picture so nothing sits frozen; captions in 2 to 4 big heavy words with a dark stroke and one active-word color, no box, placed by `cap_at` (low is the default, `top` moves it) and kept off the headline and the product's key part; the title at the top, or low if `title_at: low`; a `face` band keeps words off faces; an end card (logo, headline, button, web address) of at least 2 seconds; AI label top left on every AI scene.

## The checks (each is pass, fail or skip)

| Check | Rule |
|---|---|
| size | exact pixels for the cut |
| length | 6 s ads run 5 to 7.5 s, 15 s ads 13 to 17 s, 30 s ads 27 to 33 s |
| frame rate | 23 to 60 |
| captions | white caption text is found in the caption band in the middle of every caption line |
| first second | hook words are on screen at 0.1 s and 0.9 s and the picture is not black |
| loudness | -20 to -10 LUFS, peak under -1 dBFS. No sound is reported as skip, never pass |
| black frames | none of 0.25 s or more |
| frozen frames | no picture standing still for 1.5 s or more |
| glitch frames | no sudden jump in the picture outside the planned cuts (catches one-frame flashes and broken clips) |
| end card | the button color is on screen near the end and the end card runs at least 2 s |
| text spelling | every word on screen is in the computer's dictionary or in `spell_ok` (brand words). Skipped, with a message, when there is no dictionary |
| longest hold | no scene holds more than 4 s with no cut. In the first 6 seconds no scene holds more than 2.5 s. A scene over 2.5 s, and the first scene, must show clear motion (measured as pixel change between two frames) |
| caption overlap | from the planned boxes: no caption on a headline, and none on the scene's `key` box (the product part a scene must keep clear, as fractions `[x, y, w, h]`). A planned-box test: you still read the frames |
| AI label | when the video has AI scenes or an AI voice, the file's comment tag says AI-generated |

A pass means a rule was measured. It does not mean the ad is good.

## You judge the frames

1. `python3 scripts/video_ads.py sheet creative/<folder>/9x16.mp4` writes a picture of frames across the whole video. Open it (and the 4:5 and 1:1 sheets).
2. Read every frame: is every word spelled right; does a caption sit on a face or on the product; does the product match the reference; are there odd hands, extra parts, garbled text in a picture; is the first frame strong with the sound off; is the AI label visible?
3. Fix weak frames in `video.json` (a different still, a shorter title, a new `focus`, another motion), render that hook again (`render video.json --hooks h2 --sizes 9x16`), and open the sheet again.

Only then run `launch`.

## Also check by hand

- Open the 9:16 file in Ads Manager's preview before you turn anything on. Meta's published image sizes are 1440x1800 (4:5) and 1440x2560 (9:16); a video spec was not checked, so confirm the preview.
- Do not strip metadata when you edit further. Re-encoding can drop content credentials: keep the originals.
- Ads that show an AI person: Meta may add an "AI info" label itself. Check Meta's current ad policies before you launch.

## End card

The default end card is a sharp full-bleed product still with the product in the lower half. The price, the offer, the button and the address sit in the clean space above it, inside the safe zones. Give the last scene `media` (plus `media_4x5` and `media_1x1` if the 9:16 crop hides the clean space), `offer`, `button` and a `caption` with the address. It carries the AI-generated label because the product picture is AI. A `cutout` end card is only for the text-motion format.

## The AI label

Every scene with an AI picture, clip or person shows a small label on screen. The label must have the word AI in it, like "AI-generated" or "AI presenter". A clip bought with this skill is put on the AI list by itself, so it cannot lose the label by mistake.

Why it is strict: New York passed a law about ads with made-up AI people ([bill S8420A](https://www.nysenate.gov/legislation/bills/2025/S8420/amendment/A)). Law firms report a start date of June 9, 2026 and penalties of $1,000 for the first time and $5,000 after that. Other places have their own rules, and Meta adds its own labels. This is not legal advice: ask a lawyer about your ad and your state.
