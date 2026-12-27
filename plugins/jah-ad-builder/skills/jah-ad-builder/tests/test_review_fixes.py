"""Review fixes: unsafe values in commands (F5), a create sent with no id recorded (F6), one checked ad account (F7)."""
import copy
import json
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPT = HERE.parent / "scripts" / "ad_package.py"
sys.path.insert(0, str(HERE.parent / "scripts"))
import ad_package as ap  # noqa: E402

EXAMPLE = json.loads((HERE.parent / "templates" / "ad-package.example.json").read_text())
ACCOUNT = EXAMPLE["ids"]["ad_account_id"]
OWN = {"schema": 1, "type": "own", "key": "north-loop-yoga", "name": "North Loop Yoga Club",
       "offer": {"what": "Online yoga membership", "price": "$25 a month"}, "budget": {"monthly": 900, "approver": ""}}


def run(*args):
    return subprocess.run([sys.executable, str(SCRIPT), *map(str, args)], capture_output=True, text=True)


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "advertiser.json").write_text(json.dumps(OWN))
        for a in EXAMPLE["ads"]:
            for f in a["files"].values():
                p = self.tmp / f
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"x")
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

    def commands(self):
        return run("commands", self.write(), "--folder", self.tmp)

    def creates(self):
        data = json.loads((self.tmp / "launch" / "draft-commands.json").read_text())
        return [s for s in data["steps"] if s["level"] != "check"]


class F5UnsafeValues(Base):
    def test_billing_event_with_a_shell_operator_is_refused(self):
        self.pkg["ad_set"]["billing_event"] = "IMPRESSIONS; id"
        self.assertTrue(any("billing_event must be one of" in e for e in self.errs()))
        r = self.commands()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertFalse((self.tmp / "launch" / "draft-commands.json").exists())

    def test_other_word_fields_are_checked_against_their_list(self):
        for where, key, bad in (("campaign", "objective", "OUTCOME_LEADS && id"), ("ad_set", "custom_event_type", "LEAD|id")):
            pkg = copy.deepcopy(EXAMPLE)
            pkg[where][key] = bad
            err, _ = ap.check(pkg, self.tmp)
            self.assertTrue(any(f"{where}.{key} must be one of" in e for e in err), (key, err))
        pkg = copy.deepcopy(EXAMPLE)
        pkg["ad_set"]["daily_budget_cents"] = "5000; id"
        self.assertTrue(any("whole number of cents" in e for e in ap.check(pkg, self.tmp)[0]))
        pkg = copy.deepcopy(EXAMPLE)
        pkg["ids"]["page_id"] = "111 ; id"
        self.assertTrue(any("ids.page_id must be digits only" in e for e in ap.check(pkg, self.tmp)[0]))

    def test_a_name_with_quotes_and_a_semicolon_stays_one_argument(self):
        bad = 'It\'s "new"; rm -rf x | $(id) `id`'
        self.pkg["campaign"]["name"] = bad
        self.pkg["ad_set"]["name"] = bad
        steps, _ = ap.build_steps(self.pkg, self.tmp)
        ap.assert_all_paused(steps)
        for s in steps[:2]:
            words = shlex.split(s["command"])
            self.assertEqual(words[words.index("--name") + 1], bad)
            self.assertNotIn("id`", words)

    def test_every_word_value_in_a_command_is_quoted(self):
        steps, _ = ap.build_steps(self.pkg, self.tmp)
        for s in steps:
            self.assertEqual(shlex.join(shlex.split(s["command"])), s["command"].replace("<", "'<").replace(">", ">'")
                             if "<" in s["command"] else s["command"])

    def test_the_last_check_refuses_an_unquoted_operator(self):
        steps = [{"n": 1, "command": f"jah-meta --account {ACCOUNT} adset create --billing-event IMPRESSIONS; id --status PAUSED"}]
        with self.assertRaises(SystemExit):
            ap.assert_all_paused(steps)


