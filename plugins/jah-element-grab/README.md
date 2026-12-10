# jah-element-grab

Captures one element on a web page (markup, real CSS, cropped screenshot) and writes a paste-ready prompt another Claude session can fix it from.

![Example session: grabbing a button and writing PROMPT.md](assets/demo.svg)

## What it produces

- A capture folder, `.element-grabs/<label>/`, with the element's markup, its computed style, its box, and three screenshots (just the element, with context, whole page).
- A `PROMPT.md` that holds everything inline: your task, the selector, the markup, the resolved CSS, the design tokens in use, the matching CSS rules, the parent chain and React component names when they exist.
- A ranked shortlist when you describe the element in plain words instead of giving a selector.

![The captured button with its surroundings](assets/element-context.png)

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- A part of a page looks wrong, and the fix will happen in another session, another repo or later.
- You want to hand a designer or developer one exact element, not a vague description.
- You want to prove a fix worked: grab the same element again and compare.

Skip it for speed or console errors (use chrome-devtools directly) or for a repeatable pass or fail test (use Playwright).

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-element-grab/` | You work on more than one website or app. |
| Project | `<your-project>/.claude/skills/jah-element-grab/` | Only one web project needs it. Commit the folder. |

Recommendation: install it **globally**. Any page in any project can need a hand-off, and the skill holds no project files.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-element-grab skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-element-grab/skills/jah-element-grab) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-element-grab/skills/jah-element-grab ~/.claude/skills/
```

Run it with `/jah-element-grab`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-element-grab@jahvis-skills
```

Run it with `/jah-element-grab:jah-element-grab`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-element-grab`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- The [Chrome DevTools MCP](https://github.com/ChromeDevTools/chrome-devtools-mcp) server, added once:

```bash
claude mcp add chrome-devtools -s user -- npx chrome-devtools-mcp@latest
```

- Python 3 with Pillow (`pip install Pillow`).

Check it is ready (global install path shown):

```bash
python3 ~/.claude/skills/jah-element-grab/scripts/element_grab.py doctor
```

You should see `Pillow : ... (cropping available)` and both `grab.js` and `find.js` present.

## How to use it

```
Open https://example.com in chrome-devtools at 1280 by 800.
/jah-element-grab Grab the main heading on this page and give me the paste-ready prompt block.
```

1. It installs two small helpers on the page, finds the element and grabs its data.
2. It takes a screenshot and crops it to the element.
3. It writes the capture folder and prints `PROMPT.md`. Paste that into the session that owns the code.

Other prompts that trigger it:

- `Capture the outlined button at the bottom and hand it off: it should match the primary button.`
- `Grab .pricing-card:nth-of-type(2) and say what CSS makes it taller than the others.`

## Customize it

Edit `SKILL.md` in your copy:

- **Output folder:** change `.element-grabs/<label>` in step 6, and add it to `.gitignore`.
- **Viewport size:** change `1280 x 800` in step 1 to the width your bug happens at (for example 375 for phones).
- **Test server port:** change `3477` to a port your live app never uses.
- **All styles:** pass `true` as the second argument to `__EG_GRAB` for every computed property.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-element-grab` does not appear | Check the folder is `~/.claude/skills/jah-element-grab/SKILL.md`, then run `/reload-skills` or start a new session. |
| `doctor` says Pillow is missing | Run `pip install Pillow`. Without it there is no cropped screenshot. |
| `__EG_GRAB is not a function` | The page reloaded. Ask it to install the helpers again. |
| No chrome-devtools tools in the session | Run the `claude mcp add chrome-devtools ...` command, then start a new session. Type `/mcp` to check. |
| The crop is in the wrong place | The page scrolled or resized between grab and screenshot. Grab and screenshot again, back to back. |
| The element is inside an iframe | Not supported. Open the iframe's own URL and grab it there. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE). Idea credit: [stablyai/orca](https://github.com/stablyai/orca) (MIT); no code was copied.
