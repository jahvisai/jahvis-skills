# Offer in motion graphics

## Use it when

The news is an offer, a date or one strong fact, and people already know you. Cheapest type: $0.

## You need

- The offer exactly as it is in `advertiser.json` (or an old `client.json`). A real deadline or none.
- A clean product photo for a cut-out, or just the brand colors and font.

## Steps

1. Plan with no deadline: `python3 scripts/video_ads.py plan brief.json --idea ID --format text-motion --length 15 --hooks 3`. With a real deadline use `--format offer`.
2. One idea per screen, 5 words or fewer, in the biggest type that fits.
3. Cut the product out of a clean photo: `python3 scripts/video_ads.py cutout --image brand/references/studio.jpg --out brand/cutout.png`.
4. Start with the number or the date, not the brand name.
5. Change the layout, not just the words, from screen to screen: big number, product, product with price, end card.
6. Music helps here. Use only a file the advertiser may use in ads.

## If it does not work

- It looks like a slide deck: fewer words, larger type, quicker cuts.
- The offer is weak: fix the offer first. No video saves it.
- You only need one frame: make a static ad with the static ads skill.
