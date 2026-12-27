"""Tests for jah-ads-brief. Run: python3 -m unittest discover -s tests (from the skill folder)."""
import contextlib
import copy
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import brief as B  # noqa: E402
import validate_brief as V  # noqa: E402

CLIENT = {
    "name": "Bright Smile Dental",
    "offer": {"what": "New patient exam, X-rays and cleaning", "price": "$99", "deadline": None,
              "guarantee": "Not happy after the first visit, you pay nothing",
              "proof": ["4.8 stars from 212 Google reviews (example)"]},
    "rules": ["No before and after photos", "Never say painless", "Always greet by first name"],
}
ADS = [{"ad_archive_id": "9001", "primary_text": "New patient special: exam, X-rays and cleaning for $79. No insurance needed.",
        "headline": "Exam, X-rays, cleaning: $79"}]

PICKS = [{"id": "pick-1", "ad_id": "9001", "advertiser": "Lakeside Family Dental", "why": "price up top"}]
PICKED_MD = ("# Picked ads\n\n## pick-1\n- ad_id: 9001\n- advertiser: Lakeside Family Dental\n- format: static\n"
             "- why: price up top\n- look: a patient in a bright room\n")
STRUCTURE = {"shape": "square photo", "hook_position": "top third, large", "subject_position": "person on the right",
             "text_share": "about a quarter of the frame", "background": "plain bright room"}

HOOKS = ["Your whole first visit has one price", "Scared of the chair? Say so first", "Sore tooth that cannot wait",
         "Not happy after visit one, you pay nothing", "Neighbors left their honest opinions", "Cannot remember your last cleaning",
         "Three parts to a first visit", "What happens when you walk in"]
TOPICS = ["alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel"]


def make_idea(n):
    t = TOPICS[n]
    return {"id": f"i{n + 1:02d}", "name": f"Idea {t}", "status": "proposed", "format": "static" if n % 2 == 0 else "video",
            "hook": HOOKS[n], "main_point": f"Point about {t}",
            "learns_from": {"pick": "pick-1"}, "structure": dict(STRUCTURE),
            "rule": "No made-up proof and no made-up deadline.", "rule_source": "ours", "proof_used": [],
            "copy": {"primary_texts": [f"{t} one for new patients nearby", f"{t} two for new patients nearby", f"{t} three for new patients nearby"],
                     "headlines": [f"{t} first", f"{t} second", f"{t} third"],
                     "descriptions": [f"{t} desc one", f"{t} desc two"], "cta": "Book Now", "on_image_line": f"{t} line"}}


def make_brief():
    return {"offer_score": {"parts": {
        "clear_result": {"score": 4, "why": "Clear."}, "proof": {"score": 4, "why": "Reviews."},
        "low_risk": {"score": 3, "why": "Guarantee."}, "reason_to_act_now": {"score": 1, "why": "No deadline."}},
        "weakest": "reason_to_act_now", "total": 12,
        "fixes": [{"fix": "a"}, {"fix": "b"}, {"fix": "c"}]},
        "ideas": [make_idea(n) for n in range(8)]}


def check(b, client=CLIENT, ads=ADS, **kw):
    kw.setdefault("picks", PICKS)
    return V.validate(b, client, ads, **kw)


