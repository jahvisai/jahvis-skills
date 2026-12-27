#!/usr/bin/env python3
"""Claude Code PreToolUse hook: stops Meta ad changes that do not go through jah-meta.

A change must go through jah-meta, which asks a person before anything can spend money.
Reading with `meta` directly, and `--help`, stay allowed.

What it blocks (it reads the text of the Bash command, nothing else):
  1. the words `ads <object> <create|update|delete|connect|disconnect|assign-user>` in that order, whatever runs them:
     `meta`, a full path, a shell variable (`$M ads campaign delete 1`), `bash -c`, `echo ... | sh`, or a list of words
     in Python or JSON (['meta', 'ads', 'campaign', 'delete']). Only a command whose program is jah-meta is let through.
  2. `meta ... ads` (or a program held in a variable, then `ads`) where the object or the action is a shell variable or a
     command in backticks or $( ): the guard cannot tell what it will run, so it stops it.

What it cannot see, so it is a safety net and not a lock:
  - a script file that holds the command (written first, run later), or a command hidden as base64 or other code
  - a word built from pieces ("del" "ete") or read from a file or the network at run time
  - any tool other than Bash, and anything done in Ads Manager or another ad tool
Keep an account spending limit set in Meta, and read each command before you say yes.
"""
import json
import re
import sys

OBJ = r"(?:campaign|adset|ad|creative|dataset|catalog|product-item|product-set|product-feed)"
VERB = r"(?:create|update|delete|connect|disconnect|assign-user)"
READ_VERBS = ("list", "get", "show", "insights")
SEP = r"""[\s"',\[\]()+]+"""                    # spaces, quotes, commas, brackets, plus signs: also a Python or JSON list of words
WRITE = re.compile(rf"""(?<![\w.$/-])ads{SEP}(?:[^;|&\n]*?{SEP})??{OBJ}{SEP}{VERB}(?![\w-])[^;|&\n]*""")
# the object or the action is not plain text: `meta ads $WHAT delete 1`, `meta ads campaign $(cat verb) 1`
HIDDEN = re.compile(r"""(?<![\w.$/-])ads["']?\s+["']?(?:[^\s;|&]*[$`][^\s;|&]*|[\w-]+["']?\s+["']?[^\s;|&]*[$`][^\s;|&]*)""")
# the program itself is held in a variable or made by a command, and it is handed `ads`: `$M ads ...`, `"$(which meta)" ads ...`
HIDDEN_PROGRAM = re.compile(r"""(?:^|[;|&\n(]|\s)["']?(?:\$\{?\w+\}?|\$\([^)]*\)|`[^`]*`)["']?\s+(?:-[^;|&\n]*?\s)?["']?ads["']?\s""")
META = re.compile(r"""(?<![\w.-])meta["']?\s""")
QUOTED = re.compile(r""""[^"]*"|'[^']*'""")
SUBSHELL = re.compile(r"""\$\(|`|<\(""")       # a command inside a command: the shell runs it first, on its own
HELP = re.compile(r"""(?:^|\s)(?:--help|-h)(?=[\s"')]|$)""")
PROGRAM = re.compile(r"""^\s*(?:[A-Za-z_]\w*=(?:"[^"]*"|'[^']*'|\S*)\s+)*(?:python3?\s+)?["']?(?:[^\s"']*/)?(?:jah-meta|jah_meta\.py)["']?(?=\s|$)""")


def _segment(command: str, at: int) -> str:
    """The simple command that holds position `at`: from the last ; | & or new line before it."""
    start = max(command.rfind(c, 0, at) for c in ";|&\n") + 1
    return command[start:]


def _through_jah_meta(command: str, at: int) -> bool:
    """True when position `at` is a plain argument of a jah-meta command.

    Not true inside $( ), backticks or <( ): the shell runs that part first, as its own command, before jah-meta starts.
    """
    seg = _segment(command, at)
    if not PROGRAM.match(seg):
        return False
    before = seg[:len(seg) - (len(command) - at)]
    return not SUBSHELL.search(before)


def _asks_for_help(text: str) -> bool:
    """--help or -h as a real option of this very command.

    One inside quotes is a value (`--description "see --help"`), not a request for help. One after a closing ) or backtick
    belongs to the outer command (`jah-meta list $(... delete 1) --help`), so it says nothing about the command inside."""
    own = re.split(r"[)`]", QUOTED.sub(" ", text), maxsplit=1)[0]
    return bool(HELP.search(own))


def why_blocked(command: str) -> str:
    """'' when the command may run, else a short reason."""
    command = re.sub(r"\\\r?\n", " ", command)
    for m in WRITE.finditer(command):
        if not _asks_for_help(m.group(0)) and not _through_jah_meta(command, m.start()):
            return "a Meta ad change that does not go through jah-meta"
    for m in HIDDEN.finditer(command):
        seg = _segment(command, m.start())
        if not _through_jah_meta(command, m.start()) and (META.search(seg) or HIDDEN_PROGRAM.search(seg)):
            return "a Meta ads command whose object or action is hidden in a variable, so the guard cannot tell if it changes anything"
    for m in HIDDEN_PROGRAM.finditer(command):
        rest = re.split(r"[;|&\n]", command[m.end():], maxsplit=1)[0]
        words = re.findall(r"[\w-]+", rest)
        reads = len(words) >= 2 and re.fullmatch(OBJ, words[0]) and words[1] in READ_VERBS
        if not reads and not _asks_for_help(rest):
            return "a program held in a variable is handed `ads`, so the guard cannot tell what it runs"
    return ""


def blocked(command: str) -> bool:
    return bool(why_blocked(command))


if __name__ == "__main__":
    try:
        command = str((json.load(sys.stdin).get("tool_input") or {}).get("command") or "")
    except (ValueError, AttributeError):
        sys.exit(0)
    why = why_blocked(command)
    if why:
        print(f"BLOCKED ({why}): use jah-meta for Meta ad changes, not `meta` directly. Same command without `meta ads`, "
              "for example: jah-meta campaign update 123 --status PAUSED. It asks the person before anything that "
              "can spend. If you only meant to write this text in a file, use the Write tool.", file=sys.stderr)
        sys.exit(2)
