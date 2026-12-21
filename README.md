# JAHVIS Skills for Claude Code

Ready-to-use [Claude Code](https://code.claude.com/docs/en/overview) skills from the
[JAHVIS AI community](https://www.skool.com/jahvis-ai). Each skill has its own page with a picture of what it
makes, where to install it, setup steps, example prompts and how to change it for your business.

![Example session from jah-secrets-workflow](plugins/jah-secrets-workflow/assets/demo.svg)

## Install a skill in 1 minute

Every skill lives in `plugins/<skill-name>/`. Open the skill's page below, then pick one way.

**Copy it in (best if you will customize it).** Open Claude Code and paste, swapping in the skill name:

```
Install the jah-secrets-workflow skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-secrets-workflow/skills/jah-secrets-workflow) into ~/.claude/skills/
```

**Install as a plugin (best if you want updates and no edits).** In Claude Code:

```
/plugin marketplace add jahvisai/jahvis-skills
/plugin install jah-secrets-workflow@jahvis-skills
```

Type `/skills` to check it loaded. Not sure which way or which folder? Read
[Where to install a skill](docs/where-to-install.md).

## The skills

<!-- catalog:start -->

### Setup and safety

| Skill | What it does |
|---|---|
| [jah-adhd](plugins/jah-adhd/) | Shape every reply so the answer comes first, steps are numbered, state is restated, and each reply ends with one small next action. |
| [jah-new-project](plugins/jah-new-project/) | Start every new project from one template: AGENTS.md facts, a thin CLAUDE.md, lessons.md, .claude folders and git, after a short interview. |
| [jah-repo-intake](plugins/jah-repo-intake/) | Vet any GitHub repo, skill or MCP server before you install it: a read-only safety check, an overlap check against what you have, and a plain verdict. |
| [jah-secrets-workflow](plugins/jah-secrets-workflow/) | Add, find and test API keys by name, so a key value never lands in chat, git or a screen recording. |
| [jah-skill-chooser](plugins/jah-skill-chooser/) | Answer 4 questions about your business and get the 5 Skills, MCP servers, plugins and CLIs that fit it, ranked, with cost, needs, install line and lesson. |
| [jah-systems-audit](plugins/jah-systems-audit/) | Start or audit a rules folder for one topic: research, finished rules and lessons, with every change approved by you first. |

### Plan, build and review

| Skill | What it does |
|---|---|
| [jah-codex-review](plugins/jah-codex-review/) | Have OpenAI Codex, a different AI, review your plan or your finished change read-only, with a checked verdict and every finding logged. |
| [jah-goal](plugins/jah-goal/) | Turn a vague ask into a written goal contract on disk: one goal, Done rows that each name a check, non-goals and your decisions, then run against it. |
| [jah-parallel](plugins/jah-parallel/) | Run several Claude Code sessions on one project at once, each in its own git worktree, and merge each back only after your checks pass. |
| [jah-plan-delegate-review](plugins/jah-plan-delegate-review/) | Plan a coding task at full strength, hand the building to a cheaper helper agent, then review the result against the plan and run your check. |
| [jah-task-runner](plugins/jah-task-runner/) | Finish every build task the same way: plan with checkable goals, reuse what exists, verify by running it, commit, and end with a fixed report. |

### Memory and second brain

| Skill | What it does |
|---|---|
| [jah-brain-ask](plugins/jah-brain-ask/) | Ask questions of your own second-brain wiki and get answers with a link to the page behind every claim. |
| [jah-brain-daily](plugins/jah-brain-daily/) | Morning triage for your second brain: today's note, what landed overnight, and a filing plan you approve. |
| [jah-brain-ingest](plugins/jah-brain-ingest/) | File any article, transcript, link or pasted text into your second-brain wiki as linked pages. |
| [jah-brain-lint](plugins/jah-brain-lint/) | Health-check your second-brain wiki: fix index and link problems, flag contradictions and stale claims. |
| [jah-brain-setup](plugins/jah-brain-setup/) | Build a linked notes wiki inside your Obsidian vault, then check its health any time with one command. |

### Research

| Skill | What it does |
|---|---|
| [jah-competitor-finder](plugins/jah-competitor-finder/) | Find new Instagram competitors in your niche, skip the ones you already track, and add only the ones you approve to your Supabase watchlist. |
| [jah-competitor-research](plugins/jah-competitor-research/) | Find this week's breakout competitor videos and reels, score each against its channel's own median, and explain what the title and thumbnail did. Builds an HTML report for YouTube. |
| [jah-trend-finder](plugins/jah-trend-finder/) | Search GitHub Trending, the news and X live, score every result against 8 viral content types, and get a ranked Top 10 of topics to post today. No paid keys. |

### Content and marketing

| Skill | What it does |
|---|---|
| [jah-carousel-prescore](plugins/jah-carousel-prescore/) | Score a carousel idea before you design it: scan competitor carousels, rank 3 specs on a 95-point rubric, then save an approved spec, a creative brief and per-platform captions. |
| [jah-diagram](plugins/jah-diagram/) | Describe a process or system in a sentence and get a clean diagram as one HTML file: flowchart, architecture, sequence, timeline, org chart and 20 more types. |
| [jah-hook-engine](plugins/jah-hook-engine/) | Turn one content idea into scored angles, a menu of 4-layer hooks and a beat-sheet script, saved as one markdown file you own. |

### Video production

| Skill | What it does |
|---|---|
| [jah-demo-mode](plugins/jah-demo-mode/) | Makes Claude short, calm and question-free while you screen-record a demo, following your rehearsed run card. |
| [jah-film](plugins/jah-film/) | Get ready to film a lesson in one command: audit the lesson, rehearse the student path in a sandbox, prep your Mac, open the set and get a ready-or-not note. |
| [jah-finish](plugins/jah-finish/) | Adds the polish layer to a locked talking-head cut: a slight opening zoom, sparing zoom cuts, a zoom-out ending, and sound effects mixed under your voice. |
| [jah-higgsfield](plugins/jah-higgsfield/) | Make Higgsfield images and video from the terminal with the price shown first: cost, create, wait, get, every time. |
| [jah-loop-shortvideoskit](plugins/jah-loop-shortvideoskit/) | Build a seamless loop short video: a two-character clone-cut skit, scripted, generated on Higgsfield, voiced with ElevenLabs and cut with ffmpeg so the end flows into the start. |
| [jah-multicam](plugins/jah-multicam/) | Turns a short span of one talking-head take into a multi-camera clip with hard cuts on the speech beats, using Higgsfield gemini_omni. |
| [jah-video-qc](plugins/jah-video-qc/) | Checks a finished video render for frozen or black frames, wrong loudness, long still stretches and safe-zone problems, with a contact sheet, before you watch it. |

### Web and browser

| Skill | What it does |
|---|---|
| [jah-browser](plugins/jah-browser/) | Runs browser tasks through Playwright MCP or Claude in Chrome with the right signed-in identity, so your accounts and client accounts never mix. |
| [jah-element-grab](plugins/jah-element-grab/) | Captures one element on a web page (markup, real CSS, cropped screenshot) and writes a paste-ready prompt another Claude session can fix it from. |

### Agents

| Skill | What it does |
|---|---|
| [jah-executor](plugins/jah-executor/) | A subagent that carries out your written plan exactly, checks each step and reports real output, instead of redesigning the plan. |
| [jah-researcher](plugins/jah-researcher/) | A research subagent: give it one question, get back a cited brief with Findings, Contradictions and Open questions, each claim checked against two sources. |

### Meta ads

| Skill | What it does |
|---|---|
| [jah-ad-builder](plugins/jah-ad-builder/) | Check the offer and copy, decide where each ad goes, write launch/ad-package.json, validate it, and draft everything PAUSED in Meta through the jah-meta skill. It never turns an ad on. |
| [jah-ads-audit](plugins/jah-ads-audit/) | Audit a Meta ad account read-only: setup, tracking, structure, spend with no results, ad fatigue and delivery limits, with a ranked fix list and what the audit cannot see. |
| [jah-ads-brief](plugins/jah-ads-brief/) | Score the client's offer on 4 parts, show the weak part with 3 fixes, then write 8 to 10 Meta ad ideas with full copy, learned from competitor ads. A script checks proof, deadlines, banned words and copy length. |
| [jah-ads-database](plugins/jah-ads-database/) | Keep the history of every Meta ads client in one Postgres database: save client files, pull daily numbers, save lead tags, ask questions with read-only SQL, export or delete one client. |
| [jah-ads-kpis](plugins/jah-ads-kpis/) | Set Meta ads targets from the client's own money: the most they can pay per result, their own past numbers, and dated published benchmarks. Writes kpis.json and a plain kpis.md. |
| [jah-ads-landing-page](plugins/jah-ads-landing-page/) | Choose and build a landing page from eleven tested templates: brand colors, a design brief, an honest Meta event per template, and a lead form that saves first, then sends the same event from the browser pixel and the Conversions API. |
| [jah-ads-optimizer](plugins/jah-ads-optimizer/) | Sort every ad into keep, fix, stop or too early, find which step broke, and name what to change: the ad, the ad set, the campaign, the page, the follow-up or nothing. Changes nothing itself. |
| [jah-ads-report](plugins/jah-ads-report/) | Make a one-page weekly Meta ads report and put it where your client wants it: a file, email, Slack, the ads plan page or another portal. Draft first by default. |
| [jah-ads-research](plugins/jah-ads-research/) | Pull every active ad from each competitor's Facebook Page, rank them by days running and copies, and write research.md with breakdowns and the exact words buyers use. Optional backup source with a spending cap. Has a free no-key way. |
| [jah-funnel-tracking-qa](plugins/jah-funnel-tracking-qa/) | The go-live tracking check for Meta ads: test each way a lead comes in, grade the evidence, and write tracking/proof.json. Missing evidence fails. Zero paths tested fails. |
| [jah-landing-page-audit](plugins/jah-landing-page-audit/) | Score a landing page out of 100 before you send ads to it, with the top fixes rewritten for you, then test that its lead form saves, stops bad answers and keeps the ad tags. Dry run until you say yes. |
| [jah-meta](plugins/jah-meta/) | Read, draft and change Meta (Facebook and Instagram) ads from Claude, with a lock: nothing turns on, changes a budget or gets deleted until a person clicks Approve. |
| [jah-meta-client-intake](plugins/jah-meta-client-intake/) | Collect everything you need from a new Meta ads client with one form: they approve what you know, answer what is missing, and share the 4 assets in Meta. You get client.json back. |
| [jah-meta-plan-page](plugins/jah-meta-plan-page/) | Build a private, password-protected ads plan app for a client from your client folder and put it live on Vercel: 9 sections, ad pictures, question cards, Yes / Change it / No on every ad, and one Approve button. |
| [jah-static-ads](plugins/jah-static-ads/) | Make static Meta ad images from your own reference photos: drop photos of the product, place or team in a folder (or give a web address), pick one of 13 ad styles, and the skill makes new scenes around your real product with Codex, Gemini, fal.ai or Higgsfield. Every picture is checked against the real photo, words are drawn by code, 1x1, 4x5 and 9x16 with safe zones, a contact sheet and launch-sheet rows. Refuses fake customers, fake results and faces without permission. |
| [jah-video-ads](plugins/jah-video-ads/) | Pick the right kind of Meta video ad for an offer, with the tool, the price and the reason, then make it: 12 ad types, 6, 15 or 30 seconds, stills checked against the real product, AI clips, a talking presenter or motion in code, voice and captions, 9:16, 4:5 and 1:1, 14 checks, a price and spend cap before any paid step, and paused launch rows. |

### Business operations

| Skill | What it does |
|---|---|
| [jah-funnel-queue](plugins/jah-funnel-queue/) | Work through your product queue: pick the oldest QUEUED build, run build-to-funnel on it, and stop at BUILT with a to-do list for what needs your OK. |
| [jah-resource-hub](plugins/jah-resource-hub/) | Keep one catalog of everything you own, with a status and funnel stage for each item, and build it into a one-page HTML book. |
| [jah-skool-push](plugins/jah-skool-push/) | Update a live Skool lesson from your LESSON.md file: read the live page, show every change, then edit the lesson in your browser after you say go. |
| [jah-storefront-publisher](plugins/jah-storefront-publisher/) | Draft a product page on your own storefront for one finished resource: an email gate if it is free, checkout if it is paid, and nothing live until you say go. |

<!-- catalog:end -->

## How each skill page is laid out

Every `plugins/<skill-name>/README.md` has the same sections, so you always know where to look:

1. **What it produces**, with a picture and a full sample in `examples/sample-output.md`
2. **When to use it** (and when not to)
3. **Where to install it**: global, project or plugin, with our pick
4. **Install**, **Set up**, **How to use it**
5. **Customize it**: the exact lines to change for your business
6. **Troubleshooting**

## Customize a skill safely

Skills are plain text. Copy one in (not the plugin route), then edit its `SKILL.md`. Read
[Customize a skill](docs/customize.md) for the 4 rules we follow.

## Learn them step by step

Each skill has a video lesson in the JAHVIS AI community course "Skills & MCPs Library":
[skool.com/jahvis-ai](https://www.skool.com/jahvis-ai).

## Contributing and security

- Found a bug or want a skill? [Open an issue](https://github.com/jahvisai/jahvis-skills/issues/new/choose).
- Changing a skill? Read [CONTRIBUTING.md](CONTRIBUTING.md).
- Found a security problem? Read [SECURITY.md](SECURITY.md). Do not post it in a public issue.

## License

[MIT](LICENSE). `jah-diagram` is based on [cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design) (MIT); see its `ATTRIBUTION.md`.
