"""Uses files the sibling skills really wrote (client.json from intake, kpis.json, brief.json), copied into tests/fixtures."""
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "ad_package.py"
FIX = HERE / "fixtures"
TEMPLATE = HERE.parent / "templates" / "ad-package.example.json"


class RealFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.c = self.tmp / "c"
        shutil.copytree(FIX, self.c)
        brief = json.loads((self.c / "brief.json").read_text())
        for i in brief["ideas"]:
            for f in ("1x1.png", "4x5.png", "9x16.png", "video.mp4"):
                p = self.c / "creative" / i["id"] / f
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"x")
        pkg = json.loads(TEMPLATE.read_text())
        pkg["ads"] = []
        (self.c / "launch").mkdir()
        self.pkg = self.c / "launch" / "ad-package.json"
        self.pkg.write_text(json.dumps(pkg))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_py(self, *a):
        return subprocess.run([sys.executable, str(SCRIPT), *map(str, a)], capture_output=True, text=True)

    def fill(self):
        return self.run_py("fill-ads", self.pkg, "--client", self.c, "--url", "https://brightsmile.example.com/whitening", "--campaign-slug", "whitening-leads", "--adset-slug", "broad-us")

    def test_only_approved_ideas_become_ads_and_commands_are_paused(self):
        r = self.fill()
        self.assertEqual(r.returncode, 0, r.stdout)
        brief = json.loads((self.c / "brief.json").read_text())
        approved = [i["id"] for i in brief["ideas"] if i["status"] == "approved"]
        self.assertGreater(len(approved), 0)
        self.assertEqual([a["idea"] for a in json.loads(self.pkg.read_text())["ads"]], approved)
        self.assertEqual(self.run_py("validate", self.pkg, "--client", self.c).returncode, 0)
        r = self.run_py("commands", self.pkg, "--client", self.c)
        self.assertEqual(r.returncode, 0, r.stdout)
        text = (self.c / "launch" / "draft-commands.md").read_text()
        self.assertNotIn("ACTIVE", text)
        self.assertIn("--call-to-action BOOK_TRAVEL", text)

    def test_a_dropped_or_changed_idea_cannot_go_in_the_package(self):
        self.fill()
        pkg = json.loads(self.pkg.read_text())
        brief = json.loads((self.c / "brief.json").read_text())
        dropped = next(i["id"] for i in brief["ideas"] if i["status"] == "dropped")
        pkg["ads"][0]["idea"] = dropped
        self.pkg.write_text(json.dumps(pkg))
        r = self.run_py("validate", self.pkg, "--client", self.c)
        self.assertEqual(r.returncode, 1)
        self.assertIn("Only approved ideas", r.stdout)

    def test_offer_score_is_read_as_written_by_the_brief_skill(self):
        self.fill()
        brief = json.loads((self.c / "brief.json").read_text())
        brief["offer_score"]["parts"]["proof"]["score"] = 0
        brief["offer_score"]["weakest"] = "proof"
        brief["offer_score"]["total"] = 3
        (self.c / "brief.json").write_text(json.dumps(brief))
        r = self.run_py("validate", self.pkg, "--client", self.c)
        self.assertEqual(r.returncode, 0)
        self.assertIn("offer score is 3 of 4", r.stdout)
        self.assertIn("proof", r.stdout)

    def test_zero_approved_ideas_fails(self):
        brief = json.loads((self.c / "brief.json").read_text())
        for i in brief["ideas"]:
            i["status"] = "proposed"
        (self.c / "brief.json").write_text(json.dumps(brief))
        self.assertEqual(self.fill().returncode, 1)

    def test_kpis_target_is_used_when_the_package_has_none(self):
        self.fill()
        pkg = json.loads(self.pkg.read_text())
        del pkg["economics"]
        self.pkg.write_text(json.dumps(pkg))
        r = self.run_py("validate", self.pkg, "--client", self.c)
        self.assertEqual(r.returncode, 0)
        self.assertIn("results a week", r.stdout)


if __name__ == "__main__":
    unittest.main()