class TestShape(unittest.TestCase):
    def test_good_brief_passes(self):
        errs, warns = check(make_brief())
        self.assertEqual(errs, [])
        self.assertEqual(len(warns), 1)  # the one client rule a script cannot check
        self.assertIn("check it by eye", warns[0])

    def test_empty_fails(self):
        self.assertTrue(check({})[0])
        b = make_brief()
        b["ideas"] = []
        self.assertTrue(any("0 ideas" in e for e in check(b)[0]))

    def test_idea_count(self):
        b = make_brief()
        b["ideas"] = b["ideas"][:6]
        self.assertTrue(any("6 ideas" in e for e in check(b)[0]))
        b = make_brief()
        b["ideas"] += [make_idea(0) | {"id": f"x{i}", "hook": f"Different hook words {i} qwerty"} for i in range(3)]
        self.assertTrue(any("11 ideas" in e for e in check(b)[0]))

    def test_status_and_format(self):
        b = make_brief()
        b["ideas"][0]["status"] = "maybe"
        b["ideas"][1]["format"] = "gif"
        errs = check(b)[0]
        self.assertTrue(any("status" in e for e in errs))
        self.assertTrue(any("format" in e for e in errs))

    def test_require_proposed(self):
        b = make_brief()
        b["ideas"][0]["status"] = "approved"
        self.assertEqual(check(b)[0], [])
        self.assertTrue(check(b, require_proposed=True)[0])

    def test_copy_counts(self):
        b = make_brief()
        b["ideas"][0]["copy"]["primary_texts"].pop()
        b["ideas"][1]["copy"]["descriptions"].append("extra")
        b["ideas"][2]["copy"]["cta"] = ""
        errs = check(b)[0]
        self.assertEqual(len([e for e in errs if "needs exactly" in e or "cta is empty" in e]), 3)

    def test_headline_length(self):
        # changed by the brief: over 27 is a note, over 40 (the default max) fails
        b = make_brief()
        b["ideas"][0]["copy"]["headlines"][0] = "x" * 28
        errs, warns = check(b)
        self.assertEqual(errs, [])
        self.assertTrue(any(w.startswith(V.NOTE) and "28 characters" in w for w in warns))
        b["ideas"][0]["copy"]["headlines"][0] = "x" * 41
        self.assertTrue(any("41 characters" in e for e in check(b)[0]))
        self.assertEqual(check(b, max_headline=60)[0], [])

    def test_duplicate_headline_and_hook(self):
        b = make_brief()
        b["ideas"][1]["copy"]["headlines"][0] = b["ideas"][0]["copy"]["headlines"][0].upper()
        self.assertTrue(any("repeats idea" in e for e in check(b)[0]))
        b = make_brief()
        b["ideas"][1]["hook"] = b["ideas"][0]["hook"] + "!"
        self.assertTrue(any("almost the same" in e for e in check(b)[0]))
        b = make_brief()
        b["ideas"][0]["copy"]["headlines"][1] = b["ideas"][0]["copy"]["headlines"][0]
        self.assertTrue(any("two headlines are the same" in e for e in check(b)[0]))

    def test_duplicate_id(self):
        b = make_brief()
        b["ideas"][1]["id"] = "i01"
        self.assertTrue(any("used twice" in e for e in check(b)[0]))


class TestOfferScore(unittest.TestCase):
    def test_weakest_must_be_lowest(self):
        b = make_brief()
        b["offer_score"]["weakest"] = "proof"
        self.assertTrue(any("weakest" in e for e in check(b)[0]))

    def test_total_and_range_and_why(self):
        b = make_brief()
        b["offer_score"]["total"] = 20
        b["offer_score"]["parts"]["proof"]["score"] = 6
        b["offer_score"]["parts"]["low_risk"]["why"] = ""
        errs = check(b)[0]
        self.assertTrue(any("1 to 5" in e for e in errs))
        self.assertTrue(any("why is empty" in e for e in errs))

    def test_needs_three_fixes(self):
        b = make_brief()
        b["offer_score"]["fixes"].pop()
        self.assertTrue(any("exactly 3 fixes" in e for e in check(b)[0]))

    def test_missing_score(self):
        b = make_brief()
        del b["offer_score"]
        self.assertTrue(any("offer_score" in e for e in check(b)[0]))


