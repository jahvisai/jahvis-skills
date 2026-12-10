# Browser identities

Edit this file to match your accounts. One row per identity. Never put a password, cookie, token or full email here:
only names and where each profile lives.

| Identity | Who it is | Playwright MCP server | Profile folder | Chrome profile (rung 2 only) | Reaches |
|---|---|---|---|---|---|
| me | You, your own business | `playwright` | `~/.browser-profiles/me` | `Personal` | Your Stripe, your community admin, your analytics |
| acme | Client: Acme Co | `playwright-acme` | `~/.browser-profiles/acme` | `Acme` | Acme's social inbox and ads dashboard |
| public | No login | `playwright` (isolated) | none | any | Public pages only |

## How to add a client

1. Add a row above.
2. Register a Playwright MCP server for it (one time, in a terminal):

   ```bash
   claude mcp add playwright-acme -s user -- npx @playwright/mcp@latest --user-data-dir ~/.browser-profiles/acme
   ```

3. Start Claude Code, ask jah-browser to open the client's login page with identity `acme`, and sign in by hand in
   the window that opens. The profile folder remembers it next time.
