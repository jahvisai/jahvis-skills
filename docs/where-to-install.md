# Where to install a skill

Claude Code looks for skills in a few places. Where you put a skill decides who gets it and which projects see it.
Source: [Claude Code docs, "Where skills live"](https://code.claude.com/docs/en/skills) (checked 2026-12-09).

| Level | Folder | Who gets it | Pick it when |
|---|---|---|---|
| Global (personal) | `~/.claude/skills/<name>/` | You, in every project on this computer | You use the skill in all your work (keys, new projects, reviews, research). |
| Project | `<project>/.claude/skills/<name>/` | Anyone who opens that project. Commit it to git to share it. | The skill works on one project's files (a content folder, a notes vault, a website). |
| Plugin | Installed with `/plugin install` | You, wherever the plugin is turned on | You want updates from us and will not edit the skill. |
| Nested | `<project>/<subfolder>/.claude/skills/<name>/` | Loads when Claude works in that subfolder | A big project where one part needs its own skills. |

## If two copies have the same name

Personal (global) beats project. Plugin skills never clash, because their name gets the plugin in front:
`/jah-secrets-workflow:jah-secrets-workflow`.

## How to check what loaded

- Type `/skills` in Claude Code.
- In Finder, press Shift+Command+. to see the hidden `.claude` folder.
- If a new skill does not show, run `/reload-skills` or start a new session.

## Our default

Each skill page says where we install it and why. When in doubt: **global** for tools you use everywhere,
**project** for tools tied to one folder.
