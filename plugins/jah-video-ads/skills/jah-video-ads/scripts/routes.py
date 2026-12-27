#!/usr/bin/env python3
"""jah-video-ads: the paid and free routes. Settings, price gate, spend cap, stills, clips, voice.

Rules built in:
  * every paid call prints its price and needs --yes
  * every paid call counts against a spend cap in spend.json
  * a key is read from .env (or the environment) by NAME, sent in a header, and never printed
  * a failed route prints the next route and its price; it never switches on its own
  * a still may be remade only up to the redo limit
Standard library only (ffmpeg for the likeness sheet).
"""
from __future__ import annotations

import base64
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
SETTINGS = HERE.parent / "settings.json"
LIKENESS_ITEMS = ["shape", "color", "marks", "parts", "text", "scale"]  # what the person compares
sys.path.insert(0, str(HERE))
import policy  # noqa: E402

REFUSED_WORDS = policy.CHILD_WORDS   # kept for old imports; the choice is the advertiser's (policy.child_problem)


class Stop(Exception):
    pass


def now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def settings(path: Path | None = None) -> dict:
    return json.loads((path or SETTINGS).read_text())


def today():
    import datetime
    return datetime.date.fromisoformat(os.environ["VIDEO_ADS_TODAY"]) if os.environ.get("VIDEO_ADS_TODAY") else datetime.date.today()


def check_shutdown(name: str, r: dict) -> None:
    """A model with a shutdown date is refused on or after that date and warned about within 60 days."""
    import datetime
    sd = r.get("shutdown")
    if not sd:
        return
    d = datetime.date.fromisoformat(sd)
    left = (d - today()).days
    if left <= 0:
        raise Stop(f"route {name} ({r.get('model', r['kind'])}) shut down on {sd}. Pick another route. Nothing was sent")
    if left <= 60:
        print(f"WARNING: route {name} ({r.get('model', r['kind'])}) shuts down on {sd}, in {left} days. Move to another route now.", file=sys.stderr)


def route(name: str, st: dict | None = None) -> dict:
    st = st or settings()
    if name not in st["routes"]:
        raise Stop(f"unknown route '{name}'. Routes: {', '.join(st['routes'])}")
    check_shutdown(name, st["routes"][name])
    return st["routes"][name]


def speech_quantity(r: dict, text: str) -> float:
    """How much of the route's unit a line of speech uses: thousands of characters, or seconds for a per-minute price."""
    if str(r.get("unit", "")).startswith("1000 char"):
        return max(len(text), 1) / 1000.0
    return max(len(text.split()) / 2.6, 1.0)


# ---------- keys and network ----------

def read_key(env_name: str, env_file: Path) -> str:
    key = None
    if env_file.exists():
        for ln in env_file.read_text().splitlines():
            if ln.strip().startswith(env_name + "="):
                key = ln.split("=", 1)[1].strip().strip('"').strip("'")
    key = key or os.environ.get(env_name)
    if not key:
        raise Stop(f"no {env_name} in .env (add it by name; it is never printed)")
    return key


def base_url(default: str, env_var: str) -> str:
    """Tests point a base at a local fake server. A key may only be sent over https or to this computer."""
    u = os.environ.get(env_var, default).rstrip("/")
    host = urllib.parse.urlparse(u).hostname or ""
    if not (u.startswith("https://") or host in ("127.0.0.1", "localhost")):
        raise Stop(f"{env_var} must be https (or localhost): a key is never sent over plain http")
    return u


