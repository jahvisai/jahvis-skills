# Sample output: jah-competitor-research

Channels, titles and numbers below are made up.

## yt-channels mode: the HTML report

One self-contained file, `research/competitors/YT-Competitor-Research_<RUN>.html`, with thumbnails embedded so it
never breaks. A screenshot of a sample report:

![Sample YouTube competitor report](../assets/report-sample.png)

What the ranked table in chat looks like:

| # | Channel | Title | Views | Breakout | Title type |
|---|---|---|---|---|---|
| 1 | @plumbpro_tips | I Fixed a Burst Pipe in 10 Minutes (No Plumber) | 412K | 6.2x | Before/after promise |
| 2 | @drain_doctor | 5 Things Plumbers Never Tell You | 188K | 3.1x | Secret list |
| 3 | @home_fix_hq | Is This the Best Cheap Drain Snake? | 97K | 1.4x | Product test |

Breakout = views divided by that channel's weekly median, so a small channel's hit is not buried under a big
channel's normal video.

## ig-competitors mode: the markdown report

```markdown
# Competitor Research: Top Reels

**Generated:** 2026-12-09 | **Accounts scraped:** 3 | **Reels in report:** 9

> **Pattern:** Quick fixes filmed in one take win. Every top reel opens on the problem, not the person.

---

### 1. [Your water heater is not broken. Check this first.](https://www.instagram.com/reel/example1/), @plumbpro_tips

`178K views · 6,338 likes · 94 comments` · 3.6% like rate · posted December 2, 2026

**Topic:** Tutorial · **CTA:** Save-bait

**Why it worked:** It promises to save a service call in the first line.

> Your water heater is not broken. Check this first. Save this for when it happens to you.
```

## yt-search mode

The same markdown shape, ranked across search terms, with a "ranked for: `<term>`" tag on each video.
