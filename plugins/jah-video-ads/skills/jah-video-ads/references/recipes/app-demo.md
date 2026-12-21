# App or screen demo

## Use it when

You sell software or an app. Show it doing one job from start to finish.

## You need

- An upright screen recording with sample data.
- No real customer names, emails or balances on screen.

## Steps

1. Plan: `python3 scripts/video_ads.py plan brief.json --idea ID --format app-demo --length 15 --hooks 3`.
2. Pick one job that takes under 30 seconds in real life. One job, not a tour.
3. Record on a phone, or a browser window made tall. Turn notifications off and use sample data.
4. Register it: `python3 scripts/video_ads.py clip add --file clips/app.mov --made-with own`.
5. Open on the finished result or the painful old way. Not on the login page.
6. Cut the waiting. If you speed it up, put "sped up" on screen.
7. Keep the words off the part of the screen that matters: mark it with `key` in the scene.

## If it does not work

- Text is too small to read on a phone: record a narrower window or zoom in on one panel.
- No recording yet: use `motion-graphics` with real screenshots. Never let AI draw your app's screen.
