# Lesson body standard

A lesson file (`LESSON.md`) that follows these rules looks clean on Skool and is easy for a student to follow.
Check the file against this list before you push it. Change the rules to match your own style if you like.

## How markdown shows up on Skool

| In `LESSON.md` | On the Skool page |
|---|---|
| `## Section Title` | A large heading |
| `### STEP 3: Create your API key` | A smaller heading |
| `1. ` | A numbered list |
| `- ` | A bullet list |
| `> ` | A quote block |
| `` `text` `` | Code text |
| A table | Flattened. Turn each row into a bullet with a bold label. |

## Rule 1: a STEP heading says the number and the action

```
### STEP 4: Create your API key
```

Use a verb phrase, never a bare label. `### STEP 4: API key` is wrong. Number steps from 1 with no gaps.

When you add or move a step, every "see Step 5" in the text can go stale. Name the thing instead ("the API key
you just made"), so a renumber cannot break the sentence.

## Rule 2: sub-steps inside a STEP are numbered

```markdown
### STEP 4: Create your API key

1. Click **Settings** *(bottom left)* --> click **API** --> click **Create a key**.
2. Copy the key somewhere safe. Treat it like a password.
```

Bullets belong outside steps only: concept lists, common mistakes, reference lists.

## Rule 3: click chains use arrows, bold labels and italic locations

```markdown
Click **Settings** *(bottom left)* --> click **Developer** --> click **Edit Config**
```

- Bold the label exactly as it appears on screen.
- Put `-->` between clicks.
- Put where the control lives in *(italic parentheses)* when it is not obvious.
- Start with the verb: "Click", "Open", "Turn on".

## Rule 4: callouts are short quote blocks with a bold lead-in

```markdown
> **What this does:** These instructions turn Claude into a careful builder.
```

Keep each callout to one or two sentences.

## Rule 5: anything a student copies goes in the lesson

Put the text on the page as a bold lead-in, then a quote block where every line is its own code span:

```markdown
**Copy/Paste This Prompt:**

> `You are a careful assistant with live tools connected.`
> `Look things up before you answer.`
```

Attaching the same text as a file is extra, never instead.

## Rule 6: a download holds only what the student pastes

No preamble, no comments, no "paste this into X" header in the file. That explanation goes in the lesson as
numbered sub-steps. Placeholders are loud: `PASTE-YOUR-API-KEY-HERE`, `[FILL THIS IN]`. Never a fake value that
looks real.

## Before pushing, check

- [ ] Every sub-step under a STEP is a numbered list item
- [ ] Steps run 1 to N with no gaps, and no sentence points at a step number that moved
- [ ] Every click chain uses `-->`, bold labels, and a location where it helps
- [ ] Everything a student copies is in the body as a quote block
- [ ] No download holds explanation text
- [ ] No tables (or you accept they will be flattened)
- [ ] Every link starts with `https://`
- [ ] No key, password or private link anywhere in the body
