#!/usr/bin/env python3
"""xreview: the transport and discipline layer under the jah-codex-review skill.

One review turn is one `codex exec` (read-only, user config ignored, flat-rate
ChatGPT login) whose final message must be a schema-valid, internally consistent
verdict. This file never judges the code or plan under review. It makes the turn
mechanical, bounded and tamper-evident:

  plan        review a PLAN before building; rounds are capped, approval is bound
              to the plan's SHA256, every finding must be arbitrated before the next round
  inspect     review a change since a base commit, including staged, deleted and
              untracked files; refuses to return a verdict if the tree moved mid-review
  check       exit 0 only if a recorded approval still matches the plan / the tree
  arbitrate   log accept or reject, with a reason, for one finding of the latest round

Exit codes: 0 valid turn (READ the verdict; 0 never means approved)
            1 `check`: not approved or no longer valid
            2 invalid turn: timeout, no verdict, malformed or hollow verdict, auth
            3 refused before running: round cap, unarbitrated findings, bad input
            4 tree or plan changed while the reviewer ran; the verdict is discarded

Design credit: schema-checked verdicts, round caps, plan-hash approval and
untracked-file inspection are adapted from chaseai-yt/claudex-loop (MIT). No code
was copied. Python 3.9+, standard library only.
"""
import argparse
import datetime
import hashlib
import json
import os
import re
import signal
import stat
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCHEMA = Path(__file__).resolve().parent.parent / "schemas" / "verdict.schema.json"
EMPTY_TREE = "4b825dc642cb6eb9a060e54bf8d69288fbee4904"
DEFAULT_TIMEOUT = 600
DEFAULT_MAX_ROUNDS = 5
MAX_PLAN_BYTES = 200_000
MAX_UNTRACKED = 5000
VERDICTS = ("approved", "revise", "blocked")
SEVERITIES = ("critical", "major", "minor")
BLOCKING = ("critical", "major")
VERDICT_KEYS = {"verdict", "summary", "findings", "inspected", "limitations"}
FINDING_KEYS = {"id", "severity", "path", "evidence", "fix"}


def die(code, msg):
    print("xreview: " + msg, file=sys.stderr)
    sys.exit(code)


def now():
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ---------------------------------------------------------------- verdict checks

def check_verdict(v):
    """Return a list of problems. An empty list means valid AND internally consistent."""
    if not isinstance(v, dict):
        return ["verdict is not a JSON object"]
    errs = []
    if set(v) != VERDICT_KEYS:
        errs.append("keys must be exactly %s, got %s" % (sorted(VERDICT_KEYS), sorted(v)))
    verdict = v.get("verdict")
    if verdict not in VERDICTS:
        errs.append("verdict must be one of %s, got %r" % (list(VERDICTS), verdict))
    if not (isinstance(v.get("summary"), str) and v["summary"].strip()):
        errs.append("summary must be a non-empty string")
    for key in ("inspected", "limitations"):
        val = v.get(key)
        if not (isinstance(val, list) and all(isinstance(x, str) and x.strip() for x in val)):
            errs.append("%s must be a list of non-empty strings" % key)
    findings = v.get("findings")
    if not isinstance(findings, list):
        errs.append("findings must be a list")
        return errs
    ids = set()
    for i, f in enumerate(findings):
        tag = "findings[%d]" % i
        if not isinstance(f, dict) or set(f) != FINDING_KEYS:
            errs.append("%s must have exactly the keys %s" % (tag, sorted(FINDING_KEYS)))
            continue
        for k in ("id", "path", "evidence", "fix"):
            if not (isinstance(f[k], str) and f[k].strip()):
                errs.append("%s.%s must be a non-empty string" % (tag, k))
        if f["severity"] not in SEVERITIES:
            errs.append("%s.severity must be one of %s" % (tag, list(SEVERITIES)))
        if f.get("id") in ids:
            errs.append("%s duplicate id %r" % (tag, f.get("id")))
        ids.add(f.get("id"))
    if errs:
        return errs
    blocking = [f for f in findings if f["severity"] in BLOCKING]
    if verdict == "approved":
        if blocking:
            errs.append("approved cannot coexist with critical or major findings (%d present)" % len(blocking))
        if not v["inspected"]:
            errs.append("approved with an empty 'inspected' list is hollow: name what was actually read")
    elif verdict == "revise" and not blocking:
        errs.append("revise must name at least one critical or major finding")
    elif verdict == "blocked" and not findings:
        errs.append("blocked must name at least one finding that explains the block")
    return errs


