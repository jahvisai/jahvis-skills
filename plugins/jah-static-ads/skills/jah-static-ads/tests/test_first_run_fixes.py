"""Fixes from the first real run of the skill for an own-business, dark-brand advertiser. One class per defect.
No network, no engine, no key. Render tests need Chrome. Every business here is made up."""
import json
import re
import shutil
import subprocess
import sys
import unittest
from pathlib import Path
from unittest import mock

from PIL import Image, ImageDraw

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
sys.path.insert(0, str(HERE / "tests"))
import ads  # noqa: E402
import brandkit  # noqa: E402
import checks  # noqa: E402
import choose  # noqa: E402
import designs  # noqa: E402
import natives  # noqa: E402
import shoot  # noqa: E402
from test_rebuild import DARK, Tmp, idea, quiet, staged  # noqa: E402

LEFT, RIGHT = (255, 0, 200), (0, 230, 255)        # marker colors at the two side edges of the test screenshot


def near(px, want, tol=40):
    return all(abs(a - b) <= tol for a, b in zip(px[:3], want))


def has_color(png: Path, want) -> bool:
    im = Image.open(png).convert("RGB")
    im.thumbnail((480, 900))
    px = im.load()
    return any(near(px[x, y], want) for x in range(im.width) for y in range(im.height))


