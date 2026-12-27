---
name: jah-meta-client-intake
description: Set up any advertiser for Meta (Facebook and Instagram) ads. Your own business takes 5 questions and a read of your brand files, saved to advertiser.json with your own rules.md. A client gets one form (approve what you know, answer what is missing), a shared folder and the access requests, merged back into the same file. Use for "set up my ads", "start ads for my business", "start a new ads client", "client intake", "what do I still need". Not for writing ads, research or launching.
---

# jah-meta-client-intake

The first step for every advertiser. It makes the one facts file every ad skill reads: `advertiser.json` (an old
`client.json` still works). The shape of that file is in `references/advertiser-json.md`, the one reference for it.

`scripts/intake.py` and `scripts/advertiser.py` are in this skill's folder. Run them with `python3`. Standard library only.

## The first question

Ask once: **"Is this for your own business or a client?"** Then follow one path.

## Own business: 5 questions, no form

Ask these once, save each answer, and never ask again for something already in `advertiser.json`.

1. Own business or a client (the first question above).
2. What reference material exists, and where it is: photos of you or the people to show, the product or place,
   screenshots, results, member or customer wins, reviews. A missing photo never stops the run: note it and go on.
3. Which competitors to study, or which competitor ads you like.
4. What counts as a result (a sale, a lead, a booked call, a join) and the most you can pay for one.
5. Is there a TRUE reason to act now: a real event or date? If not, store none. Never invent one.

Ask only when it matters: a Meta special category (housing, credit, jobs), where finished ads go, and a yes before
any paid image or paid scrape.

Then save it in one command:

```bash
python3 scripts/intake.py setup --folder <folder> --type own --name "Your Business" --owner "Your Name" \
  --result sales --max-cost 40 --competitors "Competitor A, Competitor B" --reason-to-act none [--brand <brand folder>]
```

- It makes the ads folder (`1-research/`, `2-creative/`, `3-launches/`, `4-reports/`), `rules.md`, `winners.md` and
  `advertiser.json` with `type: own`. It never overwrites a file and never wipes a filled field. Run it again any time to
  add an answer.
- `--owner` lists you in `people` (you may appear in a picture) and makes you the approver.
- `--reason-to-act none` stores an empty reason. No skill invents one.
- With `--brand` (or when the folder has `reference/` fact sheets or a pointer to a brand folder) it reads colors, fonts,
  design rules, price and proof lines from those files. Your answers win over the files.
- It prints the fields still blank and the files to read. Read those files and fill the blanks in `advertiser.json`.
  Never guess a fact: leave it empty when nobody knows it.

No form, no Drive folder, no access requests and no agency ID. The form steps below and the plan page website
(`jah-meta-plan-page`) are skipped. `python3 scripts/intake.py check <folder>` confirms the file is valid.

## Client: one form, shared folder, access

1. **Set up the folder.** `python3 scripts/intake.py setup --folder <client-folder> --type client --name "<Client name>"`
   (or the older `python3 scripts/intake.py init <client-folder> --key <short-name> --name "<Client name>"`). It writes
   `advertiser.json` (`type: client`), `form.config.json` and a `.gitignore` that lists `.env`. It never overwrites.
2. **Fill in `form.config.json` with the person.** Ask for their business name, logo file, colors and their own business
   portfolio ID (Meta: Settings, then Business portfolio info). Never invent the ID. Put it in `agency.portfolio_id`.
3. **Fill the facts from what is already known.** Read the client's website, emails and call notes. Write a fact only
   when you can say where it came from. Leave anything unsure empty: the form will ask. Never write a password, card
   number or token into it.
4. **Make the Drive folder.** Follow `drive-folder.md` (4 subfolders, shared with named people only, never "anyone with
   the link"). Put the folder link in the facts file as `drive_folder`.
5. **Check, then build.** `python3 scripts/intake.py check <client-folder>` lists what is known, what the form will ask
   and any problem. Then `python3 scripts/intake.py build-form <client-folder>` (add `--offline` for one local file with
   no hosting). Look at it on desktop and phone width before anyone else sees it.
6. **Put it online (skip for offline).** Follow the README section "Put it online". Before you send the link, run
   `python3 scripts/intake.py save-test <form-address> --client-folder <client-folder>`. It must print `OK`.
   Optional notice by email or Slack: README section "Get a notice". It carries counts only, never the answers.
7. **Send the link and the access code in two separate messages.** The person sends them. Never put the code in the link.
8. **Import what comes back.** `python3 scripts/intake.py import-answers <client-folder> <answers.json>`. It writes back
   to the same facts file (an old `client.json` stays `client.json`). Suggested edits become open items unless you pass
   `--accept-edits`.
9. **Check access yourself in Meta.** The client ticking "I shared it" is not proof. Look in Business settings, then set
   each of the 4 assets to `verified`.

## The facts file and rules.md

```bash
python3 scripts/advertiser.py build --folder <folder> [--brand <brand folder>] [--force]
python3 scripts/advertiser.py show --folder <folder>
```

`build` fills `advertiser.json` from `reference/` fact sheets or a brand folder and lists what is still blank (`--force`
rebuilds an existing file; filled fields are kept). `show` says what was found: the facts file, the layout, the rules in
force and who may appear in a picture.

`rules.md` holds this advertiser's own rules. They beat the skill defaults, and every skill says which set it used.
Its "AI pictures" lines are switches the scripts read:

- `People made from their reference photos: yes` (default yes): AI pictures of the people in `people` are allowed.
- `Children: no` (default no): a kids brand switches it to yes.
- `Written OK on file before any real person is shown: no` (default no): yes needs a signed note per person.
- `Product only from a real photo of it: no` (default no): yes means the product is never drawn from text.

One advertiser's caution goes in that advertiser's `rules.md`, never into a skill. No line can switch off the honesty
rules: no made-up review or quote, no invented number, no AI-made before and after, only true deadlines, and Meta's AI
label stays on.

## Rules

- Ask only for what `check` lists as missing. Never ask again for something already saved.
- Client access: all 4 assets are always listed (ad account, Page, Instagram account, pixel). Statuses: `missing`,
  `asked`, `client_says_shared`, `verified`. Only you set `verified`.
- The access code lives in the client folder's `.env` as `INTAKE_ACCESS_CODE` and in the host's settings. It is never
  printed and never put in a link.
- The form saves answers before it says "Saved". A failed notice changes nothing for the client.
- Do not turn on, deploy or send anything the person has not asked for.

## Customize it

See "Customize it" in the README. Client form changes are lines in `form.config.json`; your own rules go in `rules.md`.

## Test

```bash
python3 -m unittest discover -s scripts -v
cd templates && node --test
```
