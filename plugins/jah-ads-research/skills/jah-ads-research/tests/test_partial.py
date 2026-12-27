"""When a pull stops short: what is saved, what the exit code says, and what is never spent. No network: adlib.call is a fake ScrapeCreators."""
import contextlib
import io
import json
import os
import sys
import tempfile
import unittest
import urllib.parse
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import adlib  # noqa: E402
from test_adlib import TODAY, ad  # noqa: E402

SC_KEY = "sc_SECRET_1"


def page(ids, cursor=None, **kw):
    return 200, {"success": True, "results": [ad(i, "2026-10-01", text=f"Text {i}") for i in ids], "cursor": cursor, "searchResultsCount": 9, **kw}


class Web:
    """pages: what ScrapeCreators answers, in order (the last one repeats). An int is a status code."""

    def __init__(self, pages, credits=500, drain=1):
        self.pages, self.credits, self.drain = list(pages), credits, drain
        self.sc, self.urls = 0, []

    def __call__(self, url, headers, body=None, timeout=0):
        self.urls.append(url)
        assert headers == {"x-api-key": SC_KEY}
        assert "scrapecreators" in url, "only ScrapeCreators may be called"
        if urllib.parse.urlparse(url).path.endswith("credit-balance"):
            return 200, {"creditCount": self.credits}
        self.sc += 1
        got = self.pages.pop(0) if len(self.pages) > 1 else self.pages[0]
        if isinstance(got, int):
            return got, {}
        self.credits -= self.drain
        return got[0], {"credits_remaining": self.credits, **got[1]}