def wide_shot(path: Path, w=2400, h=900):
    """A wide screenshot of three tiles, with a marker strip down each side edge. A crop that zooms in loses the strips."""
    im = Image.new("RGB", (w, h), "#f6f4ef")
    d = ImageDraw.Draw(im)
    for i, col in enumerate(("#1c4e80", "#a5402d", "#2e7d5b")):
        d.rectangle([i * w // 3 + 60, 60, (i + 1) * w // 3 - 60, h - 60], fill=col)
    d.rectangle([0, 0, 40, h], fill=LEFT)
    d.rectangle([w - 40, 0, w, h], fill=RIGHT)
    im.save(path)


def ads_dir(f: Path) -> Path:
    return f / "marketing" / "ads"


def add_shots(f: Path, names=("wide.png",)):
    photos = ads_dir(f) / "2-creative" / "_photos"
    pk = photos / "pack.json"
    pack = json.loads(pk.read_text())
    for n in names:
        wide_shot(photos / n)
        pack["photos"].append({"file": f"brand/references/{n}", "kind": "screenshot", "shows": "the members page", "must_stay_exact": [],
                               "person": {"present": False, "name": ""}})
    pk.write_text(json.dumps(pack))


def add_logo(f: Path):
    a = ads_dir(f)
    (a / "brand-kit" / "logo").mkdir(parents=True, exist_ok=True)
    shutil.copy(HERE / "example" / "trailmark" / "brand" / "logo-white.svg", a / "brand-kit" / "logo" / "mark-light.svg")
    adv = json.loads((a / "advertiser.json").read_text())
    adv["brand"]["logo"] = adv["brand"]["logo_light"] = "brand-kit/logo/mark-light.svg"
    (a / "advertiser.json").write_text(json.dumps(adv))


def ctx(f: Path, copy: dict, size="4x5", photo="", focus=""):
    W, H = ads.SIZES[size]
    return dict(W=W, H=H, s=1.0, safe=ads.safe_box(size), brand=ads.load_brand(ads_dir(f)), copy=copy, photo=photo, TL=False, focus=focus)


DASH = idea("dash", "dashboard", "Sprints. Feedback. *One room.*", photo="brand/references/wide.png", photo_source="client", sub="Weekly live writing sprints.")


class TestDashboard(Tmp):
    """Defects 1, 2 and 3: the logo sat on the screenshot, the screenshot was cropped, and there was no button."""

    def setUp(self):
        super().setUp()
        self.f = staged(self.root, [DASH], design=DARK)
        add_shots(self.f)
        add_logo(self.f)

    def test_the_whole_screenshot_shows_and_the_ad_passes(self):
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(self.f)])[0], 0)
        code, out = quiet(ads.main, ["render", "--folder", str(self.f), "--sizes", "4x5,9x16"])
        self.assertEqual(code, 0, out)
        for s in ("4x5", "9x16"):
            png = self.drafts(self.f) / "dash" / f"{s}.png"
            self.assertTrue(has_color(png, LEFT), f"{s}: the left edge of the screenshot is cut off")
            self.assertTrue(has_color(png, RIGHT), f"{s}: the right edge of the screenshot is cut off")

    def test_frame_keeps_the_picture_shape_unless_a_crop_is_asked_for(self):
        c = ctx(self.f, {"headline": "x"})
        html = natives._frame(c, "file:///x.png", (2400, 900), 1200, 900)
        w, h = (int(v) for v in re.search(r'class="shot"[^>]*width:(\d+)px;height:(\d+)px', html).groups())
        self.assertAlmostEqual(w / h, 2400 / 900, delta=0.03)
        self.assertIn("/contain no-repeat", html)
        self.assertIn('data-grow="fit"', html)
        crop = natives._frame(c, "file:///x.png", (2400, 900), 1200, 900, "20% 50%")
        self.assertIn("/cover no-repeat", crop)
        self.assertIn('data-grow="crop"', crop)

    def test_logo_and_button_sit_in_a_row_under_the_frame(self):
        d = natives.dashboard(ctx(self.f, {"headline": "x", "sub": "y", "cta": "Join the sprint", "_photo_wh": (2400, 900)}, photo="file:///x.png"))
        body = d["body"]
        self.assertLess(body.index('class="shotf"'), body.index('class="dbot"'))
        self.assertLess(body.index('class="dbot"'), body.index('class="logo'))
        self.assertIn('<div class="cta t">Join the sprint</div>', body)
        self.assertNotIn("z-index:3", d["css"])
        off = natives.dashboard(ctx(self.f, {"headline": "x", "cta": "Join the sprint", "button": False}, photo="file:///x.png"))
        self.assertNotIn('class="cta', off["body"])

    def test_render_fails_when_the_logo_covers_the_screenshot(self):
        quiet(ads.main, ["plan", "--folder", str(self.f)])
        real = natives._shot_css
        with mock.patch.object(natives, "_shot_css", lambda c, cls, extra="": real(c, cls, extra) + ".db .dbot{margin-top:-420px}"):
            code, out = quiet(ads.main, ["render", "--folder", str(self.f), "--sizes", "4x5"])
        self.assertEqual(code, 1, out)
        self.assertIn("sit on top of the framed screenshot", out)
        self.assertFalse((self.drafts(self.f) / "dash" / "4x5.png").exists())
        self.assertTrue((self.drafts(self.f) / "dash" / "4x5.failed.png").exists())

    def concept(self, **change):
        quiet(ads.main, ["plan", "--folder", str(self.f)])
        cp = self.drafts(self.f) / "dash" / "concept.json"
        c = {**json.loads(cp.read_text()), **change}
        cp.write_text(json.dumps(c))
        return quiet(ads.main, ["render", "--folder", str(self.f), "--sizes", "4x5,9x16", "--check-only"])

    def test_every_size_draws_only_a_real_listed_screenshot(self):
        a = ads_dir(self.f)
        wide_shot(a / "1-research" / "their-ad.png")
        code, out = self.concept(photo_by_size={"9x16": "1-research/their-ad.png"})      # the main photo is fine, one size is not
        self.assertEqual(code, 1)
        self.assertIn("research folder", out)
        wide_shot(a / "2-creative" / "_photos" / "made.png")                              # on disk, never listed as a screenshot
        code, out = self.concept(photo="brand/references/made.png", photo_by_size={})
        self.assertEqual(code, 1)
        self.assertIn("is not listed as a real screenshot", out)
        cut = a / "2-creative" / "_photos" / "wide.png"                                  # listed, but only the first bytes of a picture
        whole = cut.read_bytes()
        cut.write_bytes(whole[:24])
        code, out = self.concept(photo="brand/references/wide.png", photo_by_size={})
        self.assertEqual(code, 1)
        self.assertIn("is not a whole PNG or JPEG picture", out)
        cut.write_bytes(whole)
        (a / "2-creative" / "_photos" / "folder.png").mkdir()
        code, out = self.concept(photo="brand/references/folder.png", photo_by_size={})
        self.assertEqual(code, 1)
        self.assertIn("not found", out)

    def test_the_picture_keeps_its_corners_and_any_overlap_counts(self):
        html = natives._frame(ctx(self.f, {"headline": "x"}), "file:///x.png", (2400, 900), 1200, 900)
        shot = re.search(r'<div class="shot"[^>]*>', html).group(0)
        self.assertNotIn("border-radius", shot)
        src = (HERE / "scripts" / "layouts.py").read_text()
        self.assertIn("b.left<q.right&&b.right>q.left&&b.top<q.bottom&&b.bottom>q.top", src)

    def test_logo_false_leaves_the_logo_off(self):
        f = staged(self.root / "b", [idea("dash", "dashboard", "Sprints. Feedback. *One room.*", photo="brand/references/wide.png", photo_source="client", logo=False)],
                   design=DARK)
        add_shots(f)
        add_logo(f)
        quiet(ads.main, ["plan", "--folder", str(f)])
        c = json.loads((self.drafts(f) / "dash" / "concept.json").read_text())
        self.assertIs(c["copy"]["logo"], False)
        self.assertEqual(quiet(ads.main, ["render", "--folder", str(f), "--sizes", "1x1", "--check-only"])[0], 0)


