"""The choose step: the skill picks the ad style from the files. Runs with no network, no engine and no key."""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import ads  # noqa: E402
import choose  # noqa: E402

REAL_JPG = (HERE / "example" / "bright-smile" / "brand" / "photos" / "front-desk.jpg").read_bytes()
OK_NOTE = "I, the owner, say yes: this photo may be used in Meta ads for one year. Signed and dated 2026-12-01."


def client_files(root: Path, name, what, *, industry="", price="", deadline="", guarantee="", proof=None, facts=None, faq=None, rules=None,
                 goal="booking", idea=None, product=False, person=None, awareness="", audience=""):
    root.mkdir(parents=True, exist_ok=True)
    cj = {"client_key": "x", "name": name, "goal": {"result": goal}, "offer": {"what": what, "price": price, "deadline": deadline,
          "guarantee": guarantee, "proof": proof or []}, "rules": rules or [], "facts": facts or [], "faq": faq or []}
    if industry:
        cj["industry"] = industry
    (root / "client.json").write_text(json.dumps(cj))
    i = {"id": "idea-1", "name": name, "status": "approved", "format": "static", "hook": what, "copy": {"on_image_line": what}, "static_design": {}}
    if awareness:
        i["awareness"] = awareness
    if audience:
        i["audience"] = audience
    i.update(idea or {})
    (root / "brief.json").write_text(json.dumps({"ideas": [i]}))
    ref = root / "brand" / "references"
    photos = []
    if product or person:
        ref.mkdir(parents=True)
    if product:
        (ref / "product.jpg").write_bytes(REAL_JPG)
        photos.append({"file": "brand/references/product.jpg", "kind": "product", "shows": "the product", "must_stay_exact": ["shape"], "person": {"present": False, "name": ""}})
    if person:
        (ref / "owner.jpg").write_bytes(REAL_JPG)
        photos.append({"file": "brand/references/owner.jpg", "kind": "person", "shows": "the owner", "must_stay_exact": [], "person": {"present": True, "name": person}})
        (ref / "consent").mkdir()
        (ref / "consent" / (person.lower().replace(" ", "-") + ".md")).write_text(OK_NOTE)
    if photos:
        (ref / "pack.json").write_text(json.dumps({"photos": photos}))


class RunnerUpReason(unittest.TestCase):
    def test_an_idea_that_is_not_approved_is_asked_about(self):
        here = Path(__file__).resolve().parent.parent
        cj = json.loads((here / "example/bright-smile/client.json").read_text())
        ideas = json.loads((here / "example/bright-smile/brief.json").read_text())["ideas"]
        for idea in ideas:
            asked = " ".join(choose.choose_for(here / "example/bright-smile", cj, idea)["ask"])
            self.assertEqual("Is this idea approved?" in asked, idea.get("status") != "approved", idea["id"])

    def test_every_style_says_when_to_pick_it_instead(self):
        styles = json.loads((Path(__file__).resolve().parent.parent / "references" / "choose.json").read_text())["styles"]
        lines = [s["pick_if"] for s in styles.values()]
        self.assertEqual(len(set(lines)), 13)      # never the winner's sentence again


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name) / "c"

    def tearDown(self):
        self.tmp.cleanup()

    def pick(self, **kw):
        client_files(self.root, **kw)
        return choose.run(self.root)[0]

    def out(self, r):
        return {x["id"]: x["reason"] for x in r["ruled_out"]}


