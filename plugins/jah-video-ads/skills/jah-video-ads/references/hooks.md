# Hooks: picture, spoken line and on-screen line, planned together

The hook is the first 2 to 3 seconds. It has three parts and they must add to each other:

1. **The picture** (what the eye sees first).
2. **The spoken line** (what the ear hears).
3. **The on-screen line** (the big words at the top).

Do not repeat the same words in the spoken line and the on-screen line. If the voice asks "Is your pour-over too fast?", the screen says the answer's promise: "Pour slower. Brew better." `validate` fails a hook whose two lines are the same words.

## One body, 3 to 5 hooks

Make the body once (everything after the hook). Then make 3 to 5 hooks for the same body. Students test hooks cheaply this way: the body, offer and end card stay the same, so a change in results is the hook.

`plan --hooks 3` writes `hooks` in `video.json` from five patterns (`hooks.json`). Each hook is `{id, picture, claim, spoken, on_screen}`. Scene 1 has `"hook": true`; each hook replaces its picture and words. `render` makes one folder per hook: `creative/<idea>-h1/`, `creative/<idea>-h2/`.

| Pattern | Picture | Spoken | On screen | Check |
|---|---|---|---|---|
| problem | The moment the problem happens, no faces | The question the buyer says out loud | The problem in 5 words or fewer | The problem is real and from research.md |
| promise | The result in use | What the buyer gets | The promise in 5 words or fewer | The promise is in the brief and true |
| proof | A close detail that proves one fact | One real fact, plainly | That fact | The fact is in advertiser.json (or an old client.json) |
| curiosity | Something unexpected about the product | The gap: "most people do not know..." | A short teaser | The body answers it |
| contrast | The usual way, then ours | The usual way and why it fails | "Usual way" against "our way" | Never name or insult a competitor |

## Rules for good hooks

- The first frame already has the on-screen line (nothing fades in from black). `render` checks the first second.
- Words are short: 5 words or fewer on screen.
- The picture must work with the sound off.
- Every hook picture that shows the product is an approved still or a real clip. The `claim` names what it shows, and it must be a product fact.
- Do not make a hook that promises what the body does not show.

## Testing the hooks (paused launch)

1. `launch` writes one row per hook with `approved: false` and a `test` note: variable "hook", same body.
2. The ad-builder skill drafts them PAUSED in one ad set. You approve. Nothing is turned on by this skill.
3. Let them run until each reaches its stop line or has enough results to keep (use the rules in `kpis.json`). Compare the same number across hooks: the cost per result first, then the share of people who watch the first 3 seconds (Meta's "video plays at 3 seconds" divided by impressions) as the hook measure, and how far they keep watching as the body measure.
4. Keep the best hook, drop the rest, and write new hooks against the winner's pattern. One change at a time.

## Credit

The idea that a hook is a picture, a spoken line and an on-screen line planned together without repeating each other, and the habit of testing 3 to 5 hooks over one fixed body, are adapted from MIT-licensed work listed in `credits.md`. The patterns and wording here are our own.
