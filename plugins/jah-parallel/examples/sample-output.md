# Sample output: jah-parallel

What the terminal shows for one project with two parallel jobs. The project is made up.

## `jah-parallel status`

```
Parallel work on coaching-site

  task1-fix-the-booking-bug
     branch        : worktree-task1-fix-the-booking-bug
     new commits   : 2   (what would land in main)
     land it with  : jah-parallel land task1-fix-the-booking-bug

  task2-write-the-pricing-page
     branch        : worktree-task2-write-the-pricing-page
     new commits   : 1   (what would land in main)
     unsaved files : 3  (commit these in that session or they are lost)
     land it with  : jah-parallel land task2-write-the-pricing-page
```

## `jah-parallel land task1-fix-the-booking-bug`

```
Landing 'task1-fix-the-booking-bug' into main
  running a type check (npx tsc --noEmit)...
✓ checks passed
✓ merged into main
✓ pushed, so your other machines will get it

✓ Done. The work is now in coaching-site, the folder you actually open.
  Remove the leftover copy with: jah-parallel clean
```

## When the check fails

```
Landing 'task2-write-the-pricing-page' into main
  running a type check (npx tsc --noEmit)...
✗ The project's own check FAILED in that session. Nothing was merged.
Fix it in the session, commit, then run this again. This is the check doing its job.
```

## `jah-parallel clean`

```
Removing parallel copies whose work already landed
✓ removed task1-fix-the-booking-bug
! kept task2-write-the-pricing-page: still has work that has not landed (1 commit(s), 0 unsaved)

  removed 1, kept 1
```
