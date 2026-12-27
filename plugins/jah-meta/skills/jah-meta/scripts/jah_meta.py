#!/usr/bin/env python3
"""jah-meta: a safe way to use Meta's official ads CLI (the `meta` command).

  jah-meta check                          is everything set up?
  jah-meta campaign list                  full list, as JSON
  jah-meta insights get --date-preset last_7d
  jah-meta --client acme ad list          pick a named ad account (see below)
  jah-meta --account act_123 ad list      pick an ad account by number
  jah-meta campaign create --name "Test" --objective OUTCOME_LEADS     (made PAUSED)

Everything after `jah-meta` is a normal `meta ads` command.
Runs straight away: reading, dry runs, PAUSED drafts, pausing, renaming.
Needs a person's yes each time: turning on, budgets, bids, schedules, swaps, deletes
and anything this tool does not recognize.

Settings come from .env: META_ACCESS_TOKEN is the key, META_AD_ACCOUNT_ID (starts act_)
is the default ad account.
Several ad accounts (your own businesses or clients): ACME_META_AD_ACCOUNT_ID=act_123 makes `--client acme` work.
ACME_META_ACCESS_TOKEN gives that account its own key; without it the shared META_ACCESS_TOKEN is used.
Once any account is named, every command must say which one.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

API = "https://graph.facebook.com/" + os.environ.get("META_API_VERSION", "v25.0")
LIMIT = 500
READS = {"list", "get", "current"}
AD_OBJECTS = {"campaign", "adset", "ad", "creative"}
RESOURCES = AD_OBJECTS | {"adaccount", "page", "dataset", "catalog", "product-item", "product-set",
                          "product-feed", "insights", "guidance", "study"}
SAFE_UPDATE = {"--name", "--status", "--fields"}
FLAGS = {"--adset-budget-sharing", "--no-adset-budget-sharing",
         "--skadnetwork-attribution", "--no-skadnetwork-attribution"}
EDGES = {"campaign": "campaigns", "adset": "adsets", "ad": "ads", "creative": "adcreatives",
         "dataset": "adspixels", "page": "promote_pages"}
MONEY = {"--daily-budget", "--lifetime-budget", "--spend-cap", "--bid-amount"}
LOG = Path.home() / ".jah-meta" / "approvals.jsonl"


class Stop(Exception):
    """A plain-English reason to stop."""


def note(text):
    print("jah-meta: " + text, file=sys.stderr)


# ---------- setup ----------
def load_env():
    """Settings from .env (this folder wins over the home folder); real environment variables win over both."""
    out, blocked = {}, False
    for path in (Path.home() / ".env", Path.cwd() / ".env"):
        try:
            text = path.read_text()
        except PermissionError:
            blocked = True
            continue
        except OSError:
            continue
        for m in re.finditer(r"^[ \t]*(?:export[ \t]+)?([A-Z][A-Z0-9_]*)[ \t]*=[ \t]*(.*?)[ \t]*$", text, re.M):
            out[m.group(1)] = m.group(2).strip("\"'")
    out.update(os.environ)
    return {k: v for k, v in out.items() if v}, blocked


def clients(env):
    """{"ACME": "act_1"} from every <NAME>_META_AD_ACCOUNT_ID setting."""
    tail = "_META_AD_ACCOUNT_ID"
    return {k[:-len(tail)]: v for k, v in sorted(env.items()) if k.endswith(tail) and len(k) > len(tail)}


def find_token(env, blocked=False, client=None):
    """A client's own key if it has one, else the shared key."""
    for name in ([client + "_META_ACCESS_TOKEN"] if client else []) + ["META_ACCESS_TOKEN", "ACCESS_TOKEN"]:
        if env.get(name):
            return env[name]
    if blocked:
        raise Stop("I am not allowed to read the .env file from here. Run this again outside the sandbox.")
    raise Stop("No Meta key found. Save it as META_ACCESS_TOKEN in a .env file (this folder or your home folder).")


def find_cli():
    for c in (shutil.which("meta"), "/opt/homebrew/bin/meta", str(Path.home() / ".local/bin/meta")):
        if c and os.access(c, os.X_OK):
            return c
    raise Stop("Meta's ads CLI is not installed. Run: uv tool install meta-ads   (or: pip install meta-ads)")


