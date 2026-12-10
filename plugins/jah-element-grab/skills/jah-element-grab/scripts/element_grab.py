#!/usr/bin/env python3
"""jah-element-grab: turn one on-page element into a capture folder plus a paste-ready prompt.

The browser work is done by the chrome-devtools MCP tools in the calling session.
This script is the deterministic half: it prepares the injected JavaScript, then
turns the returned payload plus one screenshot into files on disk.

Subcommands:
  js grab   --selector CSS [--all-styles]     print the extractor JS, target baked in
  js find   --query TEXT                      print the resolver JS, query baked in
  candidates --file candidates.json           print the ranked shortlist as a table
  build     --payload payload.json --screenshot shot.png --out DIR [...]
                                              write the capture folder and PROMPT.md
  doctor                                      check local prerequisites

Everything written to disk is scanned for credential-shaped strings first and
redacted, matching the in-page guard. Values are never printed to stdout.
"""

import argparse
import json
import re
import shutil
import sys
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent

# Host-side mirror of the in-page guard. Defense in depth: the page could be
# hostile or simply broken, so nothing reaches disk unscanned.
SECRET_SHAPES = [
    ("stripe/clerk-style key", re.compile(r"\b(?:sk|pk|rk)_(?:live|test)_[A-Za-z0-9]{6,}")),
    ("github token", re.compile(r"\bgh[pousr]_[A-Za-z0-9]{20,}")),
    ("slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("jwt", re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}")),
    ("aws access key id", re.compile(r"\bAKIA[0-9A-Z]{16}\b")),
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
    ("bearer header", re.compile(r"\bBearer\s+[A-Za-z0-9._~+/-]{20,}")),
    ("supabase/openai style key", re.compile(r"\bsb[a-z]?_[A-Za-z0-9]{20,}|\bsk-[A-Za-z0-9]{20,}")),
]

STYLE_GROUPS = [
    ("box model", ["display", "box-sizing", "width", "height", "min-width", "min-height",
                   "max-width", "max-height", "margin-top", "margin-right", "margin-bottom",
                   "margin-left", "padding-top", "padding-right", "padding-bottom", "padding-left",
                   "aspect-ratio"]),
    ("position", ["position", "top", "right", "bottom", "left", "z-index", "float", "clear",
                  "overflow-x", "overflow-y", "isolation"]),
    ("flex and grid", ["flex-direction", "flex-wrap", "flex-grow", "flex-shrink", "flex-basis",
                       "justify-content", "align-items", "align-self", "align-content", "gap",
                       "order", "grid-template-columns", "grid-template-rows", "grid-column",
                       "grid-row", "grid-auto-flow"]),
    ("typography", ["font-family", "font-size", "font-weight", "font-style", "line-height",
                    "letter-spacing", "text-align", "text-transform", "text-decoration-line",
                    "text-overflow", "white-space", "word-break", "vertical-align"]),
    ("colour and paint", ["color", "background-color", "background-image", "background-size",
                          "background-position", "opacity", "visibility", "mix-blend-mode",
                          "filter", "backdrop-filter", "object-fit"]),
    ("border and shadow", ["border-top-width", "border-right-width", "border-bottom-width",
                           "border-left-width", "border-style", "border-color", "border-radius",
                           "outline", "box-shadow"]),
    ("motion and interaction", ["transform", "transition", "animation", "cursor",
                                "pointer-events", "user-select", "content-visibility"]),
]


