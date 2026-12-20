"""Builds the page from files the sibling skills really wrote (intake, kpis, brief), copied into tests/fixtures."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
FIX = HERE / "fixtures"


class RealFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copytree(FIX, self.tmp / "c")
        self.c = self.tmp / "c"

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_py(self, *a):
        return subprocess.run([sys.executable, *map(str, a)], capture_output=True, text=True)

    def test_builds_from_real_client_kpis_and_brief(self):
        r = self.run_py(SCRIPTS / "build_plan.py", "--client", self.c, "--offline")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        html = (self.c / "plan" / "offline" / "index.html").read_text()
        brief = json.loads((self.c / "brief.json").read_text())
        for idea in brief["ideas"]:
            for key in ("primary_texts", "headlines", "descriptions"):
                for text in idea["copy"][key]:
                    self.assertIn(text.replace("$", "$"), html.replace("&#x27;", "'").replace("&amp;", "&"), f"{idea['id']} {key}")
        self.assertNotIn("rule_source", html)
        kp = json.loads((self.c / "kpis.json").read_text())
        self.assertIn(kp["benchmarks"][0]["source"], html)

    def test_export_writes_only_statuses_the_brief_checker_knows(self):
        answers = self.tmp / "a.json"
        answers.write_text(json.dumps({"records": [
            {"type": "idea", "id": "i01", "choice": "yes", "note": "", "at": "2026-12-20T10:00:00Z"},
            {"type": "idea", "id": "i02", "choice": "change", "note": "Say 30 days", "at": "2026-12-20T10:01:00Z"},
            {"type": "idea", "id": "i03", "choice": "no", "note": "", "at": "2026-12-20T10:02:00Z"},
        ]}))
        r = self.run_py(SCRIPTS / "export_answers.py", "--client", self.c, "--from-file", answers)
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        got = {i["id"]: i["status"] for i in json.loads((self.c / "brief.json").read_text())["ideas"]}
        self.assertEqual((got["i01"], got["i02"], got["i03"]), ("approved", "change", "dropped"))
        self.assertTrue(set(got.values()) <= {"proposed", "approved", "change", "dropped"})

    def test_real_kpis_with_extra_keys_and_lowercase_goal_are_accepted(self):
        kp = json.loads((self.c / "kpis.json").read_text())
        self.assertIn("profit_per_customer", kp)
        self.assertEqual(kp["goal_event"], "lead")
        self.assertEqual(self.run_py(SCRIPTS / "build_plan.py", "--client", self.c, "--offline").returncode, 0)


if __name__ == "__main__":
    unittest.main()
