---
name: jah-film
description: One command to get ready to film a lesson or tutorial. Audits the lesson folder, rehearses the whole student path in a throwaway sandbox so nothing fails on camera, preps the Mac for screen recording, stages the download and opens the filming set, then hands off a short ready-or-not note. Use when the user says "/jah-film", "film lesson X", "I want to record lesson X", "get me ready to film", or "prep for the recording".
---

# jah-film: get ready to film a lesson

The user names a lesson or tutorial. You do everything else and hand back a screen that is ready to record.

**The user should never have to test anything by hand. That is the point of this command.**

Arguments: a lesson name, code or folder (`client onboarding tutorial`, `06.2.6`, `lessons/onboarding`). If none
is given, list the folders in the lessons root and ask which one, in one short line.

## Where lessons live (defaults the user can change)

| Item | Default |
|---|---|
| Lessons root | `lessons/` in the current project |
| One lesson | `lessons/<lesson>/` |
| Script or steps | `lessons/<lesson>/script.md` (or `LESSON.md`) |
| Student download source | `lessons/<lesson>/kit/` (the folder students get) |
| Shipped download | `lessons/<lesson>/download/<name>.zip` |
| Filming notes | `lessons/<lesson>/filming.md` (optional: tabs to open, slow beats, the first output to show) |
| Lessons learned | `lessons/lessons.md` |

If the project uses other names, find the closest match and say which files you used.

---

## Phase 1: AUDIT (never skip, never hide a failure)

Check, and report each as PASS or FAIL:

1. The lesson folder exists and has a script.
2. Every file, link and command the script names exists or works. Check links with `curl -sI` (status only).
3. The shipped zip opens (`unzip -t`) and matches its source: unzip to a temp folder and compare with
   `diff -rq` against `kit/`. Any difference is a FAIL.
4. No open placeholders in the script (`TODO`, `TBD`, `[fill in]`, `XXX`).
5. Every image or screenshot the script points to exists.

If the demo writes to a database or any outside service, ask the user for a **test** project or schema to use.
Never touch production. Record the row count of any real table the demo could touch, so you can prove it
unchanged afterwards.

**If anything FAILS, stop. Tell the user in one plain sentence what is broken and fix it before going on.** Do
not continue to Phase 2 with a failing audit.

## Phase 2: REHEARSE (this replaces the user's manual test)

Run the student path end to end before the user records:

1. Make a throwaway folder (`$TMPDIR/jah-film-<lesson>`), copy the kit or unzip the download into it.
2. Follow the script step by step. Run every command a student would run. Check every "You should see" line
   against what really happens.
3. Any step that fails is a defect to fix now, not a caveat to say on camera.
4. Delete the throwaway folder and anything the rehearsal created, so the recorded run starts from nothing.

Report a one-line verdict: what you ran, what worked, what you fixed. If a fix changes a step on camera, say so.

## Phase 3: PREP THE MAC

Report first, then act only on what the user approves:

1. List open apps (`osascript -e 'tell application "System Events" to get name of every process whose background only is false'`).
2. Offer to quit heavy apps that are not needed on camera. Never quit an app with unsaved work, and never quit
   the recorder, password manager or anything the user names as keep-open.
3. Offer to hide desktop icons for the take (undo after):
   `defaults write com.apple.finder CreateDesktop false; killall Finder`
4. If a second display is connected, suggest moving work apps there so they stay open but off camera.
5. If the browser uses more than about 4 GB of memory, suggest a fresh window for the take instead of closing
   tabs.

Tell the user the one thing macOS will not let you do: turn on **Do Not Disturb** from Control Center.

## Phase 4: STAGE AND OPEN THE SET

1. If the lesson has a download, put a clean copy of the zip in `~/Downloads` and remove any already-unzipped
   folder of the same name, so the download step is real on camera.
2. Open what `filming.md` lists (pages, files, folders) with `open`, in the order it lists them.

## Phase 5: HAND OFF

Give the user exactly this, short:

1. **Ready or not**, in one sentence.
2. **What is on the screen now**, and which tab or window is which.
3. **Show the finished result first**: name the files or page to show before building anything.
4. **The first thing to type** on camera.
5. **What to show during slow steps** (from `filming.md` if it lists them).
6. **Do Not Disturb**, the only manual step.

Then stop talking. The user is about to record.

---

## During the take

Short and calm. No caveats, no warnings, no decisions, no cleanup talk. A separate session for the take is best.

## After the user says "recording stopped"

1. Ask the user to capture the "You should see" screenshots, or capture them with `screencapture -i` into
   `lessons/<lesson>/screenshots/` (macOS asks for Screen Recording permission the first time).
2. Copy the run's real output into `lessons/<lesson>/last-demo-output/`, so it is the "show the result first"
   asset next time.
3. Remove the staged download from `~/Downloads`. Undo the desktop-icon change
   (`defaults write com.apple.finder CreateDesktop true; killall Finder`).
4. If a real table could have been touched, show its row count next to the Phase 1 number.
5. Only now, report anything that went wrong during the take.
6. Append anything learned to `lessons/lessons.md`.

## Hard rules

- Never write outside a test project or schema. Never print a key, token, project URL or a row of real data.
- Never hand the user a decision during Phases 4 and 5, or during a take.
- A failing audit stops the command. Filming an unrehearsed demo is the failure this exists to prevent.
