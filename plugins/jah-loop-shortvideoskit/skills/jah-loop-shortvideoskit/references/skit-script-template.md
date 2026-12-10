# Skit script template

The `[LOOP SPLIT]` convention, the 3 loop methods with one worked example each, the clone-cut
skeleton, the 8-cut arc, and the loop-format CTA rule.

## The `[LOOP SPLIT]` convention

`[LOOP SPLIT]` is a literal marker placed in the script at the exact word boundary where the
video will be cut and rejoined. Everything BEFORE the marker in the final line is the fragment
that gets physically relocated to the very end of the assembled video; everything FROM the
marker onward is what plays at the very start. The marker never appears in narration or on
screen; it exists only in `script.md` and `SHOTS.md` as an editing instruction.

**Two-way flow rule:** the fragment must read naturally in BOTH positions.
Loop join: fragment + hook = one natural sentence. Tail join: the final script line + fragment =
a natural continuation, so engineer the last line to hand off into the fragment (a connector
like "so" / "which means", or a question the fragment answers, as in method 1c). Read both
joins aloud before locking the script. And the opening hook is never weakened to make the loop
work: it must stand alone as a full viral hook; if the loop feels forced, fix the ending.

## The 3 loop methods, one worked example each

### 1a extraction

Reuse a loop line that already exists in an approved script (for example a jah-hook-engine idea file, or a `loop_script.json` from an earlier run) instead of
writing new dialogue. No new script draft; just locate the existing `[LOOP SPLIT]` line and carry it forward.

Example: the idea file's script already ends with a loop line:
`"...and that's the exact system I use," [LOOP SPLIT] "Nobody talks about the AI tool that's
about to replace your job."` Pull that line straight into `SHOTS.md`, no new writing needed.

### 1b comma-bridge

Single-speaker comma trick, the primary loop technique. One sentence written with a
comma; the editor cuts at the comma and moves the first half to the end.

Example:
```
"Don't make CTAs at the end of your videos," [LOOP SPLIT] "if you're just trying to get more
views, then this is the mistake costing you reach."
```
The editor relocates `"Don't make CTAs at the end of your videos,"` to the very end of the
video; the video now opens on `"if you're just trying to get more views..."` and closes back into
`"Don't make CTAs at the end of your videos,"`, which reads straight into the opening line again.

### 1c dialogue-bridge (skit default)

Two-hander clone-cut banter. Character B asks A to repeat themselves; A's answer IS the loop
line.

Example:
```
B: "wait, what was the first thing you said?"
A: "I said" [LOOP SPLIT] "AI isn't coming for your job, it's coming for your to-do list."
```
A's full spoken line across the cut is one continuous take: `"I said... AI isn't coming for your
job, it's coming for your to-do list."` The editor splits at `[LOOP SPLIT]`, moves `"I said"`
(the fragment) to the very end of the video, and opens the video on `"AI isn't coming for your
job..."`.

## Clone-cut skeleton (1c default)

- **Character A**: black shirt, delivers the setup and the loop line.
- **Character B**: white shirt, the clone-cut of the same performer (pitch-shifted voice per
  SKILL.md Step 5), delivers the escalation and the "wait, what did you say" bridge line.
- **Single location**: one continuous set/background across both characters, so the clone-cut
  reads as two versions of the same person in the same room, not two different scenes.
- **Arc** (4 beats):
  1. **Setup pitch**: A states the premise/claim.
  2. **Escalation**: B pushes back or raises the stakes.
  3. **Wide-shot title reveal**: a wide shot carries the on-screen title/hook text.
  4. **Loop bridge**: B asks A to repeat themselves; A's answer is the loop line, containing
     `[LOOP SPLIT]`.

## The 8-cut arc (from 3 base clips)

The reference skit is about 14 seconds across 8 cuts, built from only 3 generated clips (SKILL.md
Step 3). Cuts are edits, not new generations:

1. Loop-point clip, opening portion (post-`[LOOP SPLIT]` frame onward). From Generation 1.
2. B clone-cut, reaction cutaway. From Generation 2.
3. A clone-cut, setup continuation. From Generation 1 (different in/out points) or Generation 2.
4. B clone-cut, escalation line. From Generation 2.
5. A clone-cut, response. From Generation 1 or 2.
6. Wide title-reveal shot. From Generation 3.
7. B clone-cut, "wait, what did you say" bridge. From Generation 2.
8. Loop-point clip, tail portion (pre-`[LOOP SPLIT]` fragment). From Generation 1, the same
   source clip as cut 1, never a separate generation.

## Loop-format CTA rule

The skit carries ONE CTA: a functional keyword-DM comment-trigger ("comment [3 to 5 word
keyword]"). It DOES belong in the video so the comment gets earned. Placement is the whole
game:

- Put it MID-BODY as an ON-SCREEN TEXT OVERLAY on one of the middle cuts (for a skit, an
  overlay keeps it out of the diegetic dialogue so the characters never break to "sell").
  Good home: on or right after the wide title-reveal cut (the natural mid-skit beat).
- Keep it OFF the final cut and the last 1 to 2 seconds. The tail cut is the relocated loop
  fragment that flows back into the hook; any CTA there breaks the loop and gives the viewer
  a reason to stop.
- Do NOT have a character speak the CTA on camera in a skit (it breaks the fourth wall and
  the loop illusion); the overlay plus the caption carry it.
- Generic CTAs ("follow for more", "like and subscribe") never appear anywhere.
- Mirror the same keyword trigger in the caption as backup.