CARD = dict(route="card", route_reason="you asked for a text card")


class TestDarkOfferCard(Tmp):
    """Defect 4: a plain offer card on a dark brand was painted in the bright brand color and could never pass."""

    def test_dark_brand_keeps_its_own_ground(self):
        f = staged(self.root, [], design=DARK)
        br = ads.load_brand(ads_dir(f))
        d = designs.offer(ctx(f, {"headline": "x", "cta": "Go"}))
        self.assertEqual(d["base_bg"].lower(), br["bg"].lower())
        self.assertEqual(d["base_fg"].lower(), br["ink"].lower())
        self.assertNotIn(f'top:0;background:{br["primary"]}', d["fields"])

    def test_light_brand_still_gets_its_brand_color(self):
        f = staged(self.root, [])
        br = ads.load_brand(ads_dir(f))
        self.assertEqual(designs.offer(ctx(f, {"headline": "x", "cta": "Go"}))["base_bg"], br["primary"])

    def test_plain_card_and_offer_stack_pass_on_a_dark_brand(self):
        ideas = [idea("plain", "offer", "Still writing *alone* after work?", **CARD),
                 idea("stack", "offer", "Everything inside for *$25 a month*", **CARD,
                      items=["Weekly live writing sprints", "Feedback on every chapter you post", "Private member forum"], badge={"big": "$25", "bottom": "a month"})]
        f = staged(self.root, ideas, design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--sizes", "4x5"])
        self.assertEqual(code, 0, out)
        for i in ("plain", "stack"):
            self.assertTrue((self.drafts(f) / i / "4x5.png").exists())
            self.assertFalse((self.drafts(f) / i / "4x5.failed.png").exists())


class TestSentenceCard(Tmp):
    """Defect 5: a picked ad that is one plain sentence had no style."""

    def test_only_the_sentence_by_default(self):
        f = staged(self.root, [], design=DARK)
        d = designs.sentence(ctx(f, {"headline": "One *plain* sentence.", "cta": "Learn More", "button_text": ""}))
        self.assertNotIn('class="logo', d["body"])
        self.assertNotIn('class="cta', d["body"])
        self.assertNotIn("ssub", d["body"])
        full = designs.sentence(ctx(f, {"headline": "One *plain* sentence.", "sub": "A second line.", "cta": "Join", "button_text": "Join", "logo": True}))
        self.assertIn('class="cta t">Join<', full["body"])
        self.assertIn("A second line.", full["body"])

    def test_it_plans_and_renders_on_a_dark_brand(self):
        i = idea("one", "sentence", "If you write after work, *this room* is for you.", route="card", route_reason="the picked ad is one plain sentence")
        i["copy"]["button_text"] = ""
        f = staged(self.root, [i], design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        code, out = quiet(ads.main, ["render", "--folder", str(f)])
        self.assertEqual(code, 0, out)

    def test_the_style_is_in_the_library(self):
        st = ads.load_styles()
        self.assertEqual(st["sentence-card"]["layout"], "sentence")
        self.assertEqual(st["sentence-card"]["route"], "card")
        self.assertIn("sentence-card", ads.style_section("sentence-card"))


class TestNotesHighlight(Tmp):
    """Defect 6: the highlight behind the starred words sat under the letters like a broken selection box."""

    def test_highlight_is_tied_to_the_letters_not_to_the_line_box(self):
        f = staged(self.root, [], design=DARK)
        css = natives.notes(ctx(f, {"headline": "ur still *writing alone?*", "items": ["a", "b", "c"], "cta": "Go"}))["css"]
        rule = re.search(r"\.nn \.hl em\{[^}]*\}", css).group(0)
        self.assertNotIn("linear-gradient", rule)
        self.assertIn("text-decoration", rule)
        self.assertIn("text-decoration-skip-ink:none", rule)


class TestNoPlanningNoteOnTheAd(Tmp):
    """Defect 7: with no sub line, the idea's main_point (a planning note) was drawn on the ad."""

    def concept(self, i):
        f = staged(self.root, [i], design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        return json.loads((self.drafts(f) / i["id"] / "concept.json").read_text())

    def test_main_point_is_never_the_sub_line(self):
        i = idea("a", "offer", "Everything inside for *$25 a month*", **CARD)
        i["main_point"] = "List what is inside and put the price on it."
        c = self.concept(i)
        self.assertEqual(c["copy"]["sub"], "")
        self.assertNotIn("List what is inside", json.dumps(c["copy"]))

    def test_a_sub_the_copy_gives_is_kept(self):
        i = idea("a", "offer", "Everything inside for *$25 a month*", **CARD)
        i["main_point"] = "List what is inside and put the price on it."
        i["copy"]["sub"] = "Weekly live writing sprints."
        self.assertEqual(self.concept(i)["copy"]["sub"], "Weekly live writing sprints.")


PERSON_AT = {"left": (0.27, 0.30), "right": (0.73, 0.30), "low": (0.5, 0.62), "high": (0.5, 0.20)}      # where the head sits: across, down
GROUND = "#0b0d12"
COMPOSE_AT = {"left": "left", "right": "right", "low": "low", "high": "high"}


def person_picture(path, wh, where):
    """A made-up person on a dark studio background: a head, a neck and a body that runs down from it."""
    w, h = wh
    im = Image.new("RGB", wh, GROUND)
    d = ImageDraw.Draw(im)
    cx, cy = PERSON_AT[where][0] * w, PERSON_AT[where][1] * h
    r = w * 0.11
    low = h if where != "high" else cy + r * 3.4
    d.rounded_rectangle((cx - r * 2.1, cy + r * 1.25, cx + r * 2.1, low), radius=r * 0.7, fill="#6b1f2a")
    d.rectangle((cx - r * 0.4, cy + r * 0.7, cx + r * 0.4, cy + r * 1.4), fill="#c9a27a")
    d.ellipse((cx - r, cy - r * 1.2, cx + r, cy + r * 1.1), fill="#c9a27a")
    d.pieslice((cx - r, cy - r * 1.3, cx + r, cy + r * 0.3), 180, 360, fill="#1d1712")
    path.parent.mkdir(parents=True, exist_ok=True)
    im.save(path)


def person_idea(iid="ana", layout="photo", line="Write with *212 members*", where="", **d):
    shot = {"type": "team_at_work", "scene": "a writer at a desk at night", "refs": ["brand/references/ana.jpg"],
            "person": {"type": "real", "name": "Ana Ink", "role": "founder", "stand_in": "a woman in her 30s"}}
    if where:
        shot["compose"], shot["type"], shot["needs_product"] = COMPOSE_AT[where], "scene", False
        d.setdefault("spec", {"subject": "the founder", "framing": "half body", "light": "studio", "words_at": {"left": "the right side", "right": "the left side",
                                                                                                        "low": "the top", "high": "the bottom"}[where], "why": "eye contact"})
    return idea(iid, layout, line, shot=shot, **d)


def give_person_picture(f, folder, iid, where, confirm=False, mark=True, tall_only=False):
    """What generate leaves behind, without a paid call: the pictures, the link in concept.json and the likeness record."""
    cp = folder / "concept.json"
    c = json.loads(cp.read_text())
    files = {}
    for s, wh in (("9x16", (1024, 1820)),) if tall_only else (("4x5", (1024, 1280)), ("9x16", (1024, 1820))):
        person_picture(folder / f"gen-1-{s}.png", wh, where)
        files[s] = f"creative/{iid}/gen-1-{s}.png"
    c["photo"], c["photo_source"] = files.get("4x5") or files["9x16"], "ai"
    c["photo_by_size"] = {"9x16": files["9x16"]}
    cp.write_text(json.dumps(c))
    att = {"n": 1, "engine": "test", "model": "test", "file": c["photo"], "files": files, "refs": [], "fixes": [], "items": {}, "kind": "person" if confirm else "design",
           "status": "confirmed" if confirm else "passed", "confirmed_by": "Ana Ink" if confirm else "", "person": "Ana Ink"}
    if mark:
        att["box"] = {k: checks.find_subject(folder / f"gen-1-{k}.png") for k in files}
    shoot.save_likeness(ads_dir(f), iid, {"attempts": [att]})
    return att


class TestPersonFlow(Tmp):
    """Defects 8 and 9: a refusal crashed with a traceback, and nobody could see the stand-in inside the layout."""

    def setUp(self):
        super().setUp()
        self.f = staged(self.root, [person_idea()], design=DARK)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(self.f)])[0], 0)
        self.dir = self.drafts(self.f) / "ana"
        cp = self.dir / "concept.json"
        c = json.loads(cp.read_text())
        files = {}
        for s, wh in (("4x5", (1024, 1280)), ("9x16", (1024, 1820))):
            Image.new("RGB", wh, "#2a3340").save(self.dir / f"gen-1-{s}.png")
            files[s] = f"creative/ana/gen-1-{s}.png"
        c["photo"], c["photo_source"], c["photo_by_size"] = files["4x5"], "ai", {"9x16": files["9x16"]}
        cp.write_text(json.dumps(c))
        self.attempt = {"n": 1, "engine": "test", "model": "test", "file": files["4x5"], "files": files, "refs": [], "fixes": [], "status": "passed",
                        "items": {}, "confirmed_by": "", "kind": "design",
                        "box": {k: [0.55, 0.15, 0.95, 1.0] for k in files}}       # where the person is: marked, as likeness --pass asks
        shoot.save_likeness(ads_dir(self.f), "ana", {"attempts": [self.attempt]})

    def run_cli(self, *args):
        return subprocess.run([sys.executable, str(HERE / "scripts" / "ads.py"), *args, "--folder", str(self.f)], capture_output=True, text=True, timeout=300)

    def test_refusal_is_one_plain_line_not_a_traceback(self):
        r = self.run_cli("render", "--idea", "ana", "--sizes", "4x5")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("STOP:", r.stderr)
        self.assertIn("attempt 1 is 'passed'", r.stderr)
        self.assertNotIn("Traceback", r.stderr + r.stdout)

    def test_person_pass_refusal_is_one_plain_line_and_names_the_preview(self):
        r = self.run_cli("generate", "--idea", "ana", "--person-pass")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertNotIn("Traceback", r.stderr + r.stdout)
        self.assertIn("STOP:", r.stderr)
        self.assertIn("pick a design first", r.stderr)
        self.assertIn("render --idea ana --preview", r.stderr)
        self.assertIn('likeness --idea ana --attempt 1 --confirm "Ana Ink"', r.stderr)
        self.assertEqual([p.name for p in self.dir.glob("gen-2*")], [], "a refusal makes no new picture")

    def test_every_refusal_raised_by_the_photoshoot_code_is_the_one_main_catches(self):
        r = self.run_cli("generate", "--idea", "ana", "--variants")          # another shoot.py refusal: the master is not approved
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("STOP:", r.stderr)
        self.assertNotIn("Traceback", r.stderr + r.stdout)
        r = self.run_cli("likeness", "--idea", "ana", "--attempt", "9", "--pass")
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("STOP:", r.stderr)
        self.assertNotIn("Traceback", r.stderr + r.stdout)
        src = (HERE / "scripts" / "shoot.py").read_text()
        self.assertNotIn("import ads as", src)
        self.assertEqual(src.count("\n    import ads\n"), 1, "shoot.py reaches ads through A() only, so there is one Fail class")

    def test_the_passed_stand_in_is_shown_as_a_preview_before_the_yes(self):
        self.attempt["status"] = "needs_check"
        shoot.save_likeness(ads_dir(self.f), "ana", {"attempts": [self.attempt]})
        code, out = quiet(ads.main, ["likeness", "--folder", str(self.f), "--idea", "ana", "--attempt", "1", "--pass"])
        self.assertEqual(code, 0, out)
        self.assertIn("render --idea ana --preview", out)
        self.assertIn("PREVIEW, STAND-IN", out)
        code, out = quiet(ads.main, ["render", "--folder", str(self.f), "--idea", "ana", "--sizes", "4x5", "--preview"])
        self.assertIn("preview saved", out)                                  # drawn before anyone confirmed; it also lists what a real render would stop on
        self.assertTrue(ads.png_text(self.dir / "4x5.preview.png", "preview").startswith("PREVIEW, STAND-IN"))
        self.assertFalse((self.dir / "4x5.png").exists())
        code, out = quiet(ads.main, ["likeness", "--folder", str(self.f), "--idea", "ana", "--attempt", "1", "--confirm", "Ana Ink"])
        self.assertEqual(code, 0, out)
        code, out = quiet(ads.main, ["render", "--folder", str(self.f), "--idea", "ana", "--sizes", "4x5"])
        self.assertEqual(code, 1, "the confirmed design is still a stand-in: only the person pass makes a launchable picture")
        self.assertIn("generate --person-pass", out)
        self.assertFalse((self.dir / "4x5.png").exists())

    def test_script_and_import_share_one_module(self):
        code = ("import runpy, sys; sys.argv=['ads.py','styles']; sys.path.insert(0, %r); "
                "g = runpy.run_path(%r, run_name='not_main'); import ads; print(ads.Fail.__module__)") % (str(HERE / "scripts"), str(HERE / "scripts" / "ads.py"))
        self.assertEqual(subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60).returncode, 0)
        src = (HERE / "scripts" / "ads.py").read_text()
        self.assertIn('sys.modules.setdefault("ads", sys.modules[__name__])', src)

    def test_preview_shows_the_stand_in_and_is_never_a_finished_picture(self):
        code, out = quiet(ads.main, ["render", "--folder", str(self.f), "--idea", "ana", "--sizes", "4x5", "--preview"])
        self.assertIn("4x5.preview.png", out)
        pv = self.dir / "4x5.preview.png"
        self.assertTrue(pv.exists(), out)
        self.assertFalse((self.dir / "4x5.png").exists())
        self.assertIn(b"PREVIEW, STAND-IN", pv.read_bytes())
        self.assertTrue(has_color(pv, (230, 0, 126)), "the PREVIEW bar is not on the picture")
        with self.assertRaises(ads.Fail) as e:           # the launch step takes only <size>.png
            self.launch()
        self.assertIn("Render first", str(e.exception))

    def launch(self):
        ns = type("A", (), {"client": str(ads_dir(self.f)), "campaign": "c1", "url": "", "idea": None})()
        return ads.cmd_launch(ns)

    def test_a_preview_renamed_to_a_finished_name_is_still_refused(self):
        quiet(ads.main, ["render", "--folder", str(self.f), "--idea", "ana", "--preview"])
        for s in ads.SIZES:
            shutil.copy(self.dir / f"{s}.preview.png", self.dir / f"{s}.png")
        self.assertTrue(ads.is_preview(self.dir / "4x5.png"))
        empty = self.dir / "empty-mark.png"
        Image.new("RGB", (4, 4)).save(empty)
        ads.png_add_text(empty, "preview", "")
        self.assertTrue(ads.is_preview(empty), "the mark counts even with no words after it")
        with self.assertRaises(ads.Fail) as e:
            self.launch()
        self.assertIn("is a preview picture", str(e.exception))
        a = ads_dir(self.f)
        row = {"format": "static", "ad_name": "x", "files": {s: f"creative/ana/{s}.png" for s in ads.SIZES}, "headlines": ["Hi"], "primary_texts": ["Hi"],
               "utm": {k: "x" for k in ("source", "medium", "campaign", "term", "content")}}
        ads.at(a, "launch-sheet.json").parent.mkdir(parents=True, exist_ok=True)
        ads.at(a, "launch-sheet.json").write_text(json.dumps([row]))
        code, out = quiet(ads.main, ["check", "--folder", str(self.f)])
        self.assertEqual(code, 1)
        self.assertIn("is a preview picture", out)

    def test_a_preview_works_apart_from_a_real_render(self):
        self.assertFalse(set(ads.work_names(True)) & set(ads.work_names(False)))
        done = self.dir / "4x5.png"
        Image.new("RGB", (1440, 1800), "#101010").save(done)                # stands for a finished picture from a real render
        before = done.read_bytes()
        quiet(ads.main, ["render", "--folder", str(self.f), "--idea", "ana", "--sizes", "4x5", "--preview"])
        self.assertEqual(done.read_bytes(), before)
        self.assertFalse(ads.is_preview(done))
        self.assertEqual([p.name for p in self.dir.glob("*rendering*")], [])
        self.assertFalse((self.dir / "_build-preview").exists())

    def test_a_real_render_still_refuses_the_stand_in(self):
        self.attempt.update(status="confirmed", confirmed_by="Ana Ink")
        shoot.save_likeness(ads_dir(self.f), "ana", {"attempts": [self.attempt]})
        code, out = quiet(ads.main, ["render", "--folder", str(self.f), "--idea", "ana", "--sizes", "4x5"])
        self.assertEqual(code, 1)
        self.assertIn("described stand-in", out)
        self.assertIn("--preview", out)
        self.assertFalse((self.dir / "4x5.png").exists())

    def test_check_refuses_a_preview_file_in_the_launch_sheet(self):
        a = ads_dir(self.f)
        row = {"format": "static", "ad_name": "x", "files": {s: f"creative/ana/{s}.preview.png" for s in ads.SIZES}, "headlines": ["Hi"], "primary_texts": ["Hi"],
               "utm": {k: "x" for k in ("source", "medium", "campaign", "term", "content")}}
        ads.at(a, "launch-sheet.json").parent.mkdir(parents=True, exist_ok=True)
        ads.at(a, "launch-sheet.json").write_text(json.dumps([row]))
        code, out = quiet(ads.main, ["check", "--folder", str(self.f)])
        self.assertEqual(code, 1)
        self.assertIn("is not a finished picture", out)