class TestIndustries(Base):
    def test_roofer_gets_a_service_style_and_no_product_or_fake_proof_styles(self):
        r = self.pick(name="Ridgeline Roofing", what="Free roof inspection and written estimate", proof=["Rated 4.8 from 90 reviews"],
                      facts=["Licensed and insured", "Written estimate in 24 hours", "Same-week inspection"])
        self.assertIn(r["style"]["id"], ("checklist", "problem-fix"))
        o = self.out(r)
        for s in ("product-hero", "bold-type", "feature-callout", "phone-photo"):
            self.assertIn("no product photo", o[s])
        self.assertIn("no real review", o["review-quote"])           # a rating is not a quote
        self.assertIn("written OK", o["founder"])
        self.assertIn("no two real before and after photos", o["before-after"])
        self.assertEqual(r["facts_used"]["industry"], "home-services")

    def test_ecommerce_product_with_a_photo_picks_a_product_style(self):
        r = self.pick(name="Trailmark", what="750 ml steel bottle", price="$34", guarantee="30-day returns", goal="sales", product=True,
                      facts=["18/8 steel", "Leak-tested cap", "7.4 cm wide"])
        self.assertEqual(r["style"]["id"], "product-hero")
        self.assertNotIn("product-hero", self.out(r))
        self.assertEqual(r["engine"]["pictures"], 2)

    def test_ecommerce_without_a_product_photo_cannot_use_product_styles(self):
        r = self.pick(name="Kettle Co", what="A $64 kettle", price="$64", goal="sales", facts=["a", "b", "c"])
        self.assertNotIn(r["style"]["id"], ("product-hero", "bold-type", "feature-callout", "phone-photo"))
        self.assertIn("no product photo", self.out(r)["product-hero"])

    def test_dentist_is_health_so_no_before_after_and_claims_are_careful(self):
        r = self.pick(name="Bright Smile Dental", what="New patient exam, X-rays and cleaning", price="$99",
                      proof=['"They told me the price before I sat down." Sam R., Google review'], facts=["Open Saturdays", "Evening hours", "Same-week visits"])
        self.assertIn(r["style"]["id"], ("review-quote", "offer-card", "checklist"))
        self.assertIn("health, legal, housing, money and employment", self.out(r)["before-after"])
        self.assertTrue(any("health" in c for c in r["careful"]))
        self.assertEqual(r["facts_used"]["industry"], "dental")

    def test_saas_picks_problem_fix_or_compare_and_has_no_product_photo_styles(self):
        r = self.pick(name="Tidyflow", what="Invoice software for freelancers", goal="free trial signups", awareness="knows-options",
                      facts=["Sends invoices in 1 click", "Reminds late payers", "Works with any bank"])
        self.assertIn(r["style"]["id"], ("us-vs-them", "problem-fix"))
        self.assertEqual(r["facts_used"]["industry"], "saas")
        self.assertIn("no product photo", self.out(r)["feature-callout"])

    def test_nonprofit_with_a_sourced_number_picks_stat(self):
        r = self.pick(name="Warm Meals Fund", what="Donate to feed a neighbor", goal="donations", idea={"static_design": {
            "stat": "1 in 6", "source": "Example Food Survey 2025", "source_url": "https://example.org/survey"}})
        self.assertEqual(r["style"]["id"], "stat")
        self.assertEqual(r["facts_used"]["industry"], "nonprofit")

    def test_nonprofit_without_a_source_cannot_use_stat(self):
        r = self.pick(name="Warm Meals Fund", what="Donate to feed a neighbor", goal="donations")
        self.assertIn("no number with a named source", self.out(r)["stat"])
        self.assertNotEqual(r["style"]["id"], "stat")

    def test_lawyer_rules_out_before_after_and_prefers_questions_or_a_person(self):
        r = self.pick(name="Hale Law", what="Free consultation with an injury attorney", goal="consultation",
                      faq=[{"q": "Do I pay if I lose?", "a": "No. You pay nothing unless the firm recovers money."}], facts=["a", "b", "c"])
        self.assertIn(r["style"]["id"], ("text-thread", "checklist", "problem-fix"))
        self.assertIn("legal", " ".join(r["careful"]))
        self.assertIn("health, legal, housing, money and employment", self.out(r)["before-after"])
        self.assertEqual(r["facts_used"]["industry"], "legal")

    def test_restaurant_with_a_price_picks_the_offer(self):
        r = self.pick(name="Casa Verde", what="Taco Tuesday restaurant deal", price="$2 tacos", deadline="Every Tuesday", goal="visits")
        self.assertEqual(r["style"]["id"], "offer-card")
        self.assertEqual(r["engine"]["usd"], 0.0)               # drawn by code, no picture

    def test_coach_with_a_written_ok_picks_the_founder(self):
        r = self.pick(name="Maya Lee Coaching", what="Coaching for new managers", person="Maya Lee", goal="booked calls")
        self.assertEqual(r["style"]["id"], "founder")
        self.assertNotIn("founder", self.out(r))

    def test_coach_without_a_written_ok_rules_the_founder_out(self):
        r = self.pick(name="Maya Lee Coaching", what="Coaching for new managers", goal="booked calls")
        self.assertIn("written OK", self.out(r)["founder"])
        self.assertNotEqual(r["style"]["id"], "founder")


