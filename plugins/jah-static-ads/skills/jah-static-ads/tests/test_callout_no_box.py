"""Pins for the call-out look when there is no product box to point at (no picture yet, or a picture nobody marked).
Before the fix the three call-outs were never placed: they piled up on top of each other at the top edge of the canvas, outside the safe box,
and the sample ad `flatlay-kit` in example/trailmark failed its own render check at every size. Costs $0: no network, no engine, no key."""
import json
import shutil
import unittest

from test_rebuild import HERE, Tmp, ads, have_chrome, layouts, quiet

BRAND = {"primary": "#1f3d2b", "accent": "#e8a93a", "ink": "#0b1110", "bg": "#f6f1e7", "accent_fg": "#111111", "font_css": "Arial", "fontface": "",
         "logo_url": "", "logo_light_url": "", "name": "X"}
SIZES = ("1x1", "4x5", "9x16")


def example_copy() -> dict:
    """The copy of the `flatlay-kit` idea, read from the example so the test follows the example's own data."""
    brief = json.loads((HERE / "example" / "trailmark" / "brief.json").read_text())
    for i in brief.get("ideas") or brief.get("concepts") or []:
        if i.get("id") == "flatlay-kit":
            d = i["static_design"]
            return {"headline": i["copy"]["on_image_line"], "kicker": d["kicker"], "cta": i["copy"]["cta"], "callouts": d["callouts"]}
    raise AssertionError("example/trailmark/brief.json has no flatlay-kit idea")


def page(size: str, copy: dict) -> str:
    return layouts.build("callout", ads.SIZES[size], ads.safe_box(size), BRAND, copy, "")


class TestWhereTheCalloutsGo(unittest.TestCase):
    def test_the_example_has_three_callouts(self):
        self.assertEqual(len(example_copy()["callouts"]), 3)       # a test over 0 call-outs would prove nothing

    def test_with_no_box_they_are_a_list_inside_the_safe_box(self):
        copy = example_copy()
        for s in SIZES:
            with self.subTest(size=s):
                html = page(s, copy)
                inside = html.split('<div class="safe')[1].split('<div class="sample"')[0].split("<script>")[0]
                self.assertIn('<div class="calls">', inside)
                self.assertEqual(inside.count('class="call"'), 3)
                self.assertNotIn('id="lines"', html)               # no pointer lines: there is no product to point at
                self.assertLess(inside.index('class="calls"'), inside.index('class="obtn'))     # the facts come before the button
                for c in copy["callouts"]:
                    self.assertIn(c["text"], inside)

    def test_with_a_box_they_stay_on_the_canvas_with_their_lines(self):
        copy = {**example_copy(), "_box": [900, 300, 1300, 1300]}
        html = page("1x1", copy)
        safe_part, rest = html.split('<div class="safe')[1].split('<svg id="lines"')[0].rsplit('</div></div><div class="call"', 1)
        self.assertNotIn('class="call"', safe_part)                 # none of them is inside the safe box
        self.assertNotIn('class="calls"', html.split("</style>")[1])
        self.assertEqual(('<div class="call"' + rest).count('class="call"'), 3)
        self.assertIn('id="lines"', html)

    def test_no_callouts_draws_no_empty_list(self):
        html = page("4x5", {"headline": "Hi", "cta": "Shop"})
        self.assertNotIn('class="calls"', html.split("</style>")[1])


@unittest.skipUnless(have_chrome(), "Chrome not installed")
class TestTheCalloutSampleRenders(Tmp):
    def measure(self, size: str, copy: dict) -> dict:
        W, H = ads.SIZES[size]
        hp = self.root / f"{size}.html"
        hp.write_text(page(size, {**copy, "_sample": True}))
        return ads.measure_page(hp, W, H, self.root / f"{size}-notext.png")

    def test_no_box_nothing_outside_the_safe_box_and_no_text_on_text(self):
        copy = example_copy()
        for s in SIZES:
            with self.subTest(size=s):
                m = self.measure(s, copy)
                self.assertEqual(m["fit"], 1)
                self.assertEqual(m["outside"], 0, m["which"])
                self.assertEqual(m["clash"], [])
                drawn = [i for i in m["items"] if i["k"] in ("cn", "ct2")]
                self.assertEqual(len(drawn), 6)                     # three numbers and three facts were measured, not skipped
                tops = sorted({round(i["y"]) for i in drawn if i["k"] == "ct2"})
                self.assertEqual(len(tops), 3)                      # each fact has its own line

    def test_the_example_idea_passes_every_check_at_every_size(self):
        f = self.root / "tm"
        shutil.copytree(HERE / "example" / "trailmark", f)
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        code, out = quiet(ads.main, ["render", "--folder", str(f), "--idea", "flatlay-kit"])
        self.assertEqual(code, 0, out)
        for s in SIZES:
            self.assertIn(f"flatlay-kit/{s}.png", out)
            line = next(ln for ln in out.splitlines() if f"flatlay-kit/{s}.png" in ln)
            self.assertTrue(line.startswith("ok"), line)
            for part in ("outside safe box: 0", "text clashes: 0", "contrast fails: 0"):
                self.assertIn(part, line)
            self.assertTrue((f / "creative" / "flatlay-kit" / f"{s}.png").exists())
            self.assertFalse((f / "creative" / "flatlay-kit" / f"{s}.failed.png").exists())

    def test_with_a_box_the_callouts_still_point_at_the_product(self):
        W, H = ads.SIZES["1x1"]
        m = self.measure("1x1", {**example_copy(), "_box": [round(W * .62), round(H * .2), round(W * .92), round(H * .9)]})
        self.assertEqual(m["outside"], 0, m["which"])
        self.assertEqual(m["clash"], [])


if __name__ == "__main__":
    unittest.main()
