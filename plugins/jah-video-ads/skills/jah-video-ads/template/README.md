# Template project

`video.json` is the whole video. Copy it into your ads folder, edit the JSON, then:

```
python3 scripts/video_ads.py validate video.json
python3 scripts/video_ads.py render video.json
```

This template uses text cards only, so it renders with no photos, clips or AI. The words are placeholders: replace every one (the numbers you write must also be in `advertiser.json` (or an old `advertiser.json` (or an old `client.json`)) or `brief.json`). To use pictures, add `"media": "brand/references/shop.jpg"` and `"kind": "photo"` (or `"clip"` with an `.mp4`) to a scene. To add 3 hook versions, fill the `hooks` list (see `references/hooks.md`). Scene kinds: `photo`, `clip`, `card`, `testimonial`, `cta`. Wrap a word in `*stars*` to color it. For a full plan from an approved idea use `plan` instead of copying this file.

End card: make one still with the product in the lower half and empty space above it (`still make` or your own tool, then `still approve`). Put it on the last scene as `media`, add `offer` and `button`, and keep the address as the caption. The skill puts the words in the clean space above the product.
