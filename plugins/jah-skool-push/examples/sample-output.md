# Sample output: jah-skool-push

What one run looks like for the lesson "Connect Your Tools", from the preview to the final report.

## The settings file it saves on first run

`.claude/skool-push.json` (no secrets, safe to commit):

```json
{
  "community_url": "https://www.skool.com/your-community",
  "lessons_folder": "lessons",
  "lesson_file": "LESSON.md",
  "resources_folder": "resources"
}
```

## The preview it shows before any change

| Part | Live now | After the push |
|---|---|---|
| Title | Connect Your Tools | Connect Your Tools (no change) |
| STEP 2, line 1 | Click Settings. | Click **Settings** *(bottom left)* --> click **API**. |
| Image after STEP 2 | none | `images/api-screen.png` |
| Resources | Starter prompt (link) | Starter prompt (link), Setup checklist (file) |
| Hand edit on Skool only | "Office hours are Fridays." | Kept as is |

```
Reply go to publish these changes.
```

## The report after the push

```
Lesson: Connect Your Tools
Body: STEP 2 updated, 1 image added
Resources: 2 (added "Setup checklist")
Fresh reload matches LESSON.md: yes
Kept from the live page: "Office hours are Fridays."
Left for you: nothing
```
