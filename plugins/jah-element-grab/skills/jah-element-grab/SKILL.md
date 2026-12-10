---
name: jah-element-grab
description: Capture one on-page element (markup, computed CSS, box, cropped screenshot) and write a paste-ready prompt block another Claude session can act on. Use when the user says "grab this element", "capture that button", "this looks wrong, hand it off", or wants a UI fix done in another session or repo.
---

# jah-element-grab: point at an element, get a prompt that can fix it

Turns "this button looks wrong" into a folder on disk plus a self-contained prompt block: the element's markup, the
CSS the browser actually resolved, the authored rules that produced it, the layout around it, and a screenshot
cropped to the element itself.

Use it when the fix has to happen in a different session, in a different repo, or later. The receiving session gets
everything it needs inline and never has to open the page.

## What it needs

- A page open in the **chrome-devtools MCP** tools (`navigate_page`, `evaluate_script`, `take_screenshot`,
  `resize_page`). No other browser dependency, no extension.
- `python3` with Pillow, for cropping. Check both with (`<skill dir>` is this skill's base directory, announced when
  it loads; for a global install it is `~/.claude/skills/jah-element-grab`):

  ```bash
  python3 <skill dir>/scripts/element_grab.py doctor
  ```

## Before you capture: two hard rules

1. **Never capture a page that is showing a credential.** An API key on screen, a filled password field, a token in
   a URL, an open password manager. Look at the page first. The extractor redacts credential-shaped strings on both
   sides (in the page and again before writing), but redaction is a backstop, not permission.
2. **Never start a test server on a port the user's live app uses** (ask if unsure; 3000 is a common one). Pick a
   dedicated port, record the PID, and stop only that PID when you are done:

   ```bash
   cd <repo> && nohup npx next dev -p 3477 > /tmp/eg-dev.log 2>&1 & echo $! > /tmp/eg-dev.pid
   ```

   ```bash
   kill "$(cat /tmp/eg-dev.pid)"
   ```

## The capture, step by step

Let `EG=<skill dir>/scripts/element_grab.py` and pick a working directory for the raw files (the session scratchpad
is right).

### 1. Open the page at a fixed size

`navigate_page` to the URL, then `resize_page` to `1280 x 800` (or the width the bug happens at). A fixed viewport
makes the captured box reproducible.

### 2. Install the extractors on the page, once

```bash
python3 $EG js install
```

Paste the output as the `function` argument of `evaluate_script`. It returns `jah-element-grab installed: ...` and
defines `window.__EG_GRAB` and `window.__EG_FIND`.

Every capture after this is a one-line call, so re-grabbing after a fix is nearly free. **A page reload, a
navigation, or a closed tab wipes them.** If a call fails with `__EG_GRAB is not a function`, install again.
`--only grab` or `--only find` reinstalls just one.

For a single capture without holding state: `python3 $EG js grab --selector 'h1'` prints a self-contained one-shot.

### 3. Resolve the target

**If you were given a CSS selector**, skip to step 4.

**If you were given a plain-English description**, resolve it first. Call, via `evaluate_script` with `filePath`
pointed at `candidates.json`:

```
() => window.__EG_FIND("the outlined button at the bottom that goes back to the dashboard")
```

Then read the shortlist:

```bash
python3 $EG candidates --file <dir>/candidates.json
```

It prints a ranked table with each element's tag, size, text, selector, and *why* it matched. **You pick.** The
scorer narrows, it does not decide, and the choice is recorded in the capture. If nothing scores, rephrase with words
that are visible on screen or name the kind of element (button, heading, card, input).

### 4. Grab the payload

`evaluate_script` with `filePath` pointed at `payload.json`, so the payload goes straight to disk instead of into the
session:

```
() => window.__EG_GRAB("body > div:nth-of-type(2) > a > button", false)
```

Second argument `true` dumps every computed property instead of the curated set. The call scrolls the element into
view, so the screenshot in the next step contains it.

### 5. Screenshot

`take_screenshot` with `filePath` pointed at `shot.png`, viewport (not `fullPage`).

If the payload carries the note `tall-element-viewport-shot-will-clip`, take it again with `fullPage: true` and pass
`--shot-mode fullpage` in the next step.

### 6. Build the capture

```bash
python3 $EG build \
  --payload <dir>/payload.json \
  --screenshot <dir>/shot.png \
  --out .element-grabs/<label> \
  --label "<short name>" \
  --repo <path of the repo that renders the page> \
  --task "<what you want changed, one or two sentences>" \
  --query '<the plain-English target, if that is how it was resolved>'
```

Writes `PROMPT.md`, `element.html`, `computed.css`, `computed.json`, `box.json`, `meta.json`, `element.png`,
`element-context.png`, `page.png`, `payload.json`. Print the capture folder path and hand over `PROMPT.md`.

Default output folder: `.element-grabs/<label>` in the current project. Offer to add `.element-grabs/` to
`.gitignore` so captures never end up in a commit. Any path works.

## Reading the result back

`PROMPT.md` is the deliverable. It is self-contained: the receiving session pastes the whole file and needs nothing
else. It carries the task, the selector, the markup, the resolved style, the design tokens actually in play, the
authored rules, the ancestor chain, React component names when they exist, and absolute paths to the screenshots so
the receiving session can `Read` them.

To verify a fix, re-grab the same selector (one line, step 4) and diff the new `box.json` and `computed.json` against
the old ones. That is the loop this skill exists to close.

## What the noise filters do, so you can trust the output

- **Rules that only set custom properties are dropped.** Tailwind v4 ships a token dump on the universal selector
  that would otherwise eat the whole rule budget.
- **Tokens are narrowed to the ones in play**: a custom property is kept only if a matched rule references it, or its
  value is distinctive and equals one of this element's computed values.
- **Framework fibers are not reported as components.** Boundaries, routers, providers and contexts wrap the element,
  they do not render it. When only those exist the capture says the element is server rendered, so search the route
  file.
- **Inert defaults are dropped from the PROMPT.md style summary** (not from `computed.json`, which keeps everything).

## When it does not work

| Symptom | Cause and fix |
|---|---|
| `__EG_GRAB is not a function` | The page navigated or reloaded. Re-run step 2. |
| `The selected page has been closed` | Open a fresh page with `new_page`, then step 2. |
| `payload reports failure: no element matched selector` | The selector is stale or in a different frame. Re-run step 3, or take a fresh `take_snapshot`. |
| Crop is offset or the wrong size | Screenshot and payload came from different scroll positions or sizes. Re-run steps 4 and 5 back to back. |
| `note: stylesheet-unreadable-cross-origin` | A stylesheet is on another origin, so its rules cannot be read. Computed style is still complete. |
| `note: selector-matched-N-elements-took-first` | Your selector is ambiguous. Use the unique selector in the payload. |
| Element lives in a shadow root or an iframe | Not supported. Grab inside that context, or target the host element. |

## Lineage

The idea comes from [stablyai/orca](https://github.com/stablyai/orca) (MIT), whose `src/main/browser/browser-grab-*.ts`
implement a browser context grab. Its payload contract shaped the safety model here: the attribute allowlist, URL
query stripping, credential redaction on both sides of the boundary, and hard budgets on every string and array.
No code was copied. See `references/payload-contract.md` for the payload format.