def api(token, path, **params):
    req = urllib.request.Request(f"{API}/{path}?{urllib.parse.urlencode(params)}",
                                 headers={"Authorization": "Bearer " + token})
    try:
        with urllib.request.urlopen(req, timeout=30) as r:
            return json.load(r)
    except urllib.error.HTTPError as e:
        try:
            msg = json.load(e)["error"]["message"]
        except Exception:
            msg = f"HTTP {e.code}"
        raise Stop("Meta said: " + msg.replace(token, "<key>"))
    except (OSError, ValueError) as e:
        raise Stop(f"Could not reach Meta ({type(e).__name__}).")


def run_cli(cli, token, account, args):
    env = dict(os.environ, ACCESS_TOKEN=token)
    if account:
        env["AD_ACCOUNT_ID"] = account
    p = subprocess.run([cli, "--no-input", "--no-color", "-o", "json", "ads", *args],
                       env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL)
    return p.returncode, p.stdout.replace(token, "<key>"), p.stderr.replace(token, "<key>")


def list_accounts(cli, token):
    code, out, err = run_cli(cli, token, None, ["adaccount", "list", "--limit", str(LIMIT)])
    if code:
        raise Stop("Could not list ad accounts. " + err.strip())
    return json.loads(out) if out.strip() else []


def pick_account(cli, token, wanted, env):
    wanted = wanted or env.get("META_AD_ACCOUNT_ID") or env.get("AD_ACCOUNT_ID")
    if wanted:
        wanted = wanted if wanted.startswith("act_") else "act_" + wanted
        if not re.fullmatch(r"act_\d+", wanted):
            raise Stop("An ad account looks like act_1234567890.")
        return wanted
    if clients(env):
        raise Stop("Say whose ads: --client " + " or --client ".join(c.lower() for c in clients(env)))
    rows = list_accounts(cli, token)
    if len(rows) == 1:
        return rows[0]["id"]
    if not rows:
        raise Stop("This key sees no ad accounts. Assign one to the system user in Meta Business Settings.")
    raise Stop("This key sees several ad accounts. Pick one with --account:\n" +
               "\n".join(f"  {r['id']}  {r.get('name', '')}" for r in rows))


# ---------- the lock ----------
def options(rest):
    """[(name, value)] for every --option, value taken from '=' or the next word."""
    out = []
    for i, t in enumerate(rest):
        if t.startswith("--"):
            name, eq, val = t.partition("=")
            out.append((name, val if eq else (rest[i + 1] if i + 1 < len(rest) else "")))
    return out


def takes_next_word(word):
    return word.startswith("--") and "=" not in word and word not in FLAGS


def is_dry_run(resource, action, rest):
    if resource != "campaign" or action not in ("create", "update"):
        return False
    for i, t in enumerate(rest):
        if i and takes_next_word(rest[i - 1]):
            continue  # this word is another option's value, not an option
        if t == "--execution-options=validate_only":
            return True
        if t == "--execution-options" and rest[i + 1:i + 2] == ["validate_only"]:
            return True
    return False


def needs_yes(resource, action, rest):
    """True unless the command is on the short list of things that cannot spend or break anything."""
    if action in READS or is_dry_run(resource, action, rest):
        return False
    opts = options(rest)
    if any(n == "--status" and v.upper() != "PAUSED" for n, v in opts):
        return True
    if resource in AD_OBJECTS and action == "create":
        return False
    if resource in AD_OBJECTS and action == "update":
        return not opts or any(n not in SAFE_UPDATE for n, _ in opts)
    return True


def money(amount, currency):
    try:
        n = int(amount)
    except (TypeError, ValueError):
        return str(amount)
    return f"${n / 100:,.2f}" if currency == "USD" else f"{n} (smallest unit of {currency})"


def budget_of(o, currency):
    o = o or {}
    if int(o.get("daily_budget") or 0):
        return money(o["daily_budget"], currency) + " a day"
    if int(o.get("lifetime_budget") or 0):
        return money(o["lifetime_budget"], currency) + " in total"
    return ""