class TestRulesAndHonesty(Base):
    def base(self, **kw):
        d = dict(name="Ridgeline Roofing", what="Free roof inspection", facts=["a", "b", "c"], proof=["Rated 4.8 from 90 reviews"])
        d.update(kw)
        return self.pick(**d)

    def test_a_client_rule_against_before_after_rules_it_out_even_with_photos(self):
        r = self.base(rules=["No before and after photos"])
        self.assertIn("rules say no before and after", self.out(r)["before-after"])

    def test_no_real_quote_means_no_review_style_even_if_the_user_wants_it(self):
        r = self.base(proof=["Rated 4.9 from 212 Google reviews"])
        self.assertIn("review-quote", self.out(r))

    def test_unknown_industry_is_asked_not_guessed(self):
        r = self.pick(name="Zed", what="Things we do", facts=["a", "b", "c"])
        self.assertEqual(r["facts_used"]["industry"], "unknown")
        self.assertTrue(any("What kind of business" in a for a in r["ask"]))

    def test_missing_awareness_and_audience_are_asked(self):
        r = self.base()
        self.assertTrue(any("awareness" in a for a in r["ask"]))
        self.assertTrue(any("Who is this ad for" in a for a in r["ask"]))
        r2 = self.base(awareness="cold", audience="Home owners with an old roof")
        self.assertFalse(any("awareness" in a for a in r2["ask"]))
        self.assertEqual(r2["facts_used"]["audience"], "Home owners with an old roof")

    def test_awareness_changes_the_points(self):
        a = self.base(awareness="cold")["scores"]
        b = self.base(awareness="ready")["scores"]
        self.assertNotEqual(a, b)

    def test_the_answer_is_the_same_every_time_and_changes_no_file(self):
        client_files(self.root, name="Ridgeline Roofing", what="Free roof inspection", facts=["a", "b", "c"])
        before = {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()}
        one = json.dumps(choose.run(self.root), sort_keys=True)
        two = json.dumps(choose.run(self.root), sort_keys=True)
        self.assertEqual(one, two)
        self.assertEqual(before, {p: p.read_bytes() for p in self.root.rglob("*") if p.is_file()})

    def test_every_answer_has_the_promised_parts(self):
        r = self.base()
        for k in ("style", "runner_up", "missing", "ask", "engine", "ruled_out", "careful", "facts_used"):
            self.assertIn(k, r)
        for c in (r["style"], r["runner_up"]):
            self.assertTrue(c["reason"].endswith("."))
            self.assertTrue(c["section"].startswith("references/styles.md"))
        for x in r["ruled_out"]:
            self.assertTrue(x["reason"])

    def test_a_missing_scene_is_listed_for_a_scene_style(self):
        r = self.pick(name="Trailmark", what="750 ml steel bottle", price="$34", goal="sales", product=True, facts=["a", "b", "c"])
        self.assertTrue(any("shot.scene" in m for m in r["missing"]))

    def test_unlabeled_photos_are_not_called_a_product(self):
        client_files(self.root, name="Trailmark", what="750 ml steel bottle", price="$34", goal="sales", facts=["a", "b", "c"])
        (self.root / "brand" / "references").mkdir(parents=True)
        (self.root / "brand" / "references" / "a.jpg").write_bytes(REAL_JPG)
        r = choose.run(self.root)[0]
        self.assertIn("no product photo", self.out(r)["product-hero"])
        self.assertTrue(any("not labelled" in a for a in r["ask"]))

    def test_engine_price_matches_settings(self):
        r = self.pick(name="Trailmark", what="750 ml steel bottle", price="$34", goal="sales", product=True, facts=["a", "b", "c"])
        (self.root / "creative").mkdir()
        (self.root / "creative" / "settings.json").write_text(json.dumps({"engines": ["fal"], "fal_resolution": "2K"}))
        r = choose.run(self.root)[0]
        self.assertEqual((r["engine"]["engine"], r["engine"]["usd"]), ("fal", 0.24))      # 2 pictures at $0.12 each

    def test_bad_idea_id_and_missing_files_stop_with_a_plain_message(self):
        client_files(self.root, name="A", what="B")
        with self.assertRaises(choose.ChooseError):
            choose.run(self.root, "nope")
        shutil.rmtree(self.root)
        with self.assertRaises(choose.ChooseError):
            choose.run(self.root)