def http(method: str, url: str, headers: dict, body: bytes | None = None, timeout: int = 300) -> bytes:
    req = urllib.request.Request(url, data=body, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        msg = e.read()[:300].decode("utf-8", "replace")
        raise Stop(f"the provider answered {e.code}: {msg}")
    except urllib.error.URLError as e:
        raise Stop(f"could not reach the provider: {e.reason}")


@dataclass(frozen=True)
class Outgoing:
    """A file that passed the gate: its real name and the bytes read from the one file that was checked."""
    name: str
    data: bytes


def data_uri(item: Outgoing) -> str:
    mt = mimetypes.guess_type(item.name)[0] or "application/octet-stream"
    return f"data:{mt};base64," + base64.b64encode(item.data).decode()


def fal_upload(item: Outgoing, key: str) -> str:
    """Put a file in fal's own storage and return its web address. Some models (HeyGen) answer 500 to a file packed
    inside the request, so their route sets upload_files: true. The file is only readable through the address."""
    mt = mimetypes.guess_type(item.name)[0] or "application/octet-stream"
    base = base_url("https://rest.alpha.fal.ai", "VIDEO_ADS_FAL_STORAGE_BASE")
    init = json.loads(http("POST", f"{base}/storage/upload/initiate?storage_type=fal-cdn-v3",
                           {"Authorization": f"Key {key}", "Content-Type": "application/json"},
                           json.dumps({"content_type": mt, "file_name": item.name}).encode()))
    if not init.get("upload_url") or not init.get("file_url"):
        raise Stop("fal storage did not return an upload address")
    http("PUT", init["upload_url"], {"Content-Type": mt}, item.data)
    return init["file_url"]


def file_ref(item: Outgoing, r: dict, key: str) -> str:
    return fal_upload(item, key) if r.get("upload_files") else data_uri(item)


# ---------- price gate and ledger ----------

def ledger_path(client: Path) -> Path:
    return client / "spend.json"


def ledger(client: Path) -> dict:
    p = ledger_path(client)
    return json.loads(p.read_text()) if p.exists() else {"cap": None, "spent": []}


def total_spent(led: dict) -> float:
    return round(sum(x["amount"] for x in led["spent"]), 4)


def set_cap(client: Path, cap: float) -> None:
    led = ledger(client)
    led["cap"] = cap
    ledger_path(client).write_text(json.dumps(led, indent=2) + "\n")


def record(client: Path, route_name: str, amount: float, what: str) -> None:
    led = ledger(client)
    led["spent"].append({"at": now(), "route": route_name, "amount": round(amount, 4), "what": what})
    ledger_path(client).write_text(json.dumps(led, indent=2) + "\n")


def price_for(r: dict, quantity: float, override: float | None) -> tuple[float, str]:
    unit_price = override if override is not None else r.get("price")
    if unit_price is None:
        raise Stop("this route has no confirmed price. Read the price on the provider's page and pass --price")
    unit = r.get("unit", "image")
    if unit == "minute":
        quantity = quantity / 60.0
    long_over = r.get("long_over_seconds")
    if override is None and long_over and quantity > long_over:
        unit_price = round(unit_price * r["long_multiple"], 4)
    return round(unit_price * quantity, 4), f"${unit_price:g} per {unit}"


def gate(client: Path, route_name: str, r: dict, quantity: float, price: float | None, yes: bool, cap: float | None, label: str) -> float:
    """Show the price, check the cap, require --yes. Returns the dollar amount."""
    amount, rate = price_for(r, quantity, price)
    led = ledger(client)
    use_cap = cap if cap is not None else led.get("cap")
    if use_cap is None:
        use_cap = settings()["spend_cap_default"]
    spent = total_spent(led)
    print(f"Route: {route_name} ({r.get('model', r['kind'])})\nFor: {label}\nPrice: {rate}, {quantity:g} {r.get('unit')}{'s' if quantity != 1 and not str(r.get('unit')).endswith('s') else ''} = ${amount:.2f}"
          + (f" ({r['price_note']})" if r.get("price_note") else ""))
    print(f"Spent so far: ${spent:.2f}. Cap: ${use_cap:.2f}. After this: ${spent + amount:.2f}")
    if spent + amount > use_cap + 1e-9:
        raise Stop(f"this would pass the spend cap of ${use_cap:.2f}. Nothing was bought. Raise the cap on purpose with --cap, or pick a cheaper route")
    if not yes:
        print("Nothing bought. Say yes by running the same command again with --yes.")
        raise SystemExit(0)
    return amount


def fallback_hint(role: str, failed: str, st: dict) -> str:
    nxt = st["fallbacks"].get(role) or []
    if failed in nxt:                       # offer only the routes after the one that failed
        nxt = nxt[nxt.index(failed) + 1:]
    parts = []
    for n in nxt:
        r = st["routes"][n]
        parts.append(f"{n} ({r.get('model', r['kind'])}, {('$' + format(r['price'], 'g') + ' per ' + r['unit']) if r.get('price') is not None else 'price on its own page'})")
    return f"{failed} failed. Nothing was recorded as spent. Next route: " + ("; ".join(parts) if parts else "none") + ". Say yes again to use it."


# ---------- fal queue ----------

def fal_run(model: str, payload: dict, key: str) -> dict:
    base = base_url("https://queue.fal.run", "VIDEO_ADS_FAL_BASE")
    head = {"Authorization": f"Key {key}", "Content-Type": "application/json"}
    job = json.loads(http("POST", f"{base}/{model}", head, json.dumps(payload).encode()))
    status_url, result_url = job.get("status_url"), job.get("response_url")
    if not status_url or not result_url:
        raise Stop("the provider did not return a job address")
    for _ in range(int(os.environ.get("VIDEO_ADS_POLLS", "240"))):
        st = json.loads(http("GET", status_url, head))
        if st.get("status") == "COMPLETED":
            return json.loads(http("GET", result_url, head))
        if st.get("status") in ("FAILED", "ERROR"):
            raise Stop("the provider reported the job failed")
        time.sleep(float(os.environ.get("VIDEO_ADS_POLL_SECONDS", "4")))
    raise Stop("the job timed out")


def download(url: str, out: Path) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(http("GET", url, {}))
    if out.stat().st_size == 0:
        raise Stop("the downloaded file is empty")


# ---------- stills registry ----------

def stills_path(client: Path) -> Path:
    return client / "stills" / "stills.json"


def load_stills(client: Path) -> dict:
    p = stills_path(client)
    return json.loads(p.read_text()) if p.exists() else {"items": []}


def save_stills(client: Path, d: dict) -> None:
    p = stills_path(client)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2) + "\n")


