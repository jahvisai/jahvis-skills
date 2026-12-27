"""The rebuilt flow: winners first, three routes, per-advertiser AI rules, the brand check, the claims check and the renderer gaps.
No network, no engine, no key. Render tests need Chrome."""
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
import advertiser  # noqa: E402
import claims  # noqa: E402
import engines  # noqa: E402
import layouts  # noqa: E402
import refs  # noqa: E402
import rules  # noqa: E402
import shoot  # noqa: E402

PHOTOS = HERE / "example" / "bright-smile" / "brand" / "photos"
DARK = {"mode": "dark", "palette": {"background": "#0b0e16", "surface": "#161b27", "text": "#f4eee1", "primary": "#2e9bff", "headline": "#f4eee1", "accent": "#d99a30"},
        "fonts": {"headline": "Avenir Next", "body": "Avenir Next", "label": "Menlo"},
        "headline": {"colors": ["#f4eee1", "#8fcbff"], "never_colors": ["#d99a30"]}, "banned_backgrounds": ["#ffffff"], "never": ["a white background"]}
PROOF = ["212 members (counted 2026-12-01)", "\"I finished my first draft in six weeks.\" Lee, member", "Weekly live writing sprints",
         "Feedback on every chapter you post", "Private member forum"]


def have_chrome():
    try:
        ads.find_chrome()
        return True
    except Exception:
        return False


def quiet(fn, *a):
    o, e = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(o), contextlib.redirect_stderr(e):
        code = fn(*a)
    return code, o.getvalue() + e.getvalue()


def staged(root: Path, ideas: list, design=None, rules_md="", people=None, test="angle") -> Path:
    """An own-business staged folder: marketing/ads with 1-research, 2-creative/<batch>, 3-launches."""
    a = root / "marketing" / "ads"
    for st in ("1-research", "2-creative/2026-12-23-batch", "2-creative/_photos", "3-launches", "4-reports"):
        (a / st).mkdir(parents=True, exist_ok=True)
    adv = {"schema": 1, "type": "own", "name": "Night Shift Writers", "website": "https://example.com/join", "business_type": "creator, community or membership",
           "offer": {"what": "A paid community for writers who work a day job", "price": "$25 a month", "deadline": "January 15, 2027", "proof": PROOF},
           "brand": {"colors": ["#2e9bff", "#d99a30"], "fonts": ["Avenir Next"], **({"design": design} if design else {})},
           "people": people if people is not None else [{"name": "Ana Ink", "role": "founder", "is_owner": True}]}
    (a / "advertiser.json").write_text(json.dumps(adv))
    (a / "1-research" / "picked.md").write_text("# Picked ads\n\n## founder-note\n- ad_id: 1\n- format: image\n- days_running: 70\n- why: plain talk\n"
                                                 "- look: founder portrait with a short story\n")
    shutil.copy(PHOTOS / "dentist-greeting.jpg", a / "2-creative" / "_photos" / "ana.jpg")
    shutil.copy(PHOTOS / "front-desk.jpg", a / "2-creative" / "_photos" / "screen.jpg")
    (a / "2-creative" / "_photos" / "pack.json").write_text(json.dumps({"photos": [
        {"file": "brand/references/ana.jpg", "kind": "person", "shows": "Ana at her desk", "must_stay_exact": ["face"], "person": {"present": True, "name": "Ana Ink"}},
        {"file": "brand/references/screen.jpg", "kind": "screenshot", "shows": "the members page", "must_stay_exact": [], "person": {"present": False, "name": ""}}]}))
    if rules_md:
        (a / "rules.md").write_text(rules_md)
    (a / "2-creative" / "2026-12-23-batch" / "brief.json").write_text(json.dumps({"test": test, "ideas": ideas}))
    return root


def idea(iid, layout, line, lf=None, **d):
    return {"id": iid, "name": iid, "status": "approved", "format": "static", "hook": line, "learns_from": {"pick": "founder-note"} if lf is None else lf,
            "copy": {"on_image_line": line, "cta": "Learn More", "button_text": "Join the sprint", "headlines": ["Write with us"]}, "static_design": {"layout": layout, **d}}