class F6SentWithNoId(Base):
    def test_second_run_prints_no_create_and_names_the_lookup(self):
        self.assertEqual(self.commands().returncode, 0)
        rec = ap.read_record(ap.workspace(self.tmp))
        self.assertEqual(rec["campaign"][self.pkg["campaign"]["name"]]["status"], ap.PENDING)
        before = (self.tmp / "launch" / "draft-commands.json").read_text()
        r = self.commands()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("no id was recorded", r.stdout)
        for res in ("campaign", "adset", "creative", "ad"):
            self.assertNotIn(f"{res} create", r.stdout)
        self.assertIn(f"jah-meta --account {ACCOUNT} campaign list --fields id,name,status", r.stdout)
        self.assertIn(repr(self.pkg["campaign"]["name"]), r.stdout)
        self.assertIn("--not-created", r.stdout)
        self.assertNotEqual((self.tmp / "launch" / "draft-commands.json").read_text(), before)
        saved = json.loads((self.tmp / "launch" / "draft-commands.json").read_text())
        self.assertEqual(saved["steps"], [])
        md = (self.tmp / "launch" / "draft-commands.md").read_text()
        self.assertTrue(md.startswith("# BLOCKED"))
        for text in (md, json.dumps(saved)):
            for res in ("campaign", "adset", "creative", "ad"):
                self.assertNotIn(f"{res} create", text)
            self.assertIn("campaign list", text)
            self.assertIn("--not-created", text)
            self.assertIn("--id <the id>", text)

    def test_every_draft_with_creates_says_run_once_then_record(self):
        self.assertEqual(self.commands().returncode, 0)
        md = (self.tmp / "launch" / "draft-commands.md").read_text()
        self.assertIn("Run each create once, then record its id", md.split("\n1. ")[0])

    def test_not_created_brings_the_create_back(self):
        self.assertEqual(self.commands().returncode, 0)
        f = self.write()
        names = [("campaign", self.pkg["campaign"]["name"]), ("ad_set", self.pkg["ad_set"]["name"])] + \
            [(lv, a["name"]) for a in self.pkg["ads"] for lv in ("creative", "ad")]
        for level, name in names:
            r = run("record", f, "--folder", self.tmp, "--level", level, "--name", name, "--not-created")
            self.assertEqual(r.returncode, 0, r.stdout)
        r = self.commands()
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("campaign create", json.dumps(self.creates()))

    def test_a_recorded_id_never_brings_the_create_back(self):
        self.assertEqual(self.commands().returncode, 0)
        f = self.write()
        name = self.pkg["campaign"]["name"]
        self.assertEqual(run("record", f, "--folder", self.tmp, "--level", "campaign", "--name", name, "--id", "120000000000011").returncode, 0)
        r = run("record", f, "--folder", self.tmp, "--level", "campaign", "--name", name, "--not-created")
        self.assertNotEqual(r.returncode, 0)
        for level, nm in [("ad_set", self.pkg["ad_set"]["name"])] + [(lv, a["name"]) for a in self.pkg["ads"] for lv in ("creative", "ad")]:
            run("record", f, "--folder", self.tmp, "--level", level, "--name", nm, "--not-created")
        r = self.commands()
        self.assertEqual(r.returncode, 0, r.stdout)
        text = json.dumps(self.creates())
        self.assertNotIn("campaign create", text)
        self.assertIn("120000000000011", text)

    def test_a_held_lock_stops_a_second_run(self):
        lock = Path(str(ap.record_file(ap.workspace(self.tmp))) + ".lock")
        lock.parent.mkdir(parents=True, exist_ok=True)
        lock.write_text("123")
        r = self.commands()
        self.assertEqual(r.returncode, 1)
        self.assertIn("another run is using the build record", r.stdout)
        self.assertFalse((self.tmp / "launch" / "draft-commands.json").exists())
        self.assertTrue(lock.exists())
        lock.unlink()
        self.assertEqual(self.commands().returncode, 0)
        self.assertFalse(lock.exists())


