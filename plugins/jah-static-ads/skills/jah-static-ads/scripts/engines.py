"""Image engines for jah-static-ads: make a NEW scene from your reference photos.

One settings block (SETTINGS) holds every model id and price, each with the official page it came from and the date it was
checked. Models change: re-check the page before you trust a price, and change the id here (nowhere else).

Engines, in the order the skill tries them (you can change the order in creative/settings.json):
  codex       Codex's built-in image tool. Needs the Codex app or CLI signed in to a ChatGPT plan. No key. No extra charge.
  gemini      Google Gemini image model. Needs GEMINI_API_KEY in .env. Paid per image.
  fal         fal.ai edit endpoint (a backup that takes references). Needs FAL_KEY in .env. Paid per image.
  higgsfield  Higgsfield CLI. Only if you already pay for a plan and list it in settings. Uses plan credits.

Fallback: if an engine fails, is rate limited or refuses, the next one is tried. A paid engine needs your yes and must fit
under your spend cap. Keys are read from .env by this code, sent in a header, and never printed or put in a web address.
"""
from __future__ import annotations

import base64
import json
import mimetypes
import re
import shutil
import subprocess
import time
import urllib.error
import urllib.request
from pathlib import Path

# ---------------------------------------------------------------- the one settings block
SETTINGS = {
    "checked": "2026-12-20",
    "codex": {
        "what": "Codex built-in image tool (gpt-image-2)",
        "price": "no extra charge: it counts toward your ChatGPT plan's Codex limits (about 3 to 5 times faster than a normal turn)",
        "source": "https://learn.chatgpt.com/docs/image-generation.md",
    },
    "gemini": {
        "model": "gemini-nano-banana-3",
        "ratios": ["1:1", "1:4", "1:8", "2:3", "3:2", "3:4", "4:1", "4:3", "4:5", "5:4", "8:1", "9:16", "16:9", "21:9"],   # "Aspect ratios and image size" on the image-generation page, read 2026-12-20: 4:5 and 9:16 are listed            # Google: "Use Nano Banana 3 for new projects"
        "detail_model": "gemini-3-pro-image",       # slower and dearer: for labels and fine print on a product
        "endpoint": "https://generativelanguage.googleapis.com/v1beta/interactions",
        "api_revision": "2026-05-20",
        "image_size": "2K",
        "max_refs": 14,
        "usd_per_image": {
            "gemini-nano-banana-3": {"1K": 0.0336, "2K": 0.0504, "4K": 0.113},
            "gemini-nano-banana-2.1": {"1K": 0.0336, "2K": 0.0504, "4K": 0.113},
            "gemini-3.1-flash-image": {"1K": 0.067, "2K": 0.101, "4K": 0.151},
            "gemini-3-pro-image": {"1K": 0.134, "2K": 0.134, "4K": 0.24},
        },
        "source_models": "https://aistudio.google.com/docs/image-generation",
        "source_price": "https://aistudio.google.com/docs/pricing",
    },
    "fal": {
        # Nano Banana 2 edit: $0.08 a picture at 1K, 2K costs 1.5 times that, 4K 2 times, 0.5K 0.75 times (fal's model page, read 2026-12-20)
        "model": "fal-ai/nano-banana-2/edit",         # takes reference images (up to 14)
        "text_model": "fal-ai/nano-banana-2",         # used only when there are no reference photos
        "backup_model": "fal-ai/nano-banana-pro/edit",         # dearer, set "fal_model" to this to use it
        "backup_text_model": "fal-ai/nano-banana-pro",
        "alt_model": "openai/gpt-image-2.6/sunburst/edit",  # up to 16 references; set "fal_model" to this to use it
        "resolution": "1K",                           # change in creative/settings.json with "fal_resolution": "2K"; the price shown follows it
        "resolutions": ["0.5K", "1K", "2K", "4K"],
        "max_refs": 14,
        "usd_per_image": {"fal-ai/nano-banana-2/edit": {"0.5K": 0.06, "1K": 0.08, "2K": 0.12, "4K": 0.16},
                          "fal-ai/nano-banana-2": {"0.5K": 0.06, "1K": 0.08, "2K": 0.12, "4K": 0.16},
                          "fal-ai/nano-banana-pro/edit": {"1K": 0.15, "2K": 0.15, "4K": 0.30},
                          "fal-ai/nano-banana-pro": {"1K": 0.15, "2K": 0.15, "4K": 0.30},
                          "openai/gpt-image-2.6/sunburst/edit": {"1K": 0.053, "2K": 0.107, "4K": 0.178}},
        "source": "https://fal.ai/models/fal-ai/nano-banana-2/edit",
        "source_backup": "https://fal.ai/models/fal-ai/nano-banana-pro/edit",
        "source_alt": "https://fal.ai/models/openai/gpt-image-2.6/sunburst/edit",
        "queue": "https://queue.fal.run",
    },
    "higgsfield": {
        "model": "nano_banana_pro",
        "resolution": "2k",
        "max_refs": 14,
        "install": "npm i -g @higgsfield/cli   then   higgsfield auth login",
        "source": "https://higgsfield.ai/cli",
    },
}

