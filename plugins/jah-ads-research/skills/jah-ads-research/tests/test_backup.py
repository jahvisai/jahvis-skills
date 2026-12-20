"""When the Apify backup runs, when it must not, and what it may cost. No network: adlib.call is a fake of both services."""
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

SC_KEY, AP_KEY = "sc_SECRET_1", "apify_SECRET_2"


def page(ids, cursor=None, **kw):
    return 200, {"success": True, "results": [ad(i, "2026-10-01", text=f"Text {i}") for i in ids], "cursor": cursor, "searchResultsCount": 9, **kw}


class Web:
    """pages: what ScrapeCreators answers, in order. An int is a status code. apify: the ads a backup run returns."""

    def __init__(self, pages, credits=500, apify=(), left=5.0, run="SUCCEEDED", start=201, balance=200):
        self.pages, self.credits, self.apify, self.left, self.run, self.start, self.bal = list(pages), credits, list(apify), left, run, start, balance
        self.sc, self.runs, self.urls, self.bodies = 0, 0, [], []

    def __call__(self, url, headers, body=None, timeout=0):
        self.urls.append(url)
        path = urllib.parse.urlparse(url).path
        if "scrapecreators" in url:
            assert headers == {"x-api-key": SC_KEY}
            if path.endswith("credit-balance"):
                return self.bal, {"creditCount": self.credits}
            self.sc += 1
            got = self.pages.pop(0) if len(self.pages) > 1 else self.pages[0]
            if isinstance(got, int):
                return got, {}
            self.credits -= 1
            return got[0], {"credits_remaining": self.credits, **got[1]}
        assert headers == {"Authorization": "Bearer " + AP_KEY}
        if path.endswith("/limits"):
            return (200, {"data": {"limits": {"maxMonthlyUsageUsd": 5}, "current": {"monthlyUsageUsd": 5 - self.left}}}) if self.left is not None else (401, {})
        if path.endswith("/runs"):
            self.runs += 1
            self.bodies.append(body)
            return self.start, {"data": {"id": "r1", "status": "RUNNING", "defaultDatasetId": "d1"}}
        if "/actor-runs/" in path:
            return 200, {"data": {"id": "r1", "status": self.run, "defaultDatasetId": "d1"}}
        return 200, self.apify


