#!/usr/bin/env python3
"""Tests for xreview.py. A fake `codex` binary stands in for the real CLI, so every
guard is proven offline: python3 test_xreview.py"""
import json
import os
import stat
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
XR = HERE / "xreview.py"
sys.path.insert(0, str(HERE))
import xreview  # noqa: E402

FAKE = r'''#!/usr/bin/env python3
import json, os, sys, time
args = sys.argv[1:]
if args[:2] == ["login", "status"]:
    print(os.environ.get("FAKE_LOGIN", "Logged in using ChatGPT")); sys.exit(0)
prompt = sys.stdin.read()
with open(os.environ["FAKE_LOG"], "a") as fh:
    fh.write(json.dumps({"args": args, "prompt": prompt, "cwd": os.getcwd(),
                         "has_api_key": "OPENAI_API_KEY" in os.environ}) + "\n")
if os.environ.get("FAKE_SLEEP"):
    time.sleep(float(os.environ["FAKE_SLEEP"]))
if os.environ.get("FAKE_TOUCH"):
    open(os.environ["FAKE_TOUCH"], "w").write("x")
if os.environ.get("FAKE_EDIT"):
    open(os.environ["FAKE_EDIT"], "a").write("\nedited mid review\n")
print(json.dumps({"type": "thread.started", "thread_id": "sess-123"}))
print(json.dumps({"type": "turn.started"}))
out = args[args.index("-o") + 1]
open(out, "w").write(os.environ.get("FAKE_VERDICT", ""))
if not os.environ.get("FAKE_NO_COMPLETE"):
    print(json.dumps({"type": "turn.completed", "usage": {}}))
'''

FINDING = {"id": "F1", "severity": "major", "path": "PLAN.md#step-2",
           "evidence": "step 2 assumes a file that does not exist", "fix": "create it first"}


def verdict(kind, findings=None, inspected=("PLAN.md",)):
    return json.dumps({"verdict": kind, "summary": "ok.", "findings": findings or [],
                       "inspected": list(inspected), "limitations": []})


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = Path(self.tmp.name)
        self.fake = t / "codex"
        self.fake.write_text(FAKE)
        self.fake.chmod(self.fake.stat().st_mode | stat.S_IEXEC)
        self.log = t / "fake.log"
        self.repo = t / "repo"
        self.repo.mkdir()
        self.git("init", "-q", ".")
        (self.repo / "PLAN.md").write_text("# Plan\n1. do it\n")
        (self.repo / "app.py").write_text("print(1)\n")
        self.git("add", "-A")
        self.git("-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
        self.base = self.git("rev-parse", "HEAD").strip()
        self.env = dict(os.environ, JAH_XREVIEW_CODEX=str(self.fake), FAKE_LOG=str(self.log),
                        JAH_XREVIEW_HOME=str(t / "state"))
        self.env.pop("FAKE_LOGIN", None)

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *a):
        return subprocess.run(["git", "-C", str(self.repo)] + list(a), capture_output=True, text=True, check=True).stdout

    def xr(self, *a, **env):
        e = dict(self.env, **env)
        return subprocess.run([sys.executable, str(XR)] + list(a), capture_output=True, text=True, env=e, cwd=str(self.repo))

    def calls(self):
        return [json.loads(x) for x in self.log.read_text().splitlines()] if self.log.exists() else []

    def plan(self, *extra, **env):
        return self.xr("plan", "--plan", str(self.repo / "PLAN.md"), *extra, **env)


class VerdictChecks(unittest.TestCase):
    def test_valid_shapes(self):
        self.assertEqual(xreview.check_verdict(json.loads(verdict("approved"))), [])
        self.assertEqual(xreview.check_verdict(json.loads(verdict("revise", [FINDING]))), [])
        self.assertEqual(xreview.check_verdict(json.loads(verdict("blocked", [dict(FINDING, severity="minor")]))), [])

    def test_rejections(self):
        bad = {
            "approved with a major finding": verdict("approved", [FINDING]),
            "revise with no finding": verdict("revise"),
            "revise with only minors": verdict("revise", [dict(FINDING, severity="minor")]),
            "approved but nothing inspected": verdict("approved", inspected=()),
            "blocked with no finding": verdict("blocked"),
        }
        for name, raw in bad.items():
            self.assertTrue(xreview.check_verdict(json.loads(raw)), name)
        extra = json.loads(verdict("approved"))
        extra["bonus"] = 1
        self.assertTrue(xreview.check_verdict(extra))
        self.assertTrue(xreview.check_verdict(json.loads(verdict("revise", [FINDING, FINDING]))))  # duplicate id
        self.assertTrue(xreview.check_verdict([]))


