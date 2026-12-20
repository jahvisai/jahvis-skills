---
name: jah-meta-client-intake
description: Collect everything you need from a new Meta (Facebook and Instagram) ads client with one form. Fills client.json with what you already know, builds a form the client opens (approve or edit what you know, answer only what is missing, add notes, links and files, open a shared Drive folder, and follow the steps to share the ad account, Page, Instagram account and pixel), then merges their answers back. Can send you a short email or Slack notice when the client sends the form. Use for "start a new ads client", "client intake", "what do I still need from this client", "build the intake form", "import the client's answers".
---

# jah-meta-client-intake

One folder per client. Two files drive everything:

- `client.json`: what you know about the client (the same file every other jah- ads skill reads).
- `form.config.json`: how the form looks and what it asks (your logo, colors, business portfolio ID, questions, Drive folder, where answers go).

`scripts/intake.py` is in this skill's folder. Run it with `python3`. It uses only the Python standard library.

## Steps

1. **Make the client folder.** `python3 scripts/intake.py init <client-folder> --key <short-name> --name "<Client name>"`. It writes `client.json`, `form.config.json` and a `.gitignore` that lists `.env`. It never overwrites.
2. **Fill in `form.config.json` with the person.** Ask for their business name, logo file, colors and their own business portfolio ID (Meta: Settings, then Business portfolio info). Never invent the ID. Put the portfolio ID in `agency.portfolio_id`.
3. **Fill `client.json` from what is already known.** Read the client's website, emails and call notes. Write a fact only when you can say where it came from. Leave anything you are not sure of empty: the form will ask. Never write a password, card number or token into it.
4. **Make the Drive folder.** Follow `drive-folder.md` (4 subfolders, shared with named people only, never "anyone with the link"). Put the folder link in `client.json` as `drive_folder`.
5. **Check, then build.** `python3 scripts/intake.py check <client-folder>` lists what is known, what the form will ask and any problem. Then `python3 scripts/intake.py build-form <client-folder>` (add `--offline` for a single local file with no hosting). Open `intake/form/index.html` (or `intake/form-offline/index.html`) in a browser and look at it on desktop and phone width before anyone else sees it.
6. **Put it online (skip for offline).** Follow the README section "Put it online". Before you send the link, run `python3 scripts/intake.py save-test <form-address> --client-folder <client-folder>`. It must print `OK`. If it does not, do not send the link.
   Optional notice: the person can get an email or a Slack message when the client sends the form. Follow the README section "Get a notice". It carries counts only, never the answers.
7. **Send the link and the access code in two separate messages.** The person sends the link. Never put the code in the web address.
8. **Import what comes back.** Download the saved file (README: "Get the answers"), then `python3 scripts/intake.py import-answers <client-folder> <answers.json>`. Suggested edits become open items for you to confirm, unless you pass `--accept-edits`.
9. **Check access yourself in Meta.** The client ticking "I shared it" is not proof. Open Business settings and look. Then set the status of each of the 4 assets in `client.json` to `verified`.

## Rules

- Ask the client only for what `check` lists as missing. Never ask again for something already in `client.json`.
- All 4 assets are always listed: ad account, Page, Instagram account, pixel (dataset). Sharing only the Page is the usual mistake.
- Access statuses: `missing`, `asked`, `client_says_shared`, `verified`. Only you set `verified`.
- The access code lives in the client folder's `.env` as `INTAKE_ACCESS_CODE` and in the host's settings. It is never printed, and never put in a link.
- The form saves answers before it says "Saved". If the save fails, the client sees an error and keeps the draft.
- The notice never decides if the form worked. The answers are saved first, and a failed notice changes nothing for the client.
- Do not turn on, deploy or send anything the person has not asked for.

## Customize it

See "Customize it" in the README. Every change is a line in `form.config.json`.

## Test

```bash
python3 -m unittest discover -s scripts -v
cd templates && node --test
```
