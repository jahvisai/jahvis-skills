# Sample output: jah-secrets-workflow

What your project looks like after one run that adds `MAILER_API_KEY`.

## Files it touches

| File | What changed | Committed to git? |
|---|---|---|
| `.gitignore` | Has `.env` and `.env.*` (added only if missing) | Yes |
| `.env.example` | New line `MAILER_API_KEY=` (name only, no value) | Yes |
| `.env` | You add `MAILER_API_KEY=<your key>` yourself | Never |
| `.claude/settings.json` | Optional deny rule so Claude cannot read `.env` | Yes |

## `.env.example` after the run

```
# Keys this project needs. Copy to .env and fill in the values.
MAILER_API_KEY=
```

## The deny rule it offers

```json
{ "permissions": { "deny": ["Read(./.env)", "Read(./.env.*)"] } }
```

## The test report it gives you

```
MAILER_API_KEY: EXISTS
API check: 200 (key works)
Value shown on screen: never
```
