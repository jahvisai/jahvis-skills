#!/usr/bin/env python3
"""Save where the weekly report goes and how it looks, in delivery.json. Sends nothing.

  python3 choices.py --folder . --show                       # what is saved now (--client . works the same)
  python3 choices.py --folder . --to file --format pdf --day monday --time 07:00   # your own business: the reader is you
  python3 choices.py --folder . --reader client --to email,slack --format pdf \\
      --email-to owner@example.com --email-from reports@example.com --slack-channel C0123456789

--to takes any mix of: file, email, slack, plan_page, portal. A file is always written, whatever you pick.
Keys never go in delivery.json. It holds the NAME of each key, and the key itself stays in .env.
Draft first is the default: nothing goes out until you run deliver.py --send. To let the schedule send without
you, add --auto-send. Saving new choices without --auto-send turns automatic sending off again.
Exit codes: 0 saved, 2 a choice is missing or wrong (nothing saved).
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import folders  # noqa: E402
import render  # noqa: E402

PLACES = ("file", "email", "slack", "plan_page", "portal")
FORMATS = ("pdf", "html", "csv", "md")
DAYS = ("sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday")
READERS = ("me", "client", "team")
EMAIL = re.compile(r"[^@\s,<>\"]+@[^@\s,<>\"]+\.[^@\s,<>\"]+")
ENV_NAME = re.compile(r"[A-Z][A-Z0-9_]{2,60}")


def problems(d):
    """Everything wrong with a delivery.json, in plain words. An empty list means it can be used."""
    if not isinstance(d, dict):
        return ["delivery.json is not an object"]
    out, places = [], d.get("destinations")
    if d.get("reader") not in READERS:
        out.append("reader must be one of: %s" % ", ".join(READERS))
    if d.get("file_format") not in FORMATS:
        out.append("file_format must be one of: %s" % ", ".join(FORMATS))
    if d.get("day") not in DAYS:
        out.append("day must be a day of the week, for example monday")
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", str(d.get("time"))):
        out.append("time must be HH:MM on a 24 hour clock, for example 07:00")
    if d.get("send_mode") not in ("draft", "auto"):
        out.append("send_mode must be draft or auto")
    if d.get("send_mode") == "auto" and not d.get("auto_send_turned_on"):
        out.append("send_mode is auto but auto_send_turned_on has no date. Turn it on with choices.py --auto-send")
    look = d.get("look") or {}
    if look.get("accent") and not re.fullmatch(r"#[0-9a-fA-F]{6}", str(look["accent"])):
        out.append("look.accent must be a color like #1f4b3f")
    if look.get("detail", "simple") not in ("simple", "full"):
        out.append("look.detail must be simple or full")
    if not isinstance(places, list) or not places:
        return out + ["destinations is empty. Pick at least one of: %s" % ", ".join(PLACES)]
    for p in places:
        kind = p.get("type") if isinstance(p, dict) else None
        if kind not in PLACES:
            out.append("a destination type must be one of: %s" % ", ".join(PLACES))
            continue
        if kind == "email":
            if not p.get("to") or not all(EMAIL.fullmatch(str(x)) for x in p["to"]):
                out.append("email needs at least one good address in --email-to")
            sender = re.sub(r"^.*<(.*)>$", r"\1", str(p.get("from") or ""))
            if not EMAIL.fullmatch(sender):
                out.append("email needs --email-from, an address on a domain you verified with Resend")
        if kind == "slack" and not re.fullmatch(r"[CGD][A-Z0-9]{6,}", str(p.get("channel_id") or "")):
            out.append("slack needs --slack-channel, the channel ID (it starts with C), not the channel name")
        for key in ("key_env", "url_env"):
            if p.get(key) is not None and not ENV_NAME.fullmatch(str(p[key])):
                out.append("%s.%s must be the NAME of a line in .env, in capitals, never the value" % (kind, key))
        if kind == "portal" and not p.get("url_env"):
            out.append("portal needs url_env, the name of the .env line that holds its address")
    return out


def summary(d):
    names = {"file": "a file in reports/", "email": "email with the file attached", "slack": "Slack with the file",
             "plan_page": "the ads plan page", "portal": "another portal"}
    return ["Reader: %s" % d["reader"], "Goes to: %s" % ", ".join(names[p["type"]] for p in d["destinations"]),
            "File: %s, %s" % (d["file_format"].upper(), "one page" if (d.get("look") or {}).get("detail") != "full" else "with every ad"),
            "When: every %s at %s" % (d["day"].capitalize(), d["time"]),
            "Sending: %s" % ("automatic, turned on %s" % d["auto_send_turned_on"] if d["send_mode"] == "auto" else "draft first, you send it")]


def default_reader(folder) -> str:
    """me on your own business (advertiser.json type own), client for a client or an old client.json folder."""
    if not Path(folder).is_dir():
        return "client"
    return "me" if folders.is_own(folder) else "client"


def build(a, today):
    places = []
    for kind in dict.fromkeys(x.strip() for x in a.to.split(",") if x.strip()):
        one = {"type": kind}
        if kind == "email":
            one.update(to=[x.strip() for x in (a.email_to or "").split(",") if x.strip()], key_env="RESEND_API_KEY", **{"from": a.email_from})
        if kind == "slack":
            one.update(channel_id=a.slack_channel, key_env="SLACK_BOT_TOKEN")
        if kind == "portal":
            one.update(url_env=a.portal_url_env, key_env=a.portal_key_env)
        places.append(one)
    return {"reader": a.reader, "destinations": places, "file_format": a.format, "day": a.day.lower(), "time": a.time,
            "send_mode": "auto" if a.auto_send else "draft", "auto_send_turned_on": today.isoformat() if a.auto_send else None,
            "look": {"accent": a.accent, "logo": a.logo, "detail": a.detail}}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", "--client", dest="client", default=".", help="the advertiser's ads folder (default: this folder)")
    p.add_argument("--show", action="store_true", help="print the saved choices and stop")
    p.add_argument("--reader", choices=READERS, default=None,
                   help="who reads it: me, client or team. Default: me on your own business, client otherwise")
    p.add_argument("--to", default="file", help="where it goes: file,email,slack,plan_page,portal (any mix)")
    p.add_argument("--format", choices=FORMATS, default="pdf", help="which file")
    p.add_argument("--day", default="monday", help="day of the week it runs")
    p.add_argument("--time", default="07:00", help="24 hour clock, this computer's time")
    p.add_argument("--auto-send", action="store_true", help="let the schedule send without asking. Only after the person says yes")
    p.add_argument("--email-to", help="addresses, with commas between them")
    p.add_argument("--email-from", help="an address on your own verified domain")
    p.add_argument("--slack-channel", help="channel ID, for example C0123456789")
    p.add_argument("--portal-url-env", default="REPORT_PORTAL_URL", help="name of the .env line with the portal address")
    p.add_argument("--portal-key-env", default="REPORT_PORTAL_KEY", help="name of the .env line with the portal key")
    p.add_argument("--accent", default=render.ACCENT, help="brand color for the page, like #1f4b3f")
    p.add_argument("--logo", help="logo image inside the ads folder, under 400 KB, for example brand/logo.png")
    p.add_argument("--detail", choices=["simple", "full"], default="simple", help="simple is one page. full adds every ad")
    a = p.parse_args(argv)
    client = folders.ads(a.client) if Path(a.client).is_dir() else Path(a.client)
    path = folders.place(client, "delivery.json") if client.is_dir() else client / "delivery.json"
    if a.reader is None:
        a.reader = default_reader(client)
    if a.show:
        if not path.exists():
            print("No choices saved yet. The report is only written as files.")
            return 2
        try:
            d = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            d = None
        bad = problems(d)
        print("\n".join(bad or summary(d)), file=sys.stderr if bad else sys.stdout)
        return 2 if bad else 0
    if not client.is_dir():
        print("No folder at %s" % client, file=sys.stderr)
        return 2
    d = build(a, date.today())
    bad = problems(d)
    if a.logo and not render.logo_tag(d["look"], client):
        bad.append("the logo was not found, or it is over 400 KB, or it is not inside the ads folder")
    if bad:
        print("Nothing was saved. Fix this first:\n- " + "\n- ".join(bad), file=sys.stderr)
        return 2
    render.write_atomic(path, json.dumps(d, indent=2) + "\n")
    print("Saved delivery.json.\n" + "\n".join(summary(d)))
    need = [x[k] for x in d["destinations"] for k in ("url_env", "key_env") if x.get(k)]
    if need:
        print("Put these names in .env with their values: %s" % ", ".join(need))
    return 0


if __name__ == "__main__":
    sys.exit(main())