# Values that mean "the browser default, nothing was asked for here". Dropped
# from the PROMPT.md summary only: computed.json and computed.css keep every
# property, because a diff after a fix needs the full set.
INERT_VALUES = {
    "position": {"static"}, "float": {"none"}, "clear": {"none"},
    "overflow-x": {"visible"}, "overflow-y": {"visible"}, "isolation": {"auto"},
    "flex-direction": {"row"}, "flex-wrap": {"nowrap"}, "flex-grow": {"0"},
    "flex-shrink": {"1"}, "flex-basis": {"auto"}, "order": {"0"},
    "justify-content": {"normal"}, "align-items": {"normal"},
    "align-self": {"auto"}, "align-content": {"normal"},
    "grid-auto-flow": {"row"}, "gap": {"normal"},
    "text-align": {"start"}, "text-overflow": {"clip"}, "white-space": {"normal"},
    "word-break": {"normal"}, "vertical-align": {"baseline"},
    "text-transform": {"none"}, "text-decoration-line": {"none"},
    "font-style": {"normal"}, "letter-spacing": {"normal"},
    "opacity": {"1"}, "visibility": {"visible"}, "mix-blend-mode": {"normal"},
    "filter": {"none"}, "backdrop-filter": {"none"}, "object-fit": {"fill"},
    "background-image": {"none"}, "background-size": {"auto"},
    "background-position": {"0% 0%"}, "background-color": {"rgba(0, 0, 0, 0)"},
    "content-visibility": {"visible"}, "user-select": {"auto"},
    "transform": {"none"}, "animation": {"none 0s ease 0s 1 normal none running"},
    "transition": {"all", "all 0s ease 0s"}, "pointer-events": {"auto"},
    "cursor": {"auto"}, "aspect-ratio": {"auto"}, "z-index": {"auto"},
    "min-width": {"0px"}, "min-height": {"0px"},
    "max-width": {"none"}, "max-height": {"none"},
    "box-shadow": {"none"}, "border-radius": {"0px"},
}
BORDER_WIDTHS = ["border-top-width", "border-right-width", "border-bottom-width", "border-left-width"]


def interesting(prop, value, styles):
    if value in ("", "none", "normal", "auto", "0px"):
        return prop in ("display", "color")
    if value in INERT_VALUES.get(prop, ()):
        return False
    # Border colour and style say nothing when every border is zero wide.
    if prop in ("border-style", "border-color", "outline"):
        if all(styles.get(w, "0px") == "0px" for w in BORDER_WIDTHS):
            return False
    return True


def redact(text, hits):
    """Replace credential-shaped runs. Records the pattern NAME, never the value."""
    if not isinstance(text, str) or not text:
        return text
    out = text
    for name, pattern in SECRET_SHAPES:
        if pattern.search(out):
            hits.add(name)
            out = pattern.sub("[REDACTED]", out)
    return out


def redact_tree(node, hits):
    if isinstance(node, str):
        return redact(node, hits)
    if isinstance(node, list):
        return [redact_tree(item, hits) for item in node]
    if isinstance(node, dict):
        return {key: redact_tree(value, hits) for key, value in node.items()}
    return node


def load_json_loose(path):
    """Read a JSON file that a tool may have wrapped in prose or a code fence."""
    raw = Path(path).read_text(encoding="utf-8", errors="replace")
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    fence = re.search(r"```(?:json)?\s*(.+?)```", raw, re.S)
    if fence:
        try:
            return json.loads(fence.group(1))
        except json.JSONDecodeError:
            pass
    start, end = raw.find("{"), raw.rfind("}")
    if start != -1 and end > start:
        return json.loads(raw[start:end + 1])
    raise SystemExit(f"could not parse JSON from {path}")


def unwrap(payload, schema_prefix):
    """chrome-devtools may hand back the value nested under a result key."""
    if isinstance(payload, dict):
        if str(payload.get("schema", "")).startswith(schema_prefix):
            return payload
        for key in ("result", "value", "data", "output", "returnValue"):
            inner = payload.get(key)
            if isinstance(inner, dict):
                found = unwrap(inner, schema_prefix)
                if found:
                    return found
    return payload if isinstance(payload, dict) else {}


# ----------------------------------------------------------------- js command

def js_literal(value):
    """Escape a Python string for embedding inside a JS double-quoted literal."""
    return json.dumps(value)[1:-1]


def function_body(source, drop_prefixes):
    """Strip the outer `() => {` ... `}` and the named constant lines inside it."""
    lines = source.split("\n")
    start = next(i for i, line in enumerate(lines) if line.strip().startswith("() =>"))
    end = len(lines) - 1
    while end > start and lines[end].strip() != "}":
        end -= 1
    body = [line for line in lines[start + 1:end]
            if not any(line.strip().startswith(p) for p in drop_prefixes)]
    return "\n".join(body)


