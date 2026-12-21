# High-end product film

## Use it when

The product costs about $150 or more and its look sells it: watches, furniture, audio, perfume, design goods. This is the dearest type, so it needs one clear idea.

## You need

- 3 or more sharp studio photos from different angles.
- A yes to the price before every clip. One 4 second clip costs about $1.89.

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format product-film --length 15 --hooks 2`.
2. Choose one surface, one light and one slow movement. Write them down and use the same words in every prompt.
3. Make the hero still. Do not go on until it looks like a photo you would print.
4. Test the movement cheaply first: `python3 scripts/video_ads.py clip make --route clip_draft --still hook --seconds 3 --prompt "<movement>" --out clips/test.mp4` ($0.15). It shows you the idea, not the final look.
5. Final: `python3 scripts/video_ads.py clip make --route clip_final --still hook --seconds 4 --prompt "<film pattern>" --out clips/hero.mp4`. Use the product film pattern in `references/prompts.md`.
6. Few words: one line at the start, one near the end, then the end card. Let the picture work.
7. Use 2 clips of 4 seconds and close stills for the rest.

## If it does not work

- Markings or reflections change: ask for less camera movement, or use `--route clip_ref` at about a sixth of the price.
- Do not use this route for a talking person. Use `presenter`.
