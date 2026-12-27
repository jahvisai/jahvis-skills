# Contributing

Thanks for helping. This repo is the public home of the JAHVIS skills taught in the
[JAHVIS AI community](https://www.skool.com/jahvis-ai).

## Report a problem or ask for a skill

Use [the issue forms](https://github.com/jahvisai/jahvis-skills/issues/new/choose). Never paste an API key,
a password or private customer data into an issue.

## Change a skill

1. Fork the repo and make a branch.
2. Edit the files in `plugins/<name>/`. Keep the README sections in the same order.
3. If you change the example session, edit `examples/demo.json`, then run
   `python3 tools/render_demo.py plugins/<name>`.
4. Run `python3 tools/check_repo.py --fix`. It must print `0 with failures, 0 banned-text hits`.
5. Bump `version` in `plugins/<name>/.claude-plugin/plugin.json` and add a line to `CHANGELOG.md`.
6. Open a pull request using the template.

## Code the ad skills share

Each skill is installed on its own, so every ad skill carries its own copy of the shared files
(`advertiser.py`, `ad_defaults.json`, `ad_rules.py`, `metaapi.py`). The one source is the `shared/` folder.
Edit the file there, never a copy, then run `python3 tools/sync_shared.py`. The check script fails when a copy differs.

A skill holds the method. Facts about one business belong in that advertiser's own folder (`advertiser.json`,
`rules.md`), or in a skill's `examples/` folder as one labelled example. `python3 tools/leak_check.py` fails when a
general ad skill carries one business's story.

## Add a new skill

Copy `plugins/jah-secrets-workflow/` as your starting point. Every skill needs a `README.md`, a
`.claude-plugin/plugin.json`, `skills/<name>/SKILL.md`, `examples/demo.json`, `examples/sample-output.md` and
`assets/demo.svg`. The check script lists anything missing.

## Writing style

Plain words, short sentences, no long dashes. Name secrets by their key name only.
