# Product in hand

## Use it when

You sell a physical product for everyday use and buyers want to see size, feel and how it works. Hands only, no face.

## You need

- 2 to 4 clean product photos from different angles in your photos folder (`2-creative/_photos/`, or `brand/references/` in an older folder).
- One true action a hand can show from start to finish in 4 seconds.

## The method in one paragraph

Start from a real photo of the product. Make a still where a hand holds that exact product (pass the product photo as the reference and say the hand, the grip and the room), check it against the photo, then animate only the hand's one action from that approved still with the product photo sent again as a second reference. The product is always copied from its photo, never drawn from words.

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format product-in-hand --length 15 --hooks 3`.
2. Still 1 (hook): the hand already holds the product in the first frame. Still 2 (use): same hands, same room, the action about to start. Pass every product photo with `--ref`.
3. Check scale first. A product that is too big or small for the hand is a common mistake.
4. Clips: `python3 scripts/video_ads.py clip make --route clip_ref --still hook --seconds 4 --prompt "<movement>" --out clips/hook.mp4`. This route sends the approved still and your real product photos together, so the product stays the same while it moves. Use the product in hand pattern in `references/prompts.md`.
5. Watch each clip: count the fingers, follow the label and every part from first to last frame. Then `clip approve`. In `video.json` set the scene to `kind: clip`, `media` to the file, and `claim` to the product fact it shows.
6. The detail shot stays a still with motion in code. It is free and stays sharp.

## If it does not work

- The product changes shape: use fewer moving parts. One hand, one action, camera still.
- Try `--route clip`, which starts exactly on the approved still.
- Film it yourself: a phone, a window and your own hands cost $0.
