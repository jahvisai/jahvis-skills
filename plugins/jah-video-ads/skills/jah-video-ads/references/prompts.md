# Prompts for each tool

Write what the camera sees, in order. The model does not know your brief. Every clip prompt here starts from a still a person approved.

## Still from your photos (`still`, `still_backup`, `still_free`)

Five parts: what to keep, where it is, what is happening, the frame, what to leave out.

`Use the attached photos as the reference. Keep the exact same <product>: same shape, color, parts and markings. Scene: <place>, <one action>, <light and time of day>. Phone photo look, real texture, small everyday mess. Vertical 9:16, the product in the upper middle, calm empty space in the lower third. No text, no logos, no watermark.`

Leave out words like "stunning", "cinematic" and "8k". Name the light instead: "gray morning light from a window on the left".

## Presenter still

`A made-up <age range, adult> <role> in <clothes>, in <a real kind of room>. Chest up, looking into the lens, relaxed, mouth closed, one hand resting. Window light from one side, real skin texture, a lived-in background slightly out of focus. Shot on a phone at arm's length. Vertical 9:16, face in the upper middle. No text, no logos.`

Keep the still and use it for every scene with that person. If the product is in the shot, add its photos as references and say which hand holds it.

## Default clip, starts on the still (`clip`, `clip_draft`)

The first frame is already decided, so do not describe it again. Say what moves.

`<The one thing that moves>, then <what it causes>. Camera: <still, or one slow move>. Everything else stays still: the product keeps its shape, color and markings. One continuous shot. No new objects, no text.`

Example: `The hand tips the kettle and a thin line of water lands in the cup. Steam starts to rise. Camera still. The kettle keeps its shape, color and dial. One continuous shot. No new objects, no text.`

## Product in hand, from several photos (`clip_ref`)

The script adds the first lines for you: picture 1 is the approved scene, the others are the real product. You write the rest in time order.

`0 to 1 second: <the hand is already holding the product>. 1 to 3 seconds: <one action with a clear cause and effect>. 3 to 4 seconds: <the end position, held>. Handheld phone video, tiny natural shake, window light. Two hands at most, five fingers each. No face, no text, no music.`

## High-end product film (`clip_final`)

`SET: <one surface, one background color>. LIGHT: one soft light from <side>, it moves slowly across the product. CAMERA: <one slow move, named: slow push in, slow orbit to the left>. ACTION: <one small thing: a drop runs down the glass>. HOLD: the last second is still, so a cut is easy. KEEP: shape, proportions, markings and material exactly as in the pictures. AVOID: cuts, extra products, text, hands, lens flare.`

Use the same SET and LIGHT words in every shot of the film.

## Talking presenter (`presenter`)

This tool takes no prompt. It uses the still and the voice, so those two decide the quality:

- Voice: clean, no music, no echo, at least 5 seconds. Short natural sentences with real pauses.
- Still: face large enough (about a third of the height), front view, nothing over the mouth.

## When a clip is wrong, change one thing

| You see | Change |
|---|---|
| The product changes shape | Less movement, more product photos, `clip_ref` |
| Extra fingers or a third hand | One hand, crop closer, shorter clip |
| Nothing moves | Put the moving thing first in the prompt and name its effect |
| It cuts or morphs in the middle | Add "one continuous shot", one action only |
| Letters turn to nonsense | Take words out of the picture. The skill draws all text in code |
| It looks made by a computer | Window light, a real room, a normal angle, fewer adjectives |

After the third wrong result the still or the idea is wrong. Stop buying clips.