class TestHonesty(unittest.TestCase):
    def with_text(self, text, field="primary_texts"):
        b = make_brief()
        b["ideas"][0]["copy"][field][0] = text
        return b

    def test_fake_deadline_fails_when_no_deadline(self):
        for t in ("Hurry, this offer ends Friday", "Limited time only for new patients", "Book by March 15 to save", "Only 5 spots left"):
            errs = check(self.with_text(t))[0]
            self.assertTrue(any("deadline" in e for e in errs), t)

    def test_real_deadline_allowed(self):
        c = copy.deepcopy(CLIENT)
        c["offer"]["deadline"] = "2027-01-31"
        self.assertEqual(check(self.with_text("Book by January 31 for the new patient price"), client=c,
                               today=date(2026, 12, 19))[0], [])

    def test_unsupported_numbers_fail(self):
        self.assertTrue(any("No made-up proof" in e for e in check(self.with_text("Trusted by 500 patients"))[0]))
        self.assertTrue(any("No made-up proof" in e for e in check(self.with_text("Save 50% today"))[0]))
        self.assertTrue(any("No made-up proof" in e for e in check(self.with_text("Only $79"))[0]))

    def test_supported_numbers_pass(self):
        self.assertEqual(check(self.with_text("4.8 stars from 212 reviews. First visit $99."))[0], [])

    def test_superlative_needs_proof_used(self):
        b = self.with_text("The best dentist in town")
        self.assertTrue(any("no proof_used" in e for e in check(b)[0]))
        b["ideas"][0]["proof_used"] = ["4.8 stars from 212 Google reviews (example)"]
        self.assertEqual(check(b)[0], [])

    def test_proof_used_must_be_on_file(self):
        b = make_brief()
        b["ideas"][0]["proof_used"] = ["Voted best of the city 2025"]
        self.assertTrue(any("No made-up proof" in e for e in check(b)[0]))

    def test_guarantee_needs_client_guarantee(self):
        c = copy.deepcopy(CLIENT)
        c["offer"]["guarantee"] = ""
        self.assertTrue(any("guarantee" in e for e in check(self.with_text("Our money back guarantee"), client=c)[0]))

    def test_banned_words_from_client_rules(self):
        errs = check(self.with_text("A painless first visit"))[0]
        self.assertTrue(any("painless" in e and "banned" in e for e in errs))
        errs = check(self.with_text("See our before and after photos"))[0]
        self.assertTrue(any("before and after photos" in e for e in errs))
        # a banned word inside another word is not a hit
        errs = check(self.with_text("Painlessly is not our word"))[0]
        self.assertFalse(any("banned" in e for e in errs))

    def test_unchecked_rule_is_listed_as_warning(self):
        warns = check(make_brief())[1]
        self.assertTrue(any("Always greet by first name" in w for w in warns))
        terms, unchecked = V.banned_terms(CLIENT)
        self.assertEqual(unchecked, ["Always greet by first name"])
        self.assertIn(("painless", "Never say painless"), terms)

    def test_copied_competitor_words_fail(self):
        b = self.with_text("Exam, X-rays and cleaning for $79. No insurance needed.")
        self.assertTrue(any("copies" in e for e in check(b)[0]))

    def test_learns_from_must_match_a_pick(self):
        # changed by the brief: learns_from is checked against picked.md, not only ads-raw.json
        b = make_brief()
        b["ideas"][0]["learns_from"] = {"pick": "pick-9"}
        self.assertTrue(any("matches no pick" in e for e in check(b)[0]))
        b = make_brief()
        b["ideas"][0]["learns_from"] = {}
        self.assertTrue(any("learns_from is empty" in e for e in check(b)[0]))

    def test_client_rule_must_be_real(self):
        b = make_brief()
        b["ideas"][0]["rule_source"] = "client"
        b["ideas"][0]["rule"] = "Never say cheap"
        self.assertTrue(any("not in this advertiser's rules" in e for e in check(b)[0]))
        b["ideas"][0]["rule"] = "Never say painless"
        self.assertEqual(check(b)[0], [])

    def test_hype_word_warns(self):
        w = check(self.with_text("Unlock a seamless first visit"))[1]
        self.assertTrue(any("hype" in x for x in w))

    def test_no_ads_file_fails_because_the_copy_check_cannot_run(self):
        errs, warns = check(make_brief(), ads=None)
        self.assertTrue(errs)
        self.assertTrue(all("copy check" in e and "ads-raw.json was not found" in e for e in errs), errs)

    def test_a_picked_ad_missing_from_the_ads_file_fails(self):
        other = [dict(a, ad_archive_id="999999") for a in ADS]
        errs, _ = check(make_brief(), ads=other)
        self.assertTrue(errs)
        self.assertTrue(all("is not in ads-raw.json" in e for e in errs), errs)

    def test_a_picked_ad_with_no_saved_words_cannot_be_compared_so_it_fails(self):
        for blank in ({"primary_text": "", "headline": ""}, {"primary_text": None, "headline": None}, {"primary_text": " ... ", "headline": "!"}):
            with self.subTest(blank=blank):
                errs, _ = check(make_brief(), ads=[dict(ADS[0], **blank)])
                self.assertTrue(errs)
                self.assertTrue(all("has no words saved" in e for e in errs), errs)
                errs, warns = check(make_brief(), ads=[dict(ADS[0], **blank)], skip_copy_check=True)
                self.assertEqual(errs, [])
                self.assertTrue(any("compare your words to that ad yourself" in w for w in warns))

    def test_an_ads_file_with_0_ads_fails_each_competitor_idea_and_can_be_skipped(self):
        errs, _ = check(make_brief(), ads=[])
        self.assertTrue(errs)
        self.assertTrue(all("holds 0 ads" in e for e in errs), errs)
        self.assertEqual(check(make_brief(), ads=[], skip_copy_check=True)[0], [])
        own = [{"id": p["id"], "advertiser": "ours", "why": "our best ad last spring", "look": "photo of the owner"} for p in PICKS]
        self.assertEqual(check(make_brief(), ads=[], picks=own)[0], [])           # your own winner needs no competitor data

    def test_a_competitor_pick_added_by_hand_with_no_ad_id_cannot_be_compared_so_it_fails(self):
        by_hand = [{"id": p["id"], "advertiser": "Lakeside Family Dental", "link": "https://www.facebook.com/ads/library/?id=1", "why": "price up top"} for p in PICKS]
        unmarked = [{"id": p["id"], "why": "price up top", "look": "a patient in a bright room"} for p in PICKS]     # nobody said whose ad it is
        for picks in (by_hand, unmarked):
            for ads in (ADS, [], None):
                with self.subTest(picks=picks[0].get("advertiser"), ads=ads if ads is None else len(ads)):
                    errs, _ = check(make_brief(), ads=ads, picks=picks)
                    self.assertTrue(errs)
                    self.assertTrue(all("has no ad_id in picked.md" in e and "advertiser: ours" in e for e in errs), errs)
                    self.assertEqual(check(make_brief(), ads=ads, picks=picks, skip_copy_check=True)[0], [])

    def test_skip_copy_check_turns_it_into_a_warning_that_says_to_compare_by_hand(self):
        errs, warns = check(make_brief(), ads=None, skip_copy_check=True)
        self.assertEqual(errs, [])
        self.assertTrue(any("compare your words to that ad yourself" in w for w in warns), warns)

    def test_a_pick_of_your_own_past_winner_needs_no_ads_file(self):
        own = [{"id": p["id"], "advertiser": "ours", "why": "our best ad last spring", "look": "photo of the owner"} for p in PICKS]
        errs, _ = check(make_brief(), ads=None, picks=own)
        self.assertEqual(errs, [])