def describe_target(token, resource, rest, cur):
    ids = [t for i, t in enumerate(rest)
           if re.fullmatch(r"\d+", t) and not (i and takes_next_word(rest[i - 1]))]
    if len(ids) != 1:
        raise Stop("Put the ID right after the action, for example: campaign update 123456 --status ACTIVE")
    b = "daily_budget,lifetime_budget"
    fields = {"campaign": "name,effective_status," + b,
              "adset": f"name,effective_status,{b},campaign{{{b}}}",
              "ad": f"name,effective_status,adset{{{b}}},campaign{{{b}}}",
              "creative": "name,status"}[resource]
    o = api(token, ids[0], fields=fields)
    lines = [f"{resource.capitalize()}: {o.get('name', ids[0])}",
             f"Now: {o.get('effective_status') or o.get('status') or 'unknown'}"]
    spends = budget_of(o, cur) or budget_of(o.get("adset"), cur) or budget_of(o.get("campaign"), cur)
    if resource == "campaign" and not spends:
        sets = api(token, ids[0] + "/adsets", fields="status," + b, limit=LIMIT).get("data", [])
        on = [s for s in sets if s.get("status") == "ACTIVE"]
        daily = sum(int(s.get("daily_budget") or 0) for s in on)
        life = sum(int(s.get("lifetime_budget") or 0) for s in on)
        spends = f"{len(on)} ad set(s) switched on, {money(daily, cur)} a day"
        if life:
            spends += f" plus {money(life, cur)} in total"
    if spends:
        lines.append("Budget now: " + spends)
    return lines


def describe(token, account, resource, action, rest):
    """The text a person reads before saying yes. Stops if the current state cannot be read."""
    acc = api(token, account, fields="name,currency")
    cur = acc.get("currency", "USD")
    lines = [f"Ad account: {acc.get('name', account)}"]
    if resource in AD_OBJECTS and action in ("update", "delete"):
        lines += describe_target(token, resource, rest, cur)
    if action == "delete":
        verb = "DELETE this for good"
    elif any(n == "--status" and v.upper() == "ACTIVE" for n, v in options(rest)):
        verb = "TURN ON (this can spend money)"
    else:
        verb = f"{action} {resource}"
    lines.append("Action: " + verb)
    if resource not in AD_OBJECTS:
        lines.append("  " + " ".join(rest)[:200])
    for n, v in options(rest):
        if n != "--fields":
            lines.append(f"  {n[2:].replace('-', ' ')}: {money(v, cur) if n in MONEY else v[:80]}")
    return "\n".join(lines)


POPUP = '''on run argv
activate
display dialog (item 1 of argv) with title "Meta ads: approve this change?" ¬
  buttons {"Cancel", "Approve"} default button "Cancel" cancel button "Cancel" ¬
  with icon caution giving up after 100
end run'''


def ask_person(text):
    """A yes only counts from a person: a pop-up on a Mac, or a typed YES in a real terminal elsewhere."""
    if sys.platform == "darwin":
        p = subprocess.run(["/usr/bin/osascript", "-e", POPUP, text], capture_output=True, text=True)
        if p.returncode == 0:
            return "button returned:Approve" in p.stdout
        if "-128" in p.stderr:  # Cancel was clicked
            return False
        raise Stop("Could not show the approval pop-up, so nothing was changed. "
                   "Run this outside the sandbox, on a Mac where you are signed in to the desktop.")
    try:
        with open("/dev/tty", "r") as keys, open("/dev/tty", "w") as screen:
            print(text + "\n\nType YES to approve: ", end="", file=screen, flush=True)
            return keys.readline().strip() == "YES"
    except OSError:
        raise Stop("This change needs a person's yes. Run it yourself in a terminal window. Nothing was changed.")


def log(**entry):
    try:
        LOG.parent.mkdir(mode=0o700, exist_ok=True)
        with LOG.open("a") as f:
            f.write(json.dumps(dict(time=time.strftime("%Y-%m-%d %H:%M:%S"), **entry)) + "\n")
    except OSError:
        note("could not write the approval log.")


# ---------- commands ----------
def check():
    cli = find_cli()
    ver = subprocess.run([cli, "--version"], capture_output=True, text=True).stdout.strip()
    print(f"OK  Meta ads CLI: {ver}")
    env, blocked = load_env()
    named, bad = clients(env), 0
    for c, account in named.items():
        own = "its own key" if env.get(c + "_META_ACCESS_TOKEN") else "the shared key"
        try:
            found = api(find_token(env, blocked, c), account, fields="name")
            print(f"OK  --client {c.lower()}: {account}  {found.get('name', '')}  (uses {own})")
        except Stop as e:
            bad = 1
            print(f"NO  --client {c.lower()}: {account}  (uses {own}) {e}")
    if named:
        return bad
    token = find_token(env, blocked)
    print("OK  Key: found (not shown)")
    rows = list_accounts(cli, token)
    print(f"{'OK ' if rows else 'NO '} Ad accounts this key can reach: {len(rows)}")
    for r in rows:
        print(f"      {r['id']}  {r.get('name', '')}")
    return 0 if rows else 1