NATIVES = [
    idea("notes", "notes", "Write a book with a *day job*", items=["Weekly live writing sprints", "Feedback on every chapter you post", "Private member forum"]),
    idea("calendar", "calendar", "Doors close *January 15*", calendar={"year": 2027, "month": 1, "day": 15}),
    idea("messages", "messages", "The question we get *most*", thread=[{"from": "them", "text": "Do I need a finished chapter to join?"},
                                                                        {"from": "us", "text": "No. Feedback on every chapter you post."}]),
    idea("lockscreen", "lockscreen", "Your sprint starts *now*", notifications=[{"app": "Night Shift", "title": "The sprint starts now", "text": "Weekly live writing sprints."}]),
    idea("founder-post", "founder-post", "I wrote my first book *before work*", photo="brand/references/ana.jpg", photo_source="client",
         post="I had a day job and no time, so I started a room where we write together.",
         shot={"type": "team_at_work", "scene": "", "refs": [], "person": {"type": "real", "name": "Ana Ink", "role": "founder"}}),
    idea("dashboard", "dashboard", "*212 members* write here", photo="brand/references/screen.jpg", photo_source="client", sub="Weekly live writing sprints."),
    idea("member-win", "member-win", "A first draft in *six weeks*", quote="I finished my first draft in six weeks.", person_name="Lee"),
    idea("pinned", "pinned", "Write with *212 members*", photo="brand/references/screen.jpg", photo_source="client", pins=["Private member forum"]),
]


