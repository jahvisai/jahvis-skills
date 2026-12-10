# Sample output: jah-systems-audit

What one audit of a `client-onboarding` topic looks like.

## The folder it keeps

```
client-onboarding/
  system/
    research/      ideas not decided yet
    rules.md       the finished rules
    lessons.md     new findings waiting for review
```

## The audit it proposes

| # | Finding | Source | Decision |
|---|---|---|---|
| 1 | Welcome email goes out within 1 hour | rules.md v2 | Keep |
| 2 | Clients forget the intake form | lessons.md, 2026-11-20 | New rule |
| 3 | Kickoff call is 30 minutes, not 60 | lessons.md, 2026-11-28 | Edit rule 6 |
| 4 | Shared folder template from a downloaded SOP | research/sop-agency.md | New rule |
| 5 | Call every client on day 1 | research/old-notes.md | Reject: no capacity for it |

## The rules.md change it shows before applying

```diff
- 6. Book a 60 minute kickoff call.
+ 6. Book a 30 minute kickoff call. Send the agenda the day before.
+ 7. Put the intake form link in the welcome email, not a second email.
+ 8. Create the shared folder from templates/client-folder/ before the kickoff call.
```

## Lint mode report

| Path | Finding | Suggested fix |
|---|---|---|
| `AGENTS.md` | 164 lines, over 120 | Move detail into a linked file |
| `client-site/CLAUDE.md` | First line is not `@AGENTS.md` | Make it a one-line wrapper |
