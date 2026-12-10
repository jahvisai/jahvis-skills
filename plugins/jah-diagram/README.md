# jah-diagram

Describe a process or a system in a sentence. Get back a clean, readable diagram as one HTML file you can open,
screenshot or export.

![Example session: drawing a flowchart from one sentence](assets/demo.svg)

## What it produces

![A real diagram from this skill: a content website's architecture](assets/example-diagram.png)

- One self-contained `.html` file per diagram, saved in `diagrams/` in your project. It opens in any browser.
- 27 diagram types: flowchart, architecture, sequence, state machine, data model, timeline, swimlane, quadrant,
  org chart, Gantt, funnel, loop and more.
- A light skin (default) and a dark skin, both with one accent color, so the reader knows where to look.
- On request, a PNG or SVG copy for slides and docs.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- A new hire or client cannot picture how a process flows (a call becoming a booked job, an order being shipped).
- You need a system map for a doc, a pitch deck or a handoff.
- You want a timeline, org chart or Gantt plan that looks designed, not clip-art.

Skip it when a short table or list says the same thing. Skip it for social carousels and slide decks.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-diagram/` | You draw diagrams in many projects: docs, client work, proposals. |
| Project | `<your-project>/.claude/skills/jah-diagram/` | One project has its own brand skin and teammates should get it too. Commit the folder. |

Recommendation: install it **globally**. Diagrams come up in every kind of project, not just one.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-diagram skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-diagram/skills/jah-diagram) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-diagram/skills/jah-diagram ~/.claude/skills/
```

Run it with `/jah-diagram`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-diagram@jahvis-skills
```

Run it with `/jah-diagram:jah-diagram`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-diagram`.

## Set up

Nothing to set up to draw. You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- A web browser to open the HTML file.
- Python 3, only for the skin check (`scripts/lint-skin.py`).
- For PNG export only: [Playwright](https://playwright.dev/python/docs/intro) (`pip install playwright`, then
  `playwright install chromium`). The skill checks for it and tells you if it is missing.

## How to use it

```
/jah-diagram Draw a flowchart of how a customer call becomes a booked job: call, quote, deposit, schedule, visit, invoice.
```

1. It picks the diagram type and reads that type's layout rules.
2. It writes `diagrams/<name>.html` and checks the colors and fonts.
3. You open the file in your browser.

Other prompts that trigger it:

- `Make the same diagram in the dark skin.`
- `Draw an org chart of my team: owner, two managers, five techs.`
- `Export that diagram as PNG.`

## Customize it

Edit your copy of the skill folder:

- **Your brand colors and fonts:** change the hex values and font names in
  `references/style-guide.md`, then the `:root` block in each `assets/template*.html`. Run
  `python3 scripts/lint-skin.py --all` to confirm every file matches.
- **Where diagrams are saved:** change `diagrams/<short-name>.html` in section 12 of `SKILL.md`.
- **Fewer diagram types:** delete the `references/type-*.md` files you never use and their rows in the
  selection table in `SKILL.md`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-diagram` does not appear | Check the folder is `~/.claude/skills/jah-diagram/SKILL.md`, then run `/reload-skills` or start a new session. |
| Fonts look plain | The file loads fonts from Google Fonts. Open it while online, or switch to local fonts (see `references/style-guide.md`). |
| The diagram is crowded | Ask for fewer nodes, or for an overview plus a detail diagram. The skill caps one diagram at about 9 nodes. |
| PNG export fails | Install Playwright (see Set up), then ask again. |
| Lint shows color findings after you edit the skin | A file still uses an old hex. Update it to a value in `references/style-guide.md`. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. This skill is a fork of [cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design) by
Cathryn Lavery (MIT). Bundled icons are Tabler (MIT), Simple Icons (CC0), log-z/logos (MIT) and Devicon (MIT).
Full notice in [skills/jah-diagram/ATTRIBUTION.md](skills/jah-diagram/ATTRIBUTION.md). Repo license:
[LICENSE](../../LICENSE).