DEFAULT_CFG = {"engines": ["codex", "gemini", "fal"], "spend_cap_usd": 5.0, "credit_cap": 20, "redos": 2,
               "codex_model": "", "codex_effort": "low", "gemini_model": "", "fal_model": "", "fal_resolution": "", "higgsfield_model": "",
               "gen_aspects": ["9:16", "4:5"]}
PAID = {"gemini", "fal", "higgsfield"}


class EngineError(Exception):
    """kind: failure | rate_limit | refusal | config"""
    def __init__(self, kind: str, msg: str):
        super().__init__(msg)
        self.kind = kind


class HttpError(Exception):
    def __init__(self, code: int, body: str = ""):
        super().__init__(f"HTTP {code}")
        self.code, self.body = code, body


class NeedYes(Exception):
    pass


class OverCap(Exception):
    pass


class AllFailed(Exception):
    pass


# ---------------------------------------------------------------- real network and shell (tests replace these)
class IO:
    def post(self, url: str, headers: dict, body: dict, timeout: int = 180) -> dict:
        req = urllib.request.Request(url, data=json.dumps(body).encode(), headers={**headers, "Content-Type": "application/json"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read())
        except urllib.error.HTTPError as e:
            raise HttpError(e.code, e.read().decode("utf-8", "ignore")[:400])

    def get(self, url: str, headers: dict | None = None, timeout: int = 180) -> bytes:
        req = urllib.request.Request(url, headers=headers or {})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            raise HttpError(e.code, e.read().decode("utf-8", "ignore")[:400])

    def run(self, cmd: list, timeout: int = 600, stdin: str | None = None):
        p = subprocess.run(cmd, input=stdin, capture_output=True, text=True, timeout=timeout)
        return p.returncode, p.stdout, p.stderr

    def which(self, name: str):
        return shutil.which(name)

    def sleep(self, s: float):
        time.sleep(s)


# ---------------------------------------------------------------- config, keys, ledger
def load_env(path: Path) -> dict:
    """Read KEY=value lines from a .env file. Quotes are stripped. Values are never printed."""
    out: dict = {}
    if not path.exists():
        return out
    for raw in path.read_text(errors="ignore").splitlines():
        line = raw.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k = k.strip().removeprefix("export ").strip()
        v = v.strip().strip('"').strip("'")
        if v:
            out[k] = v
    return out


def load_cfg(client: Path) -> dict:
    cfg = dict(DEFAULT_CFG)
    p = client / "creative" / "settings.json"
    if p.exists():
        try:
            cfg.update(json.loads(p.read_text()))
        except json.JSONDecodeError as e:
            raise ValueError(f"creative/settings.json is not valid JSON ({e})")
    return cfg


def ledger_path(client: Path) -> Path:
    return client / "creative" / "spend.json"


def ledger_total(client: Path) -> dict:
    p = ledger_path(client)
    rows = json.loads(p.read_text()) if p.exists() else []
    return {"usd": round(sum(r.get("usd") or 0 for r in rows), 4), "credits": sum(r.get("credits") or 0 for r in rows), "rows": len(rows)}


def ledger_add(client: Path, row: dict):
    p = ledger_path(client)
    rows = json.loads(p.read_text()) if p.exists() else []
    rows.append({**row, "at": time.strftime("%Y-%m-%d %H:%M:%S")})
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(rows, indent=2) + "\n")