PICKS = """# Picked ads

## text-card
- ad_id: 1
- format: image
- days_running: 60
- why: reads like a thought
- look: Plain black tall card with a soft glow in one corner. One centred sentence in thin white type. Nothing else: no logo, no button, no founder photo.

## window
- ad_id: 2
- format: image
- days_running: 80
- why: shows the real thing
- look: Headline on top, then a large floating browser window showing the real members page of the founder's community.

## stack
- ad_id: 3
- format: image
- days_running: 90
- why: loud and clear price
- look: Loud offer stack: big price headline, a shocked founder on the left, four labelled product tiles and a price tag.

## screens
- ad_id: 4
- format: image
- days_running: 45
- why: shows how much is inside
- look: Row of glowing floating screens on a dark ground, the centre one largest.

## tablets
- ad_id: 5
- format: image
- days_running: 45
- why: names each part
- look: Three tablet screens side by side, each with a one-word label above it.

## selfie
- ad_id: 6
- format: image
- days_running: 30
- why: feels personal
- look: founder selfie at a desk with a short caption
"""


def bare(iid, pick, **design):
    i = idea(iid, "x", "Write with *212 members*", lf={"pick": pick})
    i["static_design"] = dict(design)
    return i


class TestChoose(Tmp):
    """Defect 10: loose words in the look line ("founder") beat what the picture is and what the idea already says."""

    def setUp(self):
        super().setUp()
        self.f = staged(self.root, [], design=DARK)
        self.a = ads_dir(self.f)
        (self.a / "1-research" / "picked.md").write_text(PICKS)
        self.adv = json.loads((self.a / "advertiser.json").read_text())

    def style(self, i):
        return choose.choose_for(self.a, self.adv, i)

    def test_the_picture_kind_is_read_from_the_look(self):
        want = {"text-card": "text", "window": "screenshot", "stack": "offer", "screens": "screens", "tablets": "labelled", "selfie": "person"}
        picks = {p["id"]: p for p in ads.advertiser.picks(ads.wsfiles.ws(self.a))}
        for pid, kind in want.items():
            self.assertEqual(choose.picture_kind(picks[pid]), kind, pid)
        self.assertEqual(choose.picture_kind({"look": ""}), "")

    def test_what_the_picture_is_beats_a_loose_word(self):
        for pick, style in (("text-card", "sentence-card"), ("window", "dashboard"), ("stack", "offer-card"), ("screens", "screens-row"),
                            ("tablets", "labelled-screens")):
            r = self.style(bare("i", pick))
            self.assertEqual(r["style"]["id"], style, f"{pick}: {r['reason']}")
            self.assertNotIn(r["style"]["id"], ("founder", "founder-post"))
        self.assertIn(self.style(bare("i", "selfie"))["style"]["id"], choose.KIND_STYLES["person"])

    def test_a_text_card_pick_is_a_card_with_its_reason(self):
        r = self.style(bare("i", "text-card"))
        self.assertEqual(r["route"], "card")
        self.assertIn("itself a text card", r["route_reason"])

    def test_the_style_the_idea_names_wins(self):
        r = self.style(bare("i", "selfie", style="dashboard"))
        self.assertEqual(r["style"]["id"], "dashboard")
        self.assertIn("already names the style", r["reason"])
        r = self.style(bare("i", "selfie", style="sentence-card"))      # a card style the idea names is not held back
        self.assertEqual(r["style"]["id"], "sentence-card")

    def test_the_route_the_idea_asks_for_wins(self):
        i = bare("i", "selfie")
        i["route_hint"] = "native"
        r = self.style(i)
        self.assertEqual(r["style"]["route"], "native")
        i["route_hint"] = "card"
        self.assertEqual(self.style(i)["style"]["route"], "card")

    def test_a_named_style_that_cannot_be_made_is_said_out_loud(self):
        r = self.style(bare("i", "selfie", style="stat"))
        self.assertNotEqual(r["style"]["id"], "stat")
        self.assertTrue(any("names the style" in q and "cannot be made yet" in q for q in r["ask"]), r["ask"])


