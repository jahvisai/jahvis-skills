#!/usr/bin/env python3
"""Send a finished weekly report to the places saved in delivery.json. A dry run unless you say --send.

  python3 deliver.py --client .             # dry run: shows what would go where, sends nothing
  python3 deliver.py --client . --send      # sends the newest report now
  python3 deliver.py --client . --dry-run   # never sends, even when automatic sending is on

It sends in 2 cases only: you pass --send, or delivery.json says automatic sending is on (you turned it on with
choices.py --auto-send). Each place works or fails alone. What was sent is written in reports/YYYY-MM-DD/deliveries.json,
so the same week never goes twice to the same place.
If the connection drops in the middle, nobody can know if it arrived. That place is marked "unknown" and is NOT tried
again until you look and then pass --send --retry-unknown.

Keys are read from .env by name: RESEND_API_KEY, SLACK_BOT_TOKEN, and the portal names you chose. Never printed.
Exit codes: 0 every place is done (or a clean dry run), 1 a place failed or is unknown, 2 no report or no saved choices.
"""
from __future__ import annotations

import argparse
import base64
import hashlib
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import folders  # noqa: E402
import choices  # noqa: E402
import metaapi as m  # noqa: E402
import render  # noqa: E402

MAX_AGE_DAYS = 14          # an older report needs --week, so a stale one is never sent by accident
MAX_EMAIL_BYTES = 40_000_000  # Resend's limit for one email, after the file is encoded
AGENT = "ads-report-skill/1.1"  # Python's own name is refused by some mail and web services
TYPES = {".pdf": "application/pdf", ".html": "text/html", ".csv": "text/csv", ".md": "text/markdown"}


class Failed(Exception):
    """It did not arrive. Safe to try again."""


class Unknown(Exception):
    """The connection dropped after we started sending. It may have arrived."""


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kw):  # a redirect could carry the key to another server
        return None


class Web:
    """POST only, https only, no redirects. Error text never shows a key or a private address."""

    def __init__(self, opener=None, secrets=()):
        self._open = opener or urllib.request.build_opener(NoRedirect).open
        self._secrets = [s for s in secrets if s]

    def scrub(self, text):
        for s in self._secrets:
            text = text.replace(s, "[hidden]")
        return text[:240]

    def post(self, url, data, headers, final=False):
        """final=True means this call is the one that makes the message appear."""
        if urllib.parse.urlparse(url).scheme != "https":
            raise Failed("the address must start with https")
        req = urllib.request.Request(url, data=data, headers={"User-Agent": AGENT, **headers}, method="POST")
        lost = Unknown if final else Failed
        try:
            with self._open(req, timeout=60) as r:
                raw = r.read()
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", "replace")
            try:
                body = str(json.loads(body).get("message") or body)
            except (ValueError, AttributeError):
                pass
            # 5xx after we handed it over: the server may still have taken it
            raise (lost if e.code >= 500 else Failed)("HTTP %d %s" % (e.code, self.scrub(body))) from None
        except (urllib.error.URLError, TimeoutError, OSError) as e:
            reason = getattr(e, "reason", e)
            never_left = isinstance(reason, (ConnectionRefusedError,)) or "getaddrinfo" in repr(reason) or "gaierror" in repr(reason)
            raise (Failed if never_left else lost)("no answer (%s)" % self.scrub(str(reason))) from None
        return raw


def as_json(raw):
    try:
        out = json.loads(raw)
        return out if isinstance(out, dict) else {}
    except ValueError:
        return {}


# ---------- each place

def send_email(web, env, place, one, pack):
    key = need(env, place["key_env"])
    content = base64.b64encode(pack["file"].read_bytes()).decode()
    if len(content) > MAX_EMAIL_BYTES:
        raise Failed("the file is too big for one email")
    body = {"from": place["from"], "to": [one], "subject": pack["subject"], "text": pack["text"],
            "attachments": [{"filename": pack["file_name"], "content": content}]}
    raw = web.post("https://api.resend.com/emails", json.dumps(body).encode(), {
        "Authorization": "Bearer " + key, "Content-Type": "application/json", "Idempotency-Key": pack["once"](one)}, final=True)
    return as_json(raw).get("id")


