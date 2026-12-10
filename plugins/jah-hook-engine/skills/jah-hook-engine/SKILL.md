---
name: jah-hook-engine
description: Turn one content idea into scored angles, a menu of 4-layer hooks and a beat-sheet script, saved as one markdown file. Use when the user says "content idea", "give me angles", "generate hooks for", "turn this idea into a script", "develop this idea", "hook engine", or "what angles should I take on".
---

# jah-hook-engine

One idea in. Scored angles, a hook menu and a drafted beat-sheet script out, saved to one idea file the user
owns. Works in Claude Code and any chat with file access.

## Inputs

- A **free-text idea** ("why frizz comes back two days after a blowout"), OR
- An **idea file** the user names, default folder `content/ideas/`. If no file exists yet, create
  `content/ideas/<YYYY-MM-DD>-<short-slug>.md` with the idea as its title, so the output has a home.

## The user's files (read if present, never required)

| File (default path in the project) | Used for |
|---|---|
| `brand/VOICE.md` | How the user talks. Hooks and scripts must sound like this. |
| `brand/BANNED-PHRASES.md` | Words and openers the user never uses. Hard gate. |
| `brand/PILLARS.md` | The user's content pillars. Every angle maps to one. |
| `brand/STORIES.md` | True stories, numbers and results the user can cite. Never invent proof. |
| `content/hooks/hook-library.md` | The user's own swipe file of proven hooks. Pull candidates from it first. |
| `content/offers.md` | Offers and CTA keywords. |

If a file is missing, say so in one line and continue with the built-in rules below. Never create these files
unless the user asks.

## Mandatory reads before generating

1. `references/structures.md`: the 8 spoken-hook structures (Educational/Tutorial, Secret Reveal,
   Contrarian/Negative, Raw Shock, Question, Experimentation, Fortuneteller, Comparison), what each does to a
   viewer, and a fill-in template for each. Pick 3 to 4 structures per idea.
2. `references/framework.md`: hook psychology, the 3-beat rule, the 6 psychology checkpoints, the Seamless Loop,
   CTA types and the validation checklist.
3. `references/twist-methodology.md`: how to copy a proven format without copying its topic.

## Built-in voice gate (used when the user has no voice files)

- 14 words or fewer for a spoken hook. One premise per hook.
- No long dashes. Plain words. Specific numbers, tools, timeframes.
- No throat-clearing openers ("In this video", "So basically", "I want to talk about").
- No vague hype ("game-changer", "insane hack", "this changes everything").

## Flow

### Step 1: Load the idea and context
Read the idea (free text or idea file). Read the user's files above if present. If a pillar or format (Reel,
carousel, long video) is already set, keep it; otherwise infer one and confirm.

### Step 2: Gather signal on the topic
Find what already works on this topic, to inform angles. In order:
1. Hooks in the user's `content/hooks/hook-library.md` that match the topic.
2. Examples the user pastes (links, captions, transcripts of videos they like).
3. A web search for recent popular posts and articles on the topic. Cite what you use.

### Step 3: Generate 3 to 5 angles, scored
Each angle is a framing, one of the 8 structures, and which signal (if any) inspired it. Score each 1 to 10 on
pattern match, pillar fit, hook potential, timeliness, money fit and reuse across formats. Present:

```
ANGLES for: [idea]   (signal: [N examples found / none])
1. [Angle]. structure: [X]. pillar: [X]. score: [N]/10. why: [1 line]
2. ...
Pick an angle (number), or mix/redirect.
```
**Wait for the user's pick.**

### Step 4: Hook menu for the chosen angle
Pick 3 to 4 structures that fit the angle (about 2 Contrarian or Question plus the best-fit others). Pull
candidates from the user's hook library when it has matches, else write from the templates in
`references/structures.md`. Fill the `[slots]` with the topic's real tools, numbers and timelines.

Every candidate has **4 hook layers**:
- **(a) Spoken line:** 14 words max, tagged with its structure.
- **(b) Text overlay:** 1 to 2 lines, about 6 words each, that tease the spoken line without repeating it.
- **(c) Visual:** one type (`Action`, `Fake UI`, `Camera`, `Context`, `Reaction`) plus what is in frame 1.
- **(d) Audio:** one type (`Impact`, `Tension`, `Notification`, `Signature`, `ASMR`), trending audio, or
  silence, plus a one-line reason.

Run the **4-question alignment check** on every candidate:
1. Do the spoken line and the text overlay tease the SAME payoff without repeating words?
2. Does the frame-1 visual show the energy or evidence the spoken line claims?
3. Does the audio match the emotion (shock gets impact, secrets get tension, demos get notification)?
4. With sound OFF, would a viewer still know the topic inside 2 seconds?