class TestLogoPaths(Tmp):
    """Defect 11: the logo was found only as logo.svg at the top of the brand folder."""

    def test_brand_logo_paths_in_advertiser_json_are_used(self):
        f = staged(self.root, [], design=DARK)
        add_logo(f)
        br = brandkit.load_brand(ads_dir(f))
        self.assertTrue(br["logo_url"].endswith("brand-kit/logo/mark-light.svg"))
        self.assertTrue(br["logo_light_url"].endswith("brand-kit/logo/mark-light.svg"))

    def test_a_path_that_points_at_nothing_stops_in_plain_words(self):
        f = staged(self.root, [], design=DARK)
        a = ads_dir(f)
        adv = json.loads((a / "advertiser.json").read_text())
        adv["brand"]["logo"] = "brand-kit/logo/missing.svg"
        (a / "advertiser.json").write_text(json.dumps(adv))
        with self.assertRaises(brandkit.BrandError) as e:
            brandkit.load_brand(a)
        self.assertIn("brand.logo", str(e.exception))
        self.assertIn("brand-kit/logo/missing.svg", str(e.exception))
        self.assertNotIn(str(Path.home()), str(e.exception))

    def test_doctor_reports_both_logos(self):
        f = staged(self.root, [], design=DARK)
        code, out = quiet(ads.main, ["doctor", "--folder", str(f)])
        self.assertIn("missing the logo: set advertiser.json brand.logo", out)
        self.assertIn("missing the light logo", out)
        add_logo(f)
        code, out = quiet(ads.main, ["doctor", "--folder", str(f)])
        self.assertIn("ok      the logo: brand-kit/logo/mark-light.svg (advertiser.json brand.logo)", out)
        self.assertIn("ok      the light logo", out)