def cmd_js(args):
    if args.which == "install":
        parts = ["() => {"]
        installed = []
        if args.only in ("both", "grab"):
            body = function_body((HERE / "grab.js").read_text(encoding="utf-8"),
                                 ["const TARGET_SELECTOR", "const ALL_STYLES"])
            parts.append("window.__EG_GRAB = (TARGET_SELECTOR, ALL_STYLES) => {\n" + body + "\n};")
            installed.append("__EG_GRAB(selector, allStyles)")
        if args.only in ("both", "find"):
            body = function_body((HERE / "find.js").read_text(encoding="utf-8"), ["const QUERY"])
            parts.append("window.__EG_FIND = (QUERY) => {\n" + body + "\n};")
            installed.append("__EG_FIND(query)")
        parts.append(f'return "jah-element-grab installed: {" and ".join(installed)}";')
        parts.append("}")
        source = "\n".join(parts) + "\n"
    elif args.which == "call":
        if args.query:
            source = f'() => window.__EG_FIND("{js_literal(args.query)}")\n'
        else:
            source = (f'() => window.__EG_GRAB("{js_literal(args.selector)}", '
                      f'{"true" if args.all_styles else "false"})\n')
        sys.stdout.write(source)
        return 0
    elif args.which == "grab":
        source = (HERE / "grab.js").read_text(encoding="utf-8")
        source = source.replace("__EG_SELECTOR__", js_literal(args.selector))
        source = source.replace("__EG_ALLSTYLES__", "true" if args.all_styles else "false")
    else:
        source = (HERE / "find.js").read_text(encoding="utf-8")
        source = source.replace("__EG_QUERY__", js_literal(args.query))
    if args.raw:
        sys.stdout.write(source)
        return 0
    # Comment-only lines, blank lines and indentation are documentation for a
    # human reading the file. Sending them to the browser on every call costs
    # the calling session context for nothing. Neither script contains a
    # multi-line template literal, so dropping whole comment lines is safe.
    kept = []
    for line in source.split("\n"):
        stripped = line.strip()
        if not stripped or stripped.startswith("//"):
            continue
        kept.append(stripped)
    sys.stdout.write("\n".join(kept))
    return 0


# --------------------------------------------------------- candidates command

def cmd_candidates(args):
    data = unwrap(load_json_loose(args.file), "jah-element-grab/find")
    cands = data.get("candidates") or []
    parsed = data.get("parsed") or {}
    print(f"query        : {data.get('query', '')}")
    print(f"parsed as    : words={parsed.get('contentTokens')} kind={parsed.get('kinds')} "
          f"position={parsed.get('positionHints')} quoted={parsed.get('quoted')}")
    print(f"scanned      : {data.get('scanned', 0)} visible elements")
    if not cands:
        print("\nNO CANDIDATES. Rephrase with words that appear on screen, or name the kind "
              "of element (button, heading, card, input).")
        return 2
    print(f"\n{'#':<3}{'score':>7}  {'tag':<10}{'box w x h':<14}{'text':<34}selector")
    print("-" * 118)
    for i, c in enumerate(cands, 1):
        box = f"{int(c['rect']['width'])}x{int(c['rect']['height'])}"
        text = (c.get("text") or "").replace("\n", " ")[:32]
        print(f"{i:<3}{c['score']:>7.1f}  {c['tag']:<10}{box:<14}{text:<34}{c['selector']}")
    print("\nwhy each matched:")
    for i, c in enumerate(cands, 1):
        print(f"  {i}. {c['why']}")
    print("\nPick one, then run the grab step with its selector.")
    return 0


# -------------------------------------------------------------- build command

def crop(image, rect, scale, pad, size):
    left = max(0, int(round((rect["x"] - pad) * scale)))
    top = max(0, int(round((rect["y"] - pad) * scale)))
    right = min(size[0], int(round((rect["x"] + rect["width"] + pad) * scale)))
    bottom = min(size[1], int(round((rect["y"] + rect["height"] + pad) * scale)))
    if right <= left:
        right = min(size[0], left + 1)
    if bottom <= top:
        bottom = min(size[1], top + 1)
    return image.crop((left, top, right, bottom))


def render_css(styles, custom_props):
    lines = ["/* computed styles, grouped. Values are what the browser resolved,",
             "   not what the source asked for. */", "", "element {"]
    seen = set()
    for title, props in STYLE_GROUPS:
        present = [(p, styles[p]) for p in props if p in styles]
        if not present:
            continue
        lines.append(f"  /* {title} */")
        for prop, value in present:
            lines.append(f"  {prop}: {value};")
            seen.add(prop)
        lines.append("")
    rest = [(p, v) for p, v in sorted(styles.items()) if p not in seen]
    if rest:
        lines.append("  /* other */")
        for prop, value in rest:
            lines.append(f"  {prop}: {value};")
    lines.append("}")
    if custom_props:
        lines += ["", "/* custom properties in scope on this element: the design tokens",
                  "   an app theme actually swaps. */", ":root-in-scope {"]
        for prop, value in sorted(custom_props.items()):
            lines.append(f"  {prop}: {value};")
        lines.append("}")
    return "\n".join(lines) + "\n"


