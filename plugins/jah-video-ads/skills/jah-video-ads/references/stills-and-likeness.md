# Stills first, then motion

Make and approve the anchor stills before any motion. A clip made from a still that drifted from the real product will drift worse.

## The loop (per still)

1. **Pick 1 to 4 reference photos** that show the real thing clearly: clean, evenly lit, different angles. More photos of the same item help; messy photos hurt.
2. **Write the prompt** with the pattern in `formats.md`: what to keep, the new scene, the composition. State clothing for any person. One scene per still.
3. **Make it.**
   - Free, if you have a paid ChatGPT plan with Codex: `codex exec --skip-git-repo-check -s workspace-write -i brand/photos/ref.png -- "<prompt>. Save it as stills/hero.png"`. The `-i` photo goes before `--` so it is not read as the prompt. If Codex says its default model is not supported on your account, add `-m <a model your account lists>`. If the file is not where you said, look in the Codex generated images folder. Register it: `python3 scripts/video_ads.py still add --id hero --file stills/hero.png --ref brand/photos/ref.png --route still_free --prompt "<the prompt>"`.
   - Paid default: `python3 scripts/video_ads.py still make --id hero --ref brand/photos/ref.png --prompt "<prompt>"` shows the price and stops. Add `--yes` to buy it. Backup model: `--route still_backup`.
4. **Check against the reference.** `still check --id hero` writes `stills/checks/hero-likeness.png`: your reference photos on the left, the new still on the right. Open it.
5. **A person decides.** Compare six things: `shape`, `color`, `marks` (logos, labels, engraving, buttons), `parts` (any added or missing part, handle, strap, label), `text` (any letters: AI often garbles them), `scale` (is the size believable next to the hand, the mug, the room). Then `still approve --id hero --by "Their Name" --all-pass`, or `still reject --id hero --reason "handle too short"`. The script will not approve without the sheet, a name and all six items. A scene that uses a still that is not approved fails `validate`.
6. **Redo limit: 3 attempts per still.** Each `still add` or `still make` for the same id is one attempt. After 3 the script stops. Then change the references (better photos, a different angle) or the idea. Do not keep rolling.

If an AI still shows a person, the person is made up or is the owner with a written permission file (`--person-ref --permission file`). A real person's photo as a reference without a permission file is refused. Children are refused.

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

- Real photos of the real thing win when they are good. AI fills gaps: a place the client cannot film, a scene that would cost a shoot.
- Never ask AI to improve the product (a new color, bigger, an extra feature).
- A result picture (a finished job, a skin change, a number) is never AI.