class Partial(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.comps(1)

    def comps(self, n):
        adlib.write_json(self.d / "research" / "competitors.json", [{"name": f"Rival {i}", "page_id": str(110 + i), "tier": "direct"} for i in range(1, n + 1)])

    def go(self, web, *extra, cmd="pull", pages=5, confirm=None):
        (self.d / ".env").write_text(f"SCRAPECREATORS_API_KEY={SC_KEY}\n")
        n = len(json.loads((self.d / "research" / "competitors.json").read_text()))
        args = [cmd, "--dir", str(self.d), "--max-pages", str(pages), "--today", TODAY]
        args += ["--confirm", str(confirm or n * pages)] if cmd == "pull" else []
        out = io.StringIO()
        with mock.patch.dict(os.environ), mock.patch.object(adlib, "call", web), mock.patch("time.sleep"), contextlib.redirect_stdout(out):
            os.environ.pop(adlib.KEY_NAME, None)
            code = adlib.main(args + list(extra))
        self.assertNotIn(SC_KEY, out.getvalue())
        self.assertFalse([u for u in web.urls if SC_KEY in u])
        return code, out.getvalue()

    def raw(self):
        return json.loads((self.d / "research" / "ads-raw.json").read_text())

    def ids(self):
        return sorted(int(x["ad_archive_id"]) for x in self.raw()["ads"])

    def test_one_or_two_empty_pages_are_normal_and_the_pull_goes_on(self):
        web = Web([page([1], "a"), page([], "b"), page([], "c"), page([2, 3])])
        code, out = self.go(web)
        self.assertEqual((code, self.ids()), (0, [1, 2, 3]), out)
        self.assertIn("Complete", out)

    def test_our_own_page_cap_is_partial(self):
        code, out = self.go(Web([page([1], "a"), page([2], "b")]), pages=2)
        self.assertEqual(code, adlib.PARTIAL)
        self.assertIn("PARTIAL RESULT", out)
        self.assertIn("Raise --max-pages", out)
        self.assertFalse(self.raw()["competitors"][0]["complete"])

    def test_a_bad_page_id_stops(self):
        web = Web([400])
        code, out = self.go(web)
        self.assertEqual((code, web.sc), (1, 1))
        self.assertIn("Check the page ID", out)

    def check_partial(self, web, ids, reason, sc_calls):
        code, out = self.go(web)
        self.assertEqual((code, self.ids(), web.sc), (adlib.PARTIAL, ids, sc_calls), out)
        self.assertIn(reason, out)
        comp = self.raw()["competitors"][0]
        self.assertFalse(comp["complete"])
        self.assertIn(reason, comp["why_not_complete"])

    def test_credits_reach_the_reserve_during_the_pull(self):
        web = Web([page([1], "a"), page([2], "b"), page([3])], credits=30, drain=4)
        code, out = self.go(web, "--reserve", "22", pages=3)
        self.assertEqual((code, self.ids(), web.sc), (adlib.PARTIAL, [1, 2], 2), out)
        self.assertIn("reached the reserve", out)

    def test_401_402_403_stop_with_a_partial_and_say_why(self):
        for status in (401, 402, 403):
            with self.subTest(status=status):
                self.setUp()
                web = Web([page([1], "a"), status])
                code, out = self.go(web)
                self.assertEqual((code, self.ids()), (adlib.PARTIAL, [1]), out)
                self.assertIn(str(status), out)

    def test_429_and_5xx_are_tried_3_times_first(self):
        for status in (429, 500, 503):
            with self.subTest(status=status):
                self.setUp()
                web = Web([page([1], "a"), status])
                code, out = self.go(web)
                self.assertEqual((code, web.sc), (adlib.PARTIAL, 1 + 3), out)

    def test_one_500_then_an_answer_is_fine(self):
        web = Web([500, page([1])])
        self.assertEqual((self.go(web)[0], self.ids()), (0, [1]))

    def test_3_empty_pages_in_a_row(self):
        self.check_partial(Web([page([1], "a"), page([], "b"), page([], "c"), page([], "d")]), [1], "3 empty pages in a row", 4)

    def test_0_ads_is_a_failure_not_a_pass(self):
        code, out = self.go(Web([page([])]))
        self.assertEqual(code, 1)
        self.assertIn("0 ads", out)
        self.assertIn("failure, not a pass", out)

    def test_over_20_percent_with_no_date_or_no_content_is_partial(self):
        bad = {**ad(1, "2026-10-01"), "start_date": None}
        empty = ad(2, "2026-10-01", text="")
        got = (200, {"success": True, "results": [bad, empty, ad(3, "2026-10-01"), ad(4, "2026-10-01"), ad(5, "2026-10-01")], "cursor": None})
        self.check_partial(Web([got]), [1, 2, 3, 4, 5], "2 of 5", 1)

    def test_exactly_20_percent_is_still_fine(self):
        bad = {**ad(1, "2026-10-01"), "start_date": None}
        web = Web([(200, {"success": True, "results": [bad] + [ad(i, "2026-10-01") for i in range(2, 6)], "cursor": None})])
        self.assertEqual(self.go(web)[0], 0)

    def test_when_the_key_dies_the_next_competitors_do_not_ask_it_again(self):
        self.comps(3)
        web = Web([402])
        code, out = self.go(web)
        self.assertEqual((code, web.sc), (1, 1))   # 0 ads at all is a failure
        self.assertEqual(out.count("NOTE Rival"), 3)

    def test_the_gap_is_recorded_so_another_tool_can_fill_it(self):
        self.go(Web([page([1], "a"), 503]))
        comp = self.raw()["competitors"][0]
        self.assertEqual((comp["page_id"], comp["complete"], comp["ads_saved"]), ("111", False, 1))
        self.assertTrue(comp["why_not_complete"])

    def test_no_other_service_is_ever_called(self):
        web = Web([page([1], "a"), 503])
        self.go(web)
        self.assertTrue(all("api.scrapecreators.com" in u for u in web.urls))

    def test_plan_has_no_money_line_for_any_other_service(self):
        self.comps(2)
        code, out = self.go(Web([page([1])]), cmd="plan")
        self.assertEqual(code, 0)
        self.assertIn("pull --confirm 10", out)
        self.assertNotIn("$", out)


class Cards(unittest.TestCase):
    def test_media_inside_carousel_cards_is_saved(self):
        x = ad(1, "2026-10-01", text="", fmt="CAROUSEL")
        x["snapshot"]["cards"] = [{"body": "Card words", "title": "T", "original_image_url": "https://cdn.example/1.jpg"},
                                  {"video_hd_url": "https://cdn.example/2.mp4", "video_preview_image_url": "https://cdn.example/2.jpg"}, {"title": "no media"}, None]
        row = adlib.normalize(x, {"name": "R", "page_id": "1", "tier": "direct"}, TODAY)
        self.assertEqual(row["media"], [{"type": "image", "url": "https://cdn.example/1.jpg", "card": 1}, {"type": "video", "url": "https://cdn.example/2.mp4", "card": 2, "thumb": "https://cdn.example/2.jpg"}])
        self.assertEqual(row["primary_text"], "Card words")
        self.assertTrue(adlib.usable(row))


if __name__ == "__main__":
    unittest.main()