class TestCommand(Base):
    def run_cmd(self, *args):
        buf, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(err):
            code = ads.main(["choose", "--client", str(self.root), *args])
        return code, buf.getvalue(), err.getvalue()

    def test_json_flag_prints_valid_json(self):
        client_files(self.root, name="Ridgeline Roofing", what="Free roof inspection", facts=["a", "b", "c"])
        code, out, _ = self.run_cmd("--idea", "idea-1", "--json")
        self.assertEqual(code, 0)
        self.assertIn("style", json.loads(out))

    def test_text_output_names_the_section_to_open(self):
        client_files(self.root, name="Ridgeline Roofing", what="Free roof inspection", facts=["a", "b", "c"])
        code, out, _ = self.run_cmd()
        self.assertEqual(code, 0)
        self.assertIn("BEST:", out)
        self.assertIn("Ruled out:", out)

    def test_apply_writes_a_style_only_where_there_is_none(self):
        client_files(self.root, name="Ridgeline Roofing", what="Free roof inspection", facts=["a", "b", "c"])
        self.run_cmd("--apply")
        d = json.loads((self.root / "brief.json").read_text())["ideas"][0]["static_design"]
        self.assertTrue(d["style"])
        d["style"] = "stat"
        b = json.loads((self.root / "brief.json").read_text())
        b["ideas"][0]["static_design"] = d
        (self.root / "brief.json").write_text(json.dumps(b))
        self.run_cmd("--apply")
        self.assertEqual(json.loads((self.root / "brief.json").read_text())["ideas"][0]["static_design"]["style"], "stat")

    def test_wrong_idea_exits_1(self):
        client_files(self.root, name="A", what="B")
        code, _, err = self.run_cmd("--idea", "nope")
        self.assertEqual(code, 1)
        self.assertIn("STOP", err)

    def test_the_examples_in_the_skill_can_be_chosen_for(self):
        for ex in ("bright-smile", "trailmark"):
            for r in choose.run(HERE / "example" / ex):
                self.assertTrue(r["style"]["id"])


class TestStylesFile(unittest.TestCase):
    SECTIONS = ("When it wins", "Layout", "Copy pattern", "Shot prompt pattern", "Backup")

    def test_every_style_has_its_own_section_with_the_five_parts(self):
        for sid in ads.load_styles():
            text = ads.style_section(sid)
            self.assertTrue(text.startswith("## "), sid)
            self.assertEqual(text.count("\n## "), 0, sid)         # only one section comes back
            for part in self.SECTIONS:
                self.assertIn(f"**{part}:**", text, f"{sid} lacks {part}")

    def test_choose_data_covers_every_style_and_only_real_ones(self):
        data = choose.load_data()
        self.assertEqual(set(data["styles"]), set(ads.load_styles()))
        for s in data["styles"].values():
            for r in s["requires"]:
                self.assertIn(r, data["requirements"])
        for rule in data["rules"]:
            for s in rule["add"]:
                self.assertIn(s, data["styles"])


if __name__ == "__main__":
    unittest.main()
