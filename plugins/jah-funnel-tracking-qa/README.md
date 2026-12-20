# jah-funnel-tracking-qa

The go-live check for Meta ads. It sends you down each way a lead can come in, collects the evidence, and grades it.
A pass means tracking works. Missing evidence is a fail, and so is testing 0 paths.

![Example session: running the tracking check](assets/demo.svg)

## What it produces

- `tracking/proof.json` and `tracking/proof.md`: PASS or FAIL, 7 checks per path, and what to fix.
- Test links with the 3 ad tags and a test click id.
- The test row copied out of the client's lead list (CSV export or a pasted row).
- A list of test rows to delete.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- Before any ads are turned on.
- After the page, the form or the pixel changes.
- When someone asks "is tracking working?" or "why are leads not tied to an ad?"

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-funnel-tracking-qa/` | You launch ads for several clients. |
| Project | `<your-project>/.claude/skills/jah-funnel-tracking-qa/` | One project holds all clients. Commit the folder. |

## Install

**Option A: copy it in (best if you will customize it)**

```
Install the jah-funnel-tracking-qa skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-funnel-tracking-qa/skills/jah-funnel-tracking-qa) into ~/.claude/skills/
```

**Option B: install as a plugin**

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-funnel-tracking-qa@jahvis-skills
```

Run it with `/jah-funnel-tracking-qa:jah-funnel-tracking-qa`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-funnel-tracking-qa`.

## Set up

You need:

- Python 3.9 or newer.
- A live page and form, the pixel installed, and the Conversions API sending from the server (see lesson 7.1).
- The client's lead list as a CSV export, or the ability to copy one row. You do not need a key to their CRM.
- A browser. Do the page steps by hand, or with any browser tool you have.
- The client's yes to one test lead, and the name of the person who deletes it.

## How to use it

```
/jah-funnel-tracking-qa Run the go-live tracking check for this client. I will send the test lead.
```

1. It asks which list, what test name and who deletes the row.
2. It makes the evidence file and prints the test links.
3. You open each link, send a test lead named `TEST DELETE ME`, and read the addresses and event ids from Meta's Test events tab.
4. It reads the test row from the CSV export or the row you paste.
5. It grades the evidence and writes `tracking/proof.md`. Exit 0 means pass.

## Customize it

Edit your copy of the skill:

- **Paths:** add a path name to `PATHS` in `scripts/qa.py` (for example a phone-call path).
- **Test name:** the text in `SKILL.md`, step "Before the first test lead".
- **CRM column names:** the `COLS` table in `scripts/qa.py`: add the names your CRM uses for the ad tags.
- **Checks:** add a line to `grade()` in `scripts/qa.py`, and a test for it.

## Troubleshooting

| Problem | Fix |
|---|---|
| `tags reach the form` fails | The landing page does not copy its address tags into the form's address. For a form in an iframe, put the tags in the iframe `src`. |
| `Meta counts the event once` fails | The page and server events have different event ids. Make both use the same id and the same event name. |
| The test row is not found | The lead never reached the client's list. Check the form's destination. |
| `click id saved with the lead` fails | Add a field to the form for the click id, and fill it from the page address. |
| `own thank-you page` fails | Give the thank-you page its own address and remove any automatic jump. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Meta Ads $ystems".

## Sources

1. [Conversions API: get started](https://developers.facebook.com/documentation/ads-commerce/conversions-api/get-started)
2. [Handling duplicate Pixel and Conversions API events](https://developers.facebook.com/documentation/ads-commerce/conversions-api/deduplicate-pixel-and-server-events)

## License

MIT. See [LICENSE](../../LICENSE).
