# Before and after (real pair only)

## Use it when

The change can be seen: a painted room, a cleaned carpet, a car, a garden. Not for health, beauty, legal or money.

## You need

- Two real pictures of the same job from the same spot, and the customer's written OK.
- A look at Meta's live ad rules for your kind of business.

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format before-after --length 15 --hooks 2`.
2. Put both files in the advertiser folder and set `result_proof` on both scenes.
3. Match them: same side, same crop, same time of day. Do not brighten only the second one.
4. Hook on the before, big and close. Show the after by second 4.
5. Say what was done and how long it took, if that is in `advertiser.json` (or an old `client.json`). Do not promise the next customer the same.
6. No AI in either picture. Not to fix light, not to clean up.

## If it does not work

- The two pictures do not match: use `service-walkthrough` and show the after at the end.
- Your ad was rejected: read the reason in Ads Manager. Do not just upload it again.