def show_list(token, account, resource, rest, out):
    if out.strip():
        print(out, end="")
        try:
            got = len(json.loads(out))
        except (ValueError, TypeError):
            return
        want = [v for n, v in options(rest) if n == "--limit"]
        if want and want[-1].isdigit() and got >= int(want[-1]):
            note(f"this list stopped at {got}. There may be more: raise --limit.")
        return
    used = {t.partition("=")[0] for t in rest if t.startswith("-")}
    rows, message = [], "Meta's CLI found nothing. Not double-checked."
    if resource in EDGES and used <= {"--limit", "-l", "--fields"}:
        try:
            rows = api(token, f"{account}/{EDGES[resource]}", fields="id,name", limit=LIMIT).get("data", [])
            message = (f"Meta's CLI missed these {len(rows)}. They come from Meta's API directly." if rows
                       else "empty, and double-checked with Meta directly.")
        except Stop as e:
            message = f"Meta's CLI found nothing and the double-check failed, so do not trust this. {e}"
    print(json.dumps(rows, indent=2))
    note(message)


def main(argv):
    picked = {}
    while argv and argv[0].partition("=")[0] in ("--account", "--client"):
        name, eq, value = argv[0].partition("=")
        if not eq:
            value = argv[1] if len(argv) > 1 else ""
        argv = argv[1 if eq else 2:]
        if picked or not value:
            raise Stop("Use one --client NAME or one --account act_NUMBER, not both.")
        picked[name] = value
    if argv[:1] == ["ads"]:
        argv = argv[1:]
    if not argv or argv[0] in ("-h", "--help", "help"):
        print(__doc__)
        return 0
    if argv == ["check"]:
        return check()
    resource, action, rest = argv[0], (argv[1] if len(argv) > 1 else ""), list(argv[2:])
    if resource not in RESOURCES:
        raise Stop(f"'{resource}' is not a Meta ads command. Try: {', '.join(sorted(RESOURCES))}")
    cli = find_cli()
    if not action or action.startswith("-") or {"-h", "--help"} & set(rest):
        tail = [a for a in (resource, action) if a and not a.startswith("-")]
        return subprocess.run([cli, "ads", *tail, "--help"]).returncode
    env, blocked = load_env()
    wanted, client = picked.get("--account"), picked.get("--client", "").upper().replace("-", "_") or None
    if client:
        if client not in clients(env):
            raise Stop("I can't read .env from here. Run this again outside the sandbox." if blocked else
                       f"No ad account named {client.lower()} in .env. Known: {', '.join(c.lower() for c in clients(env)) or 'none'}.")
        wanted = clients(env)[client]
    token = find_token(env, blocked, client)
    account = None if (resource, action) == ("adaccount", "list") else pick_account(cli, token, wanted, env)
    if action == "list" and not any(t.partition("=")[0] == "--limit" or t.startswith("-l") for t in rest):
        rest += ["--limit", str(LIMIT)]
    rest = [t for t in rest if t not in ("--force", "-f")]
    risky = needs_yes(resource, action, rest)
    if risky:
        text = describe(token, account, resource, action, rest)
        yes = ask_person(text)
        log(approved=yes, account=account, command=[resource, action, *rest], shown=text)
        if not yes:
            raise Stop("Not approved. Nothing was changed. Do not retry unless the person asks.")
        if action in ("delete", "disconnect"):
            rest.append("--force")  # the person already said yes in the pop-up
    code, out, err = run_cli(cli, token, account, [resource, action, *rest])
    if risky:
        log(exit_code=code, account=account, command=[resource, action, *rest])
    if code == 0 and action == "list":
        show_list(token, account, resource, rest, out)
        return 0
    print(out, end="")
    if is_dry_run(resource, action, rest):
        note("dry run only. Meta accepted it and nothing was saved." if code == 0
             else "dry run only. Meta refused it: " + err.strip())
    elif err.strip():
        print(err.strip(), file=sys.stderr)
    if resource == "insights" and code == 0 and '"data":[]' in re.sub(r"\s", "", out):
        note("no results means no ads ran in those dates.")
    return code


if __name__ == "__main__":
    try:
        sys.exit(main(sys.argv[1:]))
    except Stop as e:
        note(str(e))
        sys.exit(1)
