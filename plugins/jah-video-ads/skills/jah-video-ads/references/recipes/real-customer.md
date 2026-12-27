# Real customer (never AI)

## Use it when

You have a happy customer who agrees to be in an ad. Strongest for people who already know you.

## You need

- Their phone video, or their exact written words and a screenshot that proves it.
- Their written OK to be in an ad. Put the file in `video.json` under `customer.permission`. A yes to a post is not a yes to an ad: ask for the ad by name.
- A clip they already posted: use the `finished` route (see `recipes/finished-video.md`) with `--testimonial "Their Name" --ad-ok <their yes>`.

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format real-customer --length 15 --hooks 3`.
2. Ask for a 30 second phone video with 3 questions: What was going on before? Why did you pick us? What is different now?
3. Register it: `python3 scripts/video_ads.py clip add --file clips/customer.mov --made-with own`.
4. Cut for length only. Never join two answers so they mean something new.
5. Put their best sentence first, even if they said it last.
6. If they got money, a discount or a free product, say so on screen.
7. Written words only: use the `quote` scene with the quote, the name and the proof file, over a real photo of the job or product.

## If it does not work

- No permission yet: ask for it. Until then use `founder-team`.
- Never make an AI person read a review. `validate` refuses it.
