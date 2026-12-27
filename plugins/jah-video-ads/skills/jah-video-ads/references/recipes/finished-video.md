# Finished video you already have (no AI, no spend)

## Use it when

You already have a finished video (a post that did well, a clip you filmed and edited) and want to run it as a paid ad as it is. Nothing is generated and nothing is bought.

## You need

- The export with no music. Music from an app's library is cleared for posts, not for paid ads. Most apps can save a copy without it.
- A text file of every spoken word (the free transcriber in `voice-and-captions.md` makes one).
- For a customer's clip: that customer's yes to a paid ad, by name. A yes to a post is not a yes to an ad.

## Steps

1. Choose: `python3 scripts/video_ads.py choose --idea ID --folder . --have finished-video`.
2. Start: `python3 scripts/video_ads.py finished start --file clips/mine.mp4 --music-free --transcript clips/mine.txt`. It saves a frame every half second, stops if the frames do not cover the whole length, reads the transcript and takes the file's checksum (a fingerprint of the exact file).
3. Look at every frame and read the transcript: numbers, claims and names must be true and on file.
4. A customer's clip: add `--testimonial "Their Name" --ad-ok their-yes.txt` to step 2.
5. The owner watches it all the way through with sound: `finished approve --file clips/mine.mp4 --by "Name" --watched`. A file that changed since step 2 stops here.
6. Right before upload: `finished verify --file clips/mine.mp4`. A changed checksum stops the run.

## If it does not work

- No no-music export: make one in the editing app, or replace the music with a track you may use in ads.
- The frames stop short: the file is damaged or still uploading. Export it again and start over.
- The customer has not said yes to an ad: ask them. Until then use `founder-team` or `how-it-works`.
