"""advertiser.json (own business), staged folders, brand.design and the creator, community or membership type.
Run from this skill folder:  python3 -m unittest discover -s tests"""
import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import brand as B  # noqa: E402
import build_page as bp  # noqa: E402
import choose as CH  # noqa: E402

EXAMPLE = HERE / "example" / "bright-smile"
# The niche words no public file may hold, written backwards so this test file is not a hit itself.
_NICHE = [w[::-1] for w in ("foor", "mrots", "enacirruh", "emutsoc", "tcwa", "eilatan")] + ["hsiw"[::-1] + "(?!list)"]
LEAK = re.compile(r"\b(" + "|".join(_NICHE) + ")", re.I)
DESIGN = {"mode": "dark", "palette": {"background": "#080a12", "text": "#f4eee1", "primary": "#2e9bff", "accent": "#d99a30"},
          "fonts": {"headline": "Outfit", "body": "Outfit"}}


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        code = bp.main(argv)
    return code, buf.getvalue()


def write(p: Path, o):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(o))


def own(folder: Path, **extra):
    adv = {"schema": 1, "type": "own", "key": "north-loop", "name": "North Loop Club", "business_type": "creator, community or membership",
           "goal": {"result": "sales"}, "offer": {"what": "Monthly membership", "price": "$25 a month", "proof": ["212 members"]},
           "privacy_url": "https://club.example.com/privacy", "checkout_url": "https://club.example.com/join"}
    adv.update(extra)
    write(folder / "advertiser.json", adv)
    return adv


