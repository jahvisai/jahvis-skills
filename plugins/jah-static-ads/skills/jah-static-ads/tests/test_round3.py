"""Round 3: a person who fills the top of a tall picture, and shapes cut from the tall master. Every test costs $0."""
import json
import re
import sys
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
sys.path.insert(0, str(HERE / "tests"))
import ads  # noqa: E402
import checks  # noqa: E402
import shoot  # noqa: E402
from test_first_run_fixes import GROUND, add_logo, ads_dir, give_person_picture, person_idea  # noqa: E402
from test_rebuild import DARK, Tmp, quiet, staged  # noqa: E402

SIZE = {"9x16": (1024, 1820), "4x5": (1024, 1280)}


def top_person(path: Path, wh, end: float):
    """A made-up person who fills the top of the frame, shoulder to shoulder, and ends at `end` of the height. Under them: empty."""
    w, h = wh
    im = Image.new("RGB", wh, GROUND)
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((w * 0.04, h * 0.2, w * 0.96, h * end), radius=w * 0.06, fill="#6b1f2a")
    d.ellipse((w * 0.36, h * 0.015, w * 0.64, h * 0.21), fill="#c9a27a")
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


def give_top_person(f, folder, iid, end=0.475, shapes=("9x16",), confirm=False):
    """What generate --master leaves behind for a person-on-top idea: the tall picture only, unless more shapes are asked for."""
    cp = folder / "concept.json"
    c = json.loads(cp.read_text())
    files = {}
    for s in shapes:
        top_person(folder / f"gen-1-{s}.png", SIZE[s], end)
        files[s] = f"creative/{iid}/gen-1-{s}.png"
    c["photo"], c["photo_source"] = files.get("4x5") or files["9x16"], "ai"
    c["photo_by_size"] = {"9x16": files["9x16"]}
    cp.write_text(json.dumps(c))
    att = {"n": 1, "engine": "test", "model": "test", "file": c["photo"], "files": files, "refs": [], "fixes": [], "items": {}, "kind": "person" if confirm else "design",
           "status": "confirmed" if confirm else "passed", "confirmed_by": "Ana Ink" if confirm else "", "person": "Ana Ink",
           "box": {k: checks.find_subject(folder / f"gen-1-{k}.png") for k in files}}
    shoot.save_likeness(ads_dir(f), iid, {"attempts": [att]})


def measured(run):
    """Run a render and return (exit code, output, what the page measured for each drawing, by canvas height)."""
    seen = {}
    real = ads.measure_page

    def spy(hp, W, H, png):
        m = real(hp, W, H, png)
        mx = re.search(r'class="hl[^"]*" data-max="(\d+)"', hp.read_text())
        seen[H] = {**m, "max": int(mx.group(1)) if mx else 0}
        return m

    with mock.patch.object(ads, "measure_page", spy):
        code, out = run()
    return code, out, seen


class TestBandUnderThePerson(Tmp):
    """I: the person fills the top of the tall picture. The words go in the band under them, above the part the app covers."""

    def stage(self, end, sub="I teach you step by step.", confirm=False):
        f = staged(self.root, [person_idea("one", layout="founder", line="You can *build this.*", where="high", sub=sub)], design=DARK)
        add_logo(f)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        give_top_person(f, self.drafts(f) / "one", "one", end, confirm=confirm)
        return f

    def test_a_short_band_keeps_the_headline_at_its_normal_size(self):
        f = self.stage(0.475)
        code, out, seen = measured(lambda: quiet(ads.main, ["render", "--folder", str(f), "--idea", "one", "--sizes", "9x16", "--preview"]))
        self.assertEqual(code, 0, out)
        m = seen[2560]
        self.assertTrue(m["compact"], "the logo did not move beside the button, so the headline had no room")
        self.assertGreaterEqual(m["hlpx"], m["max"] * 0.8, f"the headline shrank to {m['hlpx']} pixels (its size is {m['max']})")

    def test_a_band_that_is_too_short_says_how_much_room_is_needed(self):
        f = self.stage(0.52, sub="I teach you step by step, one small build at a time, with every file you need to follow along.")
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "one", "--sizes", "9x16", "--preview"])
        self.assertEqual(code, 1, out)
        m = re.search(r"the words need a band about (\d+) pixels tall and the empty band under the person is (\d+) pixels \(from (\d+)% to (\d+)% of the height\)\. "
                      r"The person has to end above (\d+)% of the height", out)
        self.assertTrue(m, out)
        need, have, a, b, end = map(int, m.groups())
        self.assertGreater(need, have)
        self.assertTrue(51 <= a <= 55 and b == 65, (a, b))      # the band starts under the person, and stops where the app covers the picture
        self.assertLess(end, a)

    def test_a_tiny_headline_does_not_count_as_fitting(self):
        import layouts
        f = self.stage(0.475)
        W, H = ads.SIZES["9x16"]
        safe = ads.safe_box("9x16")
        zone = {"side": "bottom", "rect": [safe[0], safe[1] + safe[3] - 290, safe[0] + safe[2], safe[1] + safe[3]]}      # room for a headline at half size only
        copy = {"headline": "You can *build this.*", "sub": "I teach you step by step.", "cta": "Join for $25 a month", "_zone": zone, "_keep": []}
        hp = self.root / "tiny.html"
        hp.write_text(layouts.build("founder", (W, H), safe, ads.load_brand(ads_dir(f)), copy, (self.drafts(f) / "one" / "gen-1-9x16.png").as_uri(), "", 0))
        m = ads.measure_page(hp, W, H, self.root / "tiny-notext.png")
        self.assertGreater(m["hlpx"], 40, "this case must be one where the words do fit once the headline is tiny")
        self.assertEqual(m["fit"], 0, f"a headline of {m['hlpx']} pixels was accepted")
        self.assertGreater(m["need"], 290)

    def test_the_prompt_says_where_the_person_must_end(self):
        import refs
        shot = {"person": {"type": "real", "name": "Ana Ink"}, "needs_product": False, "compose": "high"}
        text = refs.compose_for(shot, "founder", "9:16")
        self.assertIn("Nothing of the person shows below 40%", text)
        self.assertIn("The app covers everything below 66%", text)
        self.assertIn("Nothing of the person", refs.compose_for({**shot, "compose": "low"}, "founder", "9:16"))