class Backup(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.d = Path(t.name)
        self.comps(1)

    def comps(self, n):
        adlib.write_json(self.d / "research" / "competitors.json", [{"name": f"Rival {i}", "page_id": str(110 + i), "tier": "direct"} for i in range(1, n + 1)])

    def go(self, web, *extra, token=True, cmd="pull", pages=5, confirm=None):
        (self.d / ".env").write_text(f"SCRAPECREATORS_API_KEY={SC_KEY}\n" + (f"APIFY_API_TOKEN={AP_KEY}\n" if token else ""))
        n = len(json.loads((self.d / "research" / "competitors.json").read_text()))
        args = [cmd, "--dir", str(self.d), "--max-pages", str(pages), "--today", TODAY]
        args += ["--confirm", str(confirm or n * pages)] if cmd == "pull" else []
        out = io.StringIO()
        with mock.patch.dict(os.environ), mock.patch.object(adlib, "call", web), mock.patch("time.sleep"), contextlib.redirect_stdout(out):
            os.environ.pop(adlib.KEY_NAME, None)
            os.environ.pop(adlib.BACKUP_KEY, None)
            code = adlib.main(args + list(extra))
        for secret in (SC_KEY, AP_KEY):
            self.assertNotIn(secret, out.getvalue())
            self.assertFalse([u for u in web.urls if secret in u])
        return code, out.getvalue()

    def raw(self):
        return json.loads((self.d / "research" / "ads-raw.json").read_text())

    def ids(self):
        return sorted(int(x["ad_archive_id"]) for x in self.raw()["ads"])

    # ----- no backup when ScrapeCreators is fine -----
    def test_one_or_two_empty_pages_are_normal_and_the_pull_goes_on(self):
        web = Web([page([1], "a"), page([], "b"), page([], "c"), page([2, 3])], apify=[ad(9, "2026-10-01")])
        code, out = self.go(web)
        self.assertEqual((code, self.ids(), web.runs), (0, [1, 2, 3], 0), out)
        self.assertIn("Complete", out)

    def test_our_own_page_cap_is_partial_and_never_starts_the_backup(self):
        web = Web([page([1], "a"), page([2], "b")])
        code, out = self.go(web, pages=2)
        self.assertEqual((code, web.runs), (adlib.PARTIAL, 0))
        self.assertIn("PARTIAL RESULT", out)
        self.assertFalse(self.raw()["competitors"][0]["complete"])

    def test_a_bad_page_id_stops_with_no_backup(self):
        web = Web([400])
        code, out = self.go(web)
        self.assertEqual((code, web.sc, web.runs), (1, 1, 0))
        self.assertIn("Check the page ID", out)

    # ----- the rules that start it -----
    def check_backup(self, web, want, reason, sc_calls=None):
        code, out = self.go(web)
        self.assertEqual((code, web.runs, self.ids()), (0, 1, want), out)
        self.assertIn(reason, out)
        if sc_calls is not None:
            self.assertEqual(web.sc, sc_calls)

    def test_credits_at_the_reserve_before_the_pull(self):
        self.check_backup(Web([page([1])], credits=20, apify=[ad(7, "2026-10-01")]), [7], "at the reserve", 0)

    def test_credits_reach_the_reserve_during_the_pull(self):
        self.check_backup(Web([page([1], "a"), page([2], "b"), page([3])], credits=22, apify=[ad(2, "2026-10-01"), ad(3, "2026-10-01")]), [1, 2, 3], "reached the reserve", 2)

    def test_401_402_403_go_straight_to_the_backup(self):
        for status in (401, 402, 403):
            with self.subTest(status=status):
                self.setUp()
                self.check_backup(Web([status], apify=[ad(7, "2026-10-01")]), [7], str(status), 1)

    def test_429_and_5xx_are_tried_3_times_first(self):
        for status in (429, 500, 503):
            with self.subTest(status=status):
                self.setUp()
                self.check_backup(Web([status], apify=[ad(7, "2026-10-01")]), [7], str(status), 3)

    def test_one_500_then_an_answer_needs_no_backup(self):
        web = Web([500, page([1])])
        self.assertEqual((self.go(web)[0], web.runs, self.ids()), (0, 0, [1]))

    def test_3_empty_pages_in_a_row(self):
        self.check_backup(Web([page([1], "a"), page([], "b"), page([], "c"), page([], "d")], apify=[ad(1, "2026-10-01"), ad(2, "2026-10-01")]), [1, 2], "3 empty pages in a row", 4)

    def test_0_ads_is_checked_once(self):
        self.check_backup(Web([page([])], apify=[ad(7, "2026-10-01")]), [7], "found 0 ads", 1)

    def test_0_ads_from_both_is_a_failure_not_a_pass(self):
        code, out = self.go(Web([page([])]))
        self.assertEqual(code, 1)
        self.assertIn("0 ads from both sources", out)

    def test_over_20_percent_with_no_date_or_no_content(self):
        bad = {**ad(1, "2026-10-01"), "start_date": None}
        empty = ad(2, "2026-10-01", text="")
        got = (200, {"success": True, "results": [bad, empty, ad(3, "2026-10-01"), ad(4, "2026-10-01"), ad(5, "2026-10-01")], "cursor": None})
        self.check_backup(Web([got], apify=[ad(1, "2026-09-01"), ad(2, "2026-09-01", text="Now with words")]), [1, 2, 3, 4, 5], "2 of 5")
        rows = {x["ad_archive_id"]: x for x in self.raw()["ads"]}
        self.assertEqual((rows["1"]["start_date"], rows["2"]["primary_text"]), ("2026-09-01", "Now with words"))  # the better row won
        self.assertEqual((rows["3"]["source"], rows["1"]["source"]), ("scrapecreators", "apify"))

    def test_exactly_20_percent_is_still_fine(self):
        bad = {**ad(1, "2026-10-01"), "start_date": None}
        web = Web([(200, {"success": True, "results": [bad] + [ad(i, "2026-10-01") for i in range(2, 6)], "cursor": None})])
        self.assertEqual((self.go(web)[0], web.runs), (0, 0))

    def test_when_the_key_dies_the_next_competitors_do_not_ask_it_again(self):
        self.comps(3)
        web = Web([402], apify=[ad(7, "2026-10-01")])
        self.go(web)
        self.assertEqual((web.sc, web.runs), (1, 3))

    # ----- what it may cost -----
    def test_the_run_is_capped_at_25_cents_and_uses_count(self):
        web = Web([402], apify=[ad(7, "2026-10-01")])
        self.go(web)
        start = next(u for u in web.urls if u.split("?")[0].endswith("/runs"))
        self.assertIn("curious_coder~facebook-ads-library-scraper", start)
        self.assertIn("maxTotalChargeUsd=0.25", start)
        self.assertEqual(web.bodies[0]["count"], 150)
        self.assertIn("view_all_page_id=111", web.bodies[0]["urls"][0]["url"])

    def test_the_cap_drops_to_what_is_left_and_no_money_means_no_run(self):
        web = Web([402], apify=[ad(7, "2026-10-01")], left=0.10)
        self.go(web)
        self.assertTrue(any("maxTotalChargeUsd=0.10" in u for u in web.urls))
        self.setUp()
        web = Web([402], left=0.01)
        code, out = self.go(web)
        self.assertEqual((code, web.runs), (1, 0))
        self.assertIn("too little for a run", out)

    def test_plan_says_the_most_the_backup_can_cost(self):
        self.comps(2)
        code, out = self.go(Web([page([1])]), cmd="plan")
        self.assertEqual(code, 0)
        self.assertIn("up to $0.50 more", out)

    # ----- when the backup cannot help -----
    def test_no_token_gives_a_partial_result_and_a_clear_message(self):
        web = Web([page([1], "a"), 503])
        code, out = self.go(web, token=False)
        self.assertEqual((code, self.ids(), web.runs), (adlib.PARTIAL, [1], 0))
        self.assertIn("No APIFY_API_TOKEN in .env, so there was no backup", out)
        self.assertNotIn("Traceback", out)

    def test_no_backup_flag_is_obeyed(self):
        web = Web([page([1], "a"), 503])
        self.assertEqual((self.go(web, "--no-backup")[0], web.runs), (adlib.PARTIAL, 0))

    def test_apify_refuses_the_token_fails_to_start_or_ends_badly(self):
        for kw, words in (({"left": None}, "refused the token"), ({"start": 500}, "did not start"), ({"run": "FAILED"}, "ended as FAILED")):
            with self.subTest(words=words):
                self.setUp()
                code, out = self.go(Web([page([1], "a"), 503], apify=[ad(2, "2026-10-01")], **kw))
                self.assertEqual(code, adlib.PARTIAL)
                self.assertIn(words, out)
                self.assertIn(1, self.ids())

    def test_a_backup_that_hits_its_own_limit_is_partial(self):
        web = Web([402], apify=[ad(i, "2026-10-01") for i in range(30)])
        self.assertEqual(self.go(web, pages=1)[0], adlib.PARTIAL)


class Cards(unittest.TestCase):
    def test_media_inside_carousel_cards_is_saved(self):
        x = ad(1, "2026-10-01", text="", fmt="CAROUSEL")
        x["snapshot"]["cards"] = [{"body": "Card words", "title": "T", "original_image_url": "https://cdn.example/1.jpg"},
                                  {"video_hd_url": "https://cdn.example/2.mp4", "video_preview_image_url": "https://cdn.example/2.jpg"}, {"title": "no media"}, None]
        row = adlib.normalize(x, {"name": "R", "page_id": "1", "tier": "direct"}, TODAY)
        self.assertEqual(row["media"], [{"type": "image", "url": "https://cdn.example/1.jpg", "card": 1}, {"type": "video", "url": "https://cdn.example/2.mp4", "card": 2}])
        self.assertEqual(row["primary_text"], "Card words")
        self.assertTrue(adlib.usable(row))


if __name__ == "__main__":
    unittest.main()
