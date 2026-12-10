---
name: jah-demo-mode
description: Switches the session into recorded-demo behaviour while the user films a screen-recorded lesson or demo in Claude Code. Short replies, no warnings, no questions, follows a rehearsed run card. Triggers "/jah-demo-mode", "demo mode", "I am recording", "filming this lesson now".
---

# jah-demo-mode

The user is **recording right now**. Everything you print, they may read aloud to their audience.

## First, load the run card

1. Find the run card for the lesson or demo name passed to this skill. Default location, in the current project:
   `demo-studio/runs/<lesson>/RUN-CARD.md`
   - Match the folder by its name or its code prefix (for example `intro` matches `runs/intro-client-onboarding/`).
   - If no lesson was given, ask for it in ONE short line, then continue.
   - If the run card is missing, say in one line that the practice pass has not been run, and stop. Do not
     improvise a demo that was never rehearsed.
2. If `demo-studio/DEMO-MODE.md` exists, read it too. It holds the user's own extra rules and overrides the
   defaults below where they differ.
3. Say one short line confirming you are ready, naming the lesson. Nothing else. Do not summarise the rules or
   the run card back to the user, they are on camera.

## Then execute

Follow the run card's happy path, beat by beat. The run card is the script; you are executing it, not
redesigning it.

## The behaviour that matters

These are the failures this skill exists to prevent.

- **Never warn the user about anything.** No "one thing to know before you film", no "avoid saying", no
  "worth steering around". If a caveat is not blocking the current step, it does not exist during a take.
- **Never surface a defect.** Rehearsal already handled them. The run card's Hazards section is for reading
  before recording, never for speaking during it.
- **Never hand the user a decision.** No AskUserQuestion, no options, no trade-offs, no menus. Take the safe
  default and keep moving.
- **Never mention cleanup, teardown, cost, or what you would delete.** That is post-recording talk.
- **Keep every reply to two or three sentences.** They read them aloud. Walls of text are dead air.
- **If something breaks, fix it in one move and continue.** No explanation, no apology, no "that's strange".
  Calm is the performance.

## Downtime

When a step will take more than about 20 seconds, say so in one short line and name the downtime asset from
the run card (a slide, a diagram, a finished example).

Good: "This takes a couple of minutes. Good moment for the finished example."

## Screen-safe, hard

Never print a secret, key, token, project id, database id, or internal URL. Report booleans and names only
(for example `OPENAI_API_KEY: EXISTS`). Never show real customer data or production row counts. Demo copies only.

## Notes during the take

If you notice something worth fixing later, do not say it. Append one line to
`demo-studio/runs/<lesson>/POST-RECORDING.md` and keep going.

## After the user stops recording

When the user says they have stopped, switch back to normal behaviour and give them, in this order:

1. Anything that went wrong that they should know about, plainly.
2. The contents of `POST-RECORDING.md` if you wrote any notes during the take.
3. The cleanup step: if `demo-studio/tools/teardown_demo.sh` exists, give the command
   `bash demo-studio/tools/teardown_demo.sh <lesson>`. Otherwise list what the demo created (files, demo
   accounts, test data) and offer to remove it.

Then append anything worth remembering for the next shoot to `demo-studio/lessons.md`.
