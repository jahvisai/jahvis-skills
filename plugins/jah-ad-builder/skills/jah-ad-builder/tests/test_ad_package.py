import copy
import json
import re
import shlex
from shlex import quote as q
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import ad_package as ap  # noqa: E402

EXAMPLE = json.loads((HERE.parent / "templates" / "ad-package.example.json").read_text())
NASTY = ["x --status ACTIVE", "a; rm -rf /", "$(whoami)", "`id`", "it's \"quoted\"", "pipe | here", "100% & more", "Active offer", "ACTIVE sale"]


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        for a in EXAMPLE["ads"]:
            for f in a["files"].values():
                p = self.tmp / f
                p.parent.mkdir(parents=True, exist_ok=True)
                p.write_bytes(b"x")
        self.pkg = copy.deepcopy(EXAMPLE)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def errs(self, pkg=None):
        return ap.check(pkg or self.pkg, self.tmp)[0]

    def write(self, pkg=None):
        f = self.tmp / "launch" / "ad-package.json"
        f.parent.mkdir(exist_ok=True)
        f.write_text(json.dumps(pkg or self.pkg))
        return str(f)

    def steps(self, pkg=None):
        err, _ = ap.check(pkg or self.pkg, self.tmp)
        self.assertEqual(err, [])
        steps, manual = ap.build_steps(pkg or self.pkg, self.tmp)
        ap.assert_all_paused(steps)
        return steps, manual


class TestValidate(Base):
    def test_example_passes(self):
        self.assertEqual(self.errs(), [])

    def test_special_ad_categories_is_always_asked(self):
        del self.pkg["special_ad_categories"]
        self.assertTrue(any("special_ad_categories" in e for e in self.errs()))

    def test_special_ad_category_names_are_checked(self):
        self.pkg["special_ad_categories"] = ["HOUSING"]
        self.assertEqual(self.errs(), [])
        self.pkg["special_ad_categories"] = ["LOANS"]
        self.assertTrue(self.errs())

    def test_active_anywhere_fails(self):
        for path in (("campaign", "status"), ("ad_set", "status"), ("ads", 0, "status")):
            pkg = copy.deepcopy(EXAMPLE)
            node = pkg
            for k in path[:-1]:
                node = node[k]
            node[path[-1]] = "ACTIVE"
            self.assertTrue(any("PAUSED" in e for e in self.errs(pkg)), path)
        self.pkg["ads"][1]["status"] = "active"
        self.assertTrue(self.errs())

    def test_paused_status_field_is_fine(self):
        self.pkg["campaign"]["status"] = "PAUSED"
        self.assertEqual(self.errs(), [])

    def test_zero_ads_fails(self):
        self.pkg["ads"] = []
        self.assertTrue(any("0 ads" in e for e in self.errs()))

    def test_missing_creative_file_fails(self):
        (self.tmp / EXAMPLE["ads"][0]["files"]["4x5"]).unlink()
        self.assertTrue(any("file not found" in e for e in self.errs()))

    def test_a_preview_picture_is_refused_whatever_it_is_named(self):
        import struct
        import zlib

        def chunk(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body) & 0xFFFFFFFF)
        head = b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 1, 1, 8, 2, 0, 0, 0))
        f = self.tmp / EXAMPLE["ads"][0]["files"]["4x5"]
        for note in (b"preview\0PREVIEW, STAND-IN", b"preview\0"):                 # the mark counts even with no words after it
            f.write_bytes(head + chunk(b"tEXt", note) + chunk(b"IEND", b""))
            self.assertTrue(any("is a preview picture" in e for e in self.errs()), note)
        f.write_bytes(head + chunk(b"tEXt", b"ai-disclosure\0made with AI") + chunk(b"IEND", b""))
        self.assertEqual(self.errs(), [])

    def test_budget_in_two_places_fails(self):
        self.pkg["campaign"]["daily_budget_cents"] = 5000
        self.assertTrue(any("one place" in e for e in self.errs()))

    def test_bad_cta_url_utm_and_dash(self):
        self.pkg["ads"][0]["cta"] = "CLICK_ME"
        self.pkg["ads"][0]["url"] = "http://x.example.com"
        del self.pkg["ads"][0]["utm"]["term"]
        self.pkg["ads"][1]["headlines"] = ["Refund " + chr(8212) + " no risk"]
        e = " ".join(self.errs())
        for needle in ("cta must", "https", "utm.term", "dash"):
            self.assertIn(needle, e)

    def test_headline_over_40_fails(self):
        self.pkg["ads"][0]["headlines"] = ["x" * 41]
        self.assertTrue(any("over 40" in e for e in self.errs()))

    def test_more_than_5_text_options_fails(self):
        self.pkg["ads"][0]["primary_texts"] = ["t"] * 6
        self.assertTrue(any("5 text options" in e for e in self.errs()))

    def test_existing_ad_set_needs_ids(self):
        self.pkg["placement"]["decision"] = "fits_existing_ad_set"
        e = " ".join(self.errs())
        self.assertIn("campaign.existing_id", e)
        self.assertIn("ad_set.existing_id", e)

    def test_missing_ids_fail_and_env_fills_them(self):
        del self.pkg["ids"]
        self.assertTrue(any("ids.page_id" in e for e in self.errs()))
        (self.tmp / ".env").write_text("META_AD_ACCOUNT_ID=act_300000000000003\nMETA_PAGE_ID=111\nMETA_PIXEL_ID=222\nMETA_ACCESS_TOKEN=secret-should-never-be-read\n")
        self.assertEqual(self.errs(), [])
        steps, _ = ap.build_steps(self.pkg, self.tmp)
        text = json.dumps(steps)
        self.assertIn("111", text)
        self.assertNotIn("secret-should-never-be-read", text)

    def test_learning_math_warns_not_fails(self):
        self.pkg["ad_set"]["daily_budget_cents"] = 1000
        err, warn = ap.check(self.pkg, self.tmp)
        self.assertEqual(err, [])
        self.assertTrue(any("learning" in w for w in warn))

    def test_if_you_hedge_warns_not_fails(self):
        self.pkg["ads"][0]["primary_texts"] = ["If you want whiter teeth, book 1 visit for $199."]
        err, warn = ap.check(self.pkg, self.tmp)
        self.assertEqual(err, [])
        self.assertTrue(any("when you" in w for w in warn))
        self.pkg["ads"][0]["primary_texts"] = ["When you book 1 visit, whiter teeth cost $199."]
        self.assertFalse(any("when you" in w for w in ap.check(self.pkg, self.tmp)[1]))

    def test_package_that_is_not_an_object_fails(self):
        self.assertTrue(ap.check([], None)[0])