def available(name: str, env: dict, io) -> bool:
    if name == "codex":
        return bool(io.which("codex"))
    if name == "gemini":
        return bool(env.get("GEMINI_API_KEY"))
    if name == "fal":
        return bool(env.get("FAL_KEY"))
    if name == "higgsfield":
        return bool(io.which("higgsfield"))
    return False


def build_chain(env: dict, cfg: dict, io, first: str | None = None) -> list:
    names = list(cfg.get("engines") or DEFAULT_CFG["engines"])
    for n in names:
        if n not in ("codex", "gemini", "fal", "higgsfield"):
            raise ValueError(f"unknown engine '{n}' in settings. Use codex, gemini, fal or higgsfield")
    if first:
        names = [first] + [n for n in names if n != first]
    return [n for n in names if available(n, env, io)]


def model_for(name: str, cfg: dict, detail: bool = False) -> str:
    if name == "gemini":
        return cfg.get("gemini_model") or (SETTINGS["gemini"]["detail_model"] if detail else SETTINGS["gemini"]["model"])
    if name == "fal":
        return cfg.get("fal_model") or SETTINGS["fal"]["model"]
    if name == "higgsfield":
        return cfg.get("higgsfield_model") or SETTINGS["higgsfield"]["model"]
    return ""


def fal_resolution(cfg: dict) -> str:
    """The picture size asked for from fal.ai. The price and the request both use this one value."""
    r = str(cfg.get("fal_resolution") or SETTINGS["fal"]["resolution"]).upper()
    if r not in SETTINGS["fal"]["resolutions"]:
        raise ValueError(f"fal_resolution '{r}' in settings is not one of {', '.join(SETTINGS['fal']['resolutions'])}")
    return r


def fal_text_model(model: str) -> str:
    """The model used when there are no reference photos."""
    f = SETTINGS["fal"]
    return {f["model"]: f["text_model"], f["backup_model"]: f["backup_text_model"]}.get(model, model)


# ---------------------------------------------------------------- price
def quote(name: str, cfg: dict, job: dict, io, detail: bool = False) -> dict:
    """{'free': bool, 'usd': float|None, 'credits': int|None, 'text': plain words}"""
    nrefs = len(job.get("refs") or [])
    if name == "codex":
        return {"free": True, "usd": 0.0, "credits": None, "text": "Codex image tool: " + SETTINGS["codex"]["price"]}
    if name == "gemini":
        m = model_for("gemini", cfg, detail)
        size = SETTINGS["gemini"]["image_size"]
        usd = SETTINGS["gemini"]["usd_per_image"].get(m, {}).get(size)
        if usd is None:
            return {"free": False, "usd": None, "credits": None, "text": f"Gemini {m}: price not in this skill's table. Look it up at {SETTINGS['gemini']['source_price']}"}
        return {"free": False, "usd": usd, "credits": None, "text": f"Gemini {m} at {size}: ${usd:.4f} per image (Google's list price, checked {SETTINGS['checked']})"}
    if name == "fal":
        m = model_for("fal", cfg)
        if not nrefs:
            m = fal_text_model(m)
        res = fal_resolution(cfg)
        usd = SETTINGS["fal"]["usd_per_image"].get(m, {}).get(res)
        if usd is None:
            return {"free": False, "usd": None, "credits": None, "text": f"fal {m} at {res}: price not in this skill's table. Look it up at {SETTINGS['fal']['source']}"}
        return {"free": False, "usd": usd, "credits": None, "text": f"fal.ai {m} at {res}: about ${usd:.3f} per image (fal list price, checked {SETTINGS['checked']})"}
    if name == "higgsfield":
        m = model_for("higgsfield", cfg)
        rc, out, _ = io.run(["higgsfield", "generate", "cost", m, "--prompt", "product photo", "--aspect-ratio", job.get("aspect", "9:16"),
                             "--resolution", SETTINGS["higgsfield"]["resolution"], "--json"], timeout=60)
        credits = None
        try:
            credits = int(json.loads(out).get("credits"))
        except Exception:
            pass
        if credits is None:
            return {"free": False, "usd": None, "credits": None, "text": f"Higgsfield {m}: could not read the price. Run: higgsfield generate cost {m} --prompt x"}
        return {"free": False, "usd": None, "credits": credits, "text": f"Higgsfield {m}: {credits} plan credits per image (your plan decides the dollar price)"}
    raise ValueError(name)


