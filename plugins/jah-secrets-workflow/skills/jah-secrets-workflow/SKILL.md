---
name: jah-secrets-workflow
description: Add, find, move or test an API key, token or other secret without ever printing its value. Use when the user says "add this key", "set up the env", "the key is missing", "wire the credentials", "where does this API key go", or when a project needs a .env file.
---

# jah-secrets-workflow

Keys are handled by NAME only. The value lives in a `.env` file that the user types into themselves. Assume the
screen is being recorded: never print a value in chat or in a tool result.

## Where keys live

- One project: `.env` (or `.env.local`) in the project folder. It is always listed in `.gitignore`.
- Shared by many projects: a single `~/.env` in the home folder. Scripts load it by name.
- A committed `.env.example` lists the key NAMES with empty values, so anyone can see what the project needs.

## Add a key

1. Ask for the key NAME only (for example `MAILER_API_KEY`). Never ask the user to paste the value into chat.
2. Make sure `.gitignore` lists `.env` and `.env.*` (but not `.env.example`). Add the lines if they are missing.
3. Add `MAILER_API_KEY=` to `.env.example`.
4. Tell the user: "Open `.env` and add a line `MAILER_API_KEY=` followed by your key. Save the file, then tell me
   when it is done." Do not write the value yourself unless the user already put it somewhere you can copy it
   without displaying it.

## Check a key without showing it

Run this and report only EXISTS or MISSING:

```bash
set -a; . ./.env; set +a; [ -n "$MAILER_API_KEY" ] && echo EXISTS || echo MISSING
```

To prove it works, call the service and print only the HTTP status code:

```bash
curl -s -o /dev/null -w "%{http_code}\n" -H "Authorization: Bearer $MAILER_API_KEY" <the service's test URL>
```

200 means it works. 401 or 403 means the key is wrong or lacks a permission. Never run `echo $KEY`, `cat .env`
or `env` where the output is shown.

## Block reads of key files

Offer to add a deny rule to the project's `.claude/settings.json`:

```json
{ "permissions": { "deny": ["Read(./.env)", "Read(./.env.*)"] } }
```

A sentence in CLAUDE.md does not block anything. Only a deny rule does.

## If a value was exposed

If a value was pasted in chat, committed, or shown on screen: tell the user plainly, ask them to rotate it in the
service's dashboard, and replace the value in `.env`. If it was committed, removing the line in a new commit is not
enough: the old commit still holds it, so rotation is required.

## Rules

- Refer to every secret by name. Never print, log or echo a value.
- Never commit `.env`. Commit only `.env.example`.
- Never hardcode a key in code. Read it from the environment.
