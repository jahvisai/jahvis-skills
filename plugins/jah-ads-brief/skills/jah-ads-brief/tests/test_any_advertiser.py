"""Tests for the brief after the picks, for any advertiser: own business, staged folders, the claim pool and defaults."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser  # noqa: E402
import brief as B  # noqa: E402
import validate_brief as V  # noqa: E402
from test_brief import ADS, CLIENT, PICKED_MD, PICKS, check, make_brief  # noqa: E402

OWN = {"type": "own", "name": "Demo Membership", "business_type": "creator, community or membership",
       "offer": {"what": "A monthly membership for home bakers", "price": "", "proof": ["212 members (counted 2026-01-05)"],
                 "deadline": "", "reason_to_act": "", "guarantee": ""},
       "rules": []}


def run(fn, argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = fn(argv)
    return code, out.getvalue()


def member_brief(text="Join 212 members for $49 a month"):
    b = make_brief()
    b["ideas"][0]["copy"]["primary_texts"][0] = text
    return b


class StagedOwn(unittest.TestCase):
    """An own-business folder made by advertiser.py init: no client.json anywhere."""

    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.root = Path(self.t.name) / "biz"
        self.ads = self.root / "marketing" / "ads"
        advertiser.init(self.ads, "own", "Demo Membership")
        (self.ads / "advertiser.json").write_text(json.dumps(OWN))
        (self.ads / "2-creative" / "2026-12-20-first").mkdir(parents=True)
        self.ws = advertiser.locate(self.root)

    def tearDown(self):
        self.t.cleanup()

    def add_picks(self):
        self.ws.picked_file.parent.mkdir(parents=True, exist_ok=True)
        self.ws.picked_file.write_text(PICKED_MD)
        (self.ads / "1-research" / "ads-raw.json").write_text(json.dumps({"ads": ADS}))

    def write_brief(self, b):
        p = self.ws.file("brief.json")
        p.write_text(json.dumps(b))
        return p

    def validate(self, *extra):
        return run(V.main, ["--folder", str(self.root), *extra])

    def test_start_stops_with_no_picks(self):
        code, out = run(B.main, ["start", "--folder", str(self.root)])
        self.assertEqual(code, 1)
        self.assertIn("pick the ads you want yours to be like first".lower(), out.lower())
        self.add_picks()
        code, out = run(B.main, ["start", "--folder", str(self.root)])
        self.assertEqual(code, 0, out)
        self.assertIn("pick-1", out)
        self.assertIn("you approve the ideas right here in the chat", out)
        self.assertIn("creator, community or membership", out)

    def test_validator_fails_with_no_picks(self):
        self.write_brief(member_brief("Join 212 members"))
        code, out = self.validate()
        self.assertEqual(code, 1)
        self.assertIn("no picked ads", out)

    def test_own_business_reaches_a_valid_brief_without_client_json(self):
        self.add_picks()
        p = self.write_brief(member_brief("Join 212 members and bake along"))
        self.assertIn("2026-12-20-first", str(p))
        self.assertFalse(any(self.root.rglob("client.json")))
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertIn("Defaults: the skill defaults", out)
        self.assertEqual(run(B.main, ["render", "--folder", str(self.root)])[0], 0)
        md = (p.parent / "brief.md").read_text()
        self.assertIn("Creative brief: Demo Membership", md)
        self.assertIn("pick-1: Lakeside Family Dental, ad 9001", md)

    def test_price_only_in_reference_offer_sheet_is_accepted(self):
        self.add_picks()
        self.write_brief(member_brief())
        code, out = self.validate()
        self.assertEqual(code, 1)
        self.assertIn("$49", out)
        ref = self.root / "reference"
        ref.mkdir()
        (ref / "offer.md").write_text("# Offer\n\n## Price\n\n$49 a month, cancel any time.\n")
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertIn("offer sheet", out)

    def test_headline_defaults_and_rules_md_override(self):
        self.add_picks()
        b = member_brief("Join 212 members")
        b["ideas"][0]["copy"]["headlines"][0] = "y" * 35
        self.write_brief(b)
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertIn("NOTE  idea i01: headline is 35 characters", out)
        b["ideas"][0]["copy"]["headlines"][0] = "y" * 45
        self.write_brief(b)
        code, out = self.validate()
        self.assertEqual(code, 1)
        self.assertIn("45 characters (limit 40)", out)
        rules = (self.ads / "rules.md").read_text().replace("## Claims and proof", "- Headline max characters: 60\n\n## Claims and proof")
        (self.ads / "rules.md").write_text(rules)
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertIn("rules.md changed: headline_max_chars", out)

    def test_hype_allowed_by_rules_md_and_dash_note(self):
        self.add_picks()
        self.write_brief(member_brief("Unlock your bread - bake along"))
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertIn("hype word", out)
        self.assertIn("a dash used as punctuation", out)
        (self.ads / "rules.md").write_text((self.ads / "rules.md").read_text() + "\n- Hype words allowed: yes\n- Dashes allowed: yes\n")
        code, out = self.validate()
        self.assertEqual(code, 0, out)
        self.assertNotIn("hype word", out)
        self.assertNotIn("dash used", out)


class TestPickRules(unittest.TestCase):
    def test_old_learns_from_shape_passes_when_its_ad_is_picked(self):
        b = make_brief()
        b["ideas"][0]["learns_from"] = {"competitor": "Lakeside Family Dental", "ad_archive_id": "9001", "link": "https://www.facebook.com/ads/library/?id=9001"}
        self.assertEqual(check(b)[0], [])
        b["ideas"][0]["learns_from"]["ad_archive_id"] = "4444"
        self.assertTrue(any("matches no pick" in e for e in check(b)[0]))

    def test_empty_learns_from_fails_and_no_bypass(self):
        b = make_brief()
        b["ideas"][2]["learns_from"] = {}
        errs = check(b)[0]
        self.assertTrue(any("i03: learns_from is empty" in e for e in errs))
        self.assertTrue(any("no picked ads" in e for e in check(make_brief(), picks=[])[0]))

    def test_structure_required(self):
        b = make_brief()
        del b["ideas"][0]["structure"]
        b["ideas"][1]["structure"]["background"] = ""
        errs = check(b)[0]
        self.assertTrue(any("i01: structure needs" in e for e in errs))
        self.assertTrue(any("i02: structure needs background" in e for e in errs))

    def test_repeating_the_picked_headline_fails(self):
        b = make_brief()
        b["ideas"][0]["copy"]["headlines"][0] = "Exam, X-rays, cleaning: $79"
        errs = check(b)[0]
        self.assertTrue(any("repeats the picked ad's headline" in e for e in errs))

    def test_route_hint_optional_but_checked(self):
        b = make_brief()
        b["ideas"][0]["route_hint"] = "native"
        self.assertEqual(check(b)[0], [])
        b["ideas"][0]["route_hint"] = "poster"
        self.assertTrue(any("route_hint" in e for e in check(b)[0]))

    def test_rule_source_advertiser(self):
        b = make_brief()
        b["ideas"][0]["rule_source"] = "advertiser"
        b["ideas"][0]["rule"] = "Never say painless"
        self.assertEqual(check(b)[0], [])

    def test_long_post_text_note_and_winner_length(self):
        long_ad = [{"ad_archive_id": "9001", "primary_text": "word " * 120, "headline": "x"}]
        errs, warns = check(make_brief(), ads=long_ad)
        self.assertEqual(errs, [])
        self.assertTrue(any("shorter than the picked winners" in w for w in warns))
        b = make_brief()
        b["ideas"][0]["copy"]["primary_texts"][0] = "I started this club for people like me. " * 5
        self.assertTrue(any("Only about 125 show" in w for w in check(b)[1]))

    def test_fake_deadline_still_fails_and_on_image_is_a_note(self):
        b = make_brief()
        b["ideas"][0]["copy"]["primary_texts"][0] = "Last chance to join"
        b["ideas"][1]["copy"]["on_image_line"] = "one two three four five six seven eight nine ten eleven twelve thirteen"
        errs, warns = check(b)
        self.assertTrue(any("No fake deadline" in e for e in errs))
        self.assertFalse(any("on_image_line" in e for e in errs))
        self.assertTrue(any("on_image_line is over 12 words" in w for w in warns))


class TestRender(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "client.json").write_text(json.dumps(CLIENT))
        (self.d / "research").mkdir()
        (self.d / "research" / "picked.md").write_text(PICKED_MD)
        (self.d / "research" / "ads-raw.json").write_text(json.dumps({"ads": ADS}))

    def tearDown(self):
        self.t.cleanup()

    def test_needs_from_advertiser_and_old_key_render(self):
        b = make_brief()
        b["offer_score"]["fixes"][0]["needs_from_advertiser"] = "a real class date"
        b["offer_score"]["fixes"][1]["needs_from_client"] = "a second review"
        (self.d / "brief.json").write_text(json.dumps(b))
        self.assertEqual(run(B.main, ["render", "--client", str(self.d)])[0], 0)
        md = (self.d / "brief.md").read_text()
        self.assertIn("Needs: a real class date", md)
        self.assertIn("Needs: a second review", md)
        self.assertIn("never sent to an image tool", md)

    def test_client_run_points_to_plan_page(self):
        code, out = run(B.main, ["start", "--dir", str(self.d)])
        self.assertEqual(code, 0, out)
        self.assertIn("plan page", out)

    def test_unknown_business_type_is_used_as_written(self):
        kind, reasons = B.reasons_for("Llama trekking tours")
        self.assertEqual(kind, "Llama trekking tours")
        self.assertEqual(reasons, B.GENERAL_REASONS)
        self.assertIn("member", B.reasons_for("creator, community or membership")[1])

    def test_old_flat_folder_still_validates(self):
        (self.d / "brief.json").write_text(json.dumps(make_brief()))
        code, out = run(V.main, [str(self.d / "brief.json"), "--client", str(self.d / "client.json")])
        self.assertEqual(code, 0, out)
        self.assertIn("Facts: client.json", out)


if __name__ == "__main__":
    unittest.main()
