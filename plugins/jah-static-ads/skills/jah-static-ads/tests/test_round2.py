"""Round 2: the photoshoot route and the 9:16 shapes. Every test here costs $0: the pictures are drawn in code."""
import json
import re
import sys
from pathlib import Path
from unittest import mock

from PIL import Image

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
sys.path.insert(0, str(HERE / "tests"))
import ads  # noqa: E402
import checks  # noqa: E402
import layouts  # noqa: E402
import natives  # noqa: E402
import shoot  # noqa: E402
from test_first_run_fixes import (LEFT, RIGHT, DASH, add_logo, add_shots, ads_dir, ctx, give_person_picture, person_idea,  # noqa: E402
                                  person_picture, wide_shot)
from test_rebuild import DARK, Tmp, idea, quiet, staged  # noqa: E402

SHIRT = (0x6b, 0x1f, 0x2a)          # the colour of the made-up person's body in person_picture()


def near(a, b, tol=14) -> bool:
    return all(abs(x - y) <= tol for x, y in zip(a[:3], b[:3]))


def columns_with(png: Path, rgb, tol=30) -> list:
    im = Image.open(png).convert("RGB")
    px = im.load()
    return [x for x in range(0, im.width, 2) if any(near(px[x, y], rgb, tol) for y in range(0, im.height, 6))]


def sides_used(run):
    """Run a render and return (exit code, output, the side of the picture the words were placed on, per call)."""
    seen = []
    real = layouts.build

    def spy(layout, size, safe, brand, copy, photo, focus, pm):
        z = copy.get("_zone")
        seen.append(((size[0], size[1]), z["side"] if z else None))
        return real(layout, size, safe, brand, copy, photo, focus, pm)

    with mock.patch.object(layouts, "build", spy):
        code, out = run()
    return code, out, seen


class TestPlanTouchesOneIdea(Tmp):
    """A: plan --idea rewrote every concept, and --force dropped the link to a generated picture."""

    def setUp(self):
        super().setUp()
        self.f = staged(self.root, [person_idea("one", where="left"), person_idea("two", where="right"), idea("card", "offer", "Write with *212 members*", route="card", route_reason="you asked for a text card")],
                        design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(self.f)])[0], 0)
        self.d = self.drafts(self.f)
        give_person_picture(self.f, self.d / "one", "one", "left")

    def test_idea_flag_writes_only_that_idea(self):
        before = {n: (self.d / n / "concept.json").read_bytes() for n in ("one", "two", "card")}
        (self.d / "two" / "concept.json").write_text((self.d / "two" / "concept.json").read_text() + "\n")      # a marker a rewrite would remove
        marked = (self.d / "two" / "concept.json").read_bytes()
        code, out = quiet(ads.main, ["plan", "--folder", str(self.f), "--idea", "card", "--force"])
        self.assertEqual(code, 0, out)
        self.assertEqual((self.d / "two" / "concept.json").read_bytes(), marked, "plan --idea card rewrote idea two")
        self.assertEqual((self.d / "one" / "concept.json").read_bytes(), before["one"], "plan --idea card rewrote idea one")
        self.assertIn("1 concept(s) written", out)

    def test_an_unknown_idea_id_stops(self):
        code, out = quiet(ads.main, ["plan", "--folder", str(self.f), "--idea", "nope", "--force"])
        self.assertEqual(code, 1, out)
        self.assertIn("no approved static idea with that id", out)

    def test_force_keeps_the_generated_picture_linked(self):
        code, out = quiet(ads.main, ["plan", "--folder", str(self.f), "--force"])
        self.assertEqual(code, 0, out)
        c = json.loads((self.d / "one" / "concept.json").read_text())
        self.assertEqual(c["photo"], "creative/one/gen-1-4x5.png")
        self.assertEqual(c["photo_source"], "ai")
        self.assertEqual(c["photo_by_size"], {"9x16": "creative/one/gen-1-9x16.png"})
        self.assertIn("kept   one", out)

    def test_force_puts_back_a_link_that_was_already_lost(self):
        cp = self.d / "one" / "concept.json"
        c = json.loads(cp.read_text())
        for k in ("photo", "photo_by_size", "photo_source"):
            c.pop(k, None)
        cp.write_text(json.dumps(c))
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(self.f), "--idea", "one", "--force"])[0], 0)
        c = json.loads(cp.read_text())
        self.assertEqual((c["photo"], c["photo_source"]), ("creative/one/gen-1-4x5.png", "ai"))


