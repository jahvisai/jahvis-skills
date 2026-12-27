# Stills first, then motion

Make and approve the anchor stills before any motion. A clip made from a still that drifted from the real product will drift worse.

## The loop (per still)

Reference photos live in `2-creative/_photos/` in a staged ads folder, or `brand/references/` in an older flat folder (the old `brand/photos/` is still read). The commands below use the flat path: use yours.

1. **Pick 1 to 4 reference photos** that show the real thing clearly: clean, evenly lit, different angles. More photos of the same item help; messy photos hurt.
2. **Write the prompt** with the pattern in `formats.md`: what to keep, the new scene, the composition. State clothing for any person. One scene per still.
3. **Make it.**
   - Free, if you have a paid ChatGPT plan with Codex: `codex exec --skip-git-repo-check -s workspace-write -i brand/references/ref.png -- "<prompt>. Save it as stills/hero.png"`. The `-i` photo goes before `--` so it is not read as the prompt. If Codex says its default model is not supported on your account, add `-m <a model your account lists>`. If the file is not where you said, look in the Codex generated images folder. Register it: `python3 scripts/video_ads.py still add --id hero --file stills/hero.png --ref brand/references/ref.png --route still_free --prompt "<the prompt>"`.
   - Paid default: `python3 scripts/video_ads.py still make --id hero --ref brand/references/ref.png --prompt "<prompt>"` shows the price and stops. Add `--yes` to buy it. Backup model: `--route still_backup`.
4. **Check against the reference.** `still check --id hero` writes `stills/checks/hero-likeness.png`: your reference photos on the left, the new still on the right. Open it.
5. **A person decides.** Compare six things: `shape`, `color`, `marks` (logos, labels, engraving, buttons), `parts` (any added or missing part, handle, strap, label), `text` (any letters: AI often garbles them), `scale` (is the size believable next to the hand, the mug, the room). Then `still approve --id hero --by "Their Name" --all-pass`, or `still reject --id hero --reason "handle too short"`. The script will not approve without the sheet, a name and all six items. A scene that uses a still that is not approved fails `validate`.
6. **Redo limit: 3 attempts per still.** Each `still add` or `still make` for the same id is one attempt. After 3 the script stops. Then change the references (better photos, a different angle) or the idea. Do not keep rolling.

## A real person: listed, then two steps

Who may appear is the advertiser's choice, kept in `advertiser.json` under `people`. A person listed there with `may_appear: true` may be in a still or used as a likeness reference, with no permission file. A file is needed only when the advertiser's `rules.md` says "Written OK on file before any real person is shown: yes", or for a person who is not listed (old folders keep working that way). An invented person is never posed as the real founder, a customer or a reviewer. Strangers and public figures are never shown as real people. On your own business with nobody listed, list yourself once (the script prints the line to paste).

Any made picture or frame of a real person takes two steps:

1. **Design first, with a stand-in.** Write the scene with a described stand-in ("a man in his 40s, short dark hair, navy work shirt") and no real photo. Make two or three and let the person pick one.
2. **Then the face, in one edit pass.** Send two pictures in this order: the picked design first, then the person's real reference photo. Tell the model to keep the design and match the face, hair and build to the photo exactly. Register it with `--person-ref --person "Their Name"`.

Limits that the script holds you to: two tries per still of a real person (then better reference photos, not more rolls); only that person approves the likeness (`still approve --by "Their Name"`); ask them once before their photo goes to an image or video service (`--send-photo-ok`). Anyone else's face needs that person's own yes. Children are this advertiser's choice too: off unless `rules.md` says "- Children: yes" under "## AI pictures".

## Competitor ads are words, never pictures

The research skill saves the winners you picked. Never send a competitor's picture or video to a model as a reference: the script refuses any reference from the research folder. Write the winner's structure in your own words (the shape of the frame, where the hook sits, where the person or product sits, the pacing, the kind of background), then write a new prompt from your own photos and facts. Never carry over their logo, name, faces, exact words, numbers, claims or product shots.

## Consistent character, product and place

- Reuse the **same reference photos** and the **same description words** for every still of the same product, character or place. Change only the scene.
- For a made-up presenter, approve one presenter still first, then pass it as a reference to every other still of that presenter. State the same clothing each time.
- For a place, make one wide still first and use it as a reference for the close shots.
- Check every still against the reference, never against the previous still (drift adds up).

## Then motion

- **Free first:** `motion` in code (push, pull, pan, parallax), a `cutout` of the real product, big type. A still with a slow push in a clean frame often beats an AI clip.
- **AI clip only when the scene needs real movement** (a pour, steam, a hand turning a dial). Start from an approved still, make a 3 second draft (`clip make --route clip_draft`), look at it, and only then make the final length. Compare the clip's first and last frame with the still: if the product changed, it fails.
- Keep what the AI tool returned in `clips/original/`. The copy in `clips/` is what the edit uses.

## Photo rules

- Real photos of the real thing win when they are good. AI fills gaps: a place the advertiser cannot film, a scene that would cost a shoot.
- Never ask AI to improve the product (a new color, bigger, an extra feature).
- A result picture (a finished job, a skin change, a number) is never AI.
