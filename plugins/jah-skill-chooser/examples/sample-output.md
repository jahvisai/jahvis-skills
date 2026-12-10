# Sample output: jah-skill-chooser

The shortlist for one made-up student: a local cleaning business that wants help with content and outreach,
already uses Canva and Gmail, and just installed Claude Code.

## The answers it saved

```json
{"business": "local-service", "goals": ["content", "outreach"], "pays_for": ["Canva", "Gmail"], "comfort": "beginner"}
```

## The ranked shortlist (real output of `scripts/rank.py`)

```
1. Canva (mcp): Generates, edits, resizes and exports Canva designs.
   Why: helps with content; fits a local-service business; uses canva, which you already have. Cost: Free tier. Needs: Claude chat or Cowork, Canva account.
   Install: Settings, then Connectors, then Canva (Claude chat or Cowork)
   Lesson: 10.11.9, Canva: Make and Export Canva Designs
2. canvas-design (skill): Makes original posters and static art as PNG or PDF
   Why: helps with content; fits a local-service business. Cost: Free. Needs: Claude Code.
   Install: claude plugin install example-skills@anthropic-agent-skills
   Lesson: 10.7.8, canvas-design: Make an Original Poster or Image
3. Gmail (mcp): Searches, reads and drafts email in your real inbox.
   Why: helps with outreach; uses gmail, which you already have. Cost: Free. Needs: Google account.
   Install: Settings, then Connectors, then Gmail
   Lesson: 10.10.8, Gmail: Let Claude Draft Your Sales Emails
4. script-ads (skill): Writes UGC video ad scripts with a shot list for Meta and TikTok.
   ...
5. jah-trend-finder (skill): Free ranked Top 10 of fresh topics, no keys
   Why: helps with content. Cost: Free. Needs: nothing extra.
   Install: Ask Claude to install the jah-trend-finder skill from https://github.com/jahvisai/jahvis-skills (folder plugins/jah-trend-finder/skills/jah-trend-finder) into ~/.claude/skills/
   Lesson: 10.4.11, jah-trend-finder: Find Today's Trends for Free
```

## How Claude closes the answer

```
Install only the first one today, use it on one real task, then come back for the next.
Some tools need a paid account or an API key. A key goes in a .env file, never in the chat.
Want me to set up Canva for you now?
```