class Tmp(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.root = Path(self.t.name)

    def tearDown(self):
        self.t.cleanup()

    def drafts(self, f):
        return f / "marketing" / "ads" / "2-creative" / "2026-12-23-batch" / "drafts"


class TestWinnersFirst(Tmp):
    def test_empty_or_unknown_learns_from_fails_plan(self):
        for lf in ({}, {"pick": "nobody-picked-this"}):
            f = staged(self.root / str(len(lf)), [idea("a", "notes", "Write a book", lf=lf, items=["Private member forum"])])
            code, out = quiet(ads.main, ["plan", "--folder", str(f)])
            self.assertEqual(code, 1, out)
            self.assertIn("learns_from", out)

    def test_a_pick_that_exists_passes_and_is_recorded(self):
        f = staged(self.root, [idea("a", "notes", "Write a book", items=["Private member forum"])])
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        c = json.loads((self.drafts(f) / "a" / "concept.json").read_text())
        self.assertEqual(c["learns_from"], {"pick": "founder-note"})
        self.assertIn("founder portrait", c["look"])
        self.assertEqual(c["route"], "native")

    def test_render_fails_when_the_concept_lost_its_pick(self):
        f = staged(self.root, [idea("a", "notes", "Write a book", items=["Private member forum"])])
        quiet(ads.main, ["plan", "--folder", str(f)])
        p = self.drafts(f) / "a" / "concept.json"
        c = json.loads(p.read_text())
        c["learns_from"] = {}
        p.write_text(json.dumps(c))
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--check-only"])
        self.assertEqual(code, 1)
        self.assertIn("learns_from", out)

    def test_winners_lists_picks_or_says_there_are_none(self):
        f = staged(self.root, [])
        code, out = quiet(ads.main, ["winners", "--folder", str(f)])
        self.assertEqual(code, 0)
        self.assertIn("founder-note", out)
        self.assertIn("70", out)
        (f / "marketing" / "ads" / "1-research" / "picked.md").unlink()
        code, out = quiet(ads.main, ["winners", "--folder", str(f)])
        self.assertIn("No picked ads yet.", out)

    def test_staged_folder_writes_into_the_batch_drafts(self):
        f = staged(self.root, [idea("a", "notes", "Write a book", items=["Private member forum"])])
        quiet(ads.main, ["plan", "--folder", str(f)])
        self.assertTrue((self.drafts(f) / "a" / "concept.json").exists())
        self.assertFalse((f / "marketing" / "ads" / "creative").exists())

    def test_the_batch_must_say_hook_test_or_angle_test(self):
        f = staged(self.root, [idea("a", "notes", "Write a book", items=["Private member forum"])], test="something")
        code, out = quiet(ads.main, ["plan", "--folder", str(f)])
        self.assertEqual(code, 1)
        self.assertIn('"hook"', out)


class TestPeopleRules(Tmp):
    PERSON = {"type": "real", "name": "Ana Ink", "role": "founder"}

    def folder(self, rules_md="", people=None):
        f = staged(self.root, [], rules_md=rules_md, people=people)
        return f / "marketing" / "ads"

    def test_own_business_listed_founder_gets_an_ai_photoshoot_with_no_consent_file(self):
        a = self.folder()
        self.assertFalse((a / "2-creative" / "_photos" / "consent").exists())
        rules.check_person(a, self.PERSON, photo_is_ai=True)

    def test_own_business_with_nobody_listed_is_told_how_to_list_themselves(self):
        a = self.folder(people=[])
        with self.assertRaises(rules.Refuse) as e:
            rules.check_person(a, self.PERSON, photo_is_ai=True)
        self.assertIn('"is_owner": true', str(e.exception))
        self.assertNotIn("consent", str(e.exception).lower())

    def test_consent_required_in_rules_md_brings_the_consent_file_back(self):
        a = self.folder(rules_md="## AI pictures\n\n- Written OK on file before any real person is shown: yes\n")
        with self.assertRaises(rules.Refuse) as e:
            rules.check_person(a, self.PERSON, photo_is_ai=True)
        self.assertIn("consent/ana-ink.md", str(e.exception))
        (a / "2-creative" / "_photos" / "consent").mkdir()
        (a / "2-creative" / "_photos" / "consent" / "ana-ink.md").write_text("I, Ana Ink, say yes to photos and AI-made pictures of me in ads. 2026-12-01.")
        rules.check_person(a, self.PERSON, photo_is_ai=True)

    def test_an_invented_person_still_cannot_play_the_founder(self):
        with self.assertRaises(rules.Refuse):
            rules.check_person(self.folder(), {"type": "ai", "role": "founder"}, photo_is_ai=True)

    def test_a_child_scene_is_refused_by_default_and_allowed_by_rules_md(self):
        a = self.folder()
        shot = {"type": "scene", "scene": "a parent reading with a child at a desk"}
        with self.assertRaises(rules.Refuse) as e:
            rules.check_scene_text(shot, rules.ai_rules(a))
        self.assertIn("Children: yes", str(e.exception))
        b = staged(self.root / "kids", [], rules_md="## AI pictures\n\n- Children: yes\n") / "marketing" / "ads"
        rules.check_scene_text(shot, rules.ai_rules(b))


class TestClaims(Tmp):
    def setUp(self):
        super().setUp()
        f = staged(self.root, [])
        self.ws = advertiser.locate(f)
        self.adv = advertiser.load(self.ws)

    def test_a_number_not_in_the_pool_fails(self):
        p = claims.problems(self.ws, self.adv, {"headline": "Join *500 writers*"}, "x")
        self.assertTrue(any("500" in m and claims.MSG in m for m in p), p)
        self.assertEqual(claims.problems(self.ws, self.adv, {"headline": "Join *212 members*"}, "x"), [])

    def test_a_checklist_line_must_trace_to_the_pool(self):
        p = claims.problems(self.ws, self.adv, {"headline": "Write", "items": ["Private member forum", "Free coaching calls"]}, "x")
        self.assertEqual(len(p), 1)
        self.assertIn("Free coaching calls", p[0])
        ok = claims.problems(self.ws, self.adv, {"headline": "Write", "items": ["A room to write in"],
                                                  "item_sources": {"A room to write in": "Weekly live writing sprints"}}, "x")
        self.assertEqual(ok, [])


class TestPromptsAndEngines(Tmp):
    def test_a_built_prompt_has_all_four_recipe_parts(self):
        a = staged(self.root, []) / "marketing" / "ads"
        shot = {"type": "scene", "scene": "a desk at dawn with a notebook", "refs": [], "words": ["Draft 1"], "symbols": ["a checkmark"], "needs_product": False}
        prompt, _ = refs.build_prompt(a, shot, {"photos": []}, ratio="4:5")
        self.assertTrue(prompt.startswith("Shape: 4:5."))
        self.assertTrue(prompt.endswith("Shape again: 4:5."))
        self.assertIn("Constraints: render only what is described", prompt)
        self.assertIn('"Draft 1"', prompt)
        self.assertIn("third", prompt.lower())
        self.assertIn("corner empty", prompt)
        self.assertIn("never as a word", prompt)
        dropped, _ = refs.build_prompt(a, shot, {"photos": []}, ratio="4:5", drop_words=True)
        self.assertNotIn('"Draft 1"', dropped)

    def test_a_competitor_picture_is_never_a_reference(self):
        a = staged(self.root, []) / "marketing" / "ads"
        shutil.copy(PHOTOS / "front-desk.jpg", a / "1-research" / "their-ad.jpg")
        with self.assertRaises(ValueError) as e:
            refs.check_own_material(a, a / "1-research" / "their-ad.jpg")
        self.assertIn("never sent", str(e.exception))
        refs.check_own_material(a, a / "2-creative" / "_photos" / "ana.jpg")

    def test_fal_refuses_to_guess_the_reference_field(self):
        self.assertEqual(engines.ref_field("fal-ai/nano-banana-2/edit"), "image_urls")
        with self.assertRaises(engines.EngineError) as e:
            engines.ref_field("fal-ai/some-new-model/edit")
        self.assertIn("Nothing was sent", str(e.exception))

    def test_two_word_failures_drop_words_from_the_picture(self):
        a = staged(self.root, []) / "marketing" / "ads"
        lk = {"attempts": [{"n": 1, "status": "new", "kind": "design"}, {"n": 2, "status": "new", "kind": "design"}]}
        shoot.save_likeness(a, "x", lk)
        for n in (1, 2):
            ns = type("A", (), {"client": str(a), "idea": "x", "attempt": n, "confirm": None, "na": "", "fail": "words", "passed": False, "note": ""})()
            quiet(shoot.cmd_likeness, ns)
        self.assertEqual(shoot.load_likeness(a, "x")["text_fails"], 2)

    def test_only_the_person_confirms_their_likeness(self):
        a = staged(self.root, []) / "marketing" / "ads"
        shoot.save_likeness(a, "x", {"attempts": [{"n": 1, "status": "passed", "kind": "person", "person": "Ana Ink"}]})
        ns = type("A", (), {"client": str(a), "idea": "x", "attempt": 1, "confirm": "Somebody Else"})()
        with self.assertRaises(ads.Fail):
            shoot.cmd_likeness(ns)
        ns.confirm = "Ana Ink"
        quiet(shoot.cmd_likeness, ns)

    def test_person_pass_and_edit_prompts_follow_the_order(self):
        p = refs.person_pass_prompt("4:5", "Ana Ink")
        self.assertLess(p.index("Image 1 is the approved design"), p.index("Image 2 is a real photo of Ana Ink"))
        e = refs.edit_prompt("4:5", ["the face", "the light"], "the mug color")
        self.assertIn("Keep exactly: the face; the light.", e)


class TestLayoutBits(unittest.TestCase):
    BRAND = {"primary": "#1f6feb", "accent": "#ffb703", "ink": "#111111", "bg": "#ffffff", "accent_fg": "#111111", "font_css": "Arial", "fontface": "",
             "logo_url": "", "logo_light_url": "", "name": "X"}

    def test_offer_draws_the_sub_line(self):
        copy = {"headline": "Exam and cleaning", "sub": "Clear price first.", "cta": "Book now", "badge": {"top": "Total", "big": "$99", "bottom": "new"}}
        html = layouts.build("offer", (1440, 1800), (86, 86, 86, 86), self.BRAND, copy, "")
        self.assertIn("Clear price first.", html)

    def test_button_text_is_not_metas_button_name(self):
        c = {"id": "x", "layout": "offer", "copy": {"headline": "Hi", "cta": "Learn More", "button_text": "Join the sprint"}}
        self.assertEqual(ads.drawn_copy(c)["cta"], "Join the sprint")
        c["copy"]["button_text"] = ""
        self.assertEqual(ads.drawn_copy(c)["cta"], "Learn More")


class TestBand(unittest.TestCase):
    BRAND = TestLayoutBits.BRAND
    COPY = {"headline": "The *750 ml* bottle", "sub": "Steel.", "cta": "Shop now", "items": ["Steel"], "badge": {"top": "Only", "big": "$34", "bottom": "750 ml"}}

    def test_a_tall_card_carries_a_decorative_band_and_other_sizes_do_not_change(self):
        tall = layouts.build("offer", (1440, 2560), ads.safe_box("9x16"), self.BRAND, self.COPY, "")
        self.assertIn('class="band" aria-hidden="true"', tall)
        band = tall.split('class="band"')[1].split('class="safe')[0]
        self.assertNotIn("$34", band)                   # no drawn shapes or echo by default: the brand background and a soft glow
        self.assertNotIn("border-radius:50%", band)
        self.assertIn("radial-gradient", band)
        rings = layouts.build("offer", (1440, 2560), ads.safe_box("9x16"), {**self.BRAND, "design": {"pattern": "rings"}}, self.COPY, "")
        self.assertIn("$34", rings.split('class="band"')[1].split('class="safe')[0])     # asked for: the price echoed as a large outline
        for size, key in (((1440, 1800), "4x5"), ((1440, 1440), "1x1")):
            self.assertNotIn('class="band"', layouts.build("offer", size, ads.safe_box(key), self.BRAND, self.COPY, ""))

    def test_the_band_uses_the_advertisers_photo_when_there_is_one(self):
        uri = (PHOTOS / "front-desk.jpg").as_uri()
        tall = layouts.build("offer", (1440, 2560), ads.safe_box("9x16"), self.BRAND, {**self.COPY, "_band_photo": uri}, "")
        self.assertIn(uri, tall.split('class="band"')[1])

    def test_the_band_holds_no_readable_text(self):
        tall = layouts.build("checklist", (1440, 2560), ads.safe_box("9x16"), self.BRAND, self.COPY, "")
        band = tall.split('class="band"')[1].split('class="safe')[0]
        self.assertNotIn('class="t', band)
        self.assertNotIn(' t"', band)


@unittest.skipUnless(have_chrome(), "Chrome not installed")
class TestRenders(Tmp):
    def test_a_9x16_without_the_band_fails(self):
        f = self.root / "tm"
        shutil.copytree(HERE / "example" / "trailmark", f)
        quiet(ads.main, ["plan", "--folder", str(f)])
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "offer-card", "--check-only", "--sizes", "9x16"])
        self.assertEqual(code, 0, out)
        real = layouts._band
        layouts._band = lambda *a, **k: ""
        try:
            code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "offer-card", "--check-only", "--sizes", "9x16"])
        finally:
            layouts._band = real
        self.assertEqual(code, 1)
        self.assertIn("9x16: the band under the safe box is empty", out)

    def test_each_new_native_look_renders_in_every_size_inside_the_safe_box(self):
        f = staged(self.root, NATIVES, design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        code, out = quiet(ads.main, ["render", "--folder", str(f)])
        self.assertEqual(code, 0, out)
        for i in NATIVES:
            for s in ("1x1", "4x5", "9x16"):
                self.assertTrue((self.drafts(f) / i["id"] / f"{s}.png").exists(), (i["id"], s))
        self.assertNotIn("outside safe box: 1", out)

    def test_brand_check_fails_a_light_background_on_a_dark_brand(self):
        bad = json.loads(json.dumps(DARK))
        bad["palette"]["background"] = "#f5efe0"
        f = staged(self.root, [idea("a", "checklist", "Write with us", items=["Private member forum"], route_reason="you asked for a text card")], design=bad)
        quiet(ads.main, ["plan", "--folder", str(f)])
        code, out = quiet(ads.main, ["brandcheck", "--folder", str(f), "--sizes", "1x1"])
        self.assertEqual(code, 1, out)
        self.assertIn("dark-mode only", out)

    def test_brand_check_fails_a_never_color_on_the_headline(self):
        bad = json.loads(json.dumps(DARK))
        bad["palette"]["headline"] = "#d99a30"
        bad["headline"].pop("colors")         # with an allowed list, load_brand already picks an allowed color
        f = staged(self.root, [idea("a", "checklist", "Write with us", items=["Private member forum"], route_reason="you asked for a text card")], design=bad)
        quiet(ads.main, ["plan", "--folder", str(f)])
        code, out = quiet(ads.main, ["brandcheck", "--folder", str(f), "--sizes", "1x1"])
        self.assertEqual(code, 1, out)
        self.assertIn("never_colors", out)

    def test_an_old_flat_client_json_with_brand_colors_still_renders(self):
        c = self.root / "old"
        shutil.copytree(HERE / "example" / "bright-smile", c)
        (c / "brand" / "brand.json").unlink()
        cj = json.loads((c / "client.json").read_text())
        cj["brand"] = {"colors": ["#0f6e6e", "#ffb703", "#111111", "#ffffff"], "fonts": ["Arial"]}
        (c / "client.json").write_text(json.dumps(cj))
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(c), "--idea", "new-patient-99"])[0], 0)
        code, out = quiet(ads.main, ["render", "--folder", str(c), "--idea", "new-patient-99"])
        self.assertEqual(code, 0, out)
        self.assertTrue((c / "creative" / "new-patient-99" / "9x16.png").exists())

    def test_variants_sheet_puts_every_variant_side_by_side(self):
        f = staged(self.root, [idea("a", "notes", "Write a book with a *day job*", items=["Private member forum"],
                                    variants=[{"id": "b", "copy": {"headline": "One *sprint* at a time"}}])], test="hook")
        quiet(ads.main, ["plan", "--folder", str(f)])
        self.assertEqual(quiet(ads.main, ["render", "--folder", str(f), "--idea", "a"])[0], 0)
        code, out = quiet(ads.main, ["sheet", "--folder", str(f), "--variants", "a"])
        self.assertEqual(code, 0, out)
        self.assertTrue((self.drafts(f) / "variants-a.png").exists())


if __name__ == "__main__":
    unittest.main()
