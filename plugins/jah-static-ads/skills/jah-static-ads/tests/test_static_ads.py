"""Run: python3 -m unittest discover -s tests   (from the skill folder)"""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import ads  # noqa: E402

EXAMPLE = HERE / "example" / "bright-smile"


def have_chrome():
    try:
        ads.find_chrome()
        return True
    except ads.Fail:
        return False



def builder_errors_for_rows(rows):
    """Run the launch rows through jah-ad-builder's own validator, if that plugin sits next to this one (the repo does).
    Returns the errors that name an ad. [] means the rows are valid for the ad builder."""
    base = HERE.parents[2] / "jah-ad-builder" / "skills" / "jah-ad-builder"
    if not (base / "scripts" / "ad_package.py").exists():
        return None
    sys.path.insert(0, str(base / "scripts"))
    import ad_package
    pkg = json.loads((base / "templates" / "ad-package.example.json").read_text())
    ads = []
    for r in rows:
        ad = {k: v for k, v in r.items() if k not in ("idea", "format", "approved")}
        ad["name"] = ad.pop("ad_name")
        ad["files"] = {k: v for k, v in r["files"].items()}
        if r["format"] == "static":
            ad["files"].pop("video", None)
        ads.append(ad)
    pkg["ads"] = ads
    err, _warn = ad_package.check(pkg, None)
    return [e for e in err if e.startswith("ads[")]


