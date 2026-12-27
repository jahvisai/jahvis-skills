# Product demo

## Use it when

The product does something you can see happen: it pours, folds, cleans, lights up.

## You need

- 2 to 4 clean product photos.
- The one thing it does best, as a product fact in `advertiser.json` (or an old `client.json`).

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format product-demo --length 15 --hooks 3`.
2. Give the best 4 seconds to the one action that proves the promise. Everything else is a still with motion in code.
3. Make 4 stills. Keep one light and one room through all of them.
4. One clip: `python3 scripts/video_ads.py clip make --route clip_ref --still benefit1 --seconds 4 --prompt "<movement>" --out clips/demo.mp4`. Cause first, then effect: the hand tips the jug, then the water lands.
5. Write what it means for the buyer, not the part name. "Gooseneck spout" is a part. "You control how fast it pours" is a reason to buy.
6. Watch, approve, validate, render, look.

## If it does not work

- The action looks false (water bends, parts melt): film that one action on a phone and use it with `clip add`.
- No budget: use motion in code for every scene, or pick `motion-graphics`.