A hook that trips a banned phrase or fails any of the 4 questions never reaches the menu. Present:

```
HOOKS for angle: [angle]
A) Spoken: "[filled hook]".  Structure: [X]. from: [hook library / template]
   Text overlay: "[line 1]" / "[line 2]"
   Visual: [type] - [frame-1 description]
   Audio: [type] - [why]
B) ...   (6 total)
Pick a hook (letter), tweak one, or ask for more.
```
**Wait for the user's pick.**

### Step 5: Fill gaps
Before scripting:
- **Ask the user** 1 to 3 short questions only if needed (a real number, the build being shown, a personal story).
  Prefer proof from `brand/STORIES.md`. Never invent a result.
- **From the offer:** use `content/offers.md` or ask for the CTA keyword.
- **From the web:** if the angle needs a striking fact, search and cite it. Never make up numbers.

### Step 6: Draft the script (format vs concept)
Copy the proven **format** (hook mechanism, pacing, beat order, CTA pattern) from a reference or from
`references/framework.md`. Invent a **new concept** anchored to the user's own proof. Never copy a source's
wording. Output a terse **beat sheet**, not teleprompter prose.

The beat sheet carries:
- **Body:** 3 beats max (setup, transformation, result).
- **Rehook line:** required when runtime is 30 seconds or longer (75+ spoken words). Place it near the middle.
- **ONE CTA**, chosen after the script walks the 6 psychology checkpoints (Pain Acceptance, Trust, Plan of Attack,
  Likability, Attention, Action).
- **A Seamless Loop plan** for short-form (Reel, TikTok, Short). Pick method 1a (extraction), 1b (comma-bridge)
  or 1c (dialogue-bridge for skits). Mark the split with `[LOOP SPLIT]` so the end fragment plus the hook read
  as one sentence. Make the final line hand off into the fragment ("so", "which means", or a question). Never
  weaken the hook to make the loop work. Film the loop line first, as one take. In the edit the fragment moves to
  the very end and the last frame matches the first.
- **Loop CTA rule:** a keyword comment-trigger ("comment GUIDE"), placed in the body after the value lands,
  spoken or on screen, and repeated in the caption. Never on the last line. Drop generic CTAs ("follow for more").

### Step 7: Save and check
Run the validation checklist in `references/framework.md`. Then write to the idea file:

```markdown
# <idea title>
Status: Scripted
Pillar: <pillar>   Format: <format>

## Angle
<chosen angle> (structure: <X>, score: <N>/10). Why: <one line>. Signal used: <sources>

## Hook
Spoken: "<hook>"
Text overlay: "<line 1>" / "<line 2>"
Visual: <type> - <frame 1>
Audio: <type> - <why>

## Script (beat sheet)
HOOK ...
BEAT 1 ...
REHOOK ... (if 30s+)
BEAT 2 ...
BEAT 3 ...
CLOSE: <CTA keyword>

## Loop plan
Method: <1a|1b|1c>
Loop line: "<fragment> [LOOP SPLIT] <hook>"
Filming note: one continuous take, film it first.

## Sources
- <links or "user's own story">
```

If the file already has research in it, append below it. Never delete what the user wrote. Report the file path
in chat.

## Format vs Concept

**FORMAT (copy this, it is the proven mechanism):** the hook mechanism (for short-form, what the host SAYS in the
first 3 to 5 seconds; for long-form, the title), the shape (list, demo, story, before/after, rant, walkthrough),
pacing, one 3 to 5 word CTA, the shot grammar.

**CONCEPT (must be new, anchored to the user):** the topic, claim and insight; the examples and numbers, from real
research or the user's confirmed proof; the angle on the pillar.

**The test:** if the original creator saw the user's video, they would recognize the format, not the idea. If they
would recognize the idea too, restart Step 6 with a new concept.

## Beat-sheet rules

- Bullets are fragments, about 10 words max. Use arrows, plus signs, "vs".
- One thought per bullet. No asides, no meta-commentary.
- Write the spoken words only where they matter (the hook, the CTA keyword, a number).
- Structure: `HOOK`, 3 to 4 beats (name, one-line intent, 2 to 6 direction bullets, `[SCREEN]` cues), `CLOSE`.

## Modes

- **Interactive (default):** stop at Step 3 and Step 4 for the user's picks.
- **`--auto`:** take the top angle and top hook, draft, save and report. Still runs every gate.
