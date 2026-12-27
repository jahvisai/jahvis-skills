"""The choose step: the picked ad first, the reference pack second, the points table only to break a tie. No network, no engine, no key."""
import contextlib
import io
import json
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


def picked(root: Path, look="product photo on a table", fmt="image", pid="the-pick"):
    (root / "research").mkdir(parents=True, exist_ok=True)
    (root / "research" / "picked.md").write_text(f"# Picked ads\n\n## {pid}\n- ad_id: 123\n- format: {fmt}\n- days_running: 40\n- why: it ran a long time\n- look: {look}\n")


def client_files(root: Path, name, what, *, industry="", price="", deadline="", guarantee="", proof=None, facts=None, faq=None, rules=None,
                 goal="booking", idea=None, product=False, person=None, people=None, awareness="", audience="", look="product photo on a table",
                 kind="client", screenshot=False):
    root.mkdir(parents=True, exist_ok=True)
    cj = {"name": name, "goal": {"result": goal}, "offer": {"what": what, "price": price, "deadline": deadline,
          "guarantee": guarantee, "proof": proof or []}, "rules": rules or [], "facts": facts or [], "faq": faq or []}
    if industry:
        cj["business_type"] = industry
    if people is not None:
        cj["people"] = people
    if kind == "own":
        cj.update({"schema": 1, "type": "own"})
        (root / "advertiser.json").write_text(json.dumps(cj))
    else:
        cj["client_key"] = "x"
        (root / "client.json").write_text(json.dumps(cj))
    picked(root, look)
    i = {"id": "idea-1", "name": name, "status": "approved", "format": "static", "hook": what, "copy": {"on_image_line": what}, "static_design": {},
         "learns_from": {"pick": "the-pick"}}
    if awareness:
        i["awareness"] = awareness
    if audience:
        i["audience"] = audience
    i.update(idea or {})
    (root / "brief.json").write_text(json.dumps({"ideas": [i]}))
    ref = root / "brand" / "references"
    photos = []
    if product or person or screenshot:
        ref.mkdir(parents=True)
    if product:
        (ref / "product.jpg").write_bytes(REAL_JPG)
        photos.append({"file": "brand/references/product.jpg", "kind": "product", "shows": "the product", "must_stay_exact": ["shape"], "person": {"present": False, "name": ""}})
    if screenshot:
        (ref / "screen.jpg").write_bytes(REAL_JPG)
        photos.append({"file": "brand/references/screen.jpg", "kind": "screenshot", "shows": "the members page", "must_stay_exact": [], "person": {"present": False, "name": ""}})
    if person:
        (ref / "owner.jpg").write_bytes(REAL_JPG)
        photos.append({"file": "brand/references/owner.jpg", "kind": "person", "shows": "the owner", "must_stay_exact": [], "person": {"present": True, "name": person}})
        (ref / "consent").mkdir()
        (ref / "consent" / (person.lower().replace(" ", "-") + ".md")).write_text(OK_NOTE)
    if photos:
        (ref / "pack.json").write_text(json.dumps({"photos": photos}))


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