class F7OneAccount(Base):
    def test_package_account_and_env_account_disagree_stops(self):
        (self.tmp / ".env").write_text("META_AD_ACCOUNT_ID=act_999999999\n")
        r = self.commands()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("ad account mismatch", r.stdout)
        self.assertIn(f"ad-package.json ids.ad_account_id says {ACCOUNT}", r.stdout)
        self.assertRegex(r.stdout, r"META_AD_ACCOUNT_ID in \S*\.env says act_999999999")
        self.assertFalse((self.tmp / "launch" / "draft-commands.json").exists())

    def test_two_env_files_that_disagree_stop(self):
        self.pkg["ids"].pop("ad_account_id")
        ads = self.tmp / "marketing" / "ads"
        (self.tmp / "advertiser.json").unlink()
        ads.mkdir(parents=True)
        (ads / "advertiser.json").write_text(json.dumps(OWN))
        for a in EXAMPLE["ads"]:
            for f in a["files"].values():
                p = ads / f
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"x")
        (ads / ".env").write_text("META_AD_ACCOUNT_ID=act_300000000000003\n")
        (self.tmp / ".env").write_text("META_AD_ACCOUNT_ID=act_999999999\n")
        ws = ap.workspace(ads)
        self.assertEqual(len({e for e in ap.env_files(ws) if e.exists()}), 2)
        problem = ap.account_problem(self.pkg, ws, ap.facts(ws))
        self.assertIn("ad account mismatch", problem)
        self.assertIn("act_300000000000003", problem)
        self.assertIn("act_999999999", problem)

    def test_one_env_file_with_two_lines_that_disagree_stops(self):
        (self.tmp / ".env").write_text(f"META_AD_ACCOUNT_ID={ACCOUNT}\nMETA_AD_ACCOUNT_ID=act_999999999\n")
        r = self.commands()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("act_999999999", r.stdout)

    def test_two_advertiser_fields_that_disagree_stop(self):
        adv = dict(OWN, ad_account_id=ACCOUNT, access={"ad_account": {"id": "act_999999999"}})
        (self.tmp / "advertiser.json").write_text(json.dumps(adv))
        r = self.commands()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn(f"advertiser.json ad_account_id says {ACCOUNT}", r.stdout)
        self.assertIn("advertiser.json access.ad_account.id says act_999999999", r.stdout)

    def test_act_prefix_and_bare_number_are_the_same_account(self):
        (self.tmp / ".env").write_text("META_AD_ACCOUNT_ID=" + ACCOUNT.removeprefix("act_") + "\n")
        adv = dict(OWN, ids={"ad_account_id": ACCOUNT.removeprefix("act_")})
        (self.tmp / "advertiser.json").write_text(json.dumps(adv))
        r = self.commands()
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_build_record_account_disagreeing_stops(self):
        rec = self.tmp / "launch" / "build-record.json"
        rec.parent.mkdir(parents=True, exist_ok=True)
        rec.write_text(json.dumps({"ad_account_id": "act_999999999"}))
        r = self.commands()
        self.assertEqual(r.returncode, 1, r.stdout)
        self.assertIn("build-record.json says act_999999999", r.stdout)

    def test_every_printed_command_carries_the_checked_account(self):
        r = self.commands()
        self.assertEqual(r.returncode, 0, r.stdout)
        data = json.loads((self.tmp / "launch" / "draft-commands.json").read_text())
        self.assertEqual(data["ad_account_id"], ACCOUNT)
        for s in data["steps"]:
            self.assertEqual(shlex.split(s["command"])[:3], ["jah-meta", "--account", ACCOUNT], s["command"])

    def test_a_command_without_the_account_is_refused(self):
        with self.assertRaises(SystemExit):
            ap.assert_all_paused([{"n": 1, "command": "jah-meta campaign create --name x --objective OUTCOME_LEADS --status PAUSED"}])


if __name__ == "__main__":
    unittest.main()