def screens_idea(layout, screens, iid="s"):
    return idea(iid, layout, "Real work from *212 members*", sub="Weekly live writing sprints.", screens=screens)


class TestScreenRows(Tmp):
    """The two looks for picks that show several real screens."""

    ROW = ["brand/references/a.png", "brand/references/b.png", "brand/references/c.png"]
    LAB = [{"file": "brand/references/a.png", "label": "Sprints"}, {"file": "brand/references/b.png", "label": "Feedback"}]

    def folder(self, ideas, name="w"):
        f = staged(self.root / name, ideas, design=DARK)
        add_shots(f, ("a.png", "b.png", "c.png"))
        return f

    def test_both_looks_plan_and_render(self):
        f = self.folder([screens_idea("screens-row", self.ROW, "row"), screens_idea("labelled-screens", self.LAB, "lab")])
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--sizes", "4x5,9x16"])
        self.assertEqual(code, 0, out)
        for i in ("row", "lab"):
            png = self.drafts(f) / i / "4x5.png"
            self.assertTrue(has_color(png, LEFT) and has_color(png, RIGHT), f"{i}: a screenshot is cut off")

    def test_labels_are_checked_like_any_other_words(self):
        lab = [{"file": "brand/references/a.png", "label": "500 wins"}, {"file": "brand/references/b.png", "label": "Feedback"}]
        f = self.folder([screens_idea("labelled-screens", lab, "lab")])
        quiet(ads.main, ["plan", "--folder", str(f)])
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--sizes", "1x1", "--check-only"])
        self.assertEqual(code, 1)
        self.assertIn("500", out)

    def test_a_label_that_is_not_in_the_offer_or_proof_is_refused(self):
        lab = [{"file": "brand/references/a.png", "label": "Guaranteed wins"}, {"file": "brand/references/b.png", "label": "Feedback"}]
        f = self.folder([screens_idea("labelled-screens", lab, "lab")])
        quiet(ads.main, ["plan", "--folder", str(f)])
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--sizes", "1x1", "--check-only"])
        self.assertEqual(code, 1)
        self.assertIn('"Guaranteed wins"', out)

    def test_wrong_counts_and_labels_are_refused_at_plan(self):
        for n, (layout, screens, words) in enumerate((
                ("screens-row", self.ROW[:1], "needs 2 to 5 real screenshots"),
                ("labelled-screens", [{"file": "brand/references/a.png"}, {"file": "brand/references/b.png", "label": "Feedback"}], "needs a label"),
                ("labelled-screens", [{"file": "brand/references/a.png", "label": "A very long label here"}, {"file": "brand/references/b.png", "label": "Ok"}], "needs a label"))):
            f = self.folder([screens_idea(layout, screens)], f"w{n}")
            code, out = quiet(ads.main, ["plan", "--folder", str(f)])
            self.assertEqual(code, 1, out)
            self.assertIn(words, out)

    def test_a_picture_not_listed_as_a_real_screenshot_is_refused(self):
        f = self.folder([screens_idea("screens-row", ["brand/references/a.png", "brand/references/made.png"], "row")])
        wide_shot(ads_dir(f) / "2-creative" / "_photos" / "made.png")       # on disk, but not in pack.json as a screenshot
        quiet(ads.main, ["plan", "--folder", str(f)])
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--sizes", "1x1", "--check-only"])
        self.assertEqual(code, 1)
        self.assertIn("is not listed as a real screenshot", out)

    def test_a_research_picture_is_never_shown_as_your_own_screen(self):
        f = self.folder([screens_idea("screens-row", ["1-research/their-ad.png", "brand/references/b.png"], "row")])
        wide_shot(ads_dir(f) / "1-research" / "their-ad.png")
        quiet(ads.main, ["plan", "--folder", str(f)])
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--sizes", "1x1", "--check-only"])
        self.assertEqual(code, 1)
        self.assertIn("research folder", out)


if __name__ == "__main__":
    unittest.main()
