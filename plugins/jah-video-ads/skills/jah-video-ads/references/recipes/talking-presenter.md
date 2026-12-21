# Talking presenter (AI person, labeled)

## Use it when

The message is one problem and one answer, it sounds best coming from a person, and nobody from the business will go on camera. If the owner will, use `founder-team` instead: a real person is stronger and free.

## You need

- One made-up adult, or the owner's own photo with a written OK file.
- A script of 30 to 38 words for 12 seconds of talking (`references/scripts.md`).
- The finished voice first. The mouth is made from the voice file, so a new voice means a new clip.
- Not for health, legal, money or charity ads: people could take the AI person for a real expert or someone you help.

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format ugc-presenter --length 15 --hooks 2`. Start with 2 hooks. Each hook needs its own talking clip, so each one costs money.
2. Presenter still: use the presenter still pattern in `references/prompts.md`. Mouth closed, hands simple, face in the upper middle, eyes on the lens. Make it, check it, a person approves it.
3. Mark every scene where the presenter is on screen with `"presenter": true`. The talking clip covers those scenes only, so you pay for those seconds only. Write the lines in `spoken`. The plan sets `caption_from: spoken`, so every spoken word shows as a caption in short groups.
4. Voice: your own recording (`python3 scripts/video_ads.py voice video.json --route own --file me.wav --words words.json`) or the AI voice. The free computer voice is refused here.
5. See the price: `python3 scripts/video_ads.py presenter video.json --still ID --hook h1`. Add `--yes` after the person says yes. It cuts the voice to the part where the presenter is on screen, so you pay for those seconds only.
6. Watch the clip to the end with sound: lips on the words, teeth, blinks, hands, the product. Then `python3 scripts/video_ads.py clip approve --file clips/presenter-h1.mp4 --by "Name"`.
7. Keep 1 or 2 product shots between the talking shots. The skill cuts the same talking clip closer on every second shot, so it feels edited.
8. Validate, render, look. Buy hook 2 only after hook 1 looks right.

## If it does not work

- Lips are late or soft: try `--route presenter_backup`. It is cheaper and moves more. In our test its hands moved over the product, so keep the product out of hand reach in the still. Show the price and ask again.
- The face looks like plastic: the still is the cause. Make a new still with window light, skin texture and a normal room.
- Still not right after 2 redos: switch to `founder-team` or `how-it-works`.
