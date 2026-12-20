# jah-meta-client-intake

Collect everything you need from a new Meta (Facebook and Instagram) ads client with one form. The client opens a
link, approves what you already know, answers only what is missing, and follows the steps to give you access in Meta.
You merge the answers back into `client.json`, the file every other ads skill reads.

![Example session: building and importing the intake form](assets/demo.svg)

![The client's form on a computer: known items with Approve or Suggest an edit](assets/intake-form.png)

## What it produces

- `client.json`: the client's facts (goal, offer, budget, brand, tools, access status for the 4 assets).
- `intake/form/`: a form the client opens in any browser, with a small server function that saves answers.
- `intake/form-offline/index.html`: the same form as one local file. Answers download as a JSON file. No hosting.
- After the client answers: `intake/answers.json`, `intake/notes.md`, `intake/files/` and an updated `client.json`.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You are starting ads for a new client and need their facts, logos and access.
- You keep asking clients for the same thing twice, or access arrives one asset at a time.
- You want a record of who said what, before you build anything.

Skip it for your own business: fill in `client.json` by hand.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-meta-client-intake/` | You onboard clients from many folders. |
| Project | `<your-project>/.claude/skills/jah-meta-client-intake/` | One agency project holds every client folder. Commit the skill folder, never a client's `.env`. |

Recommendation: install it **globally**. Make one folder per client anywhere you like.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-meta-client-intake skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-meta-client-intake/skills/jah-meta-client-intake) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-meta-client-intake/skills/jah-meta-client-intake ~/.claude/skills/
```

Run it with `/jah-meta-client-intake`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-meta-client-intake@jahvis-skills
```

Run it with `/jah-meta-client-intake:jah-meta-client-intake`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-meta-client-intake`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal) and Python 3 (tested on 3.14; the script uses only the standard library).
- Your own Meta business portfolio ID. In Meta Business Suite open **Settings**, then **Business portfolio info**. The ID is under your portfolio name [1].
- A logo file (png, jpg, webp or svg, under 300 KB) and two brand colors, if you want the form in your style.
- For the shared photo folder: a Google account. Steps are in `drive-folder.md`.
- Only to put the form online: a [Vercel](https://vercel.com) account and Node 20 or newer. The offline form needs neither.

Make a client folder and the two files:

```bash
python3 scripts/intake.py init my-clients/bright-smile --key bright-smile --name "Bright Smile Dental"
```

Then open `my-clients/bright-smile/form.config.json` and set `agency.name`, `agency.portfolio_id` and `brand`.

## How to use it

Ask Claude:

```
/jah-meta-client-intake Start the intake for Bright Smile Dental in my-clients/bright-smile. Fill client.json from their website https://bright-smile-dental.example, check it, and build the offline form so I can look at it.
```

Or run the steps yourself (from the skill's folder):

```bash
python3 scripts/intake.py check my-clients/bright-smile
python3 scripts/intake.py build-form my-clients/bright-smile --offline
open my-clients/bright-smile/intake/form-offline/index.html
```

`check` prints what the form will show for Approve, what it will ask, and any mistake in your two files. Exit code 0 means both files are valid.

### Put it online (about 15 minutes, once per client)

The online form saves each answer in a **private** Vercel Blob store. A private store needs a login to read, and its file addresses do not open for strangers [2].

1. Build it: `python3 scripts/intake.py build-form my-clients/bright-smile`
2. Make an access code and keep it: `python3 -c "import secrets; print(secrets.token_urlsafe(9))"`. Put `INTAKE_ACCESS_CODE=<the code>` in `my-clients/bright-smile/.env`. Never commit that file.
3. In the form folder `my-clients/bright-smile/intake/form`, run:

```bash
npx vercel@latest login
npx vercel@latest link
npx vercel@latest blob create-store bright-smile-intake --access private --yes
npx vercel@latest env add INTAKE_ACCESS_CODE production
npx vercel@latest deploy --prod
```

`link` makes the project. `create-store ... --yes` makes a private store and connects it to the project [2][3]. `env add` asks you to type the same code. `deploy` prints the form address.

4. **Test the save before you send anything:**

```bash
python3 scripts/intake.py save-test https://your-form-address --client-folder my-clients/bright-smile
```

It must print `OK`. It sends one test answer with the code in a header, and checks the server replied `saved: true`. Then open the address in a private browser window: the form must open without any Vercel sign-in.

5. Send the link in one message and the access code in another.

Vercel limits to know: a function accepts a request body up to 4.5 MB, so the form takes at most 3 files of 900 KB, and big files go in the Drive folder [4]. Vercel's terms allow the free Hobby plan only for personal or non-commercial use, so a business that onboards paying clients should use a paid plan [5].

### Get a notice when the client sends it (optional)

The form can send a short message to your own inbox or Slack. It carries counts only ("13 answers, 1 suggested edits, 2 files"), never the client's answers. The answers are saved first. If the notice fails, they are still saved and the client still sees "Saved".

| Way | Names to set |
|---|---|
| Slack | `NOTICE_SLACK_WEBHOOK` (a Slack incoming webhook address [6]) |
| Email | `RESEND_API_KEY`, `NOTICE_EMAIL_FROM`, `NOTICE_EMAIL_TO` (a [Resend](https://resend.com) account) |

Set one way, both, or none. In `intake/form`, run the first line once for each name. Vercel asks you to type the value, so it never shows in a command:

```bash
npx vercel@latest env add NOTICE_SLACK_WEBHOOK production
npx vercel@latest deploy --prod
```

Then run `save-test` again. You get a notice that starts with `[TEST]`. Resend's test sender, `onboarding@resend.dev`, only reaches the email on your own Resend account [7].

### Get the answers

```bash
npx vercel@latest blob list --prefix intake/bright-smile/
npx vercel@latest blob get intake/bright-smile/<ref>.json --access private --output answers.json
python3 scripts/intake.py import-answers my-clients/bright-smile answers.json
```

With the offline form, the client emails you the downloaded file and you run only the last command.

`import-answers` fills the new answers into `client.json`, keeps what they approved, turns each suggested edit into an open item for you (add `--accept-edits` to apply them instead), saves notes and files under `intake/`, and sets each ticked asset to `client_says_shared`. It writes nothing if anything in the file is wrong. Then look in Meta yourself and set each asset to `verified`.

## Customize it

Everything is in `form.config.json` in the client folder. Change these lines:

- **Your logo:** `brand.logo` (a file in the client folder, or an https address).
- **Your colors and font:** `brand.colors.primary`, `accent`, `background`, `text` (6-digit hex), and `brand.font` (`system`, `serif` or `rounded`).
- **Your business name:** `agency.name` and `brand.business_name`.
- **Your business portfolio ID:** `agency.portfolio_id`.
- **Where clients send replies for the offline form:** `agency.send_to`.
- **The words on the page:** `text.title`, `text.intro`, `text.thanks_online`, `text.thanks_offline`.
- **Questions:** edit, add or remove items in `questions`. Each has a `path` (which `client.json` field it fills, from the list in `intake.py`), `label`, `help`, `type` (`text`, `textarea`, `number`, `list`, `select`) and `required`.
- **Access levels and wording for each asset:** `access_steps[].level` and `level_text`.
- **Payment and spending limit steps:** `payment_steps`.
- **Drive folder link:** `drive_folder` in `client.json` (and the button text in `drive.label`).
- **Where answers go:** `submit.endpoint`. Use `/api/submit` for the included function, or the address of your own server that follows the same reply (`{"saved": true}` only after it saved). `submit.access_code` set to `false` removes the code box (do this only for the offline form).
- **Size limits:** `limits` (files, file size, text length, links).

Run `python3 scripts/intake.py check <client-folder>` after every change. It names each mistake.

## Troubleshooting

| Problem | Fix |
|---|---|
| `check` says `agency.portfolio_id must be your real business portfolio ID` | You still have the placeholder. Copy your ID from Settings, then Business portfolio info. |
| `check` says the config is too big for one request | Lower `limits.max_files` or `limits.max_file_kb`. Big files belong in the Drive folder. |
| `save-test` says HTTP 401 | The code in the client folder's `.env` is not the code set in Vercel. Set both again. |
| `save-test` says HTTP 503 | The function could not write to the store. Check `vercel blob list-stores`, and that the store is connected to this project and the code was deployed after you connected it. |
| The notice does not arrive | Deploy again after you set the names. Then look in the Vercel logs for "notice failed". The answers are saved either way. |
| The form opens but shows an old client | You are looking at an old build. Run `build-form` again, then deploy again. |
| `import-answers` says nothing imported | Read its first line. The file may be for another client, a save test, or empty. Nothing was changed. |
| The client says the form lost their answers | Answers are kept in the browser on that device until saved. They must use the same browser. Offer the offline form as a fallback. |
| Partner access does not show in Meta | The client shared only some assets, or someone with full control still has to approve. Ask for the missing asset by name. |

## Sources

1. [Find your business portfolio ID in Meta Business Suite](https://www.facebook.com/business/help/1181250022022158)
2. [Private storage with Vercel Blob](https://vercel.com/docs/vercel-blob/private-storage)
3. [vercel blob command](https://vercel.com/docs/cli/blob)
4. [Vercel Functions limits](https://vercel.com/docs/functions/limitations)
5. [Vercel terms of service](https://vercel.com/legal/terms)
6. [Slack incoming webhooks](https://docs.slack.dev/messaging/sending-messages-using-incoming-webhooks)
7. [Resend: the test sender](https://resend.com/docs/knowledge-base/403-error-resend-dev-domain)

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## License

MIT. See [LICENSE](../../LICENSE).