# ---------------------------------------------------------------- helpers
def _b64(path: Path) -> tuple[str, str]:
    mime = mimetypes.guess_type(str(path))[0] or "image/png"
    return mime, base64.b64encode(Path(path).read_bytes()).decode()


def _find_image(node):
    """Walk any JSON reply and return base64 image data (Gemini interactions or generateContent shapes) or None."""
    if isinstance(node, dict):
        if node.get("type") == "image" and isinstance(node.get("data"), str) and len(node["data"]) > 100:
            return node["data"]
        for k in ("inlineData", "inline_data"):
            d = node.get(k)
            if isinstance(d, dict) and isinstance(d.get("data"), str) and len(d["data"]) > 100:
                return d["data"]
        for v in node.values():
            r = _find_image(v)
            if r:
                return r
    elif isinstance(node, list):
        for v in node:
            r = _find_image(v)
            if r:
                return r
    return None


def _find_urls(node) -> list:
    out = []
    if isinstance(node, dict):
        for k, v in node.items():
            if isinstance(v, str) and v.startswith("http") and (k in ("url", "image_url", "result_url") or re.search(r"\.(png|jpe?g|webp)(\?|$)", v, re.I)):
                out.append(v)
            else:
                out += _find_urls(v)
    elif isinstance(node, list):
        for v in node:
            out += _find_urls(v)
    return out


def _http_error(e: HttpError, who: str) -> EngineError:
    body = (e.body or "").lower()
    if e.code == 429 or "quota" in body or "rate limit" in body or "resource_exhausted" in body:
        return EngineError("rate_limit", f"{who} says you hit a limit (HTTP {e.code}). Wait, or use the next engine")
    if e.code in (401, 403):
        return EngineError("config", f"{who} refused the key (HTTP {e.code}). Check the key name and that billing is on")
    if "safety" in body or "blocked" in body or "policy" in body or "prohibited" in body:
        return EngineError("refusal", f"{who} refused this picture (HTTP {e.code}): its safety filter said no")
    return EngineError("failure", f"{who} failed (HTTP {e.code})")


def _save(out: Path, data: bytes):
    out.parent.mkdir(parents=True, exist_ok=True)
    if len(data) < 1000:
        raise EngineError("failure", "the engine returned a file that is too small to be a picture")
    out.write_bytes(data)


# ---------------------------------------------------------------- the four engines
def run_codex(cfg: dict, job: dict, out: Path, io) -> dict:
    """Ask the Codex CLI to make the picture with its built-in image tool. The prompt goes in on stdin so many -i files are safe."""
    gen = Path.home() / ".codex" / "generated_images"
    exts = (".png", ".jpg", ".jpeg", ".webp")
    before = {p for p in gen.rglob("*") if p.is_file()} if gen.exists() else set()
    cmd = ["codex", "exec", "--skip-git-repo-check", "-s", "workspace-write"]
    if cfg.get("codex_model"):
        cmd += ["-m", cfg["codex_model"]]
    if cfg.get("codex_effort"):
        cmd += ["-c", f'model_reasoning_effort="{cfg["codex_effort"]}"']
    for r in job.get("refs") or []:
        cmd += ["-i", str(r)]
    cmd.append("-")
    prompt = ("Use the built-in image tool to make ONE image, then save it as " + str(out.resolve()) + ". "
              + ("The attached photos are references: " if job.get("refs") else "") + job["prompt"])
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        rc, so, se = io.run(cmd, timeout=900, stdin=prompt)
    except subprocess.TimeoutExpired:
        raise EngineError("failure", "Codex took more than 15 minutes")
    text = (so or "") + "\n" + (se or "")
    if out.exists() and out.stat().st_size > 1000:
        return {"model": "codex built-in image tool"}
    # Codex sometimes saves under ~/.codex/generated_images/ instead. Take a new file only when it is the ONLY new one:
    # with two runs at once we cannot tell whose picture it is, and a wrong picture in the wrong ad is worse than a failure.
    fresh = [p for p in gen.rglob("*") if p.is_file() and p.suffix.lower() in exts and p not in before] if gen.exists() else []
    if len(fresh) == 1:
        shutil.copyfile(fresh[0], out)
        return {"model": "codex built-in image tool"}
    if len(fresh) > 1:
        raise EngineError("failure", "several new pictures appeared in Codex's folder (two runs at once?). Run one picture at a time")
    low = text.lower()
    if "not supported when using codex with a chatgpt account" in low:
        raise EngineError("config", "Codex's default model is not allowed on your ChatGPT account. Set \"codex_model\" in creative/settings.json to a model your account can use")
    if "not logged in" in low or "log in" in low and "codex" in low:
        raise EngineError("config", "Codex is not signed in. Run: codex login")
    if re.search(r"usage limit|rate limit|too many requests|try again (in|later)|limit reached", low):
        raise EngineError("rate_limit", "Codex says your plan limit is used up for now")
    if re.search(r"content policy|can't help|cannot help|can’t help|unable to (create|generate)|not able to (create|generate)|safety|refus", low):
        raise EngineError("refusal", "Codex refused this picture")
    raise EngineError("failure", f"Codex finished (exit {rc}) but no picture was saved")


