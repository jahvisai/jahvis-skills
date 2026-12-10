# jah-film

One command before you record a lesson or tutorial. It checks the lesson, runs every student step for you in a
throwaway folder, tidies your Mac and opens what you need, so all you do is press record.

![Example session: audit, rehearsal, Mac prep and a ready note](assets/demo.svg)

## What it produces

- An audit report: PASS or FAIL for the lesson folder, links, download zip, leftover placeholders and images.
- A rehearsal verdict: every student step run end to end, with anything broken fixed before you film.
- A tidy Mac: apps you approved closed, desktop icons hidden, the download staged in `~/Downloads`.
- A short hand-off note: ready or not, what is on screen, what to show first, what to type, Do Not Disturb.
- After you stop recording: screenshots and the real output saved in the lesson folder for next time.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Right before you record a tutorial, course lesson or client walkthrough.
- When a step failing on camera would cost you a retake.
- When you film often and want the same prep every time.

Skip it for a talking-only segment with no setup to rehearse. It does not record for you.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| Global | `~/.claude/skills/jah-film/` | You record tutorials from many different project folders. |
| **Project (recommended)** | `<your-course-folder>/.claude/skills/jah-film/` | Your lessons live in one course or content folder. Commit the folder so teammates get it. |

Recommendation: install it **in your course or content project**. It works on that project's `lessons/` folder.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your course folder and paste:

```
Install the jah-film skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-film/skills/jah-film) into .claude/skills/ in this project
```

Or in a terminal, from your course folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-film/skills/jah-film .claude/skills/
```

Run it with `/jah-film`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-film@jahvis-skills
```

Run it with `/jah-film:jah-film`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-film`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) on a Mac (the prep steps use macOS commands).
- A screen recorder such as [Loom](https://www.loom.com).
- Your lessons in folders. Default layout (change it in `SKILL.md`):

```
lessons/
  <lesson>/
    script.md        the steps students follow, with "You should see" lines
    kit/             the files students download (optional)
    download/        the zip you ship (optional)
    filming.md       tabs to open, slow steps, what to show first (optional)
  lessons.md         what you learned from each take
```

If your demo writes to a database or outside service, have a **test** project ready. The skill never touches
production.

## How to use it

```
/jah-film client onboarding tutorial
```

1. It audits the lesson. If something fails, it stops, tells you in one sentence, and fixes it.
2. It rehearses every step in a throwaway folder, then cleans up.
3. It preps your Mac (asking before it closes anything), stages the download and opens your tabs.
4. You turn on Do Not Disturb and record. Then say `recording stopped`.

Other prompts that trigger it:

- `Get me ready to film lessons/pricing-page.`
- `Prep for the recording, lesson 06.2.6.`
- `recording stopped` (after the take)

## Customize it

Edit `SKILL.md` in your copy:

- **Your folder layout:** change the table "Where lessons live" (for example `course/modules/` instead of
  `lessons/`).
- **Apps to never close:** add them to Phase 3, step 2.
- **Your hand-off:** edit the 6 lines in Phase 5.
- **Your after-take steps:** edit "After the user says recording stopped".

What it does not do: it cannot turn on Do Not Disturb (macOS does not allow it), cannot press record, and only
moves windows to a second display if you have one.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-film` does not appear | Check the folder is `.claude/skills/jah-film/SKILL.md` in the project you opened, then run `/reload-skills` or start a new session. |
| It cannot find your lesson | Name the folder path, or update "Where lessons live" in `SKILL.md`. |
| The audit keeps failing on the zip | Rebuild the zip from `kit/`, or let the skill rebuild it, then run it again. |
| App list or quitting apps fails | Allow your terminal or Claude app under System Settings, Privacy and Security, Automation. |
| Screenshots fail | Allow Screen Recording for your terminal or Claude app in System Settings. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