class PlanMode(Base):
    def test_full_loop_hash_bound_approval(self):
        r = self.plan(FAKE_VERDICT=verdict("revise", [FINDING]))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("verdict=REVISE", r.stdout)
        # round 2 refused until the finding is arbitrated
        r = self.plan(FAKE_VERDICT=verdict("approved"))
        self.assertEqual(r.returncode, 3)
        self.assertIn("arbitrate every finding", r.stderr)
        r = self.xr("arbitrate", "--plan", str(self.repo / "PLAN.md"), "--finding", "F1", "--decision", "accept", "--reason", "fair")
        self.assertEqual(r.returncode, 0, r.stderr)
        # plan unchanged and nothing rejected: refused
        r = self.plan(FAKE_VERDICT=verdict("approved"))
        self.assertEqual(r.returncode, 3)
        self.assertIn("unchanged", r.stderr)
        (self.repo / "PLAN.md").write_text("# Plan\n1. create the file\n2. do it\n")
        r = self.plan(FAKE_VERDICT=verdict("approved"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("APPROVAL RECORDED", r.stdout)
        self.assertEqual(self.xr("check", "--plan", str(self.repo / "PLAN.md")).returncode, 0)
        # the second round resumed the same reviewer session and stayed read-only
        second = self.calls()[-1]["args"]
        self.assertIn("resume", second)
        self.assertIn("sess-123", second)
        self.assertIn('sandbox_mode="read-only"', second)
        # editing the plan voids the approval
        (self.repo / "PLAN.md").write_text("# Plan\nsneaky edit\n")
        c = self.xr("check", "--plan", str(self.repo / "PLAN.md"))
        self.assertEqual(c.returncode, 1)
        self.assertIn("changed after approval", c.stdout)

    def test_round_cap_stops_the_loop(self):
        self.assertEqual(self.plan("--max-rounds", "1", FAKE_VERDICT=verdict("revise", [FINDING])).returncode, 0)
        self.xr("arbitrate", "--plan", str(self.repo / "PLAN.md"), "--finding", "F1", "--decision", "reject", "--reason", "plan is right")
        r = self.plan("--max-rounds", "1", FAKE_VERDICT=verdict("approved"))
        self.assertEqual(r.returncode, 3)
        self.assertIn("round cap reached", r.stderr)
        self.assertIn("report the disagreement", r.stderr)

    def test_rejected_finding_allows_a_pushback_round_on_unchanged_plan(self):
        self.plan(FAKE_VERDICT=verdict("revise", [FINDING]))
        self.xr("arbitrate", "--plan", str(self.repo / "PLAN.md"), "--finding", "F1", "--decision", "reject", "--reason", "step 2 exists in app.py")
        r = self.plan(FAKE_VERDICT=verdict("approved"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("step 2 exists in app.py", self.calls()[-1]["prompt"])  # the reviewer sees the author's reason

    def test_plan_edited_mid_review_is_void(self):
        r = self.plan(FAKE_VERDICT=verdict("approved"), FAKE_EDIT=str(self.repo / "PLAN.md"))
        self.assertEqual(r.returncode, 4)
        self.assertFalse((self.repo / "PLAN.xreview.json").exists())

    def test_reviewer_write_is_caught(self):
        r = self.plan(FAKE_VERDICT=verdict("approved"), FAKE_TOUCH="stray.txt")
        self.assertEqual(r.returncode, 4)
        self.assertIn("changed while the reviewer ran", r.stderr)

    def test_sandbox_and_billing_flags(self):
        self.plan(FAKE_VERDICT=verdict("approved"), OPENAI_API_KEY="sk-test-not-real")
        c = self.calls()[0]
        self.assertFalse(c["has_api_key"], "API key must be stripped so reviews stay on the flat-rate pool")
        for flag in ("--ignore-user-config", "--output-schema", "--json", "-"):
            self.assertIn(flag, c["args"])
        self.assertEqual(c["args"][c["args"].index("-s") + 1], "read-only")
        self.assertIn("<<<PLAN", c["prompt"])  # prompt travels on stdin, not argv
        self.assertNotIn("<<<PLAN", " ".join(c["args"]))

    def test_claims_reach_the_prompt(self):
        self.plan("--claim", "the migration is reversible", FAKE_VERDICT=verdict("approved"))
        self.assertIn("1. the migration is reversible", self.calls()[0]["prompt"])


class InvalidTurns(Base):
    def test_malformed_and_empty_and_unfinished(self):
        for name, env in {"not json": {"FAKE_VERDICT": "nope"}, "empty": {"FAKE_VERDICT": ""},
                          "hollow": {"FAKE_VERDICT": verdict("approved", inspected=())},
                          "unfinished": {"FAKE_VERDICT": verdict("approved"), "FAKE_NO_COMPLETE": "1"}}.items():
            r = self.plan(**env)
            self.assertEqual(r.returncode, 2, name)
            self.assertFalse((self.repo / "PLAN.xreview.json").exists(), name)

    def test_timeout_kills_the_tree_and_fails_fast(self):
        t0 = time.time()
        r = self.plan("--timeout", "2", FAKE_SLEEP="60", FAKE_VERDICT=verdict("approved"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("timed out", r.stderr)
        self.assertLess(time.time() - t0, 20)

    def test_wrong_login_is_refused(self):
        r = self.plan(FAKE_LOGIN="Logged in using an API key", FAKE_VERDICT=verdict("approved"))
        self.assertEqual(r.returncode, 2)
        self.assertIn("ChatGPT", r.stderr)
        self.assertEqual(self.calls(), [])


class InspectMode(Base):
    def test_covers_untracked_staged_and_deleted_files(self):
        (self.repo / "brand_new.py").write_text("x = 1\n")          # untracked
        (self.repo / "staged.py").write_text("y = 2\n")
        self.git("add", "staged.py")                                  # staged
        (self.repo / "app.py").unlink()                               # deleted
        r = self.xr("inspect", "--base", self.base, FAKE_VERDICT=verdict("revise", [FINDING]))
        self.assertEqual(r.returncode, 0, r.stderr)
        p = self.calls()[0]["prompt"]
        self.assertIn("brand_new.py", p)
        self.assertIn(self.base, p)
        self.assertIn("--ephemeral", self.calls()[0]["args"])
        self.assertIn("untracked files covered: 1", r.stdout)

    def test_greenfield_base_is_supported(self):
        r = self.xr("inspect", "--base", "EMPTY", FAKE_VERDICT=verdict("approved"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn(xreview.EMPTY_TREE[:12], self.calls()[0]["prompt"])

    def test_bad_base_refused(self):
        self.assertEqual(self.xr("inspect", "--base", "nosuchref", FAKE_VERDICT=verdict("approved")).returncode, 3)

    def test_tree_change_mid_inspection_discards_verdict(self):
        r = self.xr("inspect", "--base", self.base, FAKE_VERDICT=verdict("approved"), FAKE_TOUCH="sneaky.py")
        self.assertEqual(r.returncode, 4)
        self.assertNotIn("verdict=", r.stdout)

    def test_record_is_voided_by_later_edit_including_untracked(self):
        (self.repo / "brand_new.py").write_text("x = 1\n")
        rec = Path(self.tmp.name) / "inspection.json"
        r = self.xr("inspect", "--base", self.base, "--record", str(rec), FAKE_VERDICT=verdict("approved"))
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.xr("check", "--inspection", str(rec)).returncode, 0)
        (self.repo / "brand_new.py").write_text("x = 2\n")
        self.assertEqual(self.xr("check", "--inspection", str(rec)).returncode, 1)


if __name__ == "__main__":
    unittest.main(verbosity=1)
