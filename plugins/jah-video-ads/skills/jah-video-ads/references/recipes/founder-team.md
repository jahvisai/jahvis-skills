# Founder or team talking (real person)

## Use it when

Buyers pick a person they trust: home services, health, legal, coaching, charities. This is the first choice for those, and it costs $0.

## You need

- The real person, listed in `advertiser.json` under `people` with `may_appear: true` (on your own business, that is you). A written OK only if your `rules.md` asks for one.
- A phone, a window, a quiet room, and 3 to 5 phone clips of the place or the work to cut to.
- Or, when filming is not possible: 3 or more reference photos of that person (or their `identity_asset`) for an AI photoshoot or AI video of them, labeled AI.

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format founder-talk --length 15 --hooks 3`.
2. Send them this: stand facing a window, phone at eye level and upright, lens cleaned, one arm's length away. Say it 3 times like you would to a customer. Leave 1 second before and after.
3. Give them 3 questions, not a script to read: What do people get wrong about this? What do you do differently? What should someone do today?
4. Register each clip: `python3 scripts/video_ads.py clip add --file clips/owner.mov --made-with own`. It is real, so it gets no AI label.
5. Cut out the hello and the company name. Start on the strongest sentence.
6. Make one cut of the talking first, in the order you want. Then use its sound: `python3 scripts/video_ads.py voice video.json --route own --file clips/owner-cut.mp4 --words words.json`. In each scene set `media_start` to the time that scene starts, and `caption_from` to `spoken`.
7. Cut to the work while they talk.
8. AI photoshoot or AI video of the founder instead of filming: follow "A real person: listed, then two steps" in `references/stills-and-likeness.md`. Set `person` on each AI scene (`"person": "Their Name"`, `"shows": "person"`), keep the AI label, and let only them approve the likeness. Never an invented person posed as the founder: `validate` refuses it.

## If it does not work

- They freeze: ask the questions out loud from behind the phone and use the answers.
- Echo or wind: record again in a parked car or a room with curtains.
- They will not go on camera: use `how-it-works`.
