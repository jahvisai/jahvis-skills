# Sample output: jah-diagram

What you get from one run. The picture below is a real file from this skill, opened in a browser:
[example-architecture.html](example-architecture.html).

![Architecture diagram of a content website: reader, CDN, origin server, content files and CMS](../assets/example-diagram.png)

## The file it saves

| File | What it is |
|---|---|
| `diagrams/<name>.html` | One self-contained page: inline SVG and CSS, fonts from Google Fonts. Open it in any browser. |
| `diagrams/<name>.png` | Only if you ask: a transparent PNG of just the diagram, for slides and docs. |
| `diagrams/<name>.svg` | Only if you ask: a vector copy for design tools. |

## What the diagram follows

- One page title, one small type label above it (for example `ARCHITECTURE · DIAGRAM`).
- 9 nodes or fewer. Past that, it splits into an overview and a detail view.
- One or two orange focal nodes. Blue arrows for requests and data movement.
- Every arrow label has a background so it never sits on top of a line.
- A legend strip along the bottom, never floating inside the drawing.

## The check it runs before it hands you the file

```
python3 scripts/lint-skin.py diagrams/call-to-booked-job.html
Summary: 1 file(s) checked, 0 skipped, 0 finding(s).
```
