# Founder or team talking (real person)

## Use it when

Buyers pick a person they trust: home services, health, legal, coaching, charities. This is the first choice for those, and it costs $0.

## You need

- The real person, a phone, a window, a quiet room.
- A written OK from everyone on screen.
- 3 to 5 phone clips of the place or the work to cut to.

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format founder-talk --length 15 --hooks 3`.
2. Send them this: stand facing a window, phone at eye level and upright, lens cleaned, one arm's length away. Say it 3 times like you would to a customer. Leave 1 second before and after.
3. Give them 3 questions, not a script to read: What do people get wrong about this? What do you do differently? What should someone do today?
4. Register each clip: `python3 scripts/video_ads.py clip add --file clips/owner.mov --made-with own`. It is real, so it gets no AI label.
5. Cut out the hello and the company name. Start on the strongest sentence.
6. Make one cut of the talking first, in the order you want. Then use its sound: `python3 scripts/video_ads.py voice video.json --route own --file clips/owner-cut.mp4 --words words.json`. In each scene set `media_start` to the time that scene starts, and `caption_from` to `spoken`.
7. Cut to the work while they talk. Never replace them with an AI person, voice or face.

## If it does not work

- They freeze: ask the questions out loud from behind the phone and use the answers.
- Echo or wind: record again in a parked car or a room with curtains.
- They will not go on camera: use `how-it-works`.
