# jah-skool-push

Update a live Skool lesson from the lesson file in your project. It shows you every change first and edits
nothing until you say go.

![Example session: updating the lesson Connect Your Tools](assets/demo.svg)

## What it produces

- A live Skool lesson whose body matches your `LESSON.md`, with its images and attached resources.
- A preview before any change: live text next to new text, plus any hand edit on Skool it will keep.
- A short report after the push: what changed, and what is left for you.

![Mock of an updated lesson page with its resources list](assets/lesson-page.png)

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You fixed a lesson file and the live Skool page is now out of date.
- You added a download or a link and want it attached to the lesson.
- You want to see how far your live lessons have drifted from your files.

Skip it for a lesson that does not exist on Skool yet (create the lesson in Skool first), and for store pages.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| Global | `~/.claude/skills/jah-skool-push/` | You run several communities from different folders. |
| **Project (recommended)** | `<your-community-project>/.claude/skills/jah-skool-push/` | Your lesson files live in one community project. Commit the folder. |

Recommendation: install it **in your community project**. It works on that project's lesson files and saves
its settings there.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in your community project folder and paste:

```
Install the jah-skool-push skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-skool-push/skills/jah-skool-push) into .claude/skills/ in this project
```

Or in a terminal, from your community project folder:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p .claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-skool-push/skills/jah-skool-push .claude/skills/
```

Run it with `/jah-skool-push`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-skool-push@jahvis-skills
```

Run it with `/jah-skool-push:jah-skool-push`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-skool-push`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- Your own [Skool](https://www.skool.com) community, with you signed in as an admin.
- A browser Claude can drive, such as [Claude in Chrome](https://code.claude.com/docs/en/chrome).
- A lesson folder with a `LESSON.md` for a lesson that already exists on Skool.

On the first run it asks for your community address and folder names, then saves them to
`.claude/skool-push.json` in your project. No keys or passwords are needed: it uses the browser you are
already signed in to.

## How to use it

```
/jah-skool-push Show me what is live on the lesson page first, then show me every change you would make. Wait for my OK before you publish anything.
```

1. It reads the live lesson in your browser and your `LESSON.md`.
2. It shows each change, and any hand edit on Skool it will keep.
3. You reply `go`. It edits the lesson, then asks you to pick any image or file in the file window.
4. It reloads the page and confirms the live lesson matches your file.

Other prompts that trigger it:

- `Attach resources/checklist.pdf to this lesson and show me the resource list before and after.`
- `Compare the live lesson "Connect Your Tools" to my file. Change nothing.`

## Customize it

Edit `.claude/skool-push.json` in your project:

- **Your community:** `community_url`, for example `https://www.skool.com/your-community`.
- **Your folders:** `lessons_folder` (default `lessons`), `lesson_file` (default `LESSON.md`) and
  `resources_folder` (default `resources`).

Edit `SKILL.md` and `references/lesson-format.md` in your copy:

- **Your lesson style:** change the rules in `references/lesson-format.md` to match how you write lessons.
- **More than one lesson per run:** remove the "one lesson per run" rule at the end of `SKILL.md`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-skool-push` does not appear | Check the folder is `.claude/skills/jah-skool-push/SKILL.md` in your project, then run `/reload-skills` or start a new session. |
| It cannot see the lesson editor | You are not signed in as an admin in the browser Claude controls. Sign in, then run it again. |
| "Title is too long" | Resource titles max out near 30 characters and lesson titles near 50. Shorten the title. |
| A table looks flat on Skool | Skool does not keep tables. Use bullets with bold labels instead. |
| It waits on a file window | Browser tools cannot pick files from your disk. Pick the file it names, then it carries on. |

Limit: Skool has no public API for editing lessons, so this skill edits through your browser. Images and file
attachments need you to pick the file; links and text are done for you.

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
