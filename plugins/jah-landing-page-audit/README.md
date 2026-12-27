# jah-landing-page-audit

Check a landing page before you pay for clicks. It scores the page out of 100 and rewrites the weak lines. Then it tests that the form works.

![Example session: auditing a page and testing its form](assets/demo.svg)

## What it produces

![The report for the business owner: the score, the pass mark and the first 3 fixes](assets/report.png)

- `report.html`: 1 page for the business owner. It has the score, the first 3 fixes, a phone picture with numbers on it, and each fix as "Now" and "Change to". It uses the brand colors from `advertiser.json` (or an old `client.json`).
- `audit.md` and `audit.json`: the same audit for Claude, with the score, the hard fails, at most 7 fixes (the line now, the new line, where, effort), 3 headline options, and what could not be checked.
- 4 screenshots: phone and desktop, first screen and full page.
- `test-results.md`, `test-results.json` and a `report.html` of their own: 12 form checks marked pass, fail or not tested, every path through the form, and how to delete the test leads.

Each finding says **measured** (a script read it) or **judged** (Claude decided by looking).

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Before you send ads to a page: yours, a client's, or one you already have.
- When a page gets clicks and few leads.
- After any change to the page or the form.

This skill checks the page and the form. To prove that Meta ties a lead to the right ad, run [jah-funnel-tracking-qa](../jah-funnel-tracking-qa/) right before launch.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-landing-page-audit/` | You check pages for more than one business. |
| Project | `<your-project>/.claude/skills/jah-landing-page-audit/` | One project holds your ads folders. Commit the folder. |

## Install

**Option A: copy it in (best if you will customize it)**

```
Install the jah-landing-page-audit skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-landing-page-audit/skills/jah-landing-page-audit) into ~/.claude/skills/
```

**Option B: install as a plugin**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-landing-page-audit@jahvis-skills
```

Run it with `/jah-landing-page-audit:jah-landing-page-audit`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-landing-page-audit`.

## Set up

You need:

- Node 22 or newer. Check with `node --version`.
- Google Chrome. If it is in an unusual place, set `CHROME_PATH` to its file.
- For the form test: the page's site in `advertiser.json` (or an old `client.json`), as `"owned_pages": ["https://offer.example.com"]`. Only list a page you own, or whose owner said yes.

There is no npm install, no key and no account.

## How to use it

```
/jah-landing-page-audit Audit https://offer.example.com against this ad: "$199 teeth whitening in 1 visit".
```

1. It opens the page in Chrome at phone and desktop width and measures it.
2. Claude looks at the screenshots, judges the offer, the proof and the look, and writes better lines.
3. You get the score and the fixes. It changes nothing on the page.

**Send it as a PDF:** ask Claude "Make the report a PDF", and it writes `report.pdf`. Or open `report.html` in Chrome, press Ctrl+P (Cmd+P on a Mac), pick "Save as PDF" and turn on "Background graphics".

Then test the form:

```
/jah-landing-page-audit Test the form on https://offer.example.com. Dry run first. This is my page.
```

The dry run sends nothing. After it passes, Claude asks before it sends marked test leads.

Practice on the 2 sample pages first: `node scripts/sample_server.mjs`.

## Customize it

Edit your copy of the skill:

- **Points, pass mark and limits:** `scripts/rubric.mjs`.
- **How Claude judges:** `references/judging.md`.
- **Voice of the new words:** `references/better-words.md`.
- **Test lead name and ad tags:** `NAME` and `TAGS` in `scripts/formtest.mjs`.
- **Look of the report:** `CSS` in `scripts/report.mjs`. The colors come from `"brand": {"colors": ["#0b3b46", "#ffc83d"]}` in `advertiser.json` (or an old `client.json`), and the logo from `brand/logo.png` in the ads folder.
- **Weekly check:** the prompt in `references/weekly-walk.md`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `Google Chrome was not found` | Install Chrome, or set `CHROME_PATH`. |
| `Node 22 or newer is needed` | Update Node from nodejs.org. |
| The page does not load, but it opens for you | The site blocks tools. Save the page from your browser and use `--page`. |
| `No form fields were found` | The form is in a box from another site. Audit that form's own address. |
| `REFUSED` | Add the page to `owned_pages` in `advertiser.json` (or an old `client.json`), if it is yours. |
| `No advertiser.json (or old client.json)` | Make one with the `jah-meta-client-intake` skill (it sets up your own business too), or leave out `--folder`. |
| `judged.json is not ready` | Claude used a quote or a number that is not on the page. Ask it to fix `judged.json`. |
| A run takes many minutes | The computer went to sleep. Keep it awake and run it again. |
| The speed score changes between runs | Close other heavy apps and run it again. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## Sources

1. [Meta: Ad Standards](https://transparency.meta.com/policies/ad-standards/)
2. [Google: Web Vitals](https://web.dev/articles/vitals)
3. [W3C: contrast](https://www.w3.org/WAI/WCAG22/Understanding/contrast-minimum.html) and [target size](https://www.w3.org/WAI/WCAG22/Understanding/target-size-enhanced.html)

## License

MIT. See [LICENSE](../../LICENSE).