def send_slack(web, env, place, one, pack):
    auth = {"Authorization": "Bearer " + need(env, place["key_env"])}
    hints = {"not_in_channel": "invite the app to the channel", "channel_not_found": "check the channel ID and invite the app",
             "missing_scope": "add the files:write scope, then install the app again", "invalid_auth": "the bot token is wrong"}

    def ask(method, data, kind, final=False):
        out = as_json(web.post("https://slack.com/api/" + method, data, {**auth, "Content-Type": kind}, final))
        if not out.get("ok"):
            err = str(out.get("error") or "no reason given")
            raise Failed("Slack said %s%s" % (err, ": " + hints[err] if err in hints else ""))
        return out
    raw = pack["file"].read_bytes()
    form = urllib.parse.urlencode({"filename": pack["file_name"], "length": len(raw)}).encode()
    up = ask("files.getUploadURLExternal", form, "application/x-www-form-urlencoded")
    host = urllib.parse.urlparse(up.get("upload_url") or "").hostname or ""
    if not (host == "slack.com" or host.endswith(".slack.com")) or not up.get("file_id"):
        raise Failed("Slack gave an upload address that is not on slack.com")
    web.post(up["upload_url"], raw, {"Content-Type": "application/octet-stream"})
    done = {"files": [{"id": up["file_id"], "title": pack["subject"]}], "channel_id": one, "initial_comment": pack["view"]["headline"]}
    ask("files.completeUploadExternal", json.dumps(done).encode(), "application/json; charset=utf-8", final=True)
    return up["file_id"]


def send_plan_page(web, env, place, one, pack):
    render.write_atomic(folders.reports(pack["client"]) / "latest.json", json.dumps(pack["view"], indent=1))
    return "reports/latest.json"


def send_portal(web, env, place, one, pack):
    head = {"Content-Type": "application/json", "Idempotency-Key": pack["once"](one)}
    if place.get("key_env") and env.get(place["key_env"]):
        head["Authorization"] = "Bearer " + env[place["key_env"]]
    web.post(one, json.dumps({"type": "weekly_ads_report", "report": pack["view"]}).encode(), head, final=True)
    return None


def send_file(web, env, place, one, pack):
    return pack["file_name"]


SENDERS = {"file": send_file, "email": send_email, "slack": send_slack, "plan_page": send_plan_page, "portal": send_portal}
LOCAL = ("file", "plan_page")  # writes on this computer: running them again is harmless


def need(env, name):
    if not env.get(name):
        raise Failed("%s is not set in .env" % name)
    return env[name]


def stops(d, env):
    """One entry per real place: (destination, address, name safe to print)."""
    out = []
    for p in d["destinations"]:
        kind = p["type"]
        if kind == "email":
            out += [(p, a.strip().lower(), "email %d of %d" % (i, len(p["to"]))) for i, a in enumerate(p["to"], 1)]
        elif kind == "slack":
            out.append((p, p["channel_id"], "slack channel %s" % p["channel_id"]))
        elif kind == "portal":
            out.append((p, env.get(p["url_env"]) or "", "portal (%s)" % p["url_env"]))
        else:
            out.append((p, kind, "file" if kind == "file" else "plan page"))
    return out


def place_key(kind, address):
    """A short mark for one place, so the record holds no address and no private link."""
    return "%s:%s" % (kind, hashlib.sha256(address.encode()).hexdigest()[:16])


def read_draft(folder):
    """Subject and words from email-draft.txt, with any edits the person made."""
    lines = (folder / "email-draft.txt").read_text(encoding="utf-8").splitlines()
    for i, line in enumerate(lines):
        if line.lower().startswith("subject:"):
            subject, text = line[8:].strip(), "\n".join(lines[i + 1:]).strip()
            if subject and text:
                return subject, text + "\n"
    raise Failed("email-draft.txt has no subject line or no words. Run report.py --redraw")


