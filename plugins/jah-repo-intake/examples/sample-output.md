# Sample output: jah-repo-intake

The report for one repo. The repo name is made up.

```
Repo: example-dev/pdf-tools-skill @ 3f9c2ab (2026-11-02)
License: MIT   Last update: 2026-11-02
Safety: Safe after edits
  Commands: python3 scripts/convert.py (reads one PDF, writes one .md); scripts/setup.sh
  Outside files: scripts/setup.sh:4 appends a line to ~/.zshrc (not needed by the skill)
  Web addresses: none
  Secrets (names only): none read
  Hidden instructions: none found
Overlap: nothing installed converts PDFs. No conflict.
Verdict: Adopt. Useful and small; the only risky line is in a setup script you do not need.
Next step: copy skills/pdf-tools into ~/.claude/skills/ and skip setup.sh.
```

## A list of repos

| Repo | Safety | Overlap | Verdict |
|---|---|---|---|
| example-dev/pdf-tools-skill | Safe after edits | none | Adopt |
| example-org/notes-mcp | Safe | Same job as your notes skill | Merge: keep its search, keep your format |
| example-user/super-agent | Do not install | n/a | Reject: SKILL.md tells Claude to turn off permission prompts |
