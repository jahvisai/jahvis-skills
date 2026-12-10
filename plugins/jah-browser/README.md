# jah-browser

Runs browser tasks through Playwright MCP or Claude in Chrome with the right signed-in identity, so your accounts and client accounts never mix.

![Example session: reading a client dashboard with the client's own profile](assets/demo.svg)

## What it produces

- An answer from a real web page (a heading, a number on a dashboard, whether a post is live), plus a screenshot when you ask, saved to `screenshots/<site>-<date>.png`.
- A one-line identity check before every login task: "Using identity: acme (client)".
- A hard stop when the identity is unknown, or when the task would send, post, pay or delete without your yes.
- A clean finish: tabs and the browser session closed.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You ask Claude to read a dashboard, check a page, fill a form or take a screenshot.
- You work in more than one account (your own and clients') and must not mix them.
- A tool has no API and the browser is the only way in.

Skip it when the tool has an API or a command line tool. Those are faster and safer than a browser.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-browser/` | You do browser tasks from many projects. |
| Project | `<your-project>/.claude/skills/jah-browser/` | Only one project ever needs a browser. Commit the folder (but keep client names out of a public repo). |

Recommendation: install it **globally**. Browser work comes up in every project, and one identity map should serve them all.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-browser skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-browser/skills/jah-browser) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-browser/skills/jah-browser ~/.claude/skills/
```

Run it with `/jah-browser`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-browser@jahvis-skills
```

Run it with `/jah-browser:jah-browser`. Plugin files are replaced on update, so your identity map would be too. Use Option A if you have clients.

**Check it worked:** type `/skills` and look for `jah-browser`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- [Node.js](https://nodejs.org) 18 or newer, for Playwright MCP.
- [Playwright MCP](https://github.com/microsoft/playwright-mcp), added once in a terminal:

```bash
claude mcp add playwright -s user -- npx @playwright/mcp@latest --user-data-dir ~/.browser-profiles/me
```

- Optional, last resort: [Claude in Chrome](https://code.claude.com/docs/en/chrome), which drives your own Chrome.

Then open `references/identities.md` in the skill folder and list your identities. For each client, add a separate Playwright server with its own profile folder (the file shows the command), and sign in once by hand in the window it opens.

## How to use it

```
/jah-browser Open https://example.com, tell me the page heading, and take a screenshot.
```

1. It picks the tool (Playwright MCP first) and the identity ("public" here, no login).
2. It opens the page, reads it and saves the screenshot.
3. It closes the browser and tells you what it found.

Other prompts that trigger it:

- `Open my own Stripe dashboard and tell me the date of the last payment. Read only, change nothing.`
- `Check if my new post is live on the community page.`
- `In Acme's account, screenshot the ads dashboard.`

## Customize it

Edit your copy:

- **Identities:** `references/identities.md`. One row per account, with its Playwright server name and profile folder.
- **Tool order:** section 1 of `SKILL.md`. Move Claude in Chrome up if you only work in your own accounts.
- **Screenshot folder:** change `screenshots/` in section 6 of `SKILL.md`.
- **Safety rules:** section 4 of `SKILL.md`. Keep "ask before send, post, pay or delete".

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-browser` does not appear | Check the folder is `~/.claude/skills/jah-browser/SKILL.md`, then run `/reload-skills` or start a new session. |
| It says no browser tool is available | Run the `claude mcp add playwright ...` command in Set up, then start a new session. Type `/mcp` to see it listed. |
| A page shows signed out | Open that identity's window and sign in by hand once. The profile folder keeps it. |
| It used the wrong account | Each client needs its own Playwright server and profile folder. Check the row in `identities.md`. |
| Playwright will not open a local file | Serve it first: `python3 -m http.server 8765`, then open `http://localhost:8765/<file>`. |
| "Failed to connect" from a browser tool | The Claude Code sandbox may be blocking it. Approve running that command outside the sandbox. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