class TestNoPictureNoRender(Tmp):
    """B: a photoshoot idea whose picture link was lost was drawn with no picture and reported ok."""

    def setUp(self):
        super().setUp()
        self.f = staged(self.root, [person_idea("one", where="left")], design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(self.f)])[0], 0)
        self.dir = self.drafts(self.f) / "one"

    def test_a_lost_link_stops_and_names_the_fix(self):
        give_person_picture(self.f, self.dir, "one", "left")
        cp = self.dir / "concept.json"
        c = json.loads(cp.read_text())
        c["photo"], c["photo_by_size"], c["photo_source"] = "", {}, ""
        cp.write_text(json.dumps(c))
        for extra in ([], ["--preview"]):
            code, out = quiet(ads.main, ["render", "--folder", str(self.f), "--idea", "one", "--sizes", "4x5", *extra])
            self.assertEqual(code, 1, out)
            self.assertIn("generated picture on record (attempt 1)", out)
            self.assertIn("ads.py plan --idea one --force", out)
        self.assertEqual([p.name for p in self.dir.glob("4x5*.png")], [], "nothing is drawn without the picture")

    def test_no_picture_at_all_stops_and_says_make_it(self):
        code, out = quiet(ads.main, ["render", "--folder", str(self.f), "--idea", "one", "--sizes", "4x5"])
        self.assertEqual(code, 1, out)
        self.assertIn("has no picture yet", out)
        self.assertIn("ads.py generate --idea one --master", out)
        self.assertEqual([p.name for p in self.dir.glob("4x5*.png")], [])


class TestZoneMaths(Tmp):
    """C, the maths: where the empty space beside a subject is."""
    SAFE = (86, 108, 1268, 1584)        # 4x5

    def test_the_words_go_opposite_the_person(self):
        for box, side in (([0, 200, 600, 1800], "right"), ([840, 200, 1440, 1800], "left"), ([300, 900, 1140, 1800], "top"), ([300, 0, 1140, 800], "bottom")):
            z = checks.text_zones([box], self.SAFE, 40)
            self.assertEqual(z[0]["side"], side, box)
            r = z[0]["rect"]
            self.assertFalse(r[0] < box[2] and r[2] > box[0] and r[1] < box[3] and r[3] > box[1], "the zone overlaps the person")

    def test_an_arm_that_reaches_out_does_not_block_the_space_above_it(self):
        head, arm = [800, 200, 1200, 700], [300, 900, 1440, 1800]
        z = checks.text_zones([head, arm], self.SAFE, 40)[0]
        self.assertEqual(z["side"], "left")
        self.assertLessEqual(z["rect"][2], 800 - 40)
        self.assertLessEqual(z["rect"][3], 900 - 40)

    def test_a_person_who_fills_the_frame_leaves_no_zone(self):
        self.assertEqual(checks.text_zones([[100, 100, 1340, 1700]], self.SAFE, 40), [])

    def test_the_side_comes_from_words_at_then_from_compose(self):
        self.assertEqual(checks.wanted_side("low", "a list on the right, a title at the top"), "right")
        self.assertEqual(checks.wanted_side("right", ""), "left")
        self.assertEqual(checks.wanted_side("high", ""), "bottom")
        self.assertEqual(checks.wanted_side("low", ""), "top")
        self.assertEqual(checks.wanted_side("centre", ""), "")
        self.assertEqual(checks.wanted_side("right", "an upright stack"), "left", "'upright' is not the word 'right'")

    def test_the_guess_finds_a_person_on_a_plain_background(self):
        p = self.root / "p.png"
        person_picture(p, (1024, 1280), "left")
        boxes = checks.find_subject(p)
        self.assertTrue(boxes)
        u = checks.union(boxes)
        self.assertLess(u[2], 0.62, "the person stands on the left")
        self.assertLess(u[1], 0.26)
        busy = self.root / "busy.png"
        Image.effect_noise((400, 500), 90).convert("RGB").save(busy)
        self.assertIsNone(checks.find_subject(busy), "a busy picture gets no guess")


