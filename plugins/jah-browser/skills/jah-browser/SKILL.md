---
name: jah-browser
description: The user's browser lane. Use for ANY task that needs a real web browser, including opening a page, reading a dashboard, filling a form, clicking through a UI, taking a screenshot, extracting page data, checking whether something published correctly, or operating a tool that has no API. Also use when the task touches a CLIENT account rather than the user's own, because this skill picks the right signed-in identity and refuses to mix them. Trigger phrases include "open", "check the dashboard", "log into", "screenshot the page", "is it live", "in <client>'s account". Load this before reaching for any browser tool directly.
---

# jah-browser

One way to do browser work: pick the right browser tool, sign in as the right identity, and follow the safety rules.
This skill does not replace a browser tool. It decides which one to use and how.

## 1. Pick the browser tool (first one available wins)

Check what this session actually has, in this order. Say in one line which one you picked.

| Rung | Tool | Use it for | How to tell it is available |
|---|---|---|---|
| 1 | **Playwright MCP** | Default. A separate browser Claude controls, with one saved profile per identity. Does not touch the user's own windows. | Tools named `browser_navigate`, `browser_snapshot`, `browser_click` (server `playwright`). |
| 2 | **Claude in Chrome** | Last resort. It drives the user's real Chrome, signed in as whoever is signed in there, and interrupts what they are doing. | Chrome extension tools are present. |

If none is available, stop and say which one to install (README, "Set up"). Do not fall back to `curl` for a page that
needs a login or JavaScript.

If you use rung 2, say in the same turn which higher rung was missing and why.

## 2. The identity map

Read `references/identities.md` in this skill's folder before any task behind a login. It maps each identity (the
user, each client) to how it is reached:

- for Playwright MCP: a profile folder, for example `~/.browser-profiles/client-acme`;
- for Claude in Chrome: the Chrome profile the user must switch to by hand.

Rules:

1. **Name the identity before you open the page.** Say "Using identity: Acme (client)" in one line.
2. **If the requested identity is not in the map, STOP and ask.** Never fall back to the user's own identity for a
   client task, and never create a profile and guess at logins.
3. **A client task that lands on the wrong identity is a hard stop, not a warning.** Re-check which identity is
   signed in (the account name on the page) before acting on any client page.
4. A public page (no login) needs no identity. Use a clean, isolated session.

### Playwright MCP and profiles

One Playwright MCP server uses one profile folder at a time. To keep identities apart, register one server per
identity with its own `--user-data-dir`, for example `playwright-acme`, and use only that server's tools for that
client. The map says which server name belongs to which identity. The first time a profile is used, the user signs
in by hand in the window that opens; the profile then remembers it.

## 3. The standard opening move

1. Read `references/identities.md`. Pick the identity, or "public" if no login is needed.
2. Pick the tool (section 1) and, for a client, the matching profile or server.
3. Open the page. Wait for it to load (`browser_wait_for`; its time is in **seconds**, so 6 means six seconds).
4. Take a snapshot (text first; a screenshot only when the user asked or layout matters).
5. Confirm the signed-in account name on the page matches the identity. Report the human name only.
6. Do the read. Report the answer, plus the screenshot path if one was taken.

## 4. Safety rules (these win over any tool's defaults)

1. **Never mix identities.** See section 2.
2. **Never print a session value, cookie, token, account id, or full email address.** Report identities by their
   human name only. Assume the screen is being recorded.
3. **Never publish, send, post, submit, pay or delete from a browser task without asking the user first**, even when
   the button is right there. Reading is free. Acting is the user's call.
4. **Do not sign the user in.** If a page shows signed out, stop, say which identity and which site, and let the user
   sign in by hand in that profile's window. Many sites (Google in particular) block logins they detect as automated.
5. **Leave nothing behind.** Close scratch tabs as you go and close the browser session at the end (Playwright:
   `browser_close`).
6. **If the user takes the browser back** (an error saying the user is in control, or they say so), stop and wait.

## 5. Failure modes that waste a session

- **The browser tool fails inside the command sandbox.** Errors like "Failed to connect", a socket error, or a
  port that will not open usually mean the Claude Code sandbox blocked it, not a broken install. Retry that one command
  outside the sandbox (the user approves it).
- **"Signed out of everything"** usually means the wrong profile, not a lost login. Check which profile or server you
  used before anything else.
- **Playwright refuses a `file://` URL.** Serve a local file over HTTP first (for example
  `python3 -m http.server 8765`), then open `http://localhost:8765/<file>`.
- **A hang** is usually a wait in the wrong units or a page waiting on a login prompt. Take a snapshot and look.

## 6. When the task is done

Say what you read or did, which identity and which tool you used, and the path of any screenshot or file you saved
(default `screenshots/<site>-<yyyy-mm-dd>.png` in the current project).
