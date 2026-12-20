#!/usr/bin/env python3
"""Claude Code PreToolUse hook: stops direct `meta ads ... create/update/delete` commands.

They must go through jah-meta, which asks a person before anything can spend money.
Reading with `meta` directly, and `--help`, stay allowed.
"""
import json
import re
import sys

RAW = re.compile(
    r"""(?<![\w.-])meta["']?\s(?:[^;|&\n]*?\s)?["']?ads["']?\s(?:[^;|&\n]*?\s)?["']?"""
    r"""(?:campaign|adset|ad|creative|dataset|catalog|product-item|product-set|product-feed)["']?\s+["']?"""
    r"""(?:create|update|delete|connect|disconnect|assign-user)\b[^;|&\n]*""")
HELP = re.compile(r"""(?:^|\s)(?:--help|-h)(?=[\s"')]|$)""")


def blocked(command):
    command = re.sub(r"\\\r?\n", " ", command)
    return any(not HELP.search(m.group(0)) for m in RAW.finditer(command))


if __name__ == "__main__":
    try:
        command = str((json.load(sys.stdin).get("tool_input") or {}).get("command") or "")
    except (ValueError, AttributeError):
        sys.exit(0)
    if blocked(command):
        print("BLOCKED: use jah-meta for Meta ad changes, not `meta` directly. Same command without `meta ads`, "
              "for example: jah-meta campaign update 123 --status PAUSED. It asks the person before anything that "
              "can spend. If you only meant to write this text in a file, use the Write tool.", file=sys.stderr)
        sys.exit(2)
