# Security

Skills run with the permissions you give Claude Code. Read a skill's `SKILL.md` before you install it.

## Report a problem

If you find a security problem in a skill (for example it could leak a key or run something you did not ask for),
report it privately through
[GitHub private vulnerability reporting](https://github.com/jahvisai/jahvis-skills/security/advisories/new).
Do not open a public issue. We reply within 7 days.

## What these skills never do

- Ask you to paste an API key into chat.
- Send your files anywhere you did not ask for.
- Include anyone's personal data or keys in this repo. A check (`tools/check_repo.py`) blocks that on every change.