class TestThePickComesFirst(Base):
    def test_an_empty_or_unknown_learns_from_stops(self):
        client_files(self.root, name="Pipeline Plumbing", what="Same-day drain repair")
        b = json.loads((self.root / "brief.json").read_text())
        for lf in ({}, {"pick": "not-a-pick"}):
            b["ideas"][0]["learns_from"] = lf
            (self.root / "brief.json").write_text(json.dumps(b))
            with self.subTest(lf=lf), self.assertRaises(choose.ChooseError):
                choose.run(self.root)

    def test_the_pick_look_picks_the_style_and_route(self):
        r = self.pick(name="Pipeline Plumbing", what="Same-day drain repair", look="founder portrait talking to camera", people=[{"name": "Dee Pipe", "role": "owner"}])
        self.assertEqual(r["style"]["id"], "founder-post")
        self.assertEqual(r["route"], "native")
        self.assertIn("the-pick", r["reason"])
        self.assertEqual(r["pick"]["id"], "the-pick")

    def test_a_product_with_no_photo_is_not_ruled_out(self):
        r = self.pick(name="Kettle Co", what="A $64 kettle", price="$64", goal="sales", look="product photo on a kitchen counter, studio quality")
        self.assertEqual(r["route"], "photoshoot")
        self.assertIn(r["style"]["id"], ("product-hero", "feature-callout", "bold-type", "phone-photo"))
        self.assertTrue(any("product photo (optional)" in m for m in r["missing"]))
        for s in ("product-hero", "bold-type", "feature-callout", "phone-photo"):
            self.assertNotIn(s, self.out(r))

    def test_rules_md_can_make_the_product_real_photo_only(self):
        client_files(self.root, name="Kettle Co", what="A $64 kettle", price="$64", goal="sales", look="product photo on a counter")
        (self.root / "rules.md").write_text("## AI pictures\n\n- Product only from a real photo of it: yes\n")
        r = choose.run(self.root)[0]
        self.assertIn("rules.md", self.out(r)["product-hero"])

    def test_text_cards_are_held_back_unless_the_pick_is_one(self):
        r = self.pick(name="Pipeline Plumbing", what="Same-day drain repair", price="$89", facts=["Licensed", "Same-day visits", "Written price first"])
        self.assertNotEqual(r["route"], "card")
        self.assertIn("offer-card", [x["id"] for x in r["held_back"]])
        r2 = self.pick(name="Pipeline Plumbing", what="Same-day drain repair", price="$89", look="text card, bold text on a brand color")
        self.assertEqual(r2["route"], "card")
        self.assertIn("text card", r2["route_reason"])

    def test_the_answer_never_falls_back_to_text_cards_for_missing_photos(self):
        r = self.pick(name="Quiet Studio", what="Online pottery course", look="lifestyle phone photo")
        self.assertNotEqual(r["route"], "card")


class TestHonestyStillRulesOut(Base):
    def test_no_real_quote_means_no_review_style(self):
        r = self.pick(name="Pipeline Plumbing", what="Drain repair", proof=["Rated 4.8 from 90 reviews"], look="review quote card")
        self.assertIn("no real review", self.out(r)["review-quote"])

    def test_dentist_is_health_so_no_before_after(self):
        r = self.pick(name="Bright Smile Dental", what="New patient exam, X-rays and cleaning", price="$99")
        self.assertIn("health, legal, housing, money and employment", self.out(r)["before-after"])
        self.assertTrue(any("health" in c for c in r["careful"]))
        self.assertEqual(r["facts_used"]["industry"], "dental")

    def test_stat_needs_a_source(self):
        r = self.pick(name="Warm Meals Fund", what="Donate to feed a neighbor", goal="donations")
        self.assertIn("no number with a named source", self.out(r)["stat"])

    def test_calendar_needs_a_real_date(self):
        r = self.pick(name="Pipeline Plumbing", what="Drain repair", look="calendar with a date circled")
        self.assertIn("no real date", self.out(r)["calendar"])
        r2 = self.pick(name="Pipeline Plumbing", what="Drain repair", deadline="March 3", look="calendar with a date circled")
        self.assertEqual(r2["style"]["id"], "calendar")

    def test_a_client_rule_against_before_after_rules_it_out(self):
        r = self.pick(name="Fresh Coat Painting", what="Interior painting", rules=["No before and after photos"])
        self.assertIn("before-after", self.out(r))


class TestPeople(Base):
    def test_own_business_founder_needs_no_consent_file_only_a_listing(self):
        r = self.pick(name="Sam Builds", what="A membership for new founders", kind="own", industry="creator, community or membership",
                      people=[{"name": "Sam Owner", "role": "founder", "is_owner": True}], look="founder selfie with a story")
        self.assertIn(r["style"]["id"], ("founder-post", "founder"))
        self.assertEqual(r["facts_used"]["people_who_may_appear"], ["Sam Owner"])

    def test_own_business_with_nobody_listed_is_told_how_to_list_themselves(self):
        r = self.pick(name="Sam Builds", what="A membership for new founders", kind="own", look="founder selfie")
        unlock = " ".join(x["unlock"] for x in r["ruled_out"] if x["id"] == "founder-post")
        self.assertIn('"people"', unlock)
        self.assertIn("is_owner", unlock)
        self.assertNotIn("consent", json.dumps(r["ruled_out"]).lower().replace("no written ok is on file", ""))

    def test_a_consent_file_alone_does_not_put_a_person_in_an_ad(self):
        r = self.pick(name="Maya Lee Coaching", what="Coaching for new managers", person="Maya Lee", goal="booked calls", look="founder portrait")
        self.assertIn("founder", self.out(r))                                        # Maya has a photo and an OK file, but is not in people
        self.assertEqual(r["facts_used"]["people_who_may_appear"], [])

    def test_a_listed_person_with_a_photo_can_be_the_founder(self):
        r = self.pick(name="Maya Lee Coaching", what="Coaching for new managers", person="Maya Lee", goal="booked calls", look="founder portrait",
                      people=[{"name": "Maya Lee", "role": "founder"}])
        self.assertNotIn("founder", self.out(r))


