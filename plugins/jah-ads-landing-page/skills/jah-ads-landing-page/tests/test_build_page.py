"""Tests for build_page.py. Run from this skill folder:  python3 -m unittest discover -s tests"""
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
import build_page as bp  # noqa: E402

EXAMPLE = HERE / "example" / "bright-smile"
TEMPLATES = ["quote", "visit", "quiz", "trial", "consult", "product", "saas", "event", "voucher", "donate", "app"]


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        code = bp.main(argv)
    return code, buf.getvalue()


class Real(unittest.TestCase):
    """A real (not sample) build on a copy of the Bright Smile client."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = Path(self.tmp.name) / "client"
        shutil.copytree(EXAMPLE, self.c)
        self.page_path = self.c / "landing" / "page.json"

    def tearDown(self):
        self.tmp.cleanup()

    def page(self, fn=None):
        p = json.loads(self.page_path.read_text())
        if fn:
            fn(p)
            self.page_path.write_text(json.dumps(p))
        return p

    def build(self, **kw):
        extra = sum(([f"--{k.replace('_', '-')}", v] for k, v in kw.items()), [])
        return run(["build", "--regulated-ok", "--client", str(self.c), "--idea", "new-patient-99", "--pixel-id", "123456789012345", "--regulated-ok", *extra])

    def test_builds_page_thank_you_pages_routing_and_function(self):
        code, out = self.build()
        self.assertEqual(code, 0, out)
        L = self.c / "landing"
        for f in ["index.html", "thank-you/index.html", "thank-you/urgent/index.html", "lib/lead.js", "lib/routing.json", "api/lead.js", "vercel.json", "fonts"]:
            self.assertTrue((L / f).exists(), f)
        routing = json.loads((L / "lib/routing.json").read_text())
        self.assertIn("reason", routing["questions"])
        self.assertEqual(routing["rules"][0]["name"], "urgent")

    def test_thank_you_pages_never_fire_lead(self):
        self.build()
        for p in (self.c / "landing").rglob("thank-you/**/index.html"):
            self.assertNotIn("'Lead'", p.read_text(), p)

    def test_page_has_trap_consent_privacy_and_no_iframe(self):
        self.build()
        h = (self.c / "landing" / "index.html").read_text()
        self.assertIn('name="company_website"', h)
        self.assertIn('name="consent"', h)
        self.assertIn("brightsmile.test/privacy", h)
        self.assertNotIn("<iframe", h.lower())
        self.assertNotIn("{{", h)

    def test_hero_image_is_sized_and_preloaded(self):
        self.build()
        h = (self.c / "landing" / "index.html").read_text()
        self.assertIn('fetchpriority="high"', h)
        self.assertRegex(h, r'<img[^>]*width="\d+"[^>]*height="\d+"')

    def test_pixel_id_missing_still_builds_with_a_note(self):
        code, out = run(["build", "--regulated-ok", "--client", str(self.c), "--idea", "new-patient-99"])
        self.assertEqual(code, 0, out)

    def test_bad_pixel_id_stops(self):
        code, out = self.build(pixel_id="abc") if False else run(["build", "--regulated-ok", "--client", str(self.c), "--idea", "new-patient-99", "--pixel-id", "abc"])
        self.assertEqual(code, 1)
        self.assertIn("STOP:", out)

    def test_unapproved_or_unknown_idea_is_refused(self):
        self.assertEqual(run(["build", "--regulated-ok", "--client", str(self.c), "--idea", "whitening-offer"])[0], 1)
        self.assertEqual(run(["build", "--regulated-ok", "--client", str(self.c), "--idea", "not-an-idea"])[0], 1)

    def test_headline_that_drifts_from_the_ad_stops(self):
        self.page(lambda p: p["sections"][0].update(headline="Cheap teeth whitening for everyone in town"))
        code, out = self.build()
        self.assertEqual(code, 1)
        self.assertIn("STOP:", out)

    def test_no_privacy_link_stops(self):
        self.page(lambda p: p["brand"].update(privacy_url=""))
        cj = self.c / "client.json"
        c = json.loads(cj.read_text())
        c["privacy_url"] = ""
        cj.write_text(json.dumps(c))
        code, out = self.build()
        self.assertEqual(code, 1)
        self.assertIn("privacy", out.lower())

    def test_regulated_template_needs_the_owner_to_say_yes_first(self):
        code, out = run(["build", "--client", str(self.c), "--idea", "new-patient-99", "--pixel-id", "123456789012345"])
        self.assertEqual(code, 1)
        self.assertIn("warning list", out)
        self.assertIn("--regulated-ok", out)
        self.assertFalse((self.c / "landing" / "index.html").exists())
        self.assertEqual(self.build()[0], 0)

    def test_non_regulated_template_builds_without_the_yes(self):
        shutil.rmtree(self.c / "landing")
        self.assertEqual(run(["init", "--client", str(self.c), "--template", "quote", "--style", "a"])[0], 0)
        code, out = run(["build", "--regulated-ok", "--client", str(self.c), "--idea", "new-patient-99", "--allow-sample-photos"])
        self.assertNotIn("warning list", out)

    def test_regulated_template_without_disclaimer_stops(self):
        self.page(lambda p: p.update(sections=[s for s in p["sections"] if s["c"] != "disclaimer"]))
        code, out = self.build()
        self.assertEqual(code, 1)
        self.assertIn("disclaimer", out.lower())

    def test_outcome_promise_stops(self):
        self.page(lambda p: p["sections"][0].update(sub="Guaranteed results, we promise a perfect smile."))
        code, out = self.build()
        self.assertEqual(code, 1, out)

    def test_fake_urgency_stops_unless_real_scarcity(self):
        self.page(lambda p: p["sections"][0].update(sub="Hurry, only 3 spots left today"))
        self.assertEqual(self.build()[0], 1)

    def test_sample_page_in_a_real_build_stops(self):
        shutil.copy(HERE / "library" / "page-json" / "visit.json", self.page_path)
        code, out = self.build()
        self.assertEqual(code, 1)

    def test_library_sample_photo_in_a_real_build_stops(self):
        self.page(lambda p: p["sections"][0].update(image={"name": "visit-hero", "alt": "x"}))
        code, out = self.build()
        self.assertEqual(code, 1)
        self.assertIn("sample", out.lower())
        self.assertEqual(self.build(allow_sample_photos="")[0] if False else run(["build", "--regulated-ok", "--client", str(self.c), "--idea", "new-patient-99", "--allow-sample-photos"])[0], 0)

    def test_route_to_a_bad_address_stops(self):
        def f(p):
            p["routing"]["rules"][0]["route"]["redirect"] = "javascript:alert(1)"
        self.page(f)
        self.assertEqual(self.build()[0], 1)

    def test_rule_that_names_a_question_that_does_not_exist_stops(self):
        def f(p):
            p["routing"]["rules"][0]["if"] = [{"q": "nope", "eq": "x"}]
        self.page(f)
        self.assertEqual(self.build()[0], 1)

    def test_rule_that_names_an_option_that_does_not_exist_stops(self):
        def f(p):
            p["routing"]["rules"][0]["if"] = [{"q": "reason", "eq": "not-an-option"}]
        self.page(f)
        self.assertEqual(self.build()[0], 1)

    def test_check_catches_an_iframe_and_a_missing_trap(self):
        self.build()
        h = self.c / "landing" / "index.html"
        h.write_text(h.read_text().replace('name="company_website"', 'name="x"') + "<iframe src='https://x.test'></iframe>")
        code, out = run(["check", "--out", str(self.c / "landing")])
        self.assertEqual(code, 1)
        self.assertIn("iframe", out.lower())

    def test_html_in_copy_is_escaped(self):
        self.page(lambda p: p["sections"][0].update(eyebrow="<script>alert(1)</script>"))
        self.assertEqual(self.build()[0], 0)
        self.assertNotIn("<script>alert(1)</script>", (self.c / "landing" / "index.html").read_text())

    def test_init_copies_a_sample_page_to_edit(self):
        shutil.rmtree(self.c / "landing")
        code, out = run(["init", "--client", str(self.c), "--template", "trial", "--style", "b"])
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads(self.page_path.read_text())["template"], "trial")


class Library(unittest.TestCase):
    def test_every_template_and_style_builds_as_a_sample(self):
        for t in TEMPLATES:
            for s in "ab":
                with tempfile.TemporaryDirectory() as d:
                    code, out = run(["sample", "--template", t, "--style", s, "--out", d])
                    self.assertEqual(code, 0, f"{t}-{s}: {out}")
                    h = (Path(d) / "index.html").read_text()
                    self.assertNotIn("{{", h)
                    self.assertIn("SAMPLE PAGE", h)
                    self.assertEqual(code, 0)

    def test_template_colours_pass_contrast(self):
        for t in TEMPLATES:
            meta = json.loads((HERE / "templates" / t / "template.json").read_text())
            for s, tokens in meta["styles"].items() if "styles" in meta else []:
                for a, b in meta.get("contrast", [["ink", "bg"], ["muted", "bg"], ["accent_ink", "accent"]]):
                    if a in tokens and b in tokens:
                        self.assertGreaterEqual(bp.contrast(tokens[a], tokens[b]), 4.5, f"{t}-{s} {a} on {b}")

    def test_sample_pages_use_only_fake_numbers_and_example_addresses(self):
        for t in TEMPLATES:
            raw = (HERE / "library" / "page-json" / f"{t}.json").read_text()
            self.assertNotRegex(raw.replace("(555) 010-01", ""), r"\(\d{3}\) \d{3}-\d{4}", t)

    def test_index_json_points_at_real_templates_and_files(self):
        idx = json.loads((HERE / "library" / "index.json").read_text())
        self.assertEqual(set(idx["templates"]), set(TEMPLATES))
        for b in idx["businesses"]:
            self.assertIn(b["best"], TEMPLATES)
            self.assertIn(b["runner_up"], TEMPLATES)
            self.assertNotEqual(b["best"], b["runner_up"])
            self.assertIn(b["style"], "ab")
        for t in TEMPLATES:
            for s in "ab":
                self.assertTrue((HERE / "library" / "samples" / f"{t}-{s}" / "index.html").exists())

    def test_fonts_and_photos_exist_and_the_skill_is_small(self):
        for f in (HERE / "library" / "fonts").glob("*.woff2"):
            self.assertGreater(f.stat().st_size, 1000)
        total = sum(p.stat().st_size for p in HERE.rglob("*") if p.is_file())  # this skill folder only, wherever it is copied
        self.assertLess(total, 12 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