def find_still(d: dict, sid: str) -> dict | None:
    return next((i for i in d["items"] if i["id"] == sid), None)


def check_prompt(prompt: str, client: Path | None = None) -> None:
    """Children are this advertiser's choice (rules.md), off by default."""
    p = policy.child_problem(prompt, client or Path("."))
    if p:
        raise Stop("the prompt " + p)


def check_refs(client: Path, refs: list[str]) -> None:
    """A competitor's picture or video is never a reference: anything under the research folder is refused."""
    p = policy.competitor_ref_problem(client, refs, client)
    if p:
        raise Stop(p)


def outgoing(client: Path, rel) -> Outgoing:
    """The one gate every file passes right before it leaves this machine for a model. A competitor's file never does.
    Check and read are one step on one open file: open it, find where it really is (links followed), confirm the open file is
    that same file, refuse it if it is in the research folder, then read the bytes from the open file. Nothing opens it again."""
    p = policy.competitor_ref_problem(client, [str(rel)], client)
    if p:
        raise Stop(p)
    path = client / rel
    try:
        fd = os.open(path, os.O_RDONLY)
    except OSError as e:
        raise Stop(f"{rel} could not be opened ({e.strerror})")
    try:
        real = os.path.realpath(path)
        opened, there = os.fstat(fd), os.stat(real)
        if (opened.st_dev, opened.st_ino) != (there.st_dev, there.st_ino):
            raise Stop(f"{rel} changed while it was being opened. Check it, then run again")
        p = policy.competitor_ref_problem(client, [real], client)
        if p:
            raise Stop(p)
        with os.fdopen(os.dup(fd), "rb") as f:
            data = f.read()
    finally:
        os.close(fd)
    return Outgoing(Path(real).name, data)


def check_outgoing(client: Path, rels: list) -> None:
    for rel in rels:
        outgoing(client, rel)


def person_tries(it: dict | None, person_ref: bool, limit: int) -> int:
    """A picture of a real person gets fewer tries: after two misses, better reference photos beat more rolls."""
    return min(limit, policy.PERSON_TRIES) if person_ref or (it or {}).get("person_ref") else limit