def run_gemini(env: dict, cfg: dict, job: dict, out: Path, io, detail: bool = False) -> dict:
    g = SETTINGS["gemini"]
    model = model_for("gemini", cfg, detail)
    parts = [{"type": "text", "text": job["prompt"]}]
    for r in (job.get("refs") or [])[: g["max_refs"]]:
        mime, data = _b64(r)
        parts.append({"type": "image", "mime_type": mime, "data": data})
    body = {"model": model, "input": parts,
            "response_format": {"type": "image", "mime_type": "image/png", "aspect_ratio": job.get("aspect", "9:16"), "image_size": g["image_size"]}}
    try:
        res = io.post(g["endpoint"], {"x-goog-api-key": env["GEMINI_API_KEY"], "Api-Revision": g["api_revision"]}, body)
    except HttpError as e:
        raise _http_error(e, f"Gemini {model}")
    data = _find_image(res)
    if not data:
        blob = json.dumps(res).lower()
        if "block" in blob or "safety" in blob or "prohibited" in blob:
            raise EngineError("refusal", f"Gemini {model} refused this picture (safety filter)")
        raise EngineError("failure", f"Gemini {model} returned no picture")
    _save(out, base64.b64decode(data))
    return {"model": model}


def run_fal(env: dict, cfg: dict, job: dict, out: Path, io) -> dict:
    f = SETTINGS["fal"]
    refs = (job.get("refs") or [])[: f["max_refs"]]
    model = model_for("fal", cfg)
    if not refs:
        model = fal_text_model(model)
    res = fal_resolution(cfg)
    head = {"Authorization": f"Key {env['FAL_KEY']}"}
    asp = job.get("aspect", "9:16")
    if model.startswith("openai/"):
        w, h = (1152, 2048) if asp == "9:16" else (1536, 1920) if asp == "4:5" else (1536, 1536)
        body = {"prompt": job["prompt"], "image_size": {"width": w, "height": h}, "quality": "high", "num_images": 1, "output_format": "png"}
    else:
        body = {"prompt": job["prompt"], "aspect_ratio": asp, "resolution": res, "num_images": 1, "output_format": "png"}
    if refs:
        body["image_urls"] = ["data:%s;base64,%s" % _b64(r) for r in refs]
    try:
        sub = io.post(f"{f['queue']}/{model}", head, body)
        status_url, result_url = sub.get("status_url"), sub.get("response_url")
        if not status_url or not result_url:
            raise EngineError("failure", "fal.ai did not return a job address")
        for _ in range(90):
            st = json.loads(io.get(status_url, head))
            if st.get("status") == "COMPLETED":
                break
            if st.get("status") in ("FAILED", "ERROR"):
                raise EngineError("failure", "fal.ai job failed")
            io.sleep(2)
        else:
            raise EngineError("failure", "fal.ai job timed out")
        res = json.loads(io.get(result_url, head))
        imgs = res.get("images") or []
        if not imgs or not imgs[0].get("url"):
            raise EngineError("refusal" if "safety" in json.dumps(res).lower() else "failure", "fal.ai returned no picture")
        data = io.get(imgs[0]["url"], {})
    except HttpError as e:
        raise _http_error(e, f"fal {model}")
    _save(out, data)
    return {"model": model}


