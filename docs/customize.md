# Customize a skill

Skills are text files. You can change any of them. Four rules keep your changes safe.

1. **Copy it in, do not edit the plugin.** Plugin files are replaced when the plugin updates. Use the copy route
   on the skill's page, then edit your copy in `~/.claude/skills/<name>/` or `.claude/skills/<name>/`.
2. **Edit the parts each page lists.** Every skill page has a "Customize it" section that names the lines to
   change (your brand file, your folders, your accounts).
3. **Rename it if you change what it does.** Change the folder name and the `name:` line at the top of
   `SKILL.md` to match, for example `my-hook-engine`. Then it never clashes with ours.
4. **Test it once on something you can throw away.** Run it on a copy of a project, check the output, then use
   it for real.

## Get our updates after you customize

Keep your changes in a separate file the skill reads (for example `my-rules.md` next to `SKILL.md`). When we
ship an update, copy the new `SKILL.md` over yours and keep your file.