class BrandDesign(unittest.TestCase):
    def test_palette_and_mode_come_from_brand_design_first(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d)
            write(c / "brand" / "brand.json", {"colors": {"primary": "#445566"}})
            colors, where, _ = B.read_brand(c, {"brand": {"design": DESIGN, "colors": ["#112233"]}})
            self.assertEqual(where, "advertiser.json brand.design")
            self.assertEqual(colors, {"primary": "#2e9bff", "accent": "#d99a30", "ink": "#f4eee1", "bg": "#080a12", "mode": "dark"})

    def test_old_brand_colors_still_read_when_design_is_empty(self):
        with tempfile.TemporaryDirectory() as d:
            colors, where, _ = B.read_brand(Path(d), {"brand": {"colors": ["#0F6E7A"], "design": {}}})
            self.assertEqual(colors, {"primary": "#0f6e7a"})
            self.assertIn("brand.colors", where)

    def test_fonts_by_job_and_unsafe_names_skipped(self):
        fonts, problems = B.read_fonts({"brand": {"design": {"fonts": {"headline": "Outfit", "body": "x;}</style>"}}}})
        self.assertEqual(fonts, {"headline": "Outfit"})
        self.assertTrue(problems)

    def test_mode_from_design_beats_the_style_mode(self):
        base = json.loads((HERE / "templates" / "visit" / "template.json").read_text())["styles"]["a"]["tokens"]
        light = not B.is_dark(base["bg"])
        tokens, _ = B.derive(base, {"primary": "#2e9bff", "mode": "dark" if light else "light"})
        self.assertEqual(B.is_dark(tokens["bg"]), light)

    def test_build_uses_brand_design_palette_and_fonts(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "c"
            shutil.copytree(EXAMPLE, c)
            (c / "brand" / "brand.json").unlink()
            cj = json.loads((c / "client.json").read_text())
            (c / "client.json").unlink()
            cj.pop("client_key", None)
            write(c / "advertiser.json", dict(cj, type="client", key="bright-smile", brand={"colors": [], "fonts": [], "design": DESIGN}))
            code, out = run(["build", "--regulated-ok", "--folder", str(c), "--idea", "new-patient-99", "--pixel-id", "123456789012345"])
            self.assertEqual(code, 0, out)
            h = (c / "landing" / "index.html").read_text()
            self.assertIn('"Outfit"', h)
            self.assertIn("--bg:#080a12", h)
            self.assertIn("advertiser.json brand.design", out)


class Creator(unittest.TestCase):
    def test_creator_community_or_membership_gets_a_join_or_buy_page(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d)
            own(c)
            write(c / "brief.json", {"ideas": [{"id": "i1", "status": "approved", "hook": "Join the club", "main_point": ""}]})
            r = CH.choose(c, "i1")
            self.assertEqual(r["decision"], "build")
            self.assertEqual(r["business_type"]["id"], "creator")
            self.assertEqual(r["template"], "product")
            self.assertNotEqual(r["template"], "quote")
            self.assertTrue(any("join or buy" in n for n in r["notes"]))

    def test_unknown_type_asks_in_plain_words_and_uses_what_is_typed(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d)
            own(c, business_type="", goal={"result": ""}, offer={"what": "", "proof": ["x"]})
            write(c / "brief.json", {"ideas": [{"id": "i1", "status": "approved", "hook": "x", "main_point": ""}]})
            r = CH.choose(c, "i1")
            self.assertEqual(r["decision"], "ask")
            q = r["questions"][0]
            self.assertIn("own words", q)
            self.assertIn("creator, community or membership", q)
            self.assertIsNone(LEAK.search(q))
            code, out = run(["choose", "--folder", str(c), "--idea", "i1", "--business-type", "creator, community or membership", "--json"])
            self.assertEqual(code, 0, out)
            got = json.loads(out)
            self.assertEqual(got["business_type"]["id"], "creator")
            self.assertEqual(got["business_type"]["from"], "what you typed")

    def test_old_client_json_with_type_as_business_kind_still_works(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d)
            write(c / "client.json", {"name": "Northside Plumbing", "type": "plumbing", "goal": {"result": "instant repair price"},
                                      "offer": {"what": "Repairs", "proof": ["a"]}})
            write(c / "brief.json", {"ideas": [{"id": "i1", "status": "approved", "hook": "x", "main_point": ""}]})
            r = CH.choose(c, "i1")
            self.assertEqual((r["decision"], r["template"]), ("build", "quote"))


class StagedOwnFolder(unittest.TestCase):
    def test_staged_folder_finds_the_brief_and_writes_the_page_in_the_batch(self):
        with tempfile.TemporaryDirectory() as d:
            root = Path(d)
            ads = root / "marketing" / "ads"
            batch = ads / "2-creative" / "2026-01-05-join"
            (ads / "1-research").mkdir(parents=True)
            batch.mkdir(parents=True)
            own(ads)
            write(batch / "brief.json", {"ideas": [{"id": "i1", "status": "approved", "hook": "Join the club", "main_point": ""}]})
            code, out = run(["choose", "--folder", str(root), "--idea", "i1"])
            self.assertEqual(code, 0, out)
            self.assertIn("Template: product", out)
            self.assertNotIn("client", out.lower())
            code, out = run(["init", "--folder", str(root), "--template", "product"])
            self.assertEqual(code, 0, out)
            self.assertTrue((batch / "landing" / "page.json").exists())
            self.assertIn("filled in from advertiser.json", out)

    def test_missing_facts_file_names_both_files_and_the_setup_skill(self):
        with tempfile.TemporaryDirectory() as d:
            code, out = run(["choose", "--folder", d, "--idea", "i1"])
            self.assertEqual(code, 1)
            self.assertIn("advertiser.json (or old client.json)", out)
            self.assertIn("jah-meta-client-intake", out)


class NoNicheLeft(unittest.TestCase):
    def test_library_and_samples_hold_no_niche_words(self):
        for f in [HERE / "library" / "choose.json", HERE / "library" / "index.json", HERE / "library" / "gallery.html",
                  HERE / "library" / "page-json" / "quote.json", HERE / "library" / "samples" / "quote-a" / "index.html",
                  HERE / "library" / "samples" / "quote-b" / "index.html", HERE / "scripts" / "choose.py"]:
            text = f.read_text(errors="ignore")
            self.assertIsNone(LEAK.search(re.sub(r"data:[^\"')]+", "", text)), f.name)


if __name__ == "__main__":
    unittest.main()