def register_still(client: Path, sid: str, file: str, refs: list[str], prompt: str, route_name: str, person_ref: bool = False,
                   permission: str = "", person: str = "") -> dict:
    """Add a made still (from any route) to the registry. Each call for the same id is one attempt, up to the redo limit.
    A real person in the picture: listed in advertiser.json people (or a written permission file, the old way), two tries,
    and only that person approves the likeness."""
    check_prompt(prompt, client)
    check_refs(client, [*refs, file])
    if not refs:
        raise Stop("a still needs at least one reference photo (--ref). AI shows the product only from a reference")
    for rf in refs:
        if not (client / rf).exists():
            raise Stop(f"reference {rf} not found")
    if not (client / file).exists():
        raise Stop(f"{file} not found. Save the picture there first")
    if person_ref:
        p = policy.person_problem(client, person, permission, client, "a real person's photo as a reference", "written permission file (--permission)")
        if p:
            raise Stop(p)
    d = load_stills(client)
    it = find_still(d, sid)
    limit = person_tries(it, person_ref, settings()["redo_limit"]["still"])
    if it is None:
        it = {"id": sid, "attempt": 0, "history": []}
        d["items"].append(it)
    if it["attempt"] >= limit:
        raise Stop(f"still '{sid}' already used its {limit} attempts. Change the references or the idea instead of rolling again")
    it["attempt"] += 1
    it.update({"file": file, "refs": refs, "prompt": prompt, "route": route_name, "status": "pending", "person_ref": person_ref,
               "person": person, "permission": permission, "likeness": {"sheet": "", "checked": {}}, "approved_by": "", "approved_at": ""})
    it["history"].append({"attempt": it["attempt"], "file": file, "route": route_name, "at": now()})
    save_stills(client, d)
    return it


def likeness_sheet(client: Path, sid: str) -> Path:
    """Put the references next to the new still, same height, so a person can compare them."""
    d = load_stills(client)
    it = find_still(d, sid)
    if not it:
        raise Stop(f"still '{sid}' is not registered")
    if not shutil.which("ffmpeg"):
        raise Stop("ffmpeg not found")
    files = [client / r for r in it["refs"][:3]] + [client / it["file"]]
    out = client / "stills" / "checks" / f"{sid}-likeness.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = ["ffmpeg", "-v", "error", "-y"]
    for f in files:
        cmd += ["-i", str(f)]
    n = len(files)
    chains = "".join(f"[{i}:v]scale=-2:640:flags=lanczos,format=rgb24[v{i}];" for i in range(n))
    cmd += ["-filter_complex", chains + "".join(f"[v{i}]" for i in range(n)) + f"hstack=inputs={n}", "-frames:v", "1", str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 or not out.exists():
        raise Stop("could not make the comparison sheet: " + r.stderr[-200:])
    it["likeness"]["sheet"] = str(out.relative_to(client))
    save_stills(client, d)
    return out


def approve_still(client: Path, sid: str, by: str, passed: list[str], note: str = "") -> dict:
    d = load_stills(client)
    it = find_still(d, sid)
    if not it:
        raise Stop(f"still '{sid}' is not registered")
    if not by.strip():
        raise Stop("a person must approve a still: pass --by with their name")
    if not it["likeness"].get("sheet") or not (client / it["likeness"]["sheet"]).exists():
        raise Stop("make the comparison sheet first (still check) and look at it")
    if it.get("person_ref") and it.get("person") and by.strip().lower() != it["person"].strip().lower():
        raise Stop(f"only {it['person']} judges a likeness of {it['person']}. Show them the sheet and approve with --by \"{it['person']}\"")
    missing = [i for i in LIKENESS_ITEMS if i not in passed]
    if missing:
        raise Stop("approval needs every likeness item checked by a person. Missing: " + ", ".join(missing)
                   + f". Items: {', '.join(LIKENESS_ITEMS)} (pass them with --passed or --all-pass after you looked)")
    it["status"] = "approved"
    it["likeness"]["checked"] = {i: True for i in LIKENESS_ITEMS}
    it["approved_by"], it["approved_at"], it["note"] = by.strip(), now(), note
    save_stills(client, d)
    return it


def reject_still(client: Path, sid: str, reason: str) -> dict:
    d = load_stills(client)
    it = find_still(d, sid)
    if not it:
        raise Stop(f"still '{sid}' is not registered")
    it["status"] = "rejected"
    it["reason"] = reason
    save_stills(client, d)
    left = person_tries(it, False, settings()["redo_limit"]["still"]) - it["attempt"]
    print(f"rejected. {left} attempt(s) left for this still." if left > 0 else "rejected. No attempts left: change the references or the idea.")
    return it


# ---------- paid still ----------

def make_still(client: Path, sid: str, route_name: str, refs: list[str], prompt: str, aspect: str, yes: bool, cap, price, env_file: Path,
               person_ref: bool = False, permission: str = "", person: str = "", send_ok: bool = False) -> int:
    st = settings()
    r = route(route_name, st)
    if r["kind"] != "fal_image":
        raise Stop(f"route {route_name} is not a paid image route here ({r['kind']}). For the free route run the Codex command in the guide, then 'still add'")
    check_prompt(prompt, client)
    check_refs(client, refs)
    if person_ref and not send_ok:
        raise Stop(f"this sends a photo of {person or 'a real person'} to an image service. Ask {person or 'them'} once, then add --send-photo-ok")
    if len(refs) > r["max_refs"]:
        raise Stop(f"{route_name} takes up to {r['max_refs']} reference photos")
    d = load_stills(client)
    it = find_still(d, sid)
    if it and it["attempt"] >= person_tries(it, person_ref, st["redo_limit"]["still"]):
        raise Stop(f"still '{sid}' already used its {person_tries(it, person_ref, st['redo_limit']['still'])} attempts")
    for rf in refs:
        if not (client / rf).exists():
            raise Stop(f"reference {rf} not found")
    if person_ref:          # every person check runs before any upload; register_still checks again after
        p = policy.person_problem(client, person, permission, client, "a real person's photo as a reference", "written permission file (--permission)")
        if p:
            raise Stop(p)
    check_outgoing(client, refs)
    amount = gate(client, route_name, r, 1, price, yes, cap, f"still '{sid}'")
    key = read_key(st["env_keys"]["fal"], env_file)
    payload = {"prompt": prompt, "image_urls": [data_uri(outgoing(client, x)) for x in refs], **r["payload"]}
    if r["model"].startswith("fal-ai/nano-banana"):
        payload["aspect_ratio"] = aspect
    else:
        payload["image_size"] = {"9:16": "portrait_16_9", "1:1": "square_hd", "4:5": "portrait_4_3"}.get(aspect, "portrait_16_9")
    try:
        res = fal_run(r["model"], payload, key)
        url = ((res.get("images") or [{}])[0]).get("url")
        if not url:
            raise Stop("no picture came back")
        out = client / "stills" / f"{sid}.png"
        download(url, out)
    except Stop as e:
        print(fallback_hint("still", route_name, st))
        raise Stop(str(e))
    record(client, route_name, amount, f"still {sid}")
    register_still(client, sid, f"stills/{sid}.png", refs, prompt, route_name, person_ref, permission, person)
    print(f"saved stills/{sid}.png. Next: still check, look at the sheet, then still approve")
    return 0


# ---------- clips (image to video) and presenter ----------

def clips_path(client: Path) -> Path:
    return client / "clips" / "clips.json"


def load_clips(client: Path) -> dict:
    p = clips_path(client)
    return json.loads(p.read_text()) if p.exists() else {"items": []}


def save_clips(client: Path, d: dict) -> None:
    p = clips_path(client)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(d, indent=2) + "\n")