class TestWordsBesideThePerson(Tmp):
    """C, end to end: the words go in the empty space the shot was composed for, at all three shapes, and never on the person."""
    WANT = {"left": "right", "right": "left", "low": "top", "high": "bottom"}
    LOOK = {"left": "founder", "right": "photo", "low": "offer", "high": "photo"}

    def stage(self, where, confirm=True, mark=True, **extra):
        f = staged(self.root / where, [person_idea("p", self.LOOK[where], "Do the work *yourself*", where=where, **extra)], design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        give_person_picture(f, self.drafts(f) / "p", "p", where, confirm=confirm, mark=mark)
        return f

    def test_left_right_top_and_bottom_at_every_shape(self):
        for where in ("left", "right", "low", "high"):
            with self.subTest(person=where):
                extra = {"items": ["Weekly live writing sprints", "Private member forum"]} if where == "low" else {}
                f = self.stage(where, **extra)
                code, out, seen = sides_used(lambda: quiet(ads.main, ["render", "--folder", str(f), "--idea", "p"]))
                self.assertEqual(code, 0, out)
                self.assertEqual(out.count("on product: 0"), 3, out)
                final = {}
                for wh, side in seen:
                    final[wh] = side
                self.assertEqual(len(final), 3)
                for wh, side in final.items():
                    self.assertEqual(side, self.WANT[where], f"{where} at {wh}: the words went {side}")

    def test_the_person_keeps_full_brightness_and_no_colour_band_is_drawn(self):
        f = self.stage("low", items=["Weekly live writing sprints", "Private member forum"])      # the offer look on a dark brand
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "p", "--sizes", "4x5"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("picture darkened", out)
        im = Image.open(self.drafts(f) / "p" / "4x5.png").convert("RGB")
        self.assertTrue(near(im.getpixel((720, 1700)), SHIRT, 6), f"the person was darkened: {im.getpixel((720, 1700))}")      # E
        top = im.getpixel((40, 420))                        # F: beside the words, in the top third
        self.assertLess(max(top), 60, f"a colour band was painted over the picture: {top}")
        pri = ads.load_brand(ads_dir(f))["primary"].lstrip("#")
        self.assertFalse(near(top, tuple(int(pri[i:i + 2], 16) for i in (0, 2, 4)), 60))

    def test_a_render_stops_when_nobody_marked_the_person(self):
        f = self.stage("left", mark=False)
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "p", "--sizes", "4x5"])
        self.assertEqual(code, 1, out)
        self.assertIn("nobody marked where the person is", out)
        self.assertIn("ads.py box --idea p --size 4x5 --auto", out)
        self.assertFalse((self.drafts(f) / "p" / "4x5.png").exists())

    def test_pass_is_refused_until_the_person_is_marked_and_auto_marks_them(self):
        f = self.stage("left", confirm=False, mark=False)
        lk = shoot.load_likeness(ads_dir(f), "p")
        lk["attempts"][0]["status"] = "needs_check"
        shoot.save_likeness(ads_dir(f), "p", lk)
        code, out = quiet(ads.main, ["likeness", "--folder", str(f), "--idea", "p", "--attempt", "1", "--pass"])
        self.assertEqual(code, 1, out)
        self.assertIn("mark where the person is", out)
        for s in ("4x5", "9x16"):
            code, out = quiet(ads.main, ["box", "--folder", str(f), "--idea", "p", "--size", s, "--auto"])
            self.assertEqual(code, 0, out)
            self.assertIn("person box(es)", out)
        boxes = shoot.load_likeness(ads_dir(f), "p")["attempts"][0]["box"]
        self.assertTrue(checks.boxes_of(boxes["4x5"]) and checks.boxes_of(boxes["9x16"]))
        self.assertTrue((self.drafts(f) / "p" / "box-1-4x5.png").exists())
        code, out = quiet(ads.main, ["likeness", "--folder", str(f), "--idea", "p", "--attempt", "1", "--pass"])
        self.assertEqual(code, 0, out)

    def test_several_boxes_can_be_given_by_hand(self):
        f = self.stage("left", mark=False)
        code, out = quiet(ads.main, ["box", "--folder", str(f), "--idea", "p", "--size", "4x5", "--box", "0.15,0.2,0.4,0.45;0.05,0.45,0.5,1"])
        self.assertEqual(code, 0, out)
        self.assertEqual(len(shoot.load_likeness(ads_dir(f), "p")["attempts"][0]["box"]["4x5"]), 2)
        code, out = quiet(ads.main, ["box", "--folder", str(f), "--idea", "p", "--size", "4x5"])
        self.assertEqual(code, 1, out)
        self.assertIn("--box", out)

    def test_a_person_who_fills_the_frame_fails_the_render(self):
        f = self.stage("left")
        lk = shoot.load_likeness(ads_dir(f), "p")
        lk["attempts"][0]["box"]["4x5"] = [0.04, 0.04, 0.96, 0.98]          # the person takes the whole picture: no empty space for words
        shoot.save_likeness(ads_dir(f), "p", lk)
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "p", "--sizes", "4x5"])
        self.assertEqual(code, 1, out)
        self.assertIn("no empty space beside the person", out)
        self.assertIn("words or logo sit on the person", out)
        self.assertFalse((self.drafts(f) / "p" / "4x5.png").exists())
        self.assertTrue((self.drafts(f) / "p" / "4x5.failed.png").exists())

    def test_words_that_touch_a_marked_box_are_counted(self):
        f = self.stage("left")
        W, H = ads.SIZES["4x5"]
        safe = ads.safe_box("4x5")
        zone = {"side": "right", "rect": [700, safe[1], safe[0] + safe[2], safe[1] + safe[3]]}
        copy = {"headline": "Do the work *yourself*", "cta": "Join the sprint", "_zone": zone, "_keep": [[700, 0, W, H]]}       # the box covers the zone
        hp = self.root / "hit.html"
        hp.write_text(layouts.build("photo", (W, H), safe, ads.load_brand(ads_dir(f)), copy, (self.drafts(f) / "p" / "gen-1-4x5.png").as_uri(), "", 0))
        m = ads.measure_page(hp, W, H, self.root / "hit-notext.png")
        self.assertIn("hl", m["hit"])
        copy["_keep"] = [[0, 0, 600, H]]
        hp.write_text(layouts.build("photo", (W, H), safe, ads.load_brand(ads_dir(f)), copy, (self.drafts(f) / "p" / "gen-1-4x5.png").as_uri(), "", 0))
        self.assertEqual(ads.measure_page(hp, W, H, self.root / "hit-notext.png")["hit"], [])

    def test_the_prompt_tells_the_model_where_to_leave_room(self):
        import refs
        shot = {"person": {"type": "real", "name": "Ana Ink"}, "needs_product": False, "compose": "low"}
        self.assertIn("across the whole width", refs.compose_for(shot, "offer", "4:5"))
        self.assertIn("left 4", refs.compose_for({**shot, "compose": "left"}, "photo", "9:16"))
        self.assertIn("no hand, arm or object reaches into it", refs.compose_for({**shot, "compose": "right"}, "photo", "9:16"))
        product = {"needs_product": True, "compose": "right"}
        self.assertNotIn("person", refs.compose_for(product, "photo", "9:16"))