# --------------------------------------------------------------------- git helpers

def git_out(root, *args):
    r = subprocess.run(["git", "-C", str(root)] + list(args), capture_output=True)
    return r


def git_root(path):
    r = git_out(path, "rev-parse", "--show-toplevel")
    return r.stdout.decode().strip() if r.returncode == 0 else None


def head_or_empty(root):
    r = git_out(root, "rev-parse", "--verify", "-q", "HEAD")
    return r.stdout.decode().strip() if r.returncode == 0 else EMPTY_TREE


def _file_sha(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest().encode()


def fingerprint(root, base):
    """sha256 over tracked changes vs base (staged, unstaged, deleted) plus every
    untracked, non-ignored file. Returns (hexdigest, untracked_names)."""
    d = git_out(root, "diff", "--no-ext-diff", "--binary", "--no-color", base)
    if d.returncode != 0:
        raise RuntimeError("git diff failed: " + d.stderr.decode(errors="replace")[:200])
    u = git_out(root, "ls-files", "--others", "--exclude-standard", "-z")
    if u.returncode != 0:
        raise RuntimeError("git ls-files failed: " + u.stderr.decode(errors="replace")[:200])
    names = sorted(n for n in u.stdout.decode("utf-8", "surrogateescape").split("\0") if n)
    h = hashlib.sha256()
    h.update(b"DIFF\0" + d.stdout)
    for n in names[:MAX_UNTRACKED]:
        h.update(b"\0UNTRACKED\0" + n.encode("utf-8", "surrogateescape") + b"\0")
        p = os.path.join(str(root), n)
        try:
            st = os.lstat(p)
            if stat.S_ISLNK(st.st_mode):
                h.update(b"L" + os.readlink(p).encode("utf-8", "surrogateescape"))
            elif stat.S_ISREG(st.st_mode):
                h.update(_file_sha(p))
        except OSError:
            h.update(b"UNREADABLE")
    return h.hexdigest(), names


def sha256_file(path):
    return _file_sha(path).decode()


# ----------------------------------------------------------------- codex turn runner

def state_root():
    base = os.environ.get("JAH_XREVIEW_HOME") or tempfile.gettempdir()
    return Path(base) / "jah-xreview"


def preflight(codex_bin):
    try:
        r = subprocess.run([codex_bin, "login", "status"], capture_output=True, text=True, timeout=60)
    except FileNotFoundError:
        die(2, "codex CLI not found (%s). Install: npm install -g @openai/codex" % codex_bin)
    except subprocess.TimeoutExpired:
        die(2, "`codex login status` timed out")
    text = (r.stdout or "") + (r.stderr or "")
    if "chatgpt" not in text.lower():
        first = next((ln for ln in text.splitlines() if ln.strip() and not ln.startswith("WARNING")), "no output")
        die(2, "Codex is not logged in with the ChatGPT plan (the flat-rate pool). Status: %s. "
               "Re-auth steps are in the skill's Setup notes. API-key billing is refused on purpose." % first[:160])


def find_key(obj, key):
    if isinstance(obj, dict):
        if isinstance(obj.get(key), str):
            return obj[key]
        for val in obj.values():
            hit = find_key(val, key)
            if hit:
                return hit
    elif isinstance(obj, list):
        for val in obj:
            hit = find_key(val, key)
            if hit:
                return hit
    return None


def parse_events(text):
    info = {"session_id": None, "completed": False, "failed": None}
    for line in text.splitlines():
        try:
            ev = json.loads(line)
        except ValueError:
            continue
        if not isinstance(ev, dict):
            continue
        kind = str(ev.get("type", ""))
        if kind == "thread.started" and ev.get("thread_id") and not info["session_id"]:
            info["session_id"] = ev["thread_id"]
        elif kind == "turn.completed":
            info["completed"] = True
        elif kind in ("turn.failed", "error"):
            info["failed"] = str(ev.get("error") or ev.get("message") or ev)[:300]
    return info


def observed_model(session_id):
    """Best effort: the model Codex recorded in its own rollout file. None if not found."""
    if not session_id:
        return None
    home = Path(os.environ.get("CODEX_HOME") or Path.home() / ".codex") / "sessions"
    try:
        for p in home.rglob("*%s*.jsonl" % session_id):
            with open(p, encoding="utf-8", errors="replace") as fh:
                for _, line in zip(range(80), fh):
                    try:
                        hit = find_key(json.loads(line), "model")
                    except ValueError:
                        continue
                    if hit:
                        return hit
    except OSError:
        pass
    return None


def run_turn(a, cwd, prompt, label, resume_id=None, ephemeral=False):
    """Run one codex turn. Returns a dict; never raises on reviewer failure."""
    run_dir = state_root() / ("%s-%s" % (label, time.strftime("%Y%m%d-%H%M%S")))
    run_dir.mkdir(parents=True, exist_ok=True)
    out, ev_file, err_file = run_dir / "result.json", run_dir / "events.jsonl", run_dir / "stderr.txt"
    (run_dir / "prompt.txt").write_text(prompt, encoding="utf-8")

    flags = ["--json", "--skip-git-repo-check", "--ignore-user-config", "--ignore-rules",
             "--output-schema", str(SCHEMA), "-o", str(out),
             "-c", 'approval_policy="never"', "-c", 'cli_auth_credentials_store="file"',
             "-c", 'model_reasoning_effort="%s"' % a.effort]
    if a.model:
        flags += ["-m", a.model]
    if resume_id:
        cmd = [a.codex_bin, "exec", "resume"] + flags + ["-c", 'sandbox_mode="read-only"', resume_id, "-"]
    else:
        cmd = [a.codex_bin, "exec"] + flags + ["-s", "read-only"] + (["--ephemeral"] if ephemeral else []) + ["-"]

    env = dict(os.environ)
    for k in ("OPENAI_API_KEY", "CODEX_API_KEY"):
        env.pop(k, None)  # a stray key must never flip a review onto the metered pool

    res = {"ok": False, "error": None, "verdict": None, "session_id": resume_id, "run_dir": str(run_dir),
           "model_requested": a.model, "model_observed": None, "seconds": 0.0}
    t0 = time.time()
    p = subprocess.Popen(cmd, cwd=str(cwd), stdin=subprocess.PIPE, stdout=subprocess.PIPE,
                         stderr=subprocess.PIPE, text=True, env=env, start_new_session=True)
    try:
        stdout, stderr = p.communicate(prompt, timeout=a.timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(p.pid, signal.SIGKILL)  # whole process tree, not just the parent
        except OSError:
            pass
        stdout, stderr = p.communicate()
        res["error"] = "timed out after %ds (process tree killed)" % a.timeout
    res["seconds"] = round(time.time() - t0, 1)
    ev_file.write_text(stdout or "", encoding="utf-8")
    err_file.write_text(stderr or "", encoding="utf-8")
    info = parse_events(stdout or "")
    res["session_id"] = info["session_id"] or resume_id
    res["model_observed"] = observed_model(res["session_id"])
    if res["error"]:
        return res
    if p.returncode != 0:
        tail = (stderr or "").strip().splitlines()[-1:]
        detail = info["failed"] or (tail[0] if tail else "no detail")
        res["error"] = "codex exited %s: %s" % (p.returncode, detail[:300])
        return res
    if info["failed"]:
        res["error"] = "codex reported a failed turn: " + info["failed"]
        return res
    if not info["completed"]:
        res["error"] = "turn started but never completed (no turn.completed event)"
        return res
    try:
        raw = out.read_text(encoding="utf-8")
    except OSError:
        res["error"] = "codex produced no final message file"
        return res
    if not raw.strip():
        res["error"] = "codex returned an empty final message"
        return res
    try:
        verdict = json.loads(raw)
    except ValueError as e:
        res["error"] = "final message is not valid JSON (%s)" % e
        return res
    problems = check_verdict(verdict)
    if problems:
        res["error"] = "verdict rejected: " + "; ".join(problems)
        return res
    res["ok"], res["verdict"] = True, verdict
    return res


# ------------------------------------------------------------------------- prompts

CLAIM_BLOCK = """The {subject} CLAIMS the following. Attack each claim: find inputs, states,
orderings or missing steps under which it is false.
{claims}"""

NO_CLAIMS = """No claims were supplied. First extract the 3 to 6 guarantees the {subject} makes
(acceptance criteria, proof commands, security or trust statements), then attack those."""

VERDICT_RULES = """Your reply is machine-checked. Reply with ONE JSON object and nothing else:
  verdict: "approved" (no critical or major finding remains; minor findings may be listed),
           "revise" (at least one critical or major finding that an edit can fix),
           "blocked" ({blocked_what})
  summary: two sentences at most.
  findings: id (F1, F2, ...), severity (critical|major|minor), path ({path_hint}),
            evidence (the concrete failing scenario), fix (the minimal change).
  inspected: every file, section or command you actually read or ran.
  limitations: anything you could not check.
No praise. No style nits unless they hide a bug. Do not create, modify or delete any file."""


def claims_text(claims, subject):
    if not claims:
        return NO_CLAIMS.format(subject=subject)
    return CLAIM_BLOCK.format(subject=subject, claims="\n".join("%d. %s" % (i + 1, c) for i, c in enumerate(claims)))


def plan_prompt(plan_text, sha, claims, rnd, cap, prior):
    head = ("You are the independent cross-vendor reviewer of an implementation PLAN, before any code is written. "
            "You are read-only. The plan's author is a different AI vendor: do not assume its premises are true, "
            "check them against the repository in the working directory.\n\nRound %d of at most %d." % (rnd, cap))
    body = [head]
    if prior:
        body.append("PRIOR ROUND, your findings and the author's decisions. Re-check the plan below against them. "
                    "Accepted findings must now be fixed in the text. For rejected ones, judge the author's reason on its merits "
                    "and either withdraw the finding or restate it with sharper evidence:\n" + prior)
    body.append("THE PLAN (exact text, SHA256 %s):\n<<<PLAN\n%s\nPLAN>>>" % (sha, plan_text))
    body.append(claims_text(claims, "plan"))
    body.append("Then hunt beyond the claims:\n"
                "- Missing, wrong or mis-ordered steps; the riskiest unknown not proven first; steps that cannot be done as written "
                "(verify the files, APIs and commands the plan assumes actually exist).\n"
                "- Proof commands or acceptance checks that could not fail (they would pass on a broken build) or do not test the stated criterion.\n"
                "- Phantom mechanisms: any place the plan promises a guarantee, lock, check or fallback that no step builds or verifies.\n"
                "- Security, data-loss, payment or irreversible-action risk; unstated assumptions; scope beyond the goal.\n"
                "- Anything a builder with zero context could not execute from this text alone.")
    body.append(VERDICT_RULES.format(
        blocked_what="the plan cannot proceed as framed: a needed decision, access or fact is missing, or the goal contradicts itself; name it in a finding",
        path_hint="the plan section heading, or repo file:line"))
    return "\n\n".join(body)


def inspect_prompt(base_label, base_sha, names, claims, focus):
    shown = names[:200]
    listing = "\n".join("  " + n for n in shown) if shown else "  (none)"
    more = "" if len(names) <= 200 else "\n  ... and %d more; run `git ls-files --others --exclude-standard` for the full list" % (len(names) - 200)
    body = ["You are the independent cross-vendor reviewer of a finished change. You are read-only. "
            "The author is a different AI vendor: do not assume its code does what its comments or report say.",
            "WHAT TO REVIEW: everything that differs from base %s (%s). Run `git diff --stat %s` and `git diff %s` for tracked, staged "
            "and deleted files. NEW files are not in that diff, so read each of these in full:\n%s%s" % (base_label, base_sha[:12], base_sha, base_sha, listing, more)]
    if focus:
        body.append("Author's focus: " + focus)
    body.append(claims_text(claims, "change"))
    body.append("Then hunt beyond the claims: race conditions, unchecked error paths, security bypasses, resource leaks, "
                "tests that cannot fail, and any place a comment or design doc promises a mechanism the code does not actually implement.")
    body.append(VERDICT_RULES.format(
        blocked_what="the change cannot be judged or cannot be safe as framed; name why in a finding",
        path_hint="repo file:line"))
    return "\n\n".join(body)


# ------------------------------------------------------------------ plan sidecar

def sidecar_path(plan):
    return plan.with_suffix(".xreview.json")


def load_sidecar(sc, plan):
    if sc.is_file():
        try:
            return json.loads(sc.read_text(encoding="utf-8"))
        except ValueError:
            die(3, "%s is not valid JSON; fix or remove it" % sc)
    return {"version": 1, "plan": plan.name, "rounds": [], "arbitration": [], "approval": None}


def save_sidecar(sc, data):
    tmp = sc.with_name(sc.name + ".tmp")
    tmp.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    os.replace(str(tmp), str(sc))


def current_cycle(data):
    """A cycle is the rounds since the last approval. Returns (cycle_no, rounds_in_cycle)."""
    rounds = data["rounds"]
    if not rounds:
        return 1, []
    last = rounds[-1]
    cyc = last["cycle"] + (1 if last["verdict"] == "approved" else 0)
    return cyc, [r for r in rounds if r["cycle"] == cyc]


def prior_block(data, last):
    arb = {x["finding"]: x for x in data["arbitration"] if x["round"] == last["n"] and x["cycle"] == last["cycle"]}
    lines = []
    for f in last["findings"]:
        a = arb.get(f["id"])
        decision = "no decision logged" if not a else "%s: %s" % (a["decision"].upper(), a["reason"])
        lines.append("%s [%s] %s | %s\n    author: %s" % (f["id"], f["severity"], f["path"], f["evidence"][:400], decision))
    return "\n".join(lines)


def print_result(kind, res, rnd=None, cap=None):
    v = res["verdict"]
    counts = {s: sum(1 for f in v["findings"] if f["severity"] == s) for s in SEVERITIES}
    where = " round %d/%d" % (rnd, cap) if rnd else ""
    print("xreview %s:%s verdict=%s critical=%d major=%d minor=%d (%.0fs)" %
          (kind, where, v["verdict"].upper(), counts["critical"], counts["major"], counts["minor"], res["seconds"]))
    print("summary: " + v["summary"])
    for f in v["findings"]:
        print("- %s [%s] %s\n    evidence: %s\n    fix: %s" % (f["id"], f["severity"], f["path"], f["evidence"], f["fix"]))
    print("inspected: " + "; ".join(v["inspected"]))
    if v["limitations"]:
        print("limitations: " + "; ".join(v["limitations"]))
    print("reviewer session: %s | model requested: %s | observed: %s" %
          (res["session_id"], res["model_requested"] or "codex default", res["model_observed"] or "not recorded"))
    print("diagnostics: " + res["run_dir"])


# ---------------------------------------------------------------------- commands

def collect_claims(a):
    claims = list(a.claim or [])
    if a.claims_file:
        for ln in Path(a.claims_file).read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if ln and not ln.startswith("#"):
                claims.append(re.sub(r"^\d+[.)]\s*", "", ln))
    return claims


def cmd_plan(a):
    plan = Path(a.plan).resolve()
    if not plan.is_file():
        die(3, "plan file not found: %s" % plan)
    if plan.stat().st_size > MAX_PLAN_BYTES:
        die(3, "plan is over %d bytes; split it or review the section that matters" % MAX_PLAN_BYTES)
    root = git_root(plan.parent)
    cwd = Path(a.repo).resolve() if a.repo else Path(root or plan.parent)
    sc = sidecar_path(plan)
    data = load_sidecar(sc, plan)
    cyc, in_cycle = current_cycle(data)
    rnd = len(in_cycle) + 1
    sha = sha256_file(plan)

    if in_cycle:
        last = in_cycle[-1]
        if rnd > a.max_rounds:
            open_f = ["%s [%s] %s" % (f["id"], f["severity"], f["path"]) for f in last["findings"]]
            die(3, "round cap reached (%d). Do not keep looping: report the disagreement to the user with both positions. "
                   "Open findings from round %d: %s" % (a.max_rounds, last["n"], "; ".join(open_f) or "none"))
        arb = {x["finding"] for x in data["arbitration"] if x["round"] == last["n"] and x["cycle"] == cyc}
        missing = [f["id"] for f in last["findings"] if f["id"] not in arb]
        if missing:
            die(3, "arbitrate every finding of round %d before round %d (missing: %s). "
                   "Use: xreview.py arbitrate --plan %s --finding ID --decision accept|reject --reason \"...\"" %
                   (last["n"], rnd, ", ".join(missing), a.plan))
        rejected = any(x["decision"] == "reject" for x in data["arbitration"] if x["round"] == last["n"] and x["cycle"] == cyc)
        if sha == last["plan_sha256"] and not rejected:
            die(3, "the plan is unchanged since round %d and no finding was rejected: revise the plan first" % last["n"])

    preflight(a.codex_bin)
    base = head_or_empty(root) if root else None
    before = fingerprint(root, base)[0] if root else None
    prompt = plan_prompt(plan.read_text(encoding="utf-8"), sha, collect_claims(a), rnd, a.max_rounds,
                         prior_block(data, in_cycle[-1]) if in_cycle else "")
    resume = in_cycle[-1].get("session_id") if (in_cycle and not a.fresh) else None
    res = run_turn(a, cwd, prompt, "plan-" + plan.stem, resume_id=resume)
    resume_failed = False
    if resume and not res["ok"] and "timed out" not in (res["error"] or ""):
        resume_failed = True  # resume is a convenience; the prompt already carries the prior round
        res = run_turn(a, cwd, prompt, "plan-" + plan.stem)
    if not res["ok"]:
        print_failure("plan", res)
        sys.exit(2)

    after_sha = sha256_file(plan)
    after = fingerprint(root, base)[0] if root else None
    if after_sha != sha:
        die(4, "the plan was edited while the reviewer ran; verdict discarded (diagnostics: %s)" % res["run_dir"])
    if before != after:
        die(4, "repository files changed while the reviewer ran (reviewer write or concurrent edit); "
               "verdict discarded. Inspect with git status, revert if the reviewer wrote. Diagnostics: %s" % res["run_dir"])

    v = res["verdict"]
    data["rounds"].append({"n": rnd, "cycle": cyc, "at": now(), "plan_sha256": sha, "verdict": v["verdict"],
                           "findings": v["findings"], "session_id": res["session_id"], "resume_failed": resume_failed,
                           "model_requested": res["model_requested"], "model_observed": res["model_observed"],
                           "summary": v["summary"], "inspected": v["inspected"], "limitations": v["limitations"]})
    data["approval"] = None
    if v["verdict"] == "approved":
        data["approval"] = {"plan_sha256": sha, "round": rnd, "cycle": cyc, "at": now(), "session_id": res["session_id"]}
    save_sidecar(sc, data)
    print_result("plan", res, rnd, a.max_rounds)
    if resume_failed:
        print("note: resuming the reviewer session failed; this round ran in a fresh session with the prior findings in the prompt")
    if not before:
        print("note: plan is not inside a git repo, so the read-only tamper check was skipped")
    print("sidecar: " + str(sc))
    if v["verdict"] == "approved":
        print("APPROVAL RECORDED for plan sha256 %s. Editing the plan voids it; `xreview.py check --plan %s` re-verifies." % (sha[:16], a.plan))


def print_failure(kind, res):
    print("xreview %s: INVALID TURN: %s" % (kind, res["error"]), file=sys.stderr)
    print("diagnostics: %s (prompt.txt, events.jsonl, stderr.txt, result.json)" % res["run_dir"], file=sys.stderr)


def cmd_arbitrate(a):
    plan = Path(a.plan).resolve()
    sc = sidecar_path(plan)
    if not sc.is_file():
        die(3, "no review recorded for %s" % plan)
    data = load_sidecar(sc, plan)
    if not data["rounds"]:
        die(3, "no round to arbitrate")
    last = data["rounds"][-1]
    if a.finding not in {f["id"] for f in last["findings"]}:
        die(3, "finding %s is not in round %d (has: %s)" % (a.finding, last["n"], ", ".join(f["id"] for f in last["findings"]) or "none"))
    if not a.reason.strip():
        die(3, "a reason is required for accept and reject alike")
    data["arbitration"] = [x for x in data["arbitration"]
                           if not (x["round"] == last["n"] and x["cycle"] == last["cycle"] and x["finding"] == a.finding)]
    data["arbitration"].append({"round": last["n"], "cycle": last["cycle"], "finding": a.finding,
                                "decision": a.decision, "reason": a.reason.strip(), "at": now()})
    save_sidecar(sc, data)
    open_ids = [f["id"] for f in last["findings"]
                if not any(x["finding"] == f["id"] and x["round"] == last["n"] and x["cycle"] == last["cycle"] for x in data["arbitration"])]
    print("logged %s %s for round %d. Still undecided: %s" % (a.finding, a.decision, last["n"], ", ".join(open_ids) or "none"))


def resolve_base(root, base):
    if base.upper() == "EMPTY":
        return "EMPTY", EMPTY_TREE
    r = git_out(root, "rev-parse", "--verify", "-q", base + "^{commit}")
    if r.returncode != 0:
        die(3, "base %r is not a commit in this repo (use a commit sha, or EMPTY for a greenfield tree)" % base)
    return base, r.stdout.decode().strip()


def cmd_inspect(a):
    root = git_root(Path(a.repo or ".").resolve())
    if not root:
        die(3, "inspect needs a git repository (run `git init` first)")
    label, base_sha = resolve_base(root, a.base)
    preflight(a.codex_bin)
    before, names = fingerprint(root, base_sha)
    prompt = inspect_prompt(label, base_sha, names, collect_claims(a), a.focus)
    res = run_turn(a, root, prompt, "inspect-" + Path(root).name, ephemeral=True)
    if not res["ok"]:
        print_failure("inspect", res)
        sys.exit(2)
    after = fingerprint(root, base_sha)[0]
    if before != after:
        die(4, "the working tree changed while the reviewer ran (reviewer write or concurrent edit); verdict discarded. "
               "Run git status, revert any reviewer write, and re-run. Diagnostics: %s" % res["run_dir"])
    print_result("inspect", res)
    print("base: %s (%s) | untracked files covered: %d | tree fingerprint: %s" % (label, base_sha[:12], len(names), after[:16]))
    if a.record:
        rec = {"base": label, "base_sha": base_sha, "fingerprint": after, "untracked": len(names), "at": now(),
               "verdict": res["verdict"]["verdict"], "summary": res["verdict"]["summary"], "session_id": res["session_id"]}
        Path(a.record).write_text(json.dumps(rec, indent=2) + "\n", encoding="utf-8")
        print("record: %s (`xreview.py check --inspection %s` re-verifies; any later edit voids it)" % (a.record, a.record))


def cmd_check(a):
    if a.plan:
        plan = Path(a.plan).resolve()
        sc = sidecar_path(plan)
        if not plan.is_file() or not sc.is_file():
            print("NOT APPROVED: no plan or no review record"); sys.exit(1)
        ap = load_sidecar(sc, plan).get("approval")
        if not ap:
            print("NOT APPROVED: the latest round did not approve"); sys.exit(1)
        if sha256_file(plan) != ap["plan_sha256"]:
            print("NOT APPROVED: the plan changed after approval (approved sha %s). Re-review." % ap["plan_sha256"][:16]); sys.exit(1)
        print("APPROVED: plan sha256 %s approved in round %d on %s" % (ap["plan_sha256"][:16], ap["round"], ap["at"])); return
    rec = json.loads(Path(a.inspection).read_text(encoding="utf-8"))
    root = git_root(Path(a.repo).resolve())
    if not root:
        print("NOT APPROVED: not a git repo"); sys.exit(1)
    if rec["verdict"] != "approved":
        print("NOT APPROVED: the inspection verdict was %s" % rec["verdict"]); sys.exit(1)
    if fingerprint(root, rec["base_sha"])[0] != rec["fingerprint"]:
        print("NOT APPROVED: files changed since the inspection (including untracked ones). Re-inspect."); sys.exit(1)
    print("APPROVED: tree matches the inspected fingerprint %s (base %s)" % (rec["fingerprint"][:16], rec["base_sha"][:12]))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="xreview.py", description=__doc__.split("\n\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--repo", help="repo to review in (default: plan's repo / current dir)")
        p.add_argument("--claim", action="append", help="a guarantee to attack (repeatable)")
        p.add_argument("--claims-file", help="one claim per line")
        p.add_argument("--timeout", type=int, default=DEFAULT_TIMEOUT, help="seconds before the process tree is killed")
        p.add_argument("--model", help="requested model (default: Codex's own default, recorded as such)")
        p.add_argument("--effort", default="xhigh", help="model_reasoning_effort (default xhigh)")
        p.add_argument("--codex-bin", default=os.environ.get("JAH_XREVIEW_CODEX", "codex"))

    p = sub.add_parser("plan", help="review a plan before building")
    p.add_argument("--plan", required=True)
    p.add_argument("--max-rounds", type=int, default=DEFAULT_MAX_ROUNDS)
    p.add_argument("--fresh", action="store_true", help="do not resume the previous reviewer session")
    common(p)
    p.set_defaults(fn=cmd_plan)

    p = sub.add_parser("inspect", help="review a change since a base commit, untracked files included")
    p.add_argument("--base", required=True, help="commit-ish recorded before the build, or EMPTY for a greenfield tree")
    p.add_argument("--focus", help="one sentence on what the author most wants attacked")
    p.add_argument("--record", help="write a fingerprint record here so `check --inspection` can re-verify later")
    common(p)
    p.set_defaults(fn=cmd_inspect)

    p = sub.add_parser("check", help="re-verify a recorded approval")
    g = p.add_mutually_exclusive_group(required=True)
    g.add_argument("--plan")
    g.add_argument("--inspection")
    p.add_argument("--repo", default=".")
    p.set_defaults(fn=cmd_check)

    p = sub.add_parser("arbitrate", help="log accept or reject for a finding of the latest round")
    p.add_argument("--plan", required=True)
    p.add_argument("--finding", required=True)
    p.add_argument("--decision", required=True, choices=["accept", "reject"])
    p.add_argument("--reason", required=True)
    p.set_defaults(fn=cmd_arbitrate)

    a = ap.parse_args(argv)
    a.fn(a)


if __name__ == "__main__":
    main()