def register_clip(client: Path, file: str, made_with: str, still: str, label: str, ai: bool, approved_by: str = "") -> None:
    """Every clip is written down. An AI clip is on the list from the moment it is bought, so it always gets its on-screen label
    and cannot be used before a person has watched it."""
    d = load_clips(client)
    d["items"] = [i for i in d["items"] if i["file"] != file] + [
        {"file": file, "made_with": made_with, "from_still": still, "ai": ai, "label": label, "approved_by": approved_by, "at": now()}]
    save_clips(client, d)


def approve_clip(client: Path, file: str, by: str) -> None:
    if not by.strip():
        raise Stop("a person must approve a clip: watch it to the end, then pass --by with their name")
    d = load_clips(client)
    it = next((i for i in d["items"] if i["file"] == file), None)
    if not it:
        raise Stop(f"clip '{file}' is not registered")
    if not (client / file).exists():
        raise Stop(f"{file} not found")
    it["approved_by"], it["approved_at"] = by.strip(), now()
    save_clips(client, d)


def approved_still(client: Path, still_id: str) -> dict:
    it = find_still(load_stills(client), still_id)
    if not it or it["status"] != "approved":
        raise Stop(f"still '{still_id}' is not approved. A clip starts only from a still a person approved")
    return it


def fetch_video(client: Path, res: dict, out_rel: str) -> None:
    url = (res.get("video") or {}).get("url")
    if not url:
        raise Stop("no video came back")
    orig = client / "clips" / "original" / Path(out_rel).name
    download(url, orig)          # the untouched file from the provider keeps any provenance data it carries
    out = client / out_rel
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(orig, out)


