# jah-secrets-workflow

Add, find and test API keys by name, so a key value never lands in chat, in git or in a screen recording.

![Example session: adding MAILER_API_KEY without showing it](assets/demo.svg)

## What it produces

- A `.env.example` that lists every key your project needs, by name only.
- A `.gitignore` that keeps `.env` out of git.
- A pass or fail test for each key (`EXISTS` and an HTTP status code), with the value never shown.
- An optional deny rule that stops Claude from reading your `.env` file.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You are connecting a new tool (email, payments, AI model) and have an API key to add.
- A script says a key is missing and you want to check without printing it.
- You record your screen and need keys to stay off camera.

Skip it for a project that uses no keys.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-secrets-workflow/` | Every project you open needs keys handled the same safe way. |
| Project | `<your-project>/.claude/skills/jah-secrets-workflow/` | You want teammates who clone the repo to get it too. Commit the folder. |

Recommendation: install it **globally**. Safe key handling is a habit for every project, not one.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-secrets-workflow skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-secrets-workflow/skills/jah-secrets-workflow) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-secrets-workflow/skills/jah-secrets-workflow ~/.claude/skills/
```

Run it with `/jah-secrets-workflow`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-secrets-workflow@jahvis-skills
```

Run it with `/jah-secrets-workflow:jah-secrets-workflow`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-secrets-workflow`.

## Set up

Nothing to set up. You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- A project folder, ideally a git repo.
- An API key from any service to test with (a test key is fine).

## How to use it

```
/jah-secrets-workflow I need to add a key named MAILER_API_KEY to this project.
```

1. It checks `.gitignore` and adds `MAILER_API_KEY=` to `.env.example`.
2. You open `.env` yourself and type the value after the `=`.
3. It tests the key and reports `EXISTS` and a status code, never the value.

Other prompts that trigger it:

- `The STRIPE_SECRET_KEY seems missing, check it without showing it.`
- `Block Claude from reading my .env file.`

## Customize it

Edit `SKILL.md` in your copy:

- **Your key file:** change `.env` to `.env.local` if your framework uses that (Next.js does).
- **A shared key file:** point it at one `~/.env` if many projects share keys.
- **Your test calls:** add the test URL for services you use often, so the status check is one step.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-secrets-workflow` does not appear | Check the folder is `~/.claude/skills/jah-secrets-workflow/SKILL.md`, then run `/reload-skills` or start a new session. |
| Check says `MISSING` | The line is not in `.env`, or has a space around `=`. Write it as `NAME=value`. |
| API returns `401` | The key is wrong or expired. Make a new one in the service's dashboard. |
| You pasted a key in chat | Rotate it in the service's dashboard now, then add the new one to `.env`. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