class TestCli(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "client.json").write_text(json.dumps(CLIENT))
        (self.d / "brief.json").write_text(json.dumps(make_brief()))
        (self.d / "research").mkdir()
        (self.d / "research" / "picked.md").write_text(PICKED_MD)
        (self.d / "research" / "ads-raw.json").write_text(json.dumps({"ads": ADS}))

    def tearDown(self):
        self.t.cleanup()

    def test_cli_fails_when_the_pulled_ads_file_is_gone_and_says_how_to_go_on(self):
        (self.d / "research" / "ads-raw.json").unlink()
        argv = [str(self.d / "brief.json"), "--client", str(self.d / "client.json")]
        code, out = self.run_main(V.main, argv)
        self.assertEqual(code, 1)
        self.assertIn("copy check against picked ad 9001 could not run", out)
        self.assertIn("--skip-copy-check", out)
        code, out = self.run_main(V.main, argv + ["--skip-copy-check"])
        self.assertEqual(code, 0, out)
        self.assertIn("WARN", out)

    def test_cli_with_an_empty_ads_file_fails_on_the_ideas_and_the_skip_flag_still_works(self):
        (self.d / "research" / "ads-raw.json").write_text(json.dumps({"ads": []}))
        argv = [str(self.d / "brief.json"), "--client", str(self.d / "client.json")]
        code, out = self.run_main(V.main, argv)
        self.assertEqual(code, 1)
        self.assertIn("holds 0 ads", out)
        code, out = self.run_main(V.main, argv + ["--skip-copy-check"])
        self.assertEqual(code, 0, out)

    def run_main(self, fn, argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = fn(argv)
        return code, out.getvalue()

    def test_validate_cli_pass_and_fail(self):
        code, out = self.run_main(V.main, [str(self.d / "brief.json"), "--client", str(self.d / "client.json")])
        self.assertEqual(code, 0, out)
        b = make_brief()
        b["ideas"] = []
        (self.d / "brief.json").write_text(json.dumps(b))
        self.assertEqual(self.run_main(V.main, [str(self.d / "brief.json"), "--client", str(self.d / "client.json")])[0], 1)

    def test_empty_ads_file_fails(self):
        (self.d / "research" / "ads-raw.json").write_text(json.dumps({"ads": []}))
        self.assertEqual(self.run_main(V.main, [str(self.d / "brief.json"), "--client", str(self.d / "client.json")])[0], 1)

    def test_render_and_set_status(self):
        self.assertEqual(self.run_main(B.main, ["render", "--dir", str(self.d)])[0], 0)
        md = (self.d / "brief.md").read_text()
        self.assertIn("## Offer score", md)
        self.assertIn("Weakest part: A true reason to act now", md)
        self.assertEqual(md.count("### i0"), 8)
        self.assertNotIn(chr(0x2014), md)
        code, _ = self.run_main(B.main, ["set-status", "i02", "approved", "--dir", str(self.d)])
        self.assertEqual(code, 0)
        self.assertEqual(json.loads((self.d / "brief.json").read_text())["ideas"][1]["status"], "approved")
        self.assertIn("[approved]", (self.d / "brief.md").read_text())
        code, out = self.run_main(B.main, ["summary", "--dir", str(self.d)])
        self.assertIn("approved: 1", out)

    def test_change_needs_note_and_unknown_id_fails(self):
        self.assertEqual(self.run_main(B.main, ["set-status", "i02", "change", "--dir", str(self.d)])[0], 1)
        self.assertEqual(self.run_main(B.main, ["set-status", "zz", "approved", "--dir", str(self.d)])[0], 1)

    def test_status_survives_validation(self):
        self.run_main(B.main, ["set-status", "i03", "change", "--note", "shorter", "--dir", str(self.d)])
        code, out = self.run_main(V.main, [str(self.d / "brief.json"), "--client", str(self.d / "client.json")])
        self.assertEqual(code, 0, out)


if __name__ == "__main__":
    unittest.main()