def cmd_build(args):
    hits = set()
    payload = unwrap(load_json_loose(args.payload), "jah-element-grab/1")
    if not payload.get("ok"):
        raise SystemExit(f"payload reports failure: {payload.get('error', 'unknown')} "
                         f"(selector {payload.get('selector', '?')})")
    payload = redact_tree(payload, hits)

    page, target = payload["page"], payload["target"]
    out = Path(args.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)

    # ---- screenshot crop
    shot_note = ""
    png_rel, ctx_rel = None, None
    if args.screenshot:
        try:
            from PIL import Image
        except ImportError:
            raise SystemExit("Pillow is required for cropping: python3 -m pip install --user Pillow")
        src = Path(args.screenshot).expanduser().resolve()
        if not src.exists():
            raise SystemExit(f"screenshot not found: {src}")
        image = Image.open(src)
        if args.shot_mode == "fullpage":
            rect, basis = target["rectPage"], page.get("documentWidth") or page["viewportWidth"]
        else:
            rect, basis = target["rectViewport"], page["viewportWidth"]
        scale = image.size[0] / float(basis or 1)
        crop(image, rect, scale, 0, image.size).save(out / "element.png")
        crop(image, rect, scale, args.context_padding, image.size).save(out / "element-context.png")
        png_rel, ctx_rel = out / "element.png", out / "element-context.png"
        shot_note = (f"{args.shot_mode} screenshot {image.size[0]}x{image.size[1]}px, "
                     f"scale {scale:.2f}x vs CSS pixels")
        shutil.copyfile(src, out / "page.png")

    # ---- files
    (out / "element.html").write_text(target.get("html", ""), encoding="utf-8")
    (out / "computed.css").write_text(
        render_css(payload.get("styles", {}), payload.get("customProperties", {})), encoding="utf-8")
    (out / "computed.json").write_text(
        json.dumps(payload.get("styles", {}), indent=2), encoding="utf-8")
    (out / "box.json").write_text(json.dumps({
        "rectViewport": target["rectViewport"],
        "rectPage": target["rectPage"],
        "isFixed": target.get("isFixed"),
        "viewport": {"width": page["viewportWidth"], "height": page["viewportHeight"]},
        "document": {"width": page.get("documentWidth"), "height": page.get("documentHeight")},
        "scroll": {"x": page.get("scrollX"), "y": page.get("scrollY")},
        "devicePixelRatio": page.get("devicePixelRatio"),
        "screenshot": shot_note or None,
    }, indent=2), encoding="utf-8")
    (out / "meta.json").write_text(json.dumps({
        "page": page,
        "target": {k: v for k, v in target.items() if k != "html"},
        "matchedRules": payload.get("matchedRules", []),
        "ancestors": payload.get("ancestors", []),
        "nearby": payload.get("nearby", []),
        "react": payload.get("react", {}),
        "notes": payload.get("notes", []),
        "resolvedFrom": args.query or "css selector supplied directly",
        "capturedBy": "jah-element-grab",
        "writtenAt": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }, indent=2), encoding="utf-8")
    (out / "payload.json").write_text(json.dumps(payload, indent=2), encoding="utf-8")

    prompt = build_prompt(payload, out, png_rel, ctx_rel, args, shot_note, sorted(hits))
    (out / "PROMPT.md").write_text(prompt, encoding="utf-8")

    print(f"capture written to {out}")
    for name in ["PROMPT.md", "element.html", "computed.css", "computed.json", "box.json",
                 "meta.json", "element.png", "element-context.png", "page.png", "payload.json"]:
        path = out / name
        if path.exists():
            print(f"  {name:<22}{path.stat().st_size:>9} bytes")
    print(f"\nelement   : <{target['tagName']}> {target.get('uniqueSelector', '')}")
    print(f"box       : {target['rectViewport']['width']}x{target['rectViewport']['height']} css px "
          f"at ({target['rectViewport']['x']}, {target['rectViewport']['y']}) in the viewport")
    if shot_note:
        print(f"screenshot: {shot_note}")
    if hits:
        print(f"REDACTED   : credential-shaped values found and replaced ({', '.join(sorted(hits))}). "
              f"Values were never printed.")
    for note in payload.get("notes", []):
        print(f"note      : {note}")
    return 0


