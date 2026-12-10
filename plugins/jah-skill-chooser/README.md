# jah-skill-chooser

Answer 4 questions about your business and get the 5 tools from the Skills & MCPs course that fit it best, ranked.

![Example session: picking tools for a local service business](assets/demo.svg)

## What it produces

- A short interview: your business, what you want help with, tools you already use, and your comfort level.
- A ranked shortlist of 5 Skills, MCP servers, plugins or CLIs, from a list of 174 course tools.
- For each pick: why it fits, cost, what it needs, the exact install line, and the lesson that teaches it.
- One next step: install only the first pick today. It installs it for you only after you say yes.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You just joined the course and do not know where to start.
- You are about to install everything and want a short list instead.
- Your business changed and you want a fresh shortlist.

Skip it when you already know the tool you want. Open that tool's lesson.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-skill-chooser/` | You want to ask "which tool next?" from any folder. |
| Project | `<your-project>/.claude/skills/jah-skill-chooser/` | You keep one business project and want it only there. |

Recommendation: install it **globally**. You use it before you have a project for the new tool.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-skill-chooser skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-skill-chooser/skills/jah-skill-chooser) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-skill-chooser/skills/jah-skill-chooser ~/.claude/skills/
```

Run it with `/jah-skill-chooser`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-skill-chooser@jahvis-skills
```

Run it with `/jah-skill-chooser:jah-skill-chooser`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-skill-chooser`.

## Set up

Nothing to set up. You need [Claude Code](https://code.claude.com/docs/en/overview). Python 3 makes the
ranking exact (it ships with macOS and most Linux). Without it, Claude ranks by hand with the same rules.

## How to use it

```
/jah-skill-chooser help me pick my tools
```

1. Answer the 4 questions in one reply.
2. It saves your answers and runs `scripts/rank.py`.
3. Read the 5 picks. Open the lesson for the first one.
4. Say yes if you want it to install the first pick for you.

Other prompts that trigger it:

- `Which skills should I install for my coaching business?`
- `Where do I start in the Skills & MCPs course?`

## Customize it

Edit your copy:

- **The tool list:** add or remove tools in `data/tools.json`. Each needs `name`, `kind`, `chapter`, `lesson_id`,
  `lesson_title`, `what`, `cost`, `needs`, `install`, `comfort`, `goals` and `business`.
- **The ranking rules:** change the weights at the top of `scripts/rank.py` (for example how much "free" counts).
- **Shortlist size:** change `--top 5` in `SKILL.md`.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-skill-chooser` does not appear | Check the folder is `~/.claude/skills/jah-skill-chooser/SKILL.md`, then run `/reload-skills` or start a new session. |
| "No tool in the course matches those goals" | Pick a broader goal, such as `content` or `operations`. |
| "comfort must be one of..." | Answer the last question with beginner, intermediate or advanced. |
| A pick needs a key | Put the key in `.env` by name, never in chat. See the jah-secrets-workflow skill. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