class Workspace(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.client = Path(self.tmp.name) / "client"
        shutil.copytree(EXAMPLE, self.client, ignore=shutil.ignore_patterns("creative"))

    def tearDown(self):
        self.tmp.cleanup()

    def run_cmd(self, *args):
        return ads.main([*args, "--client", str(self.client)])


class TestPlanAndLaunch(Workspace):
    def test_plan_writes_only_approved_static_ideas(self):
        self.assertEqual(self.run_cmd("plan"), 0)
        ids = sorted(p.parent.name for p in (self.client / "creative").glob("*/concept.json"))
        self.assertEqual(ids, ["new-dentist-checklist", "new-patient-99", "patients-say", "saturday-open", "usual-vs-ours"])  # the video idea is skipped

    def test_plan_fails_with_no_ideas(self):
        (self.client / "brief.json").write_text(json.dumps({"ideas": []}))
        self.assertEqual(self.run_cmd("plan"), 1)

    def test_plan_fails_with_no_approved_idea(self):
        b = json.loads((self.client / "brief.json").read_text())
        for i in b["ideas"]:
            i["status"] = "proposed"
        (self.client / "brief.json").write_text(json.dumps(b))
        self.assertEqual(self.run_cmd("plan"), 1)

    def test_render_with_zero_concepts_fails(self):
        self.assertEqual(self.run_cmd("render"), 1)

    def test_bad_brand_color_is_refused(self):
        bj = self.client / "brand" / "brand.json"
        bj.write_text(json.dumps({"colors": {"primary": "teal"}}))
        self.run_cmd("plan")
        self.assertEqual(self.run_cmd("render"), 1)

    def test_launch_needs_rendered_files(self):
        self.run_cmd("plan")
        self.assertEqual(self.run_cmd("launch"), 1)


@unittest.skipUnless(have_chrome(), "Chrome not installed")
class TestRender(Workspace):
    def test_full_run_makes_files_sheet_and_launch_rows(self):
        self.assertEqual(self.run_cmd("plan"), 0)
        self.assertEqual(self.run_cmd("render", "--idea", "usual-vs-ours"), 0)
        for s, (w, h) in ads.SIZES.items():
            f = self.client / "creative" / "usual-vs-ours" / f"{s}.png"
            self.assertEqual(ads.png_size(f), (w, h))
        self.assertEqual(self.run_cmd("sheet", "--out", str(self.client / "sheet.png")), 1)  # other ideas not rendered yet
        self.assertEqual(self.run_cmd("launch", "--idea", "usual-vs-ours", "--campaign", "test-campaign"), 0)
        rows = json.loads((self.client / "launch-sheet.json").read_text())
        self.assertEqual(len(rows), 1)
        r = rows[0]
        self.assertEqual(set(r["files"]), {"1x1", "4x5", "9x16"})
        self.assertEqual(r["utm"]["source"], "meta")
        self.assertEqual(r["utm"]["campaign"], "test-campaign")
        self.assertIs(r["approved"], False)
        self.assertEqual(self.run_cmd("check"), 0)

    def test_check_fails_on_long_headline_and_wrong_size(self):
        self.run_cmd("plan")
        self.run_cmd("render", "--idea", "usual-vs-ours")
        self.run_cmd("launch", "--idea", "usual-vs-ours")
        p = self.client / "launch-sheet.json"
        rows = json.loads(p.read_text())
        rows[0]["headlines"] = ["This headline is far longer than twenty seven characters"]
        p.write_text(json.dumps(rows))
        self.assertEqual(self.run_cmd("check"), 1)
        rows[0]["headlines"] = ["ok"]
        p.write_text(json.dumps(rows))
        shutil.copy(self.client / "creative" / "usual-vs-ours" / "1x1.png", self.client / "creative" / "usual-vs-ours" / "4x5.png")
        self.assertEqual(self.run_cmd("check"), 1)

    def test_a_size_can_use_its_own_photo_and_a_missing_one_fails(self):
        self.run_cmd("plan")
        c = self.client / "creative" / "usual-vs-ours" / "concept.json"
        d = json.loads(c.read_text())
        self.assertIn("9x16", d["photo_by_size"])
        self.assertEqual(self.run_cmd("render", "--idea", "usual-vs-ours", "--sizes", "9x16"), 0)
        d["photo_by_size"] = {"9x16": "brand/photos/nope.jpg"}
        c.write_text(json.dumps(d))
        self.assertEqual(self.run_cmd("render", "--idea", "usual-vs-ours", "--sizes", "9x16"), 1)

    def test_missing_photo_file_fails(self):
        self.run_cmd("plan")
        c = self.client / "creative" / "saturday-open" / "concept.json"
        d = json.loads(c.read_text())
        d["photo"] = "brand/photos/nope.jpg"
        c.write_text(json.dumps(d))
        self.assertEqual(self.run_cmd("render", "--idea", "saturday-open"), 1)

    def test_text_is_drawn_with_special_characters_safely(self):
        self.run_cmd("plan")
        c = self.client / "creative" / "usual-vs-ours" / "concept.json"
        d = json.loads(c.read_text())
        d["copy"]["headline"] = 'Tom & Jerry <b>say</b> "hi" *now*'
        c.write_text(json.dumps(d))
        self.assertEqual(self.run_cmd("render", "--idea", "usual-vs-ours", "--sizes", "1x1"), 0)



class TestOfficialBriefTemplate(Workspace):
    """The shape every skill reads: the brief skill's own template, filled in."""

    def fill(self):
        t = json.loads((HERE / "tests" / "fixtures" / "brief-template.json").read_text())
        i = t["ideas"][0]
        i.update({"id": "price-first", "name": "Price first", "status": "approved", "format": "static", "hook": "Your first visit costs $99",
                  "main_point": "A clear price before you come in.", "learns_from": {"pick": "office-photo-offer"},
                  "static_design": {"photo": "brand/photos/front-desk.jpg"}})
        i["copy"].update({"primary_texts": ["New patients pay $99 for an exam, X-rays and a cleaning.", "See the price before you book.", "Pick a time online."],
                          "headlines": ["New patient visit, $99", "See the price first", "Book online"], "descriptions": ["Book online", "Same-week visits"],
                          "cta": "Book Now", "on_image_line": "Your first visit costs *$99*"})
        t["ideas"].append({**json.loads(json.dumps(i)), "id": "later", "status": "proposed"})
        (self.client / "brief.json").write_text(json.dumps(t))

    def test_template_filled_in_makes_one_concept_and_skips_unapproved(self):
        self.fill()
        self.assertEqual(self.run_cmd("plan"), 0)
        self.assertTrue((self.client / "creative" / "price-first" / "concept.json").exists())
        self.assertFalse((self.client / "creative" / "later").exists())
        c = json.loads((self.client / "creative" / "price-first" / "concept.json").read_text())
        self.assertEqual(c["copy"]["headline"], "Your first visit costs *$99*")
        self.assertEqual(c["ad"]["cta"], "BOOK_TRAVEL")  # Meta's own name for the Book Now button

    def test_unfilled_template_is_not_approved_so_plan_fails(self):
        shutil.copy(HERE / "tests" / "fixtures" / "brief-template.json", self.client / "brief.json")
        self.assertEqual(self.run_cmd("plan"), 1)

    def test_launch_rows_pass_the_ad_builder_validator(self):
        self.assertEqual(self.run_cmd("plan"), 0)
        self.assertEqual(self.run_cmd("render"), 0)
        self.assertEqual(ads.main(["launch", "--client", str(self.client), "--campaign", "c1", "--url", "https://brightsmile.example/offer"]), 0)
        rows = json.loads((self.client / "launch-sheet.json").read_text())
        errs = builder_errors_for_rows(rows)
        if errs is None:
            self.skipTest("jah-ad-builder is not next to this plugin")
        self.assertEqual(errs, [])


@unittest.skipUnless(have_chrome(), "Chrome not installed")
class TestLayouts(Workspace):
    """Every layout, every size: the words fit, nothing sticks out of the safe box, and the failure cases fail."""

    def concept(self, cid, layout, **extra):
        copy = {"headline": "Exam, X-rays and a *cleaning*", "kicker": "New patients", "sub": "Clear price first.", "cta": "Book Now",
                "cta_sub": "brightsmile.example", "footer": "Small print here.",
                "items": ["Same-week visits", "Price before we start"], "badge": {"top": "Total", "big": "$99", "bottom": "New patients"},
                "compare": {"left": ["a", "b"], "right": ["c", "d"]}, "proof": "Rated 4.9 from 212 Google reviews"}
        copy.update(extra.pop("copy", {}))
        c = {"id": cid, "layout": layout, "copy": copy, "photo": extra.pop("photo", "brand/photos/front-desk.jpg"), "photo_source": "client",
             "learns_from": {"pick": "office-photo-offer"}, "route": "photoshoot"}
        if not c["photo"]:
            c["route"] = ""                   # a photoshoot idea is never drawn without its picture; these check the layout alone
        c.update(extra)
        d = self.client / "creative" / cid
        d.mkdir(parents=True, exist_ok=True)
        (d / "concept.json").write_text(json.dumps(c))
        bp = self.client / "brief.json"         # render checks that the idea behind a concept is still in brief.json with the same pick
        brief = json.loads(bp.read_text())
        if not any(i.get("id") == cid for i in brief["ideas"]):
            brief["ideas"].append({"id": cid, "name": cid, "status": "proposed", "format": "static", "learns_from": c["learns_from"]})
            bp.write_text(json.dumps(brief))
        return d

    def test_layout_list_has_photo_led_layouts_and_a_review_layout(self):
        import layouts
        for name in ("photo", "split", "offer", "review", "checklist", "compare"):
            self.assertIn(name, layouts.LAYOUTS)
        self.assertIn("review", layouts.NEEDS_PROOF)

    def test_every_layout_fits_every_size_with_a_photo_and_without(self):
        for layout in ("photo", "split", "offer", "review", "checklist", "compare"):
            copy = {"headline": "They told me the price before I sat down. No surprises."} if layout == "review" else {}
            extra = {"quote_by": "Sam R., Google review"} if layout == "review" else {}
            for photo in ("brand/photos/front-desk.jpg", ""):
                with self.subTest(layout=layout, photo=bool(photo)):
                    self.concept(f"t-{layout}", layout, photo=photo, copy={**copy, **extra})
                    self.assertEqual(self.run_cmd("render", "--idea", f"t-{layout}", "--check-only"), 0)

    def test_designed_text_layouts_fit_every_size_with_and_without_a_photo(self):
        extra = {"stat": {"stat": "1 in 3", "source": "Example Survey 2025", "source_url": "https://example.org/s"},
                 "thread": {"thread": [{"from": "them", "text": "Do I need insurance?"}, {"from": "us", "text": "No. Same price for everyone."}]},
                 "problemfix": {"problem": "You find out the price at the desk.", "fix": "We tell you the price before you book."},
                 "compare": {"compare": {"left": ["Price after", "Weeks to wait", "One size"], "right": ["Price before", "Same week", "Text us, we reply"]}},
                 "checklist": {"items": ["Full exam", "X-rays", "Cleaning", "Price first"], "sub": "No surprise bill."},
                 "offer": {"items": ["Exam", "X-rays", "Cleaning"]}}
        cj = self.client / "client.json"
        d = json.loads(cj.read_text())
        d["offer"]["proof"].append("1 in 3 adults skip the dentist (Example Survey 2025)")       # a stat must be in the proof too
        cj.write_text(json.dumps(d))
        for layout in ("stat", "thread", "problemfix", "native", "offer", "compare", "checklist"):
            for photo in ("brand/photos/front-desk.jpg", ""):
                with self.subTest(layout=layout, photo=bool(photo)):
                    self.concept(f"d-{layout}", layout, photo=photo, copy=extra.get(layout, {}))
                    self.assertEqual(self.run_cmd("render", "--idea", f"d-{layout}", "--check-only"), 0)

    def test_designed_layouts_fill_the_safe_box_instead_of_leaving_it_empty(self):
        import layouts
        page = layouts.build("stat", ads.SIZES["4x5"], ads.safe_box("4x5"), ads.load_brand(self.client),
                             {"headline": "of adults skip the dentist", "stat": "1 in 3", "source": "Example 2025"}, "")
        self.assertIn("grp d st", page)               # the group stretches to the full safe box
        self.assertIn("data-max", page)

    def test_9x16_text_stays_out_of_meta_zones(self):
        import layouts
        W, H = ads.SIZES["9x16"]
        sl, st, sw, sh = ads.safe_box("9x16")
        self.assertAlmostEqual(st / H, 0.14, places=2)
        self.assertAlmostEqual((H - st - sh) / H, 0.35, places=2)
        self.assertAlmostEqual(sl / W, 0.06, places=2)
        for layout in layouts.LAYOUTS:
            page = layouts.build(layout, (W, H), ads.safe_box("9x16"), ads.load_brand(self.client), {"headline": "Hi", "proof": "x"}, "")
            self.assertIn(f"top:{st}px", page)          # the words live inside the safe box
            self.assertIn(f"height:{sh}px", page)

    def test_too_much_text_fails_instead_of_overflowing(self):
        self.concept("t-long", "split", copy={"headline": "word " * 500})
        self.assertEqual(self.run_cmd("render", "--idea", "t-long", "--sizes", "9x16"), 1)

    def test_missing_photo_file_fails_on_a_new_layout(self):
        self.concept("t-nophoto", "split", photo="brand/photos/not-here.jpg")
        self.assertEqual(self.run_cmd("render", "--idea", "t-nophoto"), 1)

    def test_review_layout_refuses_with_no_proof_in_client_json(self):
        cj = json.loads((self.client / "client.json").read_text())
        cj["offer"]["proof"] = []
        (self.client / "client.json").write_text(json.dumps(cj))
        self.concept("t-review", "review", copy={"headline": "They told me the price before I sat down. No surprises."})
        self.assertEqual(self.run_cmd("render", "--idea", "t-review"), 1)

    def test_review_layout_refuses_a_proof_line_that_is_not_in_client_json(self):
        self.concept("t-review", "review", copy={"headline": "They told me the price before I sat down. No surprises.",
                                                 "proof": "Rated 5.0 from 900 reviews"})
        self.assertEqual(self.run_cmd("render", "--idea", "t-review"), 1)

    def test_review_layout_refuses_an_invented_quote(self):
        self.concept("t-review", "review", copy={"headline": "Best dentist on earth"})
        self.assertEqual(self.run_cmd("render", "--idea", "t-review"), 1)

    def test_review_layout_refuses_an_empty_proof_line(self):
        self.concept("t-review", "review", copy={"headline": "They told me the price before I sat down. No surprises.", "proof": ""})
        self.assertEqual(self.run_cmd("render", "--idea", "t-review"), 1)

    def test_plan_gives_the_review_idea_a_proof_line(self):
        self.assertEqual(self.run_cmd("plan"), 0)
        c = json.loads((self.client / "creative" / "patients-say" / "concept.json").read_text())
        self.assertEqual(c["layout"], "review")
        self.assertEqual(c["copy"]["proof"], "Rated 4.9 from 212 Google reviews")

    def test_photo_focus_per_size_and_zoom_are_read(self):
        import layouts
        self.assertEqual(layouts.parse_focus("50% 30%"), ("50% 30%", "1", "50% 50%"))
        self.assertEqual(layouts.parse_focus("1.3@40% 20%@50% 100%"), ("40% 20%", "1.3", "50% 100%"))
        with self.assertRaises(ValueError):
            layouts.parse_focus("big@1 1")


if __name__ == "__main__":
    unittest.main()