class TestNameCard(Tmp):
    """D: the founder name card was near-white text on a white card, and could not be left off."""

    def render(self, **extra):
        f = staged(self.root / ("card" if extra else "plain"), [person_idea("p", "founder", "I wrote mine *after work*", where="right", **extra)], design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        give_person_picture(f, self.drafts(f) / "p", "p", "right", confirm=True)
        pages = []
        real = layouts.build

        def spy(*a):
            pages.append(real(*a))
            return pages[-1]

        with mock.patch.object(layouts, "build", spy):
            code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "p", "--sizes", "4x5"])
        return code, out, pages[-1]

    def test_the_card_is_off_unless_the_idea_asks_for_it(self):
        code, out, page = self.render()
        self.assertEqual(code, 0, out)
        self.assertNotIn('class="who', page)
        self.assertNotIn("Ana Ink", page)
        W, H = ads.SIZES["4x5"]
        brand = ads.load_brand(ads_dir(staged(self.root / "b", [], design=DARK)))
        copy = {"headline": "Hi", "cta": "Join", "person_name": "Ana Ink", "person_role": "founder"}       # the layout itself: a name alone draws no card
        self.assertNotIn('class="who', layouts.build("founder", (W, H), ads.safe_box("4x5"), brand, copy, "", "", 0))
        self.assertIn('class="who', layouts.build("founder", (W, H), ads.safe_box("4x5"), brand, {**copy, "name_card": True}, "", "", 0))

    def test_the_card_is_readable_on_a_dark_brand(self):
        code, out, page = self.render(name_card=True)
        self.assertEqual(code, 0, out)                 # the contrast check reads the name and the role on the card
        self.assertIn("contrast fails: 0", out)
        self.assertIn('class="who', page)
        self.assertIn("Ana Ink", page)
        self.assertNotIn(".who{background:#ffffff", page)