def build_prompt(payload, out, png, ctx, args, shot_note, hits):
    page, target = payload["page"], payload["target"]
    a11y = target.get("accessibility", {})
    react = payload.get("react", {})
    styles = payload.get("styles", {})
    box = target["rectViewport"]

    key_props = []
    for title, props in STYLE_GROUPS:
        rows = [f"  {p}: {styles[p]};" for p in props
                if p in styles and interesting(p, styles[p], styles)]
        if rows:
            key_props.append(f"  /* {title} */")
            key_props += rows

    rules = payload.get("matchedRules", [])
    rules_text = "\n".join(
        f"/* {r['origin']}{' ' + r['condition'] if r.get('condition') else ''} */\n{r['css']}"
        for r in rules[:12]) or "(no authored rule matched: check inline styles or a shadow root)"

    ancestors = payload.get("ancestors", [])
    anc_text = "\n".join(
        f"{i + 1}. <{a['tag']}> {a['selector']}\n   display:{a['display']} position:{a['position']}"
        + (f" flex:{a['flex']}" if a.get("flex") else "")
        + (f" grid-cols:{a['grid']}" if a.get("grid") else "")
        + (f"\n   class: {a['classes'][:160]}" if a.get("classes") else "")
        for i, a in enumerate(ancestors)) or "(none captured)"

    comps = react.get("components") or []
    react_text = " -> ".join(comps) if comps else "no app component in the client tree"
    if react.get("sourceFile"):
        react_text += f"\nsource file: {react['sourceFile']}"
    if react.get("note"):
        react_text += f"\nnote: {react['note']}"

    task = args.task or "REPLACE THIS LINE with what you want changed about this element."
    repo = args.repo or "(the repo that renders this page)"
    html = target.get("html", "")
    html_shown = html[:4000] + ("\n<!-- truncated, full markup in element.html -->" if len(html) > 4000 else "")

    lines = [
        f"# Element capture: {args.label or target['tagName']}",
        "",
        "Paste this whole block into a Claude Code session opened at "
        f"{repo}. Everything needed is inline; the files referenced are on disk if you want more.",
        "",
        "## What I want changed",
        "",
        task,
        "",
        "## The element",
        "",
        f"- Page: `{page['url']}` ({page['title']})",
        f"- Selector: `{target.get('uniqueSelector') or target.get('requestedSelector')}`",
        f"- Requested as: {args.query or '`' + str(target.get('requestedSelector')) + '`  (CSS selector)'}",
        f"- Tag / role / name: `{target['tagName']}` / {a11y.get('role') or 'no explicit role'} / "
        f"{(a11y.get('accessibleName') or '(no accessible name)')[:80]}",
        f"- Classes: `{target.get('classes') or '(none)'}`",
        f"- Box: {box['width']} x {box['height']} CSS px at ({box['x']}, {box['y']}) in a "
        f"{page['viewportWidth']}x{page['viewportHeight']} viewport"
        + (", position is fixed or sticky" if target.get("isFixed") else ""),
        f"- React: {react_text}",
        "",
        "## Screenshots (Read these files, they are the visual truth)",
        "",
        f"- Just the element: `{png}`" if png else "- (no screenshot captured)",
    ]
    if ctx:
        lines.append(f"- With surrounding context: `{ctx}`")
        lines.append(f"- Whole page: `{out / 'page.png'}`")
    if shot_note:
        lines.append(f"- Capture basis: {shot_note}")
    lines += [
        "",
        "## Markup",
        "",
        "```html",
        html_shown,
        "```",
        "",
        "## Computed style (what the browser actually resolved)",
        "",
        "```css",
        "element {",
    ] + key_props + [
        "}",
        "```",
        "",
    ]
    tokens = payload.get("customProperties", {})
    if tokens:
        lines += ["## Design tokens this element actually uses", "", "```css"]
        lines += [f"{k}: {v};" for k, v in sorted(tokens.items())[:24]]
        lines += ["```", ""]
        if len(tokens) > 24:
            lines += [f"({len(tokens) - 24} more under customProperties in `payload.json`.)", ""]
    lines += [
        "## Authored CSS rules that match this element",
        "",
        "```css",
        rules_text,
        "```",
        "",
        "## Layout context (ancestor chain, nearest first)",
        "",
        anc_text,
        "",
    ]
    nearby = payload.get("nearby", [])
    if nearby:
        lines += ["## Siblings on the page", ""] + [f"- {n}" for n in nearby[:8]] + [""]

    lines += [
        "## How to act on this",
        "",
        "1. Find the source that renders it. Search the repo for the accessible name, then for the "
        "distinctive class names above, then for the React component names if any were captured.",
        "2. Confirm you have the right file by matching the markup shape, not just one class name.",
        "3. Make the change at the narrowest level that fixes it: the component, then its variant, "
        "then a design token. Do not edit a global stylesheet to fix one element.",
        "4. If the fix touches a shared component or token, say which other places it changes before "
        "you make it.",
        "5. Verify by re-rendering the page and re-grabbing the same selector, then compare boxes and "
        "computed values against `box.json` and `computed.json` in the capture folder.",
        "",
        "## Capture files",
        "",
        f"- Folder: `{out}`",
        "- `element.html` full markup, `computed.css` grouped computed style, `computed.json` raw map, "
        "`box.json` geometry, `meta.json` ancestors plus matched rules plus React trace, "
        "`payload.json` everything as captured.",
        "",
    ]
    notes = list(payload.get("notes", []))
    if hits:
        notes.append(f"credential-shaped values were redacted before writing ({', '.join(hits)})")
    if target.get("htmlTruncated"):
        notes.append("markup was truncated at the capture budget")
    if notes:
        lines += ["## Capture notes", ""] + [f"- {n}" for n in notes] + [""]
    return "\n".join(lines)


