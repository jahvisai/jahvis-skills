# Sample output: jah-browser

What three typical runs look like.

## 1. A public page

Prompt: `/jah-browser Open https://example.com, tell me the page heading, and take a screenshot.`

```
Using identity: public (no login), tool: Playwright MCP.
Heading: Example Domain
Saved screenshots/example-com-2026-12-09.png
Browser closed.
```

## 2. A client dashboard, read only

Prompt: `/jah-browser Open Acme's ads dashboard and tell me yesterday's spend. Read only, change nothing.`

```
Using identity: acme (client), tool: Playwright MCP server playwright-acme.
Signed-in account on the page: Acme Co. Matches the identity.
Yesterday's spend: $412.80 across 3 campaigns.
Saved screenshots/acme-ads-2026-12-09.png
Browser closed. Nothing was changed.
```

## 3. A stop, because a rule fired

Prompt: `/jah-browser Log into Beta Corp's inbox and reply to the newest message.`

```
Stopped before opening anything.
- "beta" is not in references/identities.md, so I will not guess which profile to use.
- Replying sends a message, so I need your yes before I click Send.
Add a beta row and a playwright-beta server (see identities.md), sign in once by hand,
then tell me what the reply should say.
```
