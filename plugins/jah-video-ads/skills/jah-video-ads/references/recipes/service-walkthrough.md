# Service walkthrough (phone clips)

## Use it when

You do a job people can watch: plumbing, painting, cleaning, a kitchen, an event, a class. Seeing it done answers "can I trust them in my house?"

## You need

- 4 to 6 upright phone clips of one real job, 5 to 10 seconds each.
- A written OK from anyone on screen and from the home owner.

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format service-walkthrough --length 15 --hooks 3`.
2. Send whoever films this shot list: the problem close up, arriving with the tools, hands doing the main step, the clean-up, a slow walk past the finished job. Hold each shot still for 5 seconds.
3. Blur or crop house numbers, number plates, papers and screens.
4. Register each clip: `python3 scripts/video_ads.py clip add --file clips/job1.mov --made-with own`.
5. Open on the most active moment. A wrench turning on the leaking pipe beats a logo or a van.
6. One short line per shot, in plain words: what you do and why it matters to them.
7. End on the offer and one next step.

## If it does not work

- Only 1 or 2 clips: use them for the hook and the work, and real photos with motion in code between.
- No clips this week: use `how-it-works` now and film the next job.
- Do not fill gaps with AI pictures of the work. People would think you did that job.