class TestCommands(Base):
    def test_every_create_has_exactly_one_status_paused(self):
        steps, _ = self.steps()
        creates = [shlex.split(s["command"]) for s in steps if shlex.split(s["command"])[4] == "create"]
        self.assertEqual(len(creates), 1 + 1 + 2 * len(EXAMPLE["ads"]))
        for words in creates:
            self.assertEqual([w for w in words if w == "--status"], ["--status"])
            self.assertEqual(words[words.index("--status") + 1], "PAUSED")
            self.assertNotIn("ACTIVE", words)

    def test_no_command_can_turn_anything_on_or_delete(self):
        steps, _ = self.steps()
        for s in steps:
            self.assertNotIn(shlex.split(s["command"])[4], ("update", "delete"))

    def test_nasty_names_stay_one_argument_and_stay_paused(self):
        for bad in NASTY:
            pkg = copy.deepcopy(EXAMPLE)
            pkg["campaign"]["name"] = bad
            pkg["ad_set"]["name"] = bad
            pkg["ads"][0]["name"] = bad
            pkg["ads"][1]["name"] = bad + " 2"
            pkg["ads"][0]["primary_texts"] = [bad]
            steps, _ = self.steps(pkg)
            for s in steps:
                words = shlex.split(s["command"])
                if words[4] == "create":
                    self.assertEqual(words.count("--status"), 1, bad)
                    self.assertEqual(words[words.index("--status") + 1], "PAUSED", bad)
                    self.assertNotIn("ACTIVE", words)

    def test_a_name_that_is_only_the_word_active_is_refused(self):
        pkg = copy.deepcopy(EXAMPLE)
        pkg["campaign"]["name"] = "ACTIVE"
        steps, _ = ap.build_steps(pkg, self.tmp)
        with self.assertRaises(SystemExit):
            ap.assert_all_paused(steps)

    def test_a_tampered_step_is_caught(self):
        steps, _ = self.steps()
        for tamper in (lambda c: c.replace("--status PAUSED", ""), lambda c: c.replace("PAUSED", "ACTIVE"), lambda c: c.replace("create", "update")):
            bad = copy.deepcopy(steps)
            bad[0]["command"] = tamper(bad[0]["command"])
            with self.assertRaises(SystemExit):
                ap.assert_all_paused(bad)

    def test_fits_existing_ad_set_makes_no_campaign_or_ad_set(self):
        pkg = copy.deepcopy(EXAMPLE)
        pkg["placement"]["decision"] = "fits_existing_ad_set"
        pkg["campaign"]["existing_id"] = "120000000000001"
        pkg["ad_set"] = {"existing_id": "120000000000002"}
        steps, _ = self.steps(pkg)
        self.assertEqual([s["level"] for s in steps], ["creative", "ad", "creative", "ad", "check"])
        self.assertIn("--adset-id 120000000000002", steps[1]["command"])

    def test_special_category_goes_into_the_campaign_command(self):
        pkg = copy.deepcopy(EXAMPLE)
        pkg["special_ad_categories"] = ["HOUSING", "CREDIT"]
        steps, _ = self.steps(pkg)
        self.assertIn("--special-ad-categories HOUSING,CREDIT", steps[0]["command"])
        steps, _ = self.steps()
        self.assertNotIn("--special-ad-categories", steps[0]["command"])

    def test_manual_steps_name_what_the_cli_cannot_do(self):
        _, manual = self.steps()
        text = " ".join(manual)
        self.assertIn("Placement asset customization", text)
        self.assertIn("text options", text)

    def test_files_written_by_the_command(self):
        out = subprocess.run([sys.executable, str(HERE.parent / "scripts" / "ad_package.py"), "commands", self.write(), "--client", str(self.tmp)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        data = json.loads((self.tmp / "launch" / "draft-commands.json").read_text())
        self.assertEqual(len(data["steps"]), 7)
        self.assertIn("PAUSED", (self.tmp / "launch" / "draft-commands.md").read_text())

    def test_commands_refuse_an_invalid_package_and_write_nothing(self):
        del self.pkg["special_ad_categories"]
        out = subprocess.run([sys.executable, str(HERE.parent / "scripts" / "ad_package.py"), "commands", self.write(), "--client", str(self.tmp)], capture_output=True, text=True)
        self.assertEqual(out.returncode, 1)
        self.assertFalse((self.tmp / "launch" / "draft-commands.json").exists())

    def test_help_works(self):
        out = subprocess.run([sys.executable, str(HERE.parent / "scripts" / "ad_package.py"), "--help"], capture_output=True, text=True)
        self.assertEqual(out.returncode, 0)


@unittest.skipUnless(shutil.which("meta"), "Meta's ads CLI is not installed here")
class TestAgainstRealCliHelp(Base):
    """Every flag we generate must exist in the installed CLI's own --help."""

    def test_flags_exist(self):
        steps, _ = self.steps()
        helps = {}
        for level in ("campaign", "adset", "creative", "ad"):
            helps[level] = subprocess.run(["meta", "ads", level, "create", "--help"], capture_output=True, text=True).stdout
        level_of = {"campaign": "campaign", "ad set": "adset", "creative": "creative", "ad": "ad"}
        checked = 0
        for s in steps:
            if s["level"] == "check":
                continue
            words = shlex.split(s["command"])
            self.assertEqual(words[:2], ["jah-meta", "--account"])  # jah-meta's own account flag, read before the resource
            for flag in re.findall(r"(?<=\s)--[a-z][a-z-]+", " ".join(q(w) for w in words[3:])):
                self.assertIn(flag, helps[level_of[s["level"]]], f"{flag} not in meta ads {s['level']} create --help")
                checked += 1
        self.assertGreater(checked, 30)
        for value in ("OUTCOME_LEADS", "OFFSITE_CONVERSIONS", "IMPRESSIONS", "SIGN_UP", "LEAD"):
            self.assertIn(value, " ".join(helps.values()))


if __name__ == "__main__":
    unittest.main()