def run(client, d, env, web, send, week=None, retry_unknown=False, today=None, out=print):
    folder = render.newest(client, week)
    if not folder:
        out("No report found. Run report.py first.")
        return 2
    n = m.load_json(folder / "numbers.json")
    if "next_steps" not in n:
        out("An older version made that report. Run report.py again first.")
        return 2
    age = ((today or date.today()) - date.fromisoformat(n["week"]["end"])).days
    if age > MAX_AGE_DAYS and not week:
        out("The newest report ended %d days ago. Make this week's report first, or name the old one with --week." % age)
        return 2
    path, note = render.make_file(folder, d["file_format"])
    if note:
        out(note)
    if not path.exists():
        out("%s is missing. Run report.py --redraw." % path.name)
        return 2
    try:
        subject, text = read_draft(folder)
    except (Failed, OSError) as e:
        out("The email draft cannot be read: %s" % e)
        return 2
    pack = {"client": client, "file": path, "file_name": "ads-report-%s%s" % (folder.name, path.suffix), "subject": subject, "text": text,
            "view": render.public_view(n),
            "once": lambda one: hashlib.sha256(("%s|%s|%s" % (client.resolve(), folder.name, one)).encode()).hexdigest()}
    book = folder / "deliveries.json"
    log, bad = m.load_json(book, {}) or {}, 0
    for place, one, name in stops(d, env):
        kind = place["type"]
        key = place_key(kind, one)
        was = (log.get(key) or {}).get("status")
        if was == "sent" and kind not in LOCAL:
            out("- %s: already sent for this week, not sent again" % name)
            continue
        if was == "unknown" and not (send and retry_unknown):
            out("- %s: UNKNOWN from last time. Look if it arrived. If not, run --send --retry-unknown" % name)
            bad += 1
            continue
        wanted = [place.get(k) for k in (("url_env", "key_env") if kind != "portal" else ("url_env",)) if place.get(k)]
        missing = [w for w in wanted if not env.get(w)]
        if missing:
            out("- %s: FAILED, %s is not set in .env" % (name, missing[0]))
            bad += 1
            continue
        if kind == "file":
            out("- file: %s" % path)
            continue
        if not send:
            out("- %s: would send %s" % (name, "the numbers" if kind in ("plan_page", "portal") else pack["file_name"]))
            continue

        def mark(status, **more):
            log[key] = {"place": name, "status": status, "at": datetime.now(timezone.utc).isoformat(timespec="seconds"), **more}
            render.write_atomic(book, json.dumps(log, indent=1))
        mark("unknown", note="started, no answer yet")  # written first: a crash now can never cause a second send
        try:
            ref = SENDERS[kind](web, env, place, one, pack)
            mark("sent", ref=ref)
            out("- %s: %s" % (name, "written to reports/latest.json" if kind == "plan_page" else "sent"))
        except Failed as e:
            mark("failed", note=str(e))
            out("- %s: FAILED, %s" % (name, e))
            bad += 1
        except Unknown as e:
            mark("unknown", note=str(e))
            out("- %s: UNKNOWN, %s. Look if it arrived before you try again" % (name, e))
            bad += 1
    return 1 if bad else 0


def locked(client):
    """One delivery at a time. A lock older than 1 hour is left over from a crash and is taken over."""
    lock = folders.reports(client) / ".deliver.lock"
    if lock.exists() and time.time() - lock.stat().st_mtime > 3600:
        lock.unlink(missing_ok=True)
    try:
        os.close(os.open(lock, os.O_CREAT | os.O_EXCL))
        return lock
    except FileExistsError:
        return None


def main(argv=None, opener=None, today=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", "--client", dest="client", default=".", help="the advertiser's ads folder (default: this folder)")
    p.add_argument("--week", help="Monday of the report to send, YYYY-MM-DD (default: the newest)")
    p.add_argument("--send", action="store_true", help="really send. Without it this is a dry run, unless automatic sending is on")
    p.add_argument("--dry-run", action="store_true", help="never send, even when automatic sending is on")
    p.add_argument("--retry-unknown", action="store_true", help="with --send: try a place again after you checked it did not arrive")
    a = p.parse_args(argv)
    client = folders.ads(a.client)
    d = m.load_json(folders.place(client, "delivery.json"))
    if d is None:
        print("No delivery.json. Choose where the report goes first: choices.py --help", file=sys.stderr)
        return 2
    wrong = choices.problems(d)
    if wrong:
        print("delivery.json needs a fix:\n- " + "\n- ".join(wrong), file=sys.stderr)
        return 2
    if not folders.reports(client).is_dir():
        print("No report found. Run report.py first.", file=sys.stderr)
        return 2
    env = m.read_env(folders.env_folder(a.client))
    names = {x.get(k) for x in d["destinations"] for k in ("key_env", "url_env") if x.get(k)}
    env.update({k: os.environ[k] for k in names if not env.get(k) and os.environ.get(k)})
    auto = d["send_mode"] == "auto"
    send = (a.send or auto) and not a.dry_run
    if send and not a.send:
        folder = render.newest(client, a.week)
        me = (m.load_json(folder / "numbers.json") if folder else {}).get("meta") or {}
        if folder and (me.get("tracking_warning") or me.get("results") is None):
            print("HELD: the count looks broken this week, so nothing was sent by itself. Check the tracking, read the report, then use --send.", file=sys.stderr)
            return 1
    print("Sending the report." if send else "Dry run. Nothing is sent. Add --send to send it.")
    lock = locked(client)
    if not lock:
        print("Another delivery is running for this ads folder. Try again in a minute.", file=sys.stderr)
        return 1
    try:
        return run(client, d, env, Web(opener, [env.get(x) for x in names]), send, a.week, a.retry_unknown, today)
    finally:
        lock.unlink(missing_ok=True)


if __name__ == "__main__":
    sys.exit(main())