class TestTallShapes(Tmp):
    """G: in 9:16 the screenshot was small, the button ran off the edge, and a gold ring and dot were drawn under the ad."""

    def stage(self, button="Join the sprint", design=DARK):
        d = json.loads(json.dumps(DASH))
        d["copy"]["button_text"] = button
        f = staged(self.root / str(abs(hash((button, json.dumps(design, sort_keys=True))))), [d], design=design)
        add_shots(f)
        add_logo(f)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        return f

    def band_pixels(self, f, rgb):
        im = Image.open(self.drafts(f) / "dash" / "9x16.png").convert("RGB")
        safe = ads.safe_box("9x16")
        top = safe[1] + safe[3] + 20
        px = im.load()
        return sum(1 for y in range(top, im.height, 8) for x in range(0, im.width, 8) if near(px[x, y], rgb, 40))

    def test_the_screenshot_takes_the_width_of_the_safe_box(self):
        f = self.stage()
        wide_shot(ads_dir(f) / "2-creative" / "_photos" / "wide.png", 1600, 1000)       # a 16:10 screen: before, it shrank to about half the width
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--sizes", "9x16"])
        self.assertEqual(code, 0, out)
        png = self.drafts(f) / "dash" / "9x16.png"
        left, right = columns_with(png, LEFT), columns_with(png, RIGHT)
        self.assertTrue(left and right, "the whole screenshot shows")
        self.assertGreater((max(right) - min(left)) / ads.safe_box("9x16")[2], 0.84, "the screenshot is not as wide as the safe box allows")

    def test_a_long_button_stacks_under_the_logo_and_stays_in_the_safe_box(self):
        f = self.stage("Join the sprint for $25 a month")
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--sizes", "9x16,1x1"])
        self.assertEqual(code, 0, out)
        self.assertEqual(out.count("outside safe box: 0"), 2, out)

    def test_no_shapes_are_drawn_under_the_ad_unless_the_brand_asks(self):
        f = self.stage()
        self.assertEqual(quiet(ads.main, ["render", "--folder", str(f), "--sizes", "9x16"])[0], 0)
        acc = ads.load_brand(ads_dir(f))["accent"].lstrip("#")
        gold = tuple(int(acc[i:i + 2], 16) for i in (0, 2, 4))
        self.assertEqual(self.band_pixels(f, gold), 0, "an accent-coloured shape was drawn under the ad")
        g = self.stage(design={**DARK, "pattern": "rings"})
        self.assertEqual(quiet(ads.main, ["render", "--folder", str(g), "--sizes", "9x16"])[0], 0)
        self.assertGreater(self.band_pixels(g, gold), 20, "design.pattern rings draws the ring pattern")

    def test_the_sentence_card_passes_tall_with_larger_type(self):
        f = staged(self.root / "s", [idea("one", "sentence", "If you write after work, *this room* is for you.", route="card",
                                        route_reason="the picked ad is one plain sentence")], design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--sizes", "9x16"])
        self.assertEqual(code, 0, out)
        import designs
        tall = designs.sentence({**ctx(f, {"headline": "x"}, "9x16"), "TL": True})["body"]
        self.assertIn('data-max="150"', tall)

    def test_the_notes_highlight_is_a_thin_underline_inside_the_line(self):
        css = natives.notes(ctx(self.stage(), {"headline": "Write a book with a *day job*", "items": ["a"]}))["css"]      # H
        rule = re.search(r"\.nn \.hl em\{[^}]*\}", css).group(0)
        thick = float(re.search(r"text-decoration-thickness:([\d.]+)em", rule).group(1))
        offset = float(re.search(r"text-underline-offset:(-?[\d.]+)em", rule).group(1))
        self.assertLessEqual(thick, 0.12, "a marker underline is thin")
        self.assertGreaterEqual(offset, 0, "the underline sits under the letters, not across them")
        self.assertLessEqual(offset + thick, 0.22, "the underline stays inside the line")


class TestReviewFindings(Tmp):
    """Gaps an outside review found in A, B and C. One test per finding."""

    def stage(self, ideas):
        f = staged(self.root, ideas, design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        return f, self.drafts(f)

    def test_force_keeps_the_generated_picture_when_the_brief_still_names_an_older_photo(self):
        f, d = self.stage([person_idea("one", where="left")])
        give_person_picture(f, d / "one", "one", "left")
        bp = d.parent / "brief.json"
        brief = json.loads(bp.read_text())
        brief["ideas"][0]["static_design"]["photo"] = "brand/references/ana.jpg"
        bp.write_text(json.dumps(brief))
        code, out = quiet(ads.main, ["plan", "--folder", str(f), "--idea", "one", "--force"])
        self.assertEqual(code, 0, out)
        c = json.loads((d / "one" / "concept.json").read_text())
        self.assertEqual((c["photo"], c["photo_source"]), ("creative/one/gen-1-4x5.png", "ai"))
        self.assertEqual(c["photo_by_size"], {"9x16": "creative/one/gen-1-9x16.png"})
        self.assertIn("--brief-photo", out)                  # the way to switch is named, and it is a choice
        code, out = quiet(ads.main, ["plan", "--folder", str(f), "--idea", "one", "--force", "--brief-photo"])
        self.assertEqual(code, 0, out)
        c = json.loads((d / "one" / "concept.json").read_text())
        self.assertEqual((c["photo"], c["photo_source"]), ("brand/references/ana.jpg", "client"))

    def test_force_keeps_a_variants_own_picture(self):
        f, d = self.stage([person_idea("one", where="left", variants=[{"id": "b", "copy": {"headline": "Write *tonight*"}}])])
        give_person_picture(f, d / "one", "one", "left")
        vp = d / "one--b" / "concept.json"
        v = json.loads(vp.read_text())
        v.update({"photo": "creative/one--b/edit-2-4x5.png", "photo_by_size": {"9x16": "creative/one--b/edit-2-9x16.png"}, "photo_source": "ai", "own_picture": True})
        vp.write_text(json.dumps(v))
        shoot.save_likeness(ads_dir(f), "one--b", {"attempts": [{"n": 2, "file": v["photo"], "files": {"4x5": v["photo"], "9x16": v["photo_by_size"]["9x16"]}, "kind": "edit"}]})
        code, out = quiet(ads.main, ["plan", "--folder", str(f), "--force"])
        self.assertEqual(code, 0, out)
        v = json.loads(vp.read_text())
        self.assertEqual(v["photo"], "creative/one--b/edit-2-4x5.png", "the variant fell back to its parent's picture")
        self.assertTrue(v.get("own_picture"))
        self.assertEqual(v["photo_by_size"], {"9x16": "creative/one--b/edit-2-9x16.png"})

    def test_a_lost_link_stops_a_native_look_too(self):
        f, d = self.stage([person_idea("one", where="left")])
        give_person_picture(f, d / "one", "one", "left")
        cp = d / "one" / "concept.json"
        c = json.loads(cp.read_text())
        c.update({"layout": "founder-post", "route": "photoshoot", "photo": "", "photo_by_size": {}, "photo_source": ""})
        cp.write_text(json.dumps(c))
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "one", "--sizes", "4x5", "--preview"])
        self.assertEqual(code, 1, out)
        self.assertIn("generated picture on record (attempt 1)", out)
        self.assertEqual([p.name for p in (d / "one").glob("4x5*.png")], [])

    def test_a_person_holding_a_product_is_still_kept_clear_of_the_words(self):
        f, d = self.stage([person_idea("one", where="left")])
        cp = d / "one" / "concept.json"
        c = json.loads(cp.read_text())
        c["shot"]["needs_product"] = True
        cp.write_text(json.dumps(c))
        self.assertTrue(ads.person_box_needed(c))
        give_person_picture(f, d / "one", "one", "left", confirm=True, mark=False)
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "one", "--sizes", "4x5"])
        self.assertEqual(code, 1, out)
        self.assertIn("nobody marked where the person is", out)
        self.assertEqual(quiet(ads.main, ["box", "--folder", str(f), "--idea", "one", "--size", "4x5", "--auto"])[0], 0)
        keep = []
        real = layouts.build

        def spy(layout, size, safe, brand, copy, photo, focus, pm):
            keep.append(len(copy.get("_keep") or []))
            return real(layout, size, safe, brand, copy, photo, focus, pm)

        with mock.patch.object(layouts, "build", spy):
            code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "one", "--sizes", "4x5"])
        self.assertEqual(code, 0, out)
        self.assertTrue(keep and all(n > 0 for n in keep), "the render drew without the person's boxes")

    def test_a_crop_that_hides_the_head_sideways_counts_as_cut(self):
        boxes, src, rect = [[0.80, 0.10, 0.98, 0.30], [0.10, 0.30, 0.99, 1.0]], (1024, 1280), (0, 0, 1440, 2560)
        hidden = checks.map_boxes(boxes, src, rect, "40% 50%")           # the crop the first version picked: 12% of the head showed
        self.assertTrue(checks.head_is_cut(hidden, rect))
        focus, _, head_cut = checks.best_crop(boxes, src, rect, ads.safe_box("9x16"), 43, "left")
        shown = checks.map_boxes(boxes, src, rect, focus)
        self.assertEqual(head_cut, checks.head_is_cut(shown, rect))
        head = shown[0]
        seen = max(0.0, min(head[2], 1440) - max(head[0], 0)) / (head[2] - head[0])
        self.assertTrue(head_cut or seen >= 0.8, f"best_crop picked {focus}: {seen:.0%} of the head shows and it was not reported")

    def test_brief_photo_moves_the_variants_too(self):
        f, d = self.stage([person_idea("one", where="left", variants=[{"id": "b", "copy": {"headline": "Write *tonight*"}}])])
        give_person_picture(f, d / "one", "one", "left")
        vp = d / "one--b" / "concept.json"
        v = json.loads(vp.read_text())
        v.update({"photo": "creative/one--b/edit-2-4x5.png", "photo_by_size": {}, "photo_source": "ai", "own_picture": True})
        vp.write_text(json.dumps(v))
        shoot.save_likeness(ads_dir(f), "one--b", {"attempts": [{"n": 2, "file": v["photo"], "files": {"4x5": v["photo"]}, "kind": "edit"}]})
        bp = d.parent / "brief.json"
        brief = json.loads(bp.read_text())
        brief["ideas"][0]["static_design"]["photo"] = "brand/references/ana.jpg"
        bp.write_text(json.dumps(brief))
        code, out = quiet(ads.main, ["plan", "--folder", str(f), "--force", "--brief-photo"])
        self.assertEqual(code, 0, out)
        v = json.loads(vp.read_text())
        self.assertEqual((v["photo"], v["photo_source"]), ("brand/references/ana.jpg", "client"))
        self.assertFalse(v.get("own_picture"))

    def test_the_dark_panel_never_grows_over_a_person_outside_the_safe_box(self):
        W, H = ads.SIZES["9x16"]
        safe = ads.safe_box("9x16")
        zone = {"side": "top", "rect": [safe[0], safe[1], safe[0] + safe[2], safe[1] + safe[3]]}       # the whole safe box is free
        person = [300, safe[1] + safe[3] + 80, 1100, H]                                               # the person stands under it

        def rect(html):
            n = {k: int(v) for k, v in re.findall(r"(left|top|width|height):(-?\d+)px", html)}
            return n["left"], n["top"], n["left"] + n["width"], n["top"] + n["height"]

        free = rect(layouts.zone_veil(zone, W, H, safe))
        self.assertGreater(free[3], H, "with nobody under the words the panel runs off the bottom")
        kept = rect(layouts.zone_veil(zone, W, H, safe, 0, [person]))
        self.assertLessEqual(kept[3], person[1], "the panel was drawn over the person")
        self.assertLess(kept[0], 0)
        self.assertGreater(kept[2], W)

    def test_a_logo_on_a_marked_box_is_counted(self):
        f, d = self.stage([person_idea("one", where="left")])
        add_logo(f)
        give_person_picture(f, d / "one", "one", "left")
        W, H = ads.SIZES["4x5"]
        safe = ads.safe_box("4x5")
        zone = {"side": "right", "rect": [700, safe[1], safe[0] + safe[2], safe[1] + safe[3]]}
        copy = {"headline": "Do the work *yourself*", "cta": "Join the sprint", "_zone": zone, "_keep": [[700, 0, W, safe[1] + 24]]}     # only the logo's row
        hp = self.root / "logo.html"
        hp.write_text(layouts.build("photo", (W, H), safe, ads.load_brand(ads_dir(f)), copy, (d / "one" / "gen-1-4x5.png").as_uri(), "", 0))
        self.assertEqual(ads.measure_page(hp, W, H, self.root / "logo-notext.png")["hit"], ["logo"])
