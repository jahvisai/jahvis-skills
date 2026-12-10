#!/usr/bin/env python3
"""Render a skill's example session (examples/demo.json) into assets/demo.svg.

The SVG looks like a Claude Code window, so a reader sees what running the skill
looks like before they install it. It is labeled as an example session.

demo.json shape:
{
  "title": "jah-secrets-workflow",            # window title
  "prompt": "/jah-secrets-workflow add MAILER_API_KEY",
  "lines": [
    {"kind": "tool", "text": "Read(.gitignore)"},   # a tool call, shown dim
    {"kind": "text", "text": "Plain reply text"},   # Claude's words
    {"kind": "ok",   "text": "Key saved by name"},  # a success line, green
    {"kind": "warn", "text": "Something to fix"},   # a warning, amber
    {"kind": "file", "text": "wrote .env.example"}, # a file it made, blue
    {"kind": "code", "text": "MAILER_API_KEY="}     # a literal, mono box
  ]
}

Usage:
  python3 tools/render_demo.py plugins/<name>          # one skill
  python3 tools/render_demo.py --all                   # every skill
  python3 tools/render_demo.py --all --check           # exit 1 if any SVG is stale
"""
from __future__ import annotations

import json
import sys
import textwrap
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WIDTH = 860
PAD = 28
LINE_H = 22
WRAP = 92
COLORS = {
    "bg": "#0f1115",
    "bar": "#1b1e24",
    "frame": "#2a2e36",
    "text": "#e6e6e6",
    "dim": "#8a909c",
    "ok": "#4ade80",
    "warn": "#fbbf24",
    "file": "#60a5fa",
    "prompt": "#d97757",
    "code_bg": "#1b1e24",
}
MARK = {"tool": "● ", "text": "", "ok": "✓ ", "warn": "! ", "file": "→ ", "code": ""}


def render(demo: dict) -> str:
    rows: list[tuple[str, str]] = [("prompt", "> " + demo["prompt"]), ("gap", "")]
    for line in demo["lines"]:
        kind = line.get("kind", "text")
        if kind not in MARK:
            raise ValueError(f"unknown kind {kind!r}")
        text = MARK[kind] + line["text"]
        wrapped = textwrap.wrap(text, WRAP, subsequent_indent="  ") or [""]
        for part in wrapped:
            rows.append((kind, part))
    top = 44
    height = top + PAD + LINE_H * len(rows) + PAD + 26
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{WIDTH}" height="{height}" '
        f'viewBox="0 0 {WIDTH} {height}" role="img" aria-label="Example Claude Code session: {escape(demo["title"])}">',
        f'<rect x="0.5" y="0.5" width="{WIDTH-1}" height="{height-1}" rx="12" fill="{COLORS["bg"]}" stroke="{COLORS["frame"]}"/>',
        f'<path d="M1 13a12 12 0 0 1 12-12h{WIDTH-26}a12 12 0 0 1 12 12v23H1z" fill="{COLORS["bar"]}"/>',
        '<circle cx="22" cy="19" r="6" fill="#ff5f57"/><circle cx="42" cy="19" r="6" fill="#febc2e"/><circle cx="62" cy="19" r="6" fill="#28c840"/>',
        f'<text x="{WIDTH/2}" y="24" text-anchor="middle" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" '
        f'font-size="13" fill="{COLORS["dim"]}">Claude Code  ·  {escape(demo["title"])}</text>',
    ]
    y = top + PAD
    mono = 'font-family="SFMono-Regular,Menlo,Consolas,monospace" font-size="14"'
    for kind, text in rows:
        if kind == "gap":
            y += LINE_H
            continue
        color = {
            "prompt": COLORS["prompt"], "tool": COLORS["dim"], "text": COLORS["text"],
            "ok": COLORS["ok"], "warn": COLORS["warn"], "file": COLORS["file"], "code": COLORS["text"],
        }[kind]
        if kind == "code":
            out.append(f'<rect x="{PAD-6}" y="{y-15}" width="{WIDTH-2*PAD+12}" height="{LINE_H}" rx="4" fill="{COLORS["code_bg"]}"/>')
        weight = ' font-weight="600"' if kind == "prompt" else ""
        out.append(f'<text x="{PAD}" y="{y}" {mono} fill="{color}"{weight} xml:space="preserve">{escape(text)}</text>')
        y += LINE_H
    out.append(
        f'<text x="{WIDTH-PAD}" y="{height-14}" text-anchor="end" font-family="-apple-system,Segoe UI,Helvetica,Arial,sans-serif" '
        f'font-size="11" fill="{COLORS["dim"]}">Example session. Your output will match your own files.</text>'
    )
    out.append("</svg>")
    return "\n".join(out) + "\n"


def one(plugin_dir: Path, check: bool) -> bool:
    demo_path = plugin_dir / "examples" / "demo.json"
    svg_path = plugin_dir / "assets" / "demo.svg"
    if not demo_path.exists():
        print(f"MISSING {demo_path.relative_to(ROOT)}")
        return False
    svg = render(json.loads(demo_path.read_text()))
    if check:
        ok = svg_path.exists() and svg_path.read_text() == svg
        if not ok:
            print(f"STALE {svg_path.relative_to(ROOT)} (run tools/render_demo.py {plugin_dir.relative_to(ROOT)})")
        return ok
    svg_path.parent.mkdir(parents=True, exist_ok=True)
    svg_path.write_text(svg)
    print(f"wrote {svg_path.relative_to(ROOT)}")
    return True


def main(argv: list[str]) -> int:
    check = "--check" in argv
    args = [a for a in argv if not a.startswith("--")]
    if "--all" in argv:
        dirs = sorted(p for p in (ROOT / "plugins").iterdir() if p.is_dir())
    else:
        dirs = [Path(a).resolve() for a in args]
    if not dirs:
        print(__doc__)
        return 2
    results = [one(d, check) for d in dirs]
    print(f"{sum(results)}/{len(results)} ok")
    return 0 if all(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