# ------------------------------------------------------------- doctor command

def cmd_doctor(_args):
    ok = True
    print(f"python           : {sys.version.split()[0]} ({sys.executable})")
    try:
        from PIL import Image  # noqa: F401
        import PIL
        print(f"Pillow           : {PIL.__version__} (cropping available)")
    except ImportError:
        ok = False
        print("Pillow           : MISSING. Run: python3 -m pip install --user Pillow")
    for name in ("grab.js", "find.js"):
        path = HERE / name
        print(f"{name:<17}: {'present' if path.exists() else 'MISSING'} ({path})")
        ok = ok and path.exists()
    print("\nBrowser side is provided by the chrome-devtools MCP tools in the calling session:")
    print("  navigate_page, resize_page, evaluate_script, take_screenshot, take_snapshot")
    return 0 if ok else 1


def main():
    parser = argparse.ArgumentParser(prog="element_grab.py", description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)

    p_js = sub.add_parser("js", help="print the JavaScript to hand to evaluate_script")
    p_js.add_argument("which", choices=["install", "call", "grab", "find"],
                      help="install both extractors on the page once, call one of them, "
                           "or emit a self-contained one-shot")
    p_js.add_argument("--selector", default="body", help="CSS selector (grab)")
    p_js.add_argument("--query", default="", help="plain-English description (find)")
    p_js.add_argument("--all-styles", action="store_true",
                      help="dump every computed property instead of the curated set")
    p_js.add_argument("--only", choices=["both", "grab", "find"], default="both",
                      help="install only one extractor (cheaper paste when the other is already up)")
    p_js.add_argument("--raw", action="store_true",
                      help="keep comments and indentation (for reading or editing the script)")
    p_js.set_defaults(func=cmd_js)

    p_c = sub.add_parser("candidates", help="print a ranked shortlist from the find payload")
    p_c.add_argument("--file", required=True)
    p_c.set_defaults(func=cmd_candidates)

    p_b = sub.add_parser("build", help="write the capture folder and PROMPT.md")
    p_b.add_argument("--payload", required=True)
    p_b.add_argument("--screenshot", default=None)
    p_b.add_argument("--shot-mode", choices=["viewport", "fullpage"], default="viewport")
    p_b.add_argument("--out", required=True)
    p_b.add_argument("--task", default="", help="what you want changed, one or two sentences")
    p_b.add_argument("--label", default="", help="short name for this capture")
    p_b.add_argument("--query", default="", help="the plain-English target, if that is how it was resolved")
    p_b.add_argument("--repo", default="", help="path of the repo that renders the page")
    p_b.add_argument("--context-padding", type=int, default=32,
                     help="CSS px of surroundings in element-context.png")
    p_b.set_defaults(func=cmd_build)

    p_d = sub.add_parser("doctor", help="check prerequisites")
    p_d.set_defaults(func=cmd_doctor)

    args = parser.parse_args()
    sys.exit(args.func(args) or 0)


if __name__ == "__main__":
    main()