def reference_prompt(prompt: str, n_refs: int) -> str:
    """Give each picture one job, so the model does not blend them."""
    jobs = ["@Image1 is the approved scene: match its place, light, framing and people."]
    if n_refs > 1:
        names = " and ".join(f"@Image{k}" for k in range(2, n_refs + 1))
        jobs.append(f"{names} show{'s' if n_refs == 2 else ''} the real product: keep its shape, color, parts and markings exactly the same in every frame.")
    return " ".join(jobs) + " " + prompt


def make_clip(client: Path, role: str, still_id: str, prompt: str, seconds: int, out_rel: str, yes: bool, cap, price, env_file: Path) -> int:
    st = settings()
    r = route(role, st)
    if r["kind"] not in ("fal_video",):
        raise Stop(f"route {role} is not an AI clip route ({r['kind']})")
    it = approved_still(client, still_id)
    if not (prompt or "").strip():
        raise Stop("--prompt is needed. references/prompts.md has the pattern for each tool")
    if not out_rel:
        raise Stop("--out is needed, for example clips/hook.mp4")
    check_prompt(prompt, client)
    if not r["min_seconds"] <= seconds <= r["max_seconds"]:
        raise Stop(f"{role} makes {r['min_seconds']} to {r['max_seconds']} second clips")
    clips_left = st["redo_limit"]["clip"]
    n_made = sum(1 for x in ledger(client)["spent"] if x["what"].startswith(f"clip {still_id} "))
    if n_made > clips_left:
        raise Stop(f"clips from still '{still_id}' reached the redo limit ({clips_left} redos)")
    check_outgoing(client, [it["file"], *it.get("refs", [])])     # checked again here: a still re-pointed after approval is caught
    amount = gate(client, role, r, seconds, price, yes, cap, f"clip from still '{still_id}'")
    key = read_key(st["env_keys"]["fal"], env_file)
    dur = seconds if r["duration_as"] == "int" else str(seconds)
    if r.get("image_list_field"):
        pics = [it["file"], *[x for x in it["refs"] if (client / x).exists()]][:r["max_refs"]]
        payload = {"prompt": reference_prompt(prompt, len(pics)), r["image_list_field"]: [data_uri(outgoing(client, x)) for x in pics], "duration": dur, **r["payload"]}
    else:
        payload = {"prompt": prompt, r["image_field"]: data_uri(outgoing(client, it["file"])), "duration": dur, **r["payload"]}
    try:
        fetch_video(client, fal_run(r["model"], payload, key), out_rel)
    except Stop as e:
        print(fallback_hint(role, role, st))
        raise Stop(str(e))
    record(client, role, amount, f"clip {still_id} {seconds}s")
    register_clip(client, out_rel, role, still_id, "AI-generated", True)
    print(f"saved {out_rel} (original kept in clips/original/). It is on the AI list, so it gets its label on screen.")
    print(f"Next: watch it to the end, then: clip approve --file {out_rel} --by <your name>")
    return 0


def audio_seconds(path: Path) -> float:
    if not shutil.which("ffprobe"):
        raise Stop("ffprobe not found")
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)], capture_output=True, text=True)
    try:
        return float(r.stdout.strip())
    except ValueError:
        raise Stop(f"could not read the length of {path.name}")


