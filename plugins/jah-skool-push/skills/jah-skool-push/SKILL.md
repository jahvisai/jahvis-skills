---
name: jah-skool-push
description: Update a live Skool lesson from a LESSON.md file in the project. Reads the live lesson page first, shows every change, then rewrites the body, adds images and attaches resources through the user's signed-in browser after the user says go. Use when the user says "update the Skool lesson", "push this lesson live", "attach the resources to the lesson", "add the download to Skool" or "publish lesson X".
---

# jah-skool-push

Make a live Skool lesson match the lesson file in this project. The user's own community, the user's own
lessons. Every write waits for the user's OK, because the live page may hold edits the user made by hand.

## Settings

Read `.claude/skool-push.json` in the project. If it is missing, ask the user for each value once, then save the
file (it holds no secrets, so it can be committed):

```json
{
  "community_url": "https://www.skool.com/your-community",
  "lessons_folder": "lessons",
  "lesson_file": "LESSON.md",
  "resources_folder": "resources"
}
```

- `community_url`: the user's own Skool community address.
- `lessons_folder`: where lesson folders live. Each lesson is one folder holding `LESSON.md`.
- `resources_folder`: the subfolder inside a lesson folder that holds files to attach.

## How it reaches Skool

Skool has no public API for lesson editing. This skill works through the browser, the same way the user does:

- Use a browser tool that can drive the user's own signed-in browser, such as
  [Claude in Chrome](https://code.claude.com/docs/en/chrome). The user must be signed in to Skool as an admin
  of the community.
- If several browsers are connected, ask which one to use. Never guess.
- Skool changes its layout from time to time. Take a screenshot and find each control by the label on screen
  rather than by a fixed position.
- Never store or print cookies, tokens or session data.

## Step 1: read the live lesson first

1. Open `community_url` + `/classroom`, then the course, then the lesson.
2. Read the live title, the body text, the video link and the list of attached resources.
3. Read the local `LESSON.md` and the files in the lesson's `resources_folder`.
4. If the live page and the file disagree on something the file does not mention (a hand edit on Skool, a
   resource only on Skool), list it. Do not overwrite it silently.

## Step 2: show the changes and wait

Show the user, in plain words:

- The title: live vs new (only if it changes).
- Each body section that changes: live text next to new text.
- Images to add or replace.
- Resources to attach, and any live resource the file does not list.

Then stop and ask: "Reply go to publish these changes." Do nothing live until the user says go.

## Step 3: rewrite the body

1. Open the lesson's edit view (the lesson's menu, then **Edit**).
2. Replace the body section by section, top to bottom. Use the editor's own formatting: headings, numbered
   lists, bullet lists, quote blocks and code. Skool's editor turns markdown shortcuts like `#`, `-`, `1.` and
   `>` into formatting as you type.
3. Keep the live video link unless the user asked to change it. Leaving it blank can remove it.
4. Tables do not survive in Skool. Turn each table row into a bullet with a bold label.
5. Save, then screenshot the result.

The lesson body standard is in [references/lesson-format.md](references/lesson-format.md). Check the file
against it before Step 3.

## Step 4: add images

1. Use the editor's image button at the spot where the image belongs.
2. Most browser tools cannot pick a file from the user's disk. Tell the user the exact file to pick (for
   example `lessons/03-setup/images/step-2.png`), then wait while the user picks it.
3. After saving, open the lesson in a fresh tab and confirm each image shows. A broken image means the upload
   did not finish: remove it and add it again.

## Step 5: attach resources

- **A link** (a hosted guide, a GitHub page, a product page): add it as a link resource with a short title.
  Claude can do this end to end.
- **A file** (a PDF, a zip, a cheat sheet): add it as a file resource. Tell the user the exact file to pick,
  then wait.
- Keep resource titles under about 30 characters. Skool rejects longer ones with "Title is too long".
- Keep lesson titles under about 50 characters for the same reason.
- Anything a student copies (a prompt, a config) also goes in the lesson body as a quote block. Attaching a
  file is extra, never instead.

## Step 6: verify

1. Reload the lesson in a fresh tab.
2. Compare the live body to `LESSON.md` section by section.
3. Confirm each resource shows in the lesson's resources list and opens.
4. Report to the user: which lesson changed, what changed, and anything left for the user to do.

## Rules

- Read live before writing, every time. Show the changes. Write only after the user says go.
- Never delete a lesson, a resource or a file on Skool. Deleting is the user's job.
- Never change pricing, community settings, members or posts. This skill edits lesson pages only.
- Never paste a key or private link into a lesson body.
- One lesson per run unless the user names more.
