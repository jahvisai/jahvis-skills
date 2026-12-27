#!/usr/bin/env python3
"""Check every skill in plugins/ meets the repo standard, and rebuild the marketplace.

Each plugins/<name>/ must have:
  .claude-plugin/plugin.json   name matches the folder
  skills/<name>/SKILL.md       frontmatter with name and description
  README.md                    the required sections below, and the demo image
  examples/demo.json           the example session (rendered to assets/demo.svg)
  examples/sample-output.md    a real-shaped sample of what the skill produces
  assets/demo.svg              current (tools/render_demo.py --all --check)
No file may hold a personal path, an email address, an API key shape or a long dash.
The ad skills' shared files must equal shared/ (tools/sync_shared.py --check), and no ad skill may hold
one business's story outside examples/ (tools/leak_check.py). An own-business run must reach a finished brief
with no client step (tools/own_run_check.py).

Usage:
  python3 tools/check_repo.py          # check, exit 1 on any failure
  python3 tools/check_repo.py --fix    # also rewrite .claude-plugin/marketplace.json
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REQUIRED_SECTIONS = [
    "## What it produces",
    "## When to use it",
    "## Where to install it",
    "## Install",
    "## Set up",
    "## How to use it",
    "## Customize it",
    "## Troubleshooting",
]
LONG_DASH = chr(0x2014)
CATEGORIES = json.loads((ROOT / "tools" / "categories.json").read_text())
BANNED = [
    (re.compile(r"/Users/[A-Za-z]"), "personal path"),  # jah-guard: allow
    (re.compile(r"~/work\b"), "private workspace path"),
    (re.compile(r"elitanenbaum"), "personal name"),
    (re.compile(r"[A-Za-z0-9._%+-]+@(gmail|yahoo|outlook|icloud)\.com"), "email address"),
    (re.compile(r"\b(sk-[A-Za-z0-9]{20,}|ghp_[A-Za-z0-9]{20,}|xox[bp]-[A-Za-z0-9-]{10,})"), "key shape"),
    (re.compile(LONG_DASH), "long dash"),
]
TEXT_SUFFIXES = {".md", ".json", ".py", ".sh", ".txt", ".yml", ".yaml", ".js", ".mjs", ".html", ".css"}


def frontmatter(text: str) -> dict:
    m = re.match(r"^---\n(.*?)\n---", text, re.S)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if ":" in line and not line.startswith(" "):
            k, v = line.split(":", 1)
            out[k.strip()] = v.strip().strip('"')
    return out


def check_plugin(d: Path) -> tuple[list[str], dict | None]:
    errs: list[str] = []
    name = d.name
    pj = d / ".claude-plugin" / "plugin.json"
    meta = None
    if not pj.exists():
        errs.append("no .claude-plugin/plugin.json")
    else:
        meta = json.loads(pj.read_text())
        if meta.get("name") != name:
            errs.append(f"plugin.json name {meta.get('name')!r} != folder")
    skill = d / "skills" / name / "SKILL.md"
    agent = d / "agents" / f"{name}.md"
    if not skill.exists() and agent.exists():
        skill = agent  # an agent plugin: agents/<name>.md carries the same frontmatter
    if not skill.exists():
        errs.append(f"no skills/{name}/SKILL.md or agents/{name}.md")
    else:
        fm = frontmatter(skill.read_text())
        if fm.get("name") != name:
            errs.append("SKILL.md frontmatter name missing or wrong")
        if not fm.get("description"):
            errs.append("SKILL.md frontmatter description missing")
    readme = d / "README.md"
    if not readme.exists():
        errs.append("no README.md")
    else:
        body = readme.read_text()
        for s in REQUIRED_SECTIONS:
            if s not in body:
                errs.append(f"README missing section {s!r}")
        if "assets/demo.svg" not in body:
            errs.append("README does not show assets/demo.svg")
        if "examples/sample-output.md" not in body:
            errs.append("README does not link examples/sample-output.md")
    for rel in ["examples/demo.json", "examples/sample-output.md", "assets/demo.svg"]:
        if not (d / rel).exists():
            errs.append(f"no {rel}")
    return errs, meta


def scan_banned() -> list[str]:
    hits = []
    for f in ROOT.rglob("*"):
        if not f.is_file() or f.suffix not in TEXT_SUFFIXES or ".git" in f.parts:
            continue
        if f.name == "check_repo.py":
            continue
        text = f.read_text(errors="ignore")
        for rx, label in BANNED:
            for m in rx.finditer(text):
                line = text.count("\n", 0, m.start()) + 1
                hits.append(f"{f.relative_to(ROOT)}:{line}: {label}")
    return hits


CATEGORY_TITLES = {
    "security": "Setup and safety",
    "setup": "Setup and safety",
    "workflow": "Plan, build and review",
    "knowledge": "Memory and second brain",
    "research": "Research",
    "content": "Content and marketing",
    "video": "Video production",
    "development": "Web and browser",
    "agents": "Agents",
    "ads": "Meta ads",
    "business": "Business operations",
    "productivity": "Other",
}


def with_catalog(readme: str, entries: list[dict]) -> str:
    start, end = "<!-- catalog:start -->", "<!-- catalog:end -->"
    if start not in readme or end not in readme:
        return readme
    groups: dict[str, list[dict]] = {}
    for e in entries:
        groups.setdefault(CATEGORY_TITLES.get(e["category"], "Other"), []).append(e)
    order = list(dict.fromkeys(CATEGORY_TITLES.values()))
    lines = [start, ""]
    for title in order:
        if title not in groups:
            continue
        lines += [f"### {title}", "", "| Skill | What it does |", "|---|---|"]
        for e in sorted(groups[title], key=lambda x: x["name"]):
            lines.append(f"| [{e['name']}](plugins/{e['name']}/) | {e['description']} |")
        lines.append("")
    lines.append(end)
    head, rest = readme.split(start, 1)
    tail = rest.split(end, 1)[1]
    return head + "\n".join(lines) + tail


def main(argv: list[str]) -> int:
    plugins = sorted(p for p in (ROOT / "plugins").iterdir() if p.is_dir())
    failed = 0
    entries = []
    for d in plugins:
        errs, meta = check_plugin(d)
        if errs:
            failed += 1
            for e in errs:
                print(f"FAIL {d.name}: {e}")
        if meta:
            entries.append({
                "name": d.name,
                "source": f"./plugins/{d.name}",
                "description": meta.get("description", ""),
                "category": CATEGORIES.get(d.name, "productivity"),
            })
    hits = scan_banned()
    for h in hits:
        print(f"FAIL banned text {h}")
    stale = subprocess.run([sys.executable, str(ROOT / "tools" / "render_demo.py"), "--all", "--check"],
                           capture_output=True, text=True)
    if stale.returncode != 0:
        print(stale.stdout.strip())
    # The ad skills share code (shared/). Each skill carries its own copy, and the copies must equal the source.
    shared = subprocess.run([sys.executable, str(ROOT / "tools" / "sync_shared.py"), "--check"], capture_output=True, text=True)
    if shared.returncode != 0:
        print(shared.stdout.strip())
        failed += 1
    # No general ad skill may carry one business's story (names, a niche's lessons) outside examples/.
    leak = subprocess.run([sys.executable, str(ROOT / "tools" / "leak_check.py")], capture_output=True, text=True)
    if leak.returncode != 0:
        print(leak.stdout.strip())
        failed += 1
    # Your own business, in an empty folder, reaches a finished brief with no client step (no network, $0).
    own = subprocess.run([sys.executable, str(ROOT / "tools" / "own_run_check.py")], capture_output=True, text=True)
    if own.returncode != 0:
        print((own.stdout + own.stderr).strip()[-1500:])
        failed += 1
    mp_path = ROOT / ".claude-plugin" / "marketplace.json"
    marketplace = {
        "name": "jahvis-skills",
        "description": "Claude Code skills from the JAHVIS AI community (skool.com/jahvis-ai). One plugin per skill.",
        "owner": {"name": "JAHVIS AI"},
        "plugins": entries,
    }
    want = json.dumps(marketplace, indent=2) + "\n"
    readme_path = ROOT / "README.md"
    readme = readme_path.read_text() if readme_path.exists() else ""
    new_readme = with_catalog(readme, entries)
    if "--fix" in argv and new_readme != readme:
        readme_path.write_text(new_readme)
    elif new_readme != readme:
        print("FAIL README.md catalog is stale (run tools/check_repo.py --fix)")
        failed += 1
    if "--fix" in argv:
        mp_path.parent.mkdir(exist_ok=True)
        mp_path.write_text(want)
    elif not mp_path.exists() or mp_path.read_text() != want:
        print("FAIL marketplace.json is stale (run tools/check_repo.py --fix)")
        failed += 1
    print(f"{len(plugins)} skills checked, {failed} with failures, {len(hits)} banned-text hits")
    if not plugins:
        return 1
    return 0 if failed == 0 and not hits and stale.returncode == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