def make_presenter(client: Path, still_id: str, audio_rel: str, out_rel: str, yes: bool, cap, price, env_file: Path,
                   role: str = "presenter") -> int:
    """The price comes from the real length of the voice file, never from a typed number."""
    st = settings()
    r = route(role, st)
    if r["kind"] != "fal_lipsync":
        raise Stop(f"route {role} is not a talking presenter route ({r['kind']})")
    it = approved_still(client, still_id)
    if not (client / audio_rel).exists():
        raise Stop(f"audio {audio_rel} not found")
    seconds = round(audio_seconds(client / audio_rel), 2)
    if seconds < r.get("min_seconds", 0):
        raise Stop(f"the voice is {seconds:g}s. {role} needs at least {r['min_seconds']}s of sound")
    n_made = sum(1 for x in ledger(client)["spent"] if x["what"].startswith(f"presenter {out_rel} "))
    if n_made > st["redo_limit"]["clip"]:
        raise Stop(f"{out_rel} reached the redo limit ({st['redo_limit']['clip']} redos). Change the still or the voice instead")
    check_outgoing(client, [it["file"], audio_rel])
    amount = gate(client, role, r, seconds, price, yes, cap, f"talking presenter from still '{still_id}'")
    key = read_key(st["env_keys"]["fal"], env_file)
    payload = {"image_url": file_ref(outgoing(client, it["file"]), r, key), "audio_url": file_ref(outgoing(client, audio_rel), r, key), **r["payload"]}
    try:
        fetch_video(client, fal_run(r["model"], payload, key), out_rel)
    except Stop as e:
        print(fallback_hint("presenter", role, st))
        raise Stop(str(e))
    record(client, role, amount, f"presenter {out_rel} {seconds:g}s")
    register_clip(client, out_rel, role, still_id, "AI presenter", True)
    print(f"saved {out_rel}. The presenter speaks for the business and is labeled on screen.")
    print(f"Next: watch the mouth, teeth and hands to the end with the sound on, then: clip approve --file {out_rel} --by <your name>")
    return 0


# ---------- voice ----------

def tts(client: Path, route_name: str, text: str, out: Path, voice: str | None, yes: bool, cap, price, env_file: Path, gated: bool = False) -> float:
    """One line of speech to a file. Returns dollars. Paid routes show the price first."""
    st = settings()
    r = route(route_name, st)
    out.parent.mkdir(parents=True, exist_ok=True)
    if r["kind"] == "local_say":
        if not shutil.which("say"):
            raise Stop("macOS 'say' is not on this computer. Use an own recording or a paid voice route")
        aiff = out.with_suffix(".aiff")
        rate = os.environ.get("VIDEO_ADS_SAY_RATE", "185")
        subprocess.run(["say", "-r", rate, "-o", str(aiff), text], check=True)
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(aiff), "-ar", "44100", "-ac", "1", str(out)], check=True)
        aiff.unlink()
        return 0.0
    amount = 0.0
    if not gated:   # a caller that already showed one price for all the lines passes gated=True
        amount = gate(client, route_name, r, speech_quantity(r, text), price, yes, cap, "voice line")
    if r["kind"] == "tts_openai":
        key = read_key(st["env_keys"]["openai"], env_file)
        base = base_url("https://api.openai.com", "VIDEO_ADS_OPENAI_BASE")
        body = {"model": r["model"], "input": text, "voice": voice or r["default_voice"], "response_format": "wav"}
        data = http("POST", f"{base}/v1/audio/speech", {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}, json.dumps(body).encode())
    elif r["kind"] == "tts_elevenlabs":
        if not voice:
            raise Stop("ElevenLabs needs --voice-id (a voice you may use: your own voice, or one from their library)")
        key = read_key(st["env_keys"]["elevenlabs"], env_file)
        base = base_url("https://api.elevenlabs.io", "VIDEO_ADS_ELEVEN_BASE")
        body = {"text": text, "model_id": r["model"]}
        data = http("POST", f"{base}/v1/text-to-speech/{urllib.parse.quote(voice)}?output_format=mp3_44100_128",
                    {"xi-api-key": key, "Content-Type": "application/json"}, json.dumps(body).encode())
    else:
        raise Stop(f"{route_name} is not a voice route")
    if not data:
        raise Stop("no audio came back")
    out.write_bytes(data)
    if not gated:
        record(client, route_name, amount, f"voice {out.name}")
    return amount


def manual_clip(client: Path, file: str, how: str, ref: str, label: str, approved_by: str = "") -> None:
    """Register a clip made in an app the person already pays for (Higgsfield, HeyGen) or filmed by them."""
    if not file or not (client / file).exists():
        raise Stop(f"{file} not found")
    register_clip(client, file, how, ref, label, how != "own", approved_by)


def spend_add(client: Path, route_name: str, amount: float, what: str) -> None:
    """Write down money spent outside the scripts (an app's credits, a manual route)."""
    if amount < 0:
        raise Stop("amount must be 0 or more")
    record(client, route_name, amount, what)
