# jah-researcher

A research subagent: give it one question, get back a cited brief with Findings, Contradictions and Open
questions, each important claim checked against two sources.

![Example session: a pricing question answered as a cited brief](assets/demo.svg)

This is a **subagent**, not a skill. It is one text file, `agents/jah-researcher.md`. Claude hands it a
research question, it works in its own context window, and it returns only the finished brief. Your main chat
stays clean.

## What it produces

- A brief in four parts: TL;DR (answer, confidence, what would change it), Findings, Contradictions, Open
  questions.
- A source link and a date read next to every finding. No link, no finding.
- Vendor claims labeled apart from independent evidence.
- A saved copy in `research/YYYY-MM-DD-<topic>.md` in your project, which it checks first next time so it does
  not redo work.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have to make a decision (a price, a tool, a vendor) and want sources, not an opinion.
- You want to know what competitors charge, offer or changed lately.
- You want research done without filling your main chat with search results.

Skip it for questions about your own project's code. Claude's built-in Explore agent fits that better.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/agents/jah-researcher.md` | You want research help in every project. |
| Project | `<your-project>/.claude/agents/jah-researcher.md` | Only one project needs it, or teammates should get it from git. |
| Plugin | `/plugin install jah-researcher@jahvis-skills` | You want updates and will not edit it. |

Recommendation: install it **globally**. Research questions come up in every project, not one.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-researcher agent from https://github.com/jahvisai/jahvis-skills (file plugins/jah-researcher/agents/jah-researcher.md) into ~/.claude/agents/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/agents
cp /tmp/jahvis-skills/plugins/jah-researcher/agents/jah-researcher.md ~/.claude/agents/
```

Start a new Claude Code session so it loads.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-researcher@jahvis-skills
```

Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/agents` and look for `jah-researcher`.

## Set up

It works with no keys, using Claude Code's built-in web search. It does better with these optional tools:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal). Required.
- The [Firecrawl](https://www.firecrawl.dev) CLI, with `FIRECRAWL_API_KEY` in your `.env`. Reads full pages.
- An [Exa](https://exa.ai) account, with `EXA_API_KEY` in your `.env`. Finds pages by meaning.
- Optional: the `last30days` skill, for recent Reddit, Hacker News and X opinion.

Add keys by name only. The [jah-secrets-workflow](../jah-secrets-workflow) skill walks you through it without
showing the value.

## How to use it

```
Use the jah-researcher agent: what do mobile pet grooming vans charge per visit in Texas in 2026? I need a decision on my price, not a list.
```

1. It checks `research/` for an earlier brief on the same topic.
2. It searches with the best tool it has, reads the pages, and checks each key claim against a second source.
3. It returns the brief and saves a copy in `research/`.

Other prompts that trigger it:

- `Research the top 3 email tools for a 2-person agency and recommend one.`
- `Have the researcher check what changed in this API's pricing this year.`

Ask one question at a time. A three-part question gets split, or it asks which part to run first.

## Customize it

Edit `jah-researcher.md` in your copy:

- **Model:** change `model: sonnet` to `opus` for hard questions, or `haiku` to save cost.
- **Where briefs go:** change `research/` in Step 0 and the Output section.
- **Your tools:** add or remove tools in the Method list, for example a paid data source your business uses.
- **Brief shape:** add a section to the Output list, such as "Recommended next step".

## Troubleshooting

| Problem | Fix |
|---|---|
| `jah-researcher` is not in `/agents` | Check the file is `~/.claude/agents/jah-researcher.md`, then start a new session. |
| It only uses web search | Firecrawl or Exa is not set up, or the key is missing. It names the missing key. Add it to `.env`. |
| A finding has no link | That breaks its own rules. Ask it to move the claim to Open questions or find a source. |
| The brief is short | Evidence was thin and it said so. That is on purpose. Narrow the question and run it again. |
| You pasted a key in chat | Rotate it in the service's dashboard now, then add the new one to `.env`. |

## Learn it step by step

This agent has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library", chapter "Research".

## License

MIT. See [LICENSE](../../LICENSE).
