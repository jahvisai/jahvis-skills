# jah-funnel-queue

Work through your product queue one build at a time. It picks the oldest queued build, turns it into drafted
materials with build-to-funnel, and stops before anything goes public.

![Example session: processing the oldest queued build](assets/demo.svg)

## What it produces

- One queued build turned into drafted materials (free guide, lesson, kit, marketing), made by build-to-funnel.
- The queue row changed from `QUEUED` to `BUILT`, with a to-do list of what waits for your OK.
- A short report: where each draft is, which checks passed, and what is next in the queue.

See the full sample: [examples/sample-output.md](examples/sample-output.md).

## When to use it

- You have finished builds that could become products or lessons, and you keep losing track of which is next.
- You clear sessions often and do not want an idea to vanish with the chat.
- You want one build packaged per session, in order, with nothing published by surprise.

Skip it for a single build you want packaged right now: call build-to-funnel directly.

## Where to install it

| Level | Folder | Use it when |
|---|---|---|
| **Global (recommended)** | `~/.claude/skills/jah-funnel-queue/` | Builds that join the queue come from many projects. |
| Project | `<your-project>/.claude/skills/jah-funnel-queue/` | All your builds and the queue live in one business project. Commit the folder. |

Recommendation: install it **globally**. One queue collects builds from every project you work in.

## Install

Pick one way.

**Option A: copy it in (best if you will customize it)**

Open Claude Code in any folder and paste:

```
Install the jah-funnel-queue skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-funnel-queue/skills/jah-funnel-queue) into ~/.claude/skills/
```

Or in a terminal:

```bash
git clone --depth 1 https://github.com/jahvisai/jahvis-skills.git /tmp/jahvis-skills
mkdir -p ~/.claude/skills
cp -R /tmp/jahvis-skills/plugins/jah-funnel-queue/skills/jah-funnel-queue ~/.claude/skills/
```

Run it with `/jah-funnel-queue`.

**Option B: install as a plugin (best if you want updates and no edits)**

In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-funnel-queue@jahvis-skills
```

Run it with `/jah-funnel-queue:jah-funnel-queue`. Plugin files are replaced on update, so do not edit them.

**Check it worked:** type `/skills` and look for `jah-funnel-queue`.

## Set up

You need:

- [Claude Code](https://code.claude.com/docs/en/overview) (desktop app or terminal).
- The build-to-funnel skill installed. It defines the materials this skill makes. It is taught in the
  Skills & MCPs Library course.
- A queue file with at least one row set to `QUEUED`. If you have none, the skill offers to make
  `~/funnel-queue.md` for you.

The queue file is a plain table:

```markdown
| # | Build | Source | Status | Added | Notes |
|---|---|---|---|---|---|
| 1 | Invoice reminder bot | projects/invoice-bot/ | QUEUED | 2026-11-02 | |
```

Add a row each time you finish a build worth packaging. Use `NOT-READY` for builds still in progress.

## How to use it

```
/jah-funnel-queue Take the oldest QUEUED candidate in the queue and run build-to-funnel on it. Get it to BUILT and stop. Do not publish, price or wire a storefront.
```

1. It reads the queue and marks the oldest `QUEUED` row `BUILDING`.
2. It runs build-to-funnel's ground and produce stages on that build.
3. It re-runs the checks itself, then marks the row `BUILT` with a to-do list.
4. You decide later what to publish and at what price.

Other prompts that trigger it:

- `Run funnel #3.`
- `What is in my funnel queue? Change nothing.`

## Customize it

Edit `SKILL.md` in your copy:

- **Your queue file:** change the default `~/funnel-queue.md` to where you keep it, for example
  `business/funnel-queue.md` in one project.
- **Your status words:** rename `QUEUED`, `BUILT` and the rest, but change them in the queue file too.
- **How many per run:** change "one row per run" if you want it to do two in a row.

## Troubleshooting

| Problem | Fix |
|---|---|
| `/jah-funnel-queue` does not appear | Check the folder is `~/.claude/skills/jah-funnel-queue/SKILL.md`, then run `/reload-skills` or start a new session. |
| "No QUEUED rows" | Every row is `BUILT`, `NOT-READY` or `DECLINED`. Add a row or change one to `QUEUED`. |
| It says build-to-funnel is missing | Install build-to-funnel first, then run it again. |
| A row is stuck on `BUILDING` | A session stopped midway. Check its folder, then set the row back to `QUEUED`. |
| `No tools available: nothing processed.` | Start it in a normal Claude Code session with file access. |

## Learn it step by step

This skill has a full video lesson in the [JAHVIS AI community](https://www.skool.com/jahvis-ai), course "Skills & MCPs Library".

## License

MIT. See [LICENSE](../../LICENSE).