class TestShapesCutFromTheTallMaster(Tmp):
    """J: before generate --variants, 1x1 and 4x5 are cut from the tall master. A shape with no usable cut is skipped, not failed."""

    def stage(self, end=0.475, shapes=("9x16",), confirm=False):
        f = staged(self.root, [person_idea("one", layout="founder", line="You can *build this.*", where="high", sub="I teach you step by step.")], design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        give_top_person(f, self.drafts(f) / "one", "one", end, shapes, confirm)
        return f, self.drafts(f) / "one"

    def test_a_preview_skips_the_shape_and_names_the_next_step(self):
        f, d = self.stage()
        (d / "1x1.preview.png").write_bytes(b"old")           # a preview from an earlier run must not stay and mislead
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "one", "--preview"])
        self.assertEqual(code, 0, out)
        self.assertRegex(out, r"skip   one/1x1  skipped\. The 1x1 shape is cut from the tall 9x16 master")
        self.assertIn("ads.py generate --idea one --variants", out)
        self.assertNotIn("sit on the person", out)
        self.assertNotIn("FAIL", out)
        self.assertEqual(sorted(p.name for p in d.glob("*.preview.png")), ["4x5.preview.png", "9x16.preview.png"])
        self.assertIn("1 shape(s) skipped", out)

    def test_a_real_render_stops_that_shape_with_the_same_plain_line(self):
        f, d = self.stage(confirm=True)
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "one", "--sizes", "1x1"])
        self.assertEqual(code, 1, out)
        self.assertIn("ads.py generate --idea one --variants", out)
        self.assertNotIn("sit on the person", out)
        self.assertEqual([p.name for p in d.glob("1x1*.png")], [], "nothing is drawn for a shape that needs its own picture")

    def test_once_the_shape_has_its_own_picture_a_bad_one_is_a_real_fail(self):
        f, d = self.stage(end=0.9, shapes=("4x5", "9x16"))
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "one", "--sizes", "4x5", "--preview"])
        self.assertEqual(code, 1, out)
        self.assertIn("FAIL", out)
        self.assertNotIn("skip", out)

    def test_a_cut_that_keeps_the_words_zone_is_used(self):
        f = staged(self.root, [person_idea("two", where="left")], design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        give_person_picture(f, self.drafts(f) / "two", "two", "left", tall_only=True)
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "two", "--preview"])
        self.assertEqual(code, 0, out)
        self.assertNotIn("skip", out)
        self.assertEqual(len(list((self.drafts(f) / "two").glob("*.preview.png"))), 3)


class TestNarrowColumn(Tmp):
    """Beside a person the words column is narrow: the headline takes two even lines before it takes three short ones."""

    def test_the_offer_headline_beside_a_person_takes_two_lines(self):
        f = staged(self.root, [person_idea("one", layout="offer", line="Every skill. *One membership.*", where="left",
                                           items=["Weekly live writing sprints", "Feedback on every chapter you post", "Private member forum"])], design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        give_person_picture(f, self.drafts(f) / "one", "one", "left")
        code, out, seen = measured(lambda: quiet(ads.main, ["render", "--folder", str(f), "--idea", "one", "--sizes", "4x5", "--preview"]))
        self.assertEqual(code, 0, out)
        m = seen[1800]
        self.assertLessEqual(m["hlrows"], 2, f"the headline runs over {m['hlrows']} lines at {m['hlpx']} pixels")
        self.assertGreaterEqual(m["hlpx"], m["max"] * 0.42)
