#!/usr/bin/env python3
"""Put the weekly report on a schedule. Shows the plan first; changes nothing unless you ask.

  python3 schedule.py --client .                  # print what would be installed (changes nothing)
  python3 schedule.py --client . --install        # add the weekly job
  python3 schedule.py --client . --remove         # take it off again
  python3 schedule.py --client . --day friday --time 06:30

The day and time come from delivery.json when you saved them there, else Monday 07:00 on this computer's clock.
The job runs weekly.py: it makes the report, then deliver.py follows your saved choice (draft first, or send).
Mac: launchd, a file in ~/Library/LaunchAgents. If the Mac is asleep at the set time, it runs when the Mac wakes.
Windows: Task Scheduler, through schtasks, plus a small run-weekly-report.cmd in the ads folder.
Linux: one line in your crontab. Cron skips the run if the computer is off or asleep.
Exit codes: 0 ok, 1 the system command failed, 2 bad arguments.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import plistlib
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import folders  # noqa: E402

HERE = Path(__file__).resolve().parent
MARK = "# jah-ads-report:"
DAYS = ("sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday")  # launchd and cron both count from 0
CMD_FILE = "run-weekly-report.cmd"


def label_for(client: Path) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", client.name.lower()).strip("-") or "ads"
    return "com.jahvis.ads-report.%s-%s" % (slug, hashlib.sha1(str(client).encode()).hexdigest()[:6])


def command(client: Path, python: str) -> list:
    return [python, str(HERE / "weekly.py"), "--client", str(client)]


def parse_time(text: str):
    mt = re.fullmatch(r"(\d{1,2}):(\d{2})", text.strip())
    if not mt or int(mt.group(1)) > 23 or int(mt.group(2)) > 59:
        raise ValueError("--time must be HH:MM on a 24 hour clock, for example 07:00")
    return int(mt.group(1)), int(mt.group(2))


def launchd_plist(client: Path, python: str, hour: int, minute: int, day: int = 1) -> bytes:
    log = client / "logs" / "ads-report.log"
    return plistlib.dumps({
        "Label": label_for(client), "ProgramArguments": command(client, python),
        "WorkingDirectory": str(client),
        "StartCalendarInterval": {"Weekday": day, "Hour": hour, "Minute": minute},  # 1 = Monday
        "StandardOutPath": str(log), "StandardErrorPath": str(log)})


def cron_line(client: Path, python: str, hour: int, minute: int, day: int = 1) -> str:
    cmd = " ".join("'%s'" % c for c in command(client, python))
    log = "'%s'" % (client / "logs" / "ads-report.log")
    # cron reads a bare % as a new line, so it is escaped
    return "%d %d * * %d %s >> %s 2>&1 %s%s" % (minute, hour, day, cmd.replace("%", "\\%"), log.replace("%", "\\%"), MARK, label_for(client))


def windows_cmd(client: Path, python: str) -> str:
    """Task Scheduler limits how long a command may be, so the long one lives in this small file."""
    line = " ".join('"%s"' % c.replace("%", "%%") for c in command(client, python))
    log = str(client / "logs" / "ads-report.log").replace("%", "%%")
    return "@echo off\r\nchcp 65001 >nul\r\nset PYTHONUTF8=1\r\n%s >> \"%s\" 2>&1\r\n" % (line, log)


def windows_task(client: Path, hour: int, minute: int, day: int) -> list:
    return ["schtasks", "/Create", "/F", "/SC", "WEEKLY", "/D", DAYS[day][:3].upper(), "/ST", "%02d:%02d" % (hour, minute),
            "/TN", label_for(client), "/TR", '"%s"' % (client / CMD_FILE)]


def cron_add(existing: str, line: str, label: str) -> str:
    kept = [l for l in existing.splitlines() if (MARK + label) not in l]
    return "\n".join(kept + [line]) + "\n"


def cron_remove(existing: str, label: str) -> str:
    kept = [l for l in existing.splitlines() if (MARK + label) not in l]
    return "\n".join(kept) + ("\n" if kept else "")


def run(cmd, **kw):
    return subprocess.run(cmd, capture_output=True, text=True, **kw)


def mac_paths(client: Path):
    return Path.home() / "Library" / "LaunchAgents" / (label_for(client) + ".plist")


def do_install(system, client, python, hour, minute, runner=run, plist_dir=None, day=1):
    (client / "logs").mkdir(exist_ok=True)
    label = label_for(client)
    if system == "Darwin":
        path = (plist_dir / (label + ".plist")) if plist_dir else mac_paths(client)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(launchd_plist(client, python, hour, minute, day))
        runner(["launchctl", "bootout", "gui/%d/%s" % (os.getuid(), label)])  # replace an older copy, ignore "not loaded"
        r = runner(["launchctl", "bootstrap", "gui/%d" % os.getuid(), str(path)])
        if r.returncode != 0:
            print("launchctl said: %s" % r.stderr.strip(), file=sys.stderr)
            return 1
        print("Installed %s. It runs every %s at %02d:%02d." % (label, DAYS[day].capitalize(), hour, minute))
        return 0
    if system == "Windows":
        (client / CMD_FILE).write_bytes(windows_cmd(client, python).encode("utf-8"))
        r = runner(windows_task(client, hour, minute, day))
        if r.returncode != 0:
            print("schtasks said: %s" % (r.stderr or r.stdout).strip(), file=sys.stderr)
            return 1
        print("Installed %s in Task Scheduler. It runs every %s at %02d:%02d." % (label, DAYS[day].capitalize(), hour, minute))
        return 0
    cur = runner(["crontab", "-l"])
    existing = cur.stdout if cur.returncode == 0 else ""
    r = runner(["crontab", "-"], input=cron_add(existing, cron_line(client, python, hour, minute, day), label))
    if r.returncode != 0:
        print("crontab said: %s" % r.stderr.strip(), file=sys.stderr)
        return 1
    print("Installed in crontab (%s). It runs every %s at %02d:%02d." % (label, DAYS[day].capitalize(), hour, minute))
    return 0


def do_remove(system, client, runner=run, plist_dir=None):
    label = label_for(client)
    if system == "Darwin":
        path = (plist_dir / (label + ".plist")) if plist_dir else mac_paths(client)
        runner(["launchctl", "bootout", "gui/%d/%s" % (os.getuid(), label)])
        existed = path.exists()
        if existed:
            path.unlink()
        print("Removed %s." % label if existed else "Nothing to remove for %s." % label)
        return 0
    if system == "Windows":
        r = runner(["schtasks", "/Delete", "/F", "/TN", label])
        (client / CMD_FILE).unlink(missing_ok=True)
        print("Removed %s." % label if r.returncode == 0 else "Nothing to remove for %s." % label)
        return 0
    cur = runner(["crontab", "-l"])
    if cur.returncode != 0 or (MARK + label) not in cur.stdout:
        print("Nothing to remove for %s." % label)
        return 0
    r = runner(["crontab", "-"], input=cron_remove(cur.stdout, label))
    print("Removed %s from crontab." % label if r.returncode == 0 else "crontab said: " + r.stderr.strip())
    return 0 if r.returncode == 0 else 1


def saved(client: Path) -> dict:
    """Day and time from delivery.json, when the person chose them."""
    try:
        d = json.loads(folders.place(client, "delivery.json").read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--folder", "--client", dest="client", default=".", help="the advertiser's ads folder (default: this folder)")
    p.add_argument("--time", help="24 hour HH:MM (default: delivery.json, else 07:00)")
    p.add_argument("--day", choices=DAYS, help="day of the week (default: delivery.json, else monday)")
    p.add_argument("--install", action="store_true", help="add the job")
    p.add_argument("--remove", action="store_true", help="remove the job")
    p.add_argument("--system", choices=["Darwin", "Linux", "Windows"], help="override the detected system (for previews)")
    a = p.parse_args(argv)
    if a.install and a.remove:
        p.error("choose --install or --remove, not both")
    client = Path(a.client).resolve()
    picks = saved(client)
    try:
        hour, minute = parse_time(str(a.time or picks.get("time") or "07:00"))
        name = a.day or str(picks.get("day") or "monday").lower()
        if name not in DAYS:
            raise ValueError("day in delivery.json must be a day of the week, for example monday")
    except ValueError as e:
        print(e, file=sys.stderr)
        return 2
    day = DAYS.index(name)
    system = a.system or (platform.system() if platform.system() in ("Darwin", "Windows") else "Linux")
    if a.remove:
        return do_remove(system, client)
    print("Job: %s" % label_for(client))
    print("Runs: every %s at %02d:%02d (this computer's clock)" % (name.capitalize(), hour, minute))
    print("Sending: %s" % ("automatic, as you chose" if picks.get("send_mode") == "auto" else "off. It makes the report and shows what it would send"))
    print("Command: %s" % " ".join(command(client, sys.executable)))
    print("Log: %s" % (client / "logs" / "ads-report.log"))
    print("Where: %s" % ({"Darwin": str(mac_paths(client)), "Windows": "Task Scheduler"}.get(system, "your crontab")))
    if system == "Darwin":
        print("If the Mac is asleep at that time, it runs when the Mac wakes.")
    elif system == "Windows":
        print("If the PC is off at that time, Windows skips it. To catch up, open Task Scheduler, open the task, then Settings, "
              "and tick: Run task as soon as possible after a scheduled start is missed.")
    else:
        print("Cron skips the run if the computer is off or asleep at that time.")
    if not a.install:
        print("Nothing was changed. Add --install to turn it on, --remove to turn it off.")
        return 0
    return do_install(system, client, sys.executable, hour, minute, day=day)


if __name__ == "__main__":
    sys.exit(main())
