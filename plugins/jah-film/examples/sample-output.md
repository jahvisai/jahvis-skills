# Sample output: jah-film

One run before recording a "client onboarding" tutorial. Folder names are the skill's defaults.

## Phase 1: audit report

```
lessons/client-onboarding/
PASS  lesson folder and script.md found
PASS  4 links checked (all 200)
FAIL  download/onboarding-kit.zip differs from kit/ (welcome.md)  -> rebuilt zip, re-checked: PASS
PASS  no TODO, TBD or [fill in] left in the script
PASS  3 screenshots referenced, 3 found
```

## Phase 2: rehearsal verdict

```
Ran all 6 student steps in a throwaway folder. All 6 "You should see" lines matched.
Fixed: step 4 said "templates/" but the kit folder is "template/". Script updated, so say "template" on camera.
Throwaway folder deleted.
```

## Phase 5: hand-off note

```
1. Ready to record.
2. On screen: tab 1 the lesson page, tab 2 the finished welcome email, Finder window on Downloads.
3. Show first: last-demo-output/welcome-email.png, the result students will get.
4. Type first: "Help me set this up" in a new Claude Code session in the unzipped kit folder.
5. Slow step: the folder copy in step 3 takes about 20 seconds. Show the email preview while it runs.
6. Turn on Do Not Disturb in Control Center. That is the only thing left for you.
```

## After "recording stopped"

| Item | Where it goes |
|---|---|
| "You should see" screenshots | `lessons/client-onboarding/screenshots/` |
| The run's real output | `lessons/client-onboarding/last-demo-output/` |
| What went wrong during the take | Reported in chat, then added to `lessons/lessons.md` |
| Staged zip and desktop-icon change | Removed and undone |
