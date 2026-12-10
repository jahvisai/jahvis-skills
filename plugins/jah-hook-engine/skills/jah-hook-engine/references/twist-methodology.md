# Format-vs-Concept Twist Methodology

Doctrine reference for `jah-hook-engine`, not a standalone skill. This
elaborates on the "Format vs Concept" section already in `SKILL.md` with the
one technical piece that section doesn't cover: how to decompose a source
video's format WITHOUT letting its topic leak into the new script.

Adapted from the package `scriptwriter` and `ideate` skills' TWIST flow, not
copied wording.

## The core principle

**FORMAT (copy this, it's the proven viral mechanism):**
- Hook type and mechanism. What counts as "the hook" depends on the format:
  short-form (Reels/TikTok/Shorts), the hook is whatever the host SAYS in the
  first 3 to 5 seconds (the on-screen title/caption is decoration); long-form
  (YouTube), the hook is the title, paired with the thumbnail.
- Structural shape (list, demo, story, build-in-public, before/after, rant,
  walkthrough).
- Pacing and beat timing (when the payoff lands, how long the value section
  runs).
- CTA pattern (comment-keyword, DM, link in bio).
- Visual/shot grammar (proof shot opener, screen recording, talking head,
  B-roll style).

**CONCEPT (must be net-new, this is where the creator actually says
something):**
- The topic, claim, argument, insight.
- The specific examples, numbers, frameworks, names.
- The proof anchors and stories.
- The angle on the niche.
- The belief shift being reinforced.

If both are copied, it's AI slop: the source diluted and rewritten. If neither
is copied, the structural reason the source worked is lost. The job is
**proven format plus original concept**, always.

## The isolated-subagent decomposition pattern

The whole point of a twist is "throw away concept, keep format." The failure
mode is contamination: an orchestrator that reads the full source transcript
to build the format skeleton will unconsciously drift toward the source's
specific topic when it later writes the "new" concept, because the topic is
sitting right there in its context window.

The fix is structural, not a discipline reminder: **never let the orchestrator
read the source transcript at all.**

1. Spawn an isolated subagent (Sonnet-tier is enough; this is mechanical
   extraction, not creative work) whose only job is to transcribe (or read an
   already-cached transcript) and decompose it into a FORMAT skeleton.
2. The subagent returns ONLY the skeleton: hook mechanism, hook structural
   pattern (the grammatical/rhetorical shape with the concept words stripped
   out), structural shape, ordered beat list (beat names describe structural
   function only, "DIAGNOSE BOTTLENECK" not "DIAGNOSE HVAC PRICING"), pacing
   notes, CTA pattern, visual/shot grammar, and the signature psychological
   move.
3. The subagent also returns one line, a **source concept signature**: a
   generic phrase naming what the source is about at the topic level (e.g.
   "small-business consulting transformation," not "HVAC duct cleaning
   pricing"). This is the only piece of concept-level information that
   crosses back to the orchestrator, and only for the overlap check in the
   next step, never to build the new script from.
4. The orchestrator works exclusively from that returned skeleton for the rest
   of the flow. It never opens the full transcript, never second-guesses the
   decomposition by re-reading the source. The subagent's return is the
   canonical decomposition.

This is a token-efficiency win too (a 30-minute long-form transcript can run
40K+ tokens the orchestrator never needs), but the reason it's mandatory is
concept isolation, not context budget.

### Anti-slop check (after writing the new beats)

Because the orchestrator never had the source transcript, it can't
self-verify against it directly. Instead: scan the written beats and confirm
none of them topic-overlap with the subagent's source concept signature. If
anything looks suspiciously close, or there's genuine uncertainty, send the
suspect beats back to the SAME subagent and ask whether they overlap with
concept content from the source. If yes, throw out the concept and rebuild it,
keeping the format, with a genuinely different idea.

## The source-creator recognition test

A successful twist passes this test:

> If the source creator saw the new video, they'd recognize the format but
> not the idea.

Concretely: the new concept must sit in a different topic-space than the
subagent's source concept signature. If the source creator (or anyone who
knows the source video) would recognize the IDEA, not just the shape, restart
the concept step. This is the same bar `jah-hook-engine` Step 6 already states
inline ("if the original creator whose format inspired this saw your video,
they would recognize the format, not the idea"); this reference exists so the
isolated-subagent mechanics that make the test actually enforceable don't have
to be restated inline every time.

## When to reach for the isolated-subagent pattern

Any time `jah-hook-engine` Step 6 (or any other skill doing a format-vs-concept
twist) is working from a real source video rather than
`references/framework.md`'s generic structural shells: spawn the decomposition
subagent first, work only from its skeleton, run the source-creator test
before finalizing the beat sheet.