def run_higgsfield(cfg: dict, job: dict, out: Path, io) -> dict:
    h = SETTINGS["higgsfield"]
    model = model_for("higgsfield", cfg)
    cmd = ["higgsfield", "generate", "create", model, "--prompt", job["prompt"], "--aspect-ratio", job.get("aspect", "9:16"),
           "--resolution", h["resolution"]]
    for r in (job.get("refs") or [])[: h["max_refs"]]:
        cmd += ["--image-references", str(r)]
    cmd += ["--wait", "--json"]
    rc, so, se = io.run(cmd, timeout=900)
    low = (so + se).lower()
    if rc != 0 and ("login" in low or "unauthorized" in low or "not authenticated" in low):
        raise EngineError("config", "Higgsfield is not signed in. Run: higgsfield auth login")
    if rc != 0 and ("credit" in low or "limit" in low):
        raise EngineError("rate_limit", "Higgsfield says you are out of credits or at a limit")
    if rc != 0 and ("nsfw" in low or "policy" in low or "moderation" in low):
        raise EngineError("refusal", "Higgsfield refused this picture")
    try:
        urls = _find_urls(json.loads(so))
    except json.JSONDecodeError:
        urls = re.findall(r"https?://\S+\.(?:png|jpe?g|webp)\S*", so)
    if rc != 0 or not urls:
        raise EngineError("failure", f"Higgsfield made no picture (exit {rc})")
    try:
        data = io.get(urls[0], {})
    except HttpError:
        raise EngineError("failure", "could not download the Higgsfield picture")
    _save(out, data)
    return {"model": model}


def run_engine(name: str, env: dict, cfg: dict, job: dict, out: Path, io, detail: bool = False) -> dict:
    if name == "codex":
        return run_codex(cfg, job, out, io)
    if name == "gemini":
        return run_gemini(env, cfg, job, out, io, detail)
    if name == "fal":
        return run_fal(env, cfg, job, out, io)
    if name == "higgsfield":
        return run_higgsfield(cfg, job, out, io)
    raise ValueError(name)


# ---------------------------------------------------------------- the chain with fallback, yes and cap
def generate(client: Path, chain: list, env: dict, cfg: dict, job: dict, out: Path, io, yes: bool, idea: str = "", detail: bool = False) -> dict:
    """Try each engine in order. Move to the next on failure, rate limit or refusal.
    A paid engine needs yes=True and has to fit under the spend cap, or NeedYes / OverCap is raised.
    Returns {engine, model, file, log[]}. Raises AllFailed when every engine failed."""
    if not chain:
        raise AllFailed("no engine is set up. Sign in to Codex (codex login), or add GEMINI_API_KEY or FAL_KEY to .env")
    log = []
    for name in chain:
        q = quote(name, cfg, job, io, detail)
        if name in PAID:
            tot = ledger_total(client)
            if not yes:
                raise NeedYes(("; ".join(f"{l['engine']}: {l['why']}" for l in log) + ". " if log else "") + f"Next is {q['text']}. Say yes by adding --yes")
            if q["usd"] is None and q["credits"] is None:
                log.append({"engine": name, "kind": "config", "why": "price unknown, so the spend cap cannot be checked: " + q["text"]})
                continue
            if q["usd"] is not None and tot["usd"] + q["usd"] > float(cfg["spend_cap_usd"]) + 1e-9:
                raise OverCap(f"spend cap: ${tot['usd']:.2f} spent plus ${q['usd']:.2f} is over your ${float(cfg['spend_cap_usd']):.2f} cap (creative/settings.json)")
            if q["credits"] is not None and tot["credits"] + q["credits"] > int(cfg["credit_cap"]):
                raise OverCap(f"credit cap: {tot['credits']} used plus {q['credits']} is over your cap of {cfg['credit_cap']} credits (creative/settings.json)")
        try:
            meta = run_engine(name, env, cfg, job, out, io, detail)
        except EngineError as e:
            log.append({"engine": name, "kind": e.kind, "why": str(e)})
            continue
        if name in PAID:
            ledger_add(client, {"engine": name, "model": meta.get("model"), "usd": q["usd"], "credits": q["credits"], "idea": idea})
        return {"engine": name, "model": meta.get("model", ""), "file": str(out), "log": log, "price": q["text"]}
    raise AllFailed("every engine failed: " + "; ".join(f"{l['engine']} ({l['kind']}): {l['why']}" for l in log))
