"""Own business, old client folders, the rules.md defaults and the launch guards."""
import copy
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
sys.path.insert(0, str(HERE.parent / "scripts"))
import ad_package as ap  # noqa: E402

EXAMPLE = json.loads((HERE.parent / "templates" / "ad-package.example.json").read_text())
BATCH = "2026-01-05-first-test"
OWN = {
    "schema": 1, "type": "own", "key": "north-loop-yoga", "name": "North Loop Yoga Club",
    "business_type": "creator, community or membership",
    "offer": {"what": "Online yoga membership", "price": "$25 a month", "proof": ["212 members (counted 2026-01-05)"]},
    "budget": {"monthly": 900, "approver": ""},
}


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)


def touch(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")


class OwnBusinessStaged(unittest.TestCase):
    """A new own-business folder: advertiser.json, staged layout, no client anywhere."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.ads = self.tmp / "marketing" / "ads"
        for stage in ("1-research", f"2-creative/{BATCH}", "3-launches", "4-reports"):
            (self.ads / stage).mkdir(parents=True)
        (self.ads / "advertiser.json").write_text(json.dumps(OWN))
        shutil.copy(FIX / "brief.json", self.ads / "2-creative" / BATCH / "brief.json")
        shutil.copy(FIX / "kpis.json", self.ads / "1-research" / "kpis.json")
        brief = json.loads((FIX / "brief.json").read_text())
        for i in brief["ideas"]:
            for f in ("1x1.png", "4x5.png", "9x16.png", "video.mp4"):
                touch(self.ads / "2-creative" / BATCH / "drafts" / i["id"] / f)
        pkg = copy.deepcopy(EXAMPLE)
        pkg.pop("client_key", None)
        pkg["key"] = "north-loop-yoga"
        pkg["approval"] = {"covers": "build, switched off", "by": "you", "date": "2026-01-05"}
        pkg["ads"] = []
        self.pkg = self.ads / "3-launches" / "ad-package.json"
        self.pkg.write_text(json.dumps(pkg))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_fill_validate_and_commands_use_the_staged_homes_and_say_you(self):
        r = run("fill-ads", self.pkg, "--folder", self.tmp, "--url", "https://yoga.example.com/join",
                "--campaign-slug", "join", "--adset-slug", "broad-us")
        self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
        pkg = json.loads(self.pkg.read_text())
        self.assertTrue(pkg["ads"][0]["files"]["4x5"].startswith(f"2-creative/{BATCH}/drafts/"))
        r = run("validate", self.pkg, "--folder", self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Approver: you", r.stdout)
        self.assertIn("Defaults used: the skill defaults", r.stdout)
        r = run("commands", self.pkg, "--folder", self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout)
        md = (self.ads / "3-launches" / "draft-commands.md").read_text()
        self.assertIn("you say yes, in this chat", md)
        self.assertIn("north-loop-yoga", md)
        self.assertNotIn("client", (md + r.stdout).lower())

    def test_no_kpis_still_runs_with_a_plain_warning(self):
        (self.ads / "1-research" / "kpis.json").unlink()
        run("fill-ads", self.pkg, "--folder", self.tmp, "--url", "https://yoga.example.com/join", "--campaign-slug", "join", "--adset-slug", "broad-us")
        pkg = json.loads(self.pkg.read_text())
        del pkg["economics"]
        self.pkg.write_text(json.dumps(pkg))
        r = run("validate", self.pkg, "--folder", self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("no stop rule", r.stdout)


class OldClientFolder(unittest.TestCase):
    """An old flat folder with only client.json behaves as before, and names the client's approver."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.c = self.tmp / "c"
        shutil.copytree(FIX, self.c)
        for a in EXAMPLE["ads"]:
            for f in a["files"].values():
                touch(self.c / f)
        self.pkg = self.c / "launch" / "ad-package.json"
        self.pkg.parent.mkdir()
        pkg = copy.deepcopy(EXAMPLE)
        self.pkg.write_text(json.dumps(pkg))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_client_json_folder_still_works(self):
        r = run("commands", self.pkg, "--client", self.c)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Facts: client.json", r.stdout)
        md = (self.c / "launch" / "draft-commands.md").read_text()
        self.assertIn("Dr. Lee says yes", md)


class Defaults(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "advertiser.json").write_text(json.dumps(OWN))
        for a in EXAMPLE["ads"]:
            for f in a["files"].values():
                touch(self.tmp / f)
        self.pkg = copy.deepcopy(EXAMPLE)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def check(self):
        return ap.check(self.pkg, self.tmp)

    def test_35_character_headline_passes_with_a_note(self):
        self.pkg["ads"][0]["headlines"] = ["x" * 35]
        err, warn = self.check()
        self.assertEqual(err, [])
        self.assertTrue(any("35 characters" in w and "not a fail" in w for w in warn))

    def test_45_character_headline_fails_by_default(self):
        self.pkg["ads"][0]["headlines"] = ["x" * 45]
        err, _ = self.check()
        self.assertTrue(any("45 characters, over 40" in e for e in err))

    def test_rules_md_raises_the_headline_limit_and_says_so(self):
        (self.tmp / "rules.md").write_text("# Rules\n\n## Defaults changed\n\n- Headline max characters: 50\n")
        self.pkg["ads"][0]["headlines"] = ["x" * 45]
        err, _ = self.check()
        self.assertEqual(err, [])
        f = self.tmp / "launch" / "ad-package.json"
        f.parent.mkdir()
        f.write_text(json.dumps(self.pkg))
        r = run("validate", f, "--folder", self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("rules.md changed: headline_max_chars", r.stdout)

    def test_dash_fails_by_default_and_rules_md_can_allow_it(self):
        self.pkg["ads"][0]["headlines"] = ["Fast " + chr(8212) + " easy"]
        self.assertTrue(any("dash" in e for e in self.check()[0]))
        (self.tmp / "rules.md").write_text("- Dashes allowed: yes\n")
        self.assertEqual(self.check()[0], [])

    def test_hype_word_is_a_note(self):
        self.pkg["ads"][0]["primary_texts"] = ["Unlock whiter teeth in 1 visit."]
        err, warn = self.check()
        self.assertEqual(err, [])
        self.assertTrue(any("hype word unlock" in w for w in warn))


class LaunchGuards(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "advertiser.json").write_text(json.dumps(OWN))
        for a in EXAMPLE["ads"]:
            for f in a["files"].values():
                touch(self.tmp / f)
        self.pkg = copy.deepcopy(EXAMPLE)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def write(self):
        f = self.tmp / "launch" / "ad-package.json"
        f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps(self.pkg))
        return f

    def errs(self):
        return ap.check(self.pkg, self.tmp)[0]

    def test_account_mismatch_with_advertiser_json_stops(self):
        adv = dict(OWN, access={"ad_account": {"id": "act_999999999"}})
        (self.tmp / "advertiser.json").write_text(json.dumps(adv))
        self.assertTrue(any("ad account mismatch" in e for e in self.errs()))
        r = run("commands", self.write(), "--folder", self.tmp)
        self.assertEqual(r.returncode, 1)
        self.assertFalse((self.tmp / "launch" / "draft-commands.md").exists())

    def test_account_check_compares_the_live_account(self):
        f = self.write()
        self.assertEqual(run("account-check", f, "--folder", self.tmp, "--account", "act_300000000000003").returncode, 0)
        r = run("account-check", f, "--folder", self.tmp, "--account", "act_111")
        self.assertEqual(r.returncode, 1)
        self.assertIn("mismatch", r.stdout)

    def test_missing_account_fails(self):
        del self.pkg["ids"]["ad_account_id"]
        self.assertTrue(any("ids.ad_account_id is missing" in e for e in self.errs()))

    def test_second_run_after_recording_builds_nothing_new(self):
        f = self.write()
        self.assertEqual(run("commands", f, "--folder", self.tmp).returncode, 0)
        n = 1000001
        for level, name in [("campaign", self.pkg["campaign"]["name"]), ("ad_set", self.pkg["ad_set"]["name"])] + \
                [(lv, a["name"]) for a in self.pkg["ads"] for lv in ("creative", "ad")]:
            r = run("record", f, "--folder", self.tmp, "--level", level, "--name", name, "--id", n)
            self.assertEqual(r.returncode, 0, r.stdout)
            n += 1
        r = run("commands", f, "--folder", self.tmp)
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("Nothing new to build", r.stdout)
        data = json.loads((self.tmp / "launch" / "draft-commands.json").read_text())
        self.assertEqual([s["level"] for s in data["steps"]], ["check"])
        self.assertIn("1000002", data["steps"][0]["command"])

    def test_partly_built_retry_reuses_recorded_ids(self):
        rec = ap.read_record(ap.workspace(self.tmp))
        self.assertEqual(rec["ads"], {})
        ws = ap.workspace(self.tmp)
        ap.add_record(ws, "campaign", self.pkg["campaign"]["name"], "120000000000011")
        steps, _ = ap.build_steps(self.pkg, self.tmp)
        self.assertNotIn("campaign", [s["level"] for s in steps])
        self.assertIn("--campaign-id 120000000000011", steps[0]["command"])

    def test_worldwide_and_exclude_only_audiences_fail(self):
        self.pkg["ad_set"]["countries"] = []
        self.pkg["ad_set"]["excluded_countries"] = ["RU"]
        self.assertTrue(any("only countries to leave out" in e for e in self.errs()))
        self.pkg["ad_set"]["countries"] = ["worldwide"]
        self.assertTrue(any("2-letter country codes" in e for e in self.errs()))

    def test_start_time_is_required_and_sent(self):
        steps, _ = ap.build_steps(self.pkg, self.tmp)
        self.assertIn("--start-time", steps[1]["command"])
        del self.pkg["ad_set"]["start_time"]
        self.assertTrue(any("start_time is missing" in e for e in self.errs()))

    def test_yes_for_the_sheet_only_refuses_to_build(self):
        self.pkg["approval"]["covers"] = "build sheet only"
        self.assertEqual(self.errs(), [])
        r = run("commands", self.write(), "--folder", self.tmp)
        self.assertEqual(r.returncode, 1)
        self.assertIn("REFUSED", r.stdout)
        self.assertFalse((self.tmp / "launch" / "draft-commands.json").exists())

    def test_a_yes_cannot_cover_switching_on(self):
        self.pkg["approval"]["covers"] = "build and switch on"
        self.assertTrue(any("separate, named yes" in e for e in self.errs()))

    def test_winner_is_copied_by_reusing_its_creative_id(self):
        self.pkg["ads"][0]["reuse_creative_id"] = "120000000000077"
        steps, _ = ap.build_steps(self.pkg, self.tmp)
        self.assertEqual([s["level"] for s in steps].count("creative"), 1)
        self.assertTrue(any("--creative-id 120000000000077" in s["command"] for s in steps))

    def test_structure_notes(self):
        _, warn = ap.check(self.pkg, self.tmp)
        self.assertTrue(any("3 to 5 ads" in w for w in warn))
        self.pkg["ad_set"]["daily_budget_cents"] = 1000
        self.pkg["economics"]["target_cost_per_result"] = 45
        _, warn = ap.check(self.pkg, self.tmp)
        self.assertTrue(any("Cut the number of ad sets" in w for w in warn))
        self.pkg["ad_set"]["daily_budget_cents"] = 20000
        _, warn = ap.check(self.pkg, self.tmp)
        self.assertTrue(any("afford to lose" in w for w in warn))


if __name__ == "__main__":
    unittest.main()