class TestCreatorBusiness(Base):
    def test_creator_type_is_known_and_prefers_personal_looks(self):
        r = self.pick(name="Night Shift Writers", what="A paid community for writers", industry="creator, community or membership",
                      people=[{"name": "Ana Ink", "role": "founder", "is_owner": True}], look="photo", kind="own", screenshot=True,
                      proof=['"I finished my first draft in six weeks." Lee, member'])
        self.assertEqual(r["facts_used"]["industry"], "creator")
        self.assertIn(r["style"]["id"], ("founder-post", "dashboard", "member-win", "founder", "phone-photo"))
        self.assertNotIn("dashboard", self.out(r))
        self.assertNotIn("member-win", self.out(r))


class TestCommand(Base):
    def run_cmd(self, *args):
        o, e = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
            code = ads.main(["choose", "--client", str(self.root), *args])
        return code, o.getvalue(), e.getvalue()

    def test_json_and_text_name_route_style_reason_and_price(self):
        client_files(self.root, name="Pipeline Plumbing", what="Same-day drain repair", look="phone photo of hands fixing a sink")
        code, out, _ = self.run_cmd("--json")
        self.assertEqual(code, 0)
        r = json.loads(out)[0]
        for k in ("route", "style", "reason", "missing", "engine", "pick"):
            self.assertIn(k, r)
        code, out, _ = self.run_cmd()
        self.assertIn("ROUTE:", out)
        self.assertIn("Learns from: the-pick", out)

    def test_apply_writes_route_and_style_only_where_there_is_none(self):
        client_files(self.root, name="Pipeline Plumbing", what="Same-day drain repair", look="product photo")
        self.assertEqual(self.run_cmd("--apply")[0], 0)
        d = json.loads((self.root / "brief.json").read_text())["ideas"][0]["static_design"]
        self.assertTrue(d["style"] and d["route"])

    def test_same_answer_every_time_and_no_file_changes(self):
        client_files(self.root, name="Pipeline Plumbing", what="Same-day drain repair")
        before = (self.root / "brief.json").read_text()
        self.assertEqual(choose.run(self.root), choose.run(self.root))
        self.assertEqual((self.root / "brief.json").read_text(), before)

    def test_wrong_idea_exits_1(self):
        client_files(self.root, name="Pipeline Plumbing", what="Same-day drain repair")
        code, _, err = self.run_cmd("--idea", "nope")
        self.assertEqual(code, 1)
        self.assertIn("STOP", err)

    def test_the_examples_in_the_skill_can_be_chosen_for(self):
        for ex in ("bright-smile", "trailmark"):
            for r in choose.run(HERE / "example" / ex):
                self.assertTrue(r["style"]["id"] and r["route"])


class TestStylesFile(unittest.TestCase):
    SECTIONS = ("When it wins", "Layout", "Copy pattern", "Shot prompt pattern", "Backup", "Route")

    def test_every_style_has_its_own_section(self):
        for sid in ads.load_styles():
            text = ads.style_section(sid)
            self.assertTrue(text.startswith("## "), sid)
            self.assertEqual(text.count("\n## "), 0, sid)
            for part in self.SECTIONS:
                self.assertIn(f"**{part}:**", text, f"{sid} lacks {part}")

    def test_choose_data_covers_every_style_and_only_real_ones(self):
        data = choose.load_data()
        self.assertEqual(set(data["styles"]), set(ads.load_styles()))
        for s in data["styles"].values():
            self.assertIn(s["route"], ("photoshoot", "native", "card"))
            for r in s["requires"]:
                self.assertIn(r, data["requirements"])
        for rule in data["rules"]:
            for s in rule["add"]:
                self.assertIn(s, data["styles"])
        for sig in data["pick_signals"]:
            for s in sig["styles"]:
                self.assertIn(s, data["styles"])
        lines = [s["pick_if"] for s in data["styles"].values()]
        self.assertEqual(len(set(lines)), len(lines))

    def test_creator_business_type_is_listed(self):
        self.assertEqual(choose.load_data()["industries"]["creator"]["name"], "creator, community or membership")


if __name__ == "__main__":
    unittest.main()
