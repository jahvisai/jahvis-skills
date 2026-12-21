# Problem then fix

## Use it when

The buyer feels the problem today and would nod at the first picture. Works for new people who do not know you.

## You need

- The problem in the buyer's own words, from `research.md`.
- The fix as a product fact or a service you really do.

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format problem-fix --length 15 --hooks 3`.
2. Show the problem happening, not a sad face. Cold coffee, a dripping ceiling, a full inbox.
3. Make the problem still and the fix still in the same place, from the same side, so the change is clear without words. Do not show a body, a health change or a result you cannot prove.
4. Two short clips: `python3 scripts/video_ads.py clip make --route clip --still hook --seconds 4 --prompt "<movement>" --out clips/problem.mp4` and the same for `fix`. This route starts exactly on the still you approved.
5. Say the problem in one line, then go to the fix by second 4 or 5. Do not make people sit in the problem.
6. An AI picture of a finished job is not proof. Use real photos for any result.

## If it does not work

- The problem picture looks staged: make it smaller and more normal, or film the real thing.
- $0 version: make the stills with the free Codex route and use motion in code.
