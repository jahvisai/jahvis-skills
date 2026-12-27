"""Tests for jah-ads-research. Run: python3 -m unittest discover -s tests (from the skill folder).
No network: http_get is replaced by a fake that mimics what ScrapeCreators returned on 2026-12-19."""
import contextlib
import csv
import io
import json
import os
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import adlib  # noqa: E402
import check_research as CR  # noqa: E402

TODAY = "2026-12-19"
SECRET = "sk_test_SECRET_VALUE_123"


def epoch(iso):
    return int(date.fromisoformat(iso).strftime("%s")) + 43200 if False else int(__import__("datetime").datetime.fromisoformat(iso + "T12:00:00+00:00").timestamp())


def ad(i, start, text="Fix your smile", fmt="IMAGE", copies=1, title="Smile offer"):
    return {"ad_archive_id": str(i), "collation_count": copies, "collation_id": "c" + str(i), "is_active": True,
            "page_name": "Rival Dental", "start_date": epoch(start), "url": f"https://www.facebook.com/ads/library?id={i}",
            "publisher_platform": ["FACEBOOK"],
            "snapshot": {"body": {"text": text}, "title": title, "display_format": fmt, "cta_text": "Book now",
                         "link_url": "https://rival.example.com", "link_description": None, "cards": [], "images": [], "videos": []}}


class Fake:
    """A fake ScrapeCreators with 3 pages of ads for one page id."""
    def __init__(self, credits=500, fail_on_call=None, drain=1):
        self.credits, self.calls, self.fail_on_call, self.drain, self.log = credits, 0, fail_on_call, drain, []

    def __call__(self, path, key, params=None):
        self.log.append((path, dict(params or {})))
        if path.endswith("credit-balance"):
            return {"success": True, "creditCount": self.credits}
        self.calls += 1
        if self.fail_on_call and self.calls == self.fail_on_call:
            raise adlib.Fail("could not reach ScrapeCreators: test")
        cur = (params or {}).get("cursor")
        page = {None: 1, "c2": 2, "c3": 3}[cur]
        self.credits -= self.drain
        results = [ad(f"{page}{n}", "2026-10-01", text=f"Text {page}{n}") for n in range(3)]
        return {"success": True, "credits_remaining": self.credits, "credits_charged": 1, "results": results,
                "searchResultsCount": 9, "cursor": {1: "c2", 2: "c3", 3: None}[page]}


def run(argv, fake=None, key=True):
    out = io.StringIO()
    env = {adlib.KEY_NAME: SECRET} if key else {}
    with contextlib.redirect_stdout(out), mock.patch.dict(os.environ, env, clear=False):
        if not key:
            os.environ.pop(adlib.KEY_NAME, None)
        with mock.patch.object(adlib, "http_get", fake or Fake()):
            code = adlib.main(argv)
    return code, out.getvalue()


class Dir(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "research").mkdir()
        self.set_comps([{"name": "Rival Dental", "page_id": "111", "tier": "direct"}])

    def tearDown(self):
        self.t.cleanup()

    def set_comps(self, rows):
        (self.d / "research" / "competitors.json").write_text(json.dumps(rows))

    def raw(self):
        return json.loads((self.d / "research" / "ads-raw.json").read_text())


class TestKey(Dir):
    def test_missing_key_fails_with_free_route(self):
        code, out = run(["balance", "--dir", str(self.d)], key=False)
        self.assertEqual(code, 1)
        self.assertIn("paste-sheet", out)

    def test_reads_env_file_and_never_prints_it(self):
        (self.d / ".env").write_text(f"OTHER=1\nSCRAPECREATORS_API_KEY='{SECRET}'\n")
        code, out = run(["balance", "--dir", str(self.d)], key=False)
        self.assertEqual(code, 0, out)
        self.assertNotIn(SECRET, out)

    def test_env_in_the_work_folder_above_the_ads_folder_is_found_like_the_audit_does(self):
        work = self.d / "work"
        ads = work / "marketing" / "ads"
        (ads / "1-research").mkdir(parents=True)
        (ads / "advertiser.json").write_text(json.dumps({"schema": 1, "type": "own", "name": "Night Shift Writers"}))
        (work / ".env").write_text(f"SCRAPECREATORS_API_KEY={SECRET}\n")
        for start in (ads, ads / "1-research", work):                               # wherever the skill is pointed, the one .env is found
            with self.subTest(start=start.name):
                code, out = run(["balance", "--dir", str(start)], key=False)
                self.assertEqual(code, 0, out)
                self.assertNotIn(SECRET, out)

    def test_a_missing_key_says_every_place_it_looked(self):
        code, out = run(["balance", "--dir", str(self.d)], key=False)
        self.assertEqual(code, 1)
        self.assertIn("looked in:", out)
        self.assertIn(str(self.d / ".env"), out)

    def test_key_goes_in_header_not_address(self):
        seen = {}

        class R:
            def __enter__(s): return s
            def __exit__(s, *a): return False
            def read(s): return b'{"success": true, "creditCount": 5}'

        def fake_open(req, timeout=0):
            seen["url"], seen["headers"] = req.full_url, dict(req.header_items())
            return R()
        with mock.patch("urllib.request.urlopen", fake_open):
            adlib.http_get("/v1/account/credit-balance", SECRET, {"a": "b"})
        self.assertNotIn(SECRET, seen["url"])
        self.assertEqual(seen["headers"].get("X-api-key"), SECRET)


class TestPlanPull(Dir):
    def test_plan_counts_and_checks_balance(self):
        code, out = run(["plan", "--dir", str(self.d), "--max-pages", "3"])
        self.assertEqual(code, 0)
        self.assertIn("pull --confirm 3", out)
        code, out = run(["plan", "--dir", str(self.d), "--max-pages", "3"], Fake(credits=10))
        self.assertEqual(code, 1)
        self.assertIn("NOT ENOUGH", out)

    def test_zero_competitors_and_bad_page_id_fail(self):
        self.set_comps([])
        self.assertEqual(run(["plan", "--dir", str(self.d)])[0], 1)
        self.set_comps([{"name": "X", "page_id": "Rival Dental"}])
        code, out = run(["plan", "--dir", str(self.d)])
        self.assertEqual(code, 1)
        self.assertIn("page_id", out)

    def test_pull_needs_exact_confirm(self):
        fake = Fake()
        for args in ([], ["--confirm", "2"]):
            code, out = run(["pull", "--dir", str(self.d), "--max-pages", "3"] + args, fake)
            self.assertEqual(code, 2)
            self.assertIn("CONFIRM STEP", out)
        self.assertEqual(fake.calls, 0)
        self.assertFalse((self.d / "research" / "ads-raw.json").exists())

    def test_pull_saves_dedupes_and_marks_complete(self):
        fake = Fake()
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "5", "--confirm", "5", "--today", TODAY], fake)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.raw()["ads"]), 9)
        self.assertEqual(fake.calls, 3)  # stopped when the cursor ran out, not at the cap
        self.assertTrue(self.raw()["competitors"][0]["complete"])
        self.assertNotIn(SECRET, out)

    def test_page_cap_then_resume_uses_saved_cursor(self):
        fake = Fake()
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "1", "--confirm", "1", "--today", TODAY], fake)
        self.assertEqual(code, adlib.PARTIAL)  # our own cap is a partial result, never "complete"
        self.assertIn("Raise --max-pages", out)
        self.assertEqual(len(self.raw()["ads"]), 3)
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "3", "--confirm", "2", "--today", TODAY], fake)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.raw()["ads"]), 9)
        cursors = [p.get("cursor") for path, p in fake.log if "company/ads" in path]
        self.assertEqual(cursors, [None, "c2", "c3"])

    def test_crash_keeps_saved_pages_and_resumes(self):
        fake = Fake(fail_on_call=2)
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "3", "--confirm", "3", "--today", TODAY], fake)
        self.assertEqual(code, 1)
        self.assertEqual(len(self.raw()["ads"]), 3)
        fake2 = Fake()
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "3", "--confirm", "2", "--today", TODAY], fake2)
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.raw()["ads"]), 9)

    def test_stops_at_reserve(self):
        fake = Fake(credits=30, drain=5)  # something else is spending credits too
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "3", "--confirm", "3", "--reserve", "22", "--today", TODAY], fake)
        self.assertEqual(code, adlib.PARTIAL)
        self.assertIn("reserve", out)
        self.assertIn("NOTE Rival Dental", out)
        self.assertEqual(fake.calls, 2)

    def test_not_enough_credits_pulls_nothing(self):
        fake = Fake(credits=5)
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "3", "--confirm", "3"], fake)
        self.assertEqual(code, 1)
        self.assertEqual(fake.calls, 0)

    def test_normalize_fields(self):
        row = adlib.normalize(ad(7, "2026-10-01", fmt="VIDEO", copies=6), {"name": "R", "page_id": "1", "tier": "direct"}, TODAY)
        self.assertEqual(row["format"], "video")
        self.assertEqual(row["start_date"], "2026-10-01")
        self.assertEqual(row["copies"], 6)


class TestRank(Dir):
    def write(self, ads, today=TODAY):
        rows = [adlib.normalize(a, {"name": a["page_name"], "page_id": "111", "tier": "direct"}, today) for a in ads]
        (self.d / "research" / "ads-raw.json").write_text(json.dumps({"ads": rows}))

    def ranked(self):
        return json.loads((self.d / "research" / "ranked.json").read_text())

    def test_orders_by_days_then_copies(self):
        self.write([ad(1, "2026-12-01"), ad(2, "2026-09-01", text="B"), ad(3, "2026-09-01", text="C", copies=5)])
        code, out = run(["rank", "--dir", str(self.d), "--today", TODAY])
        self.assertEqual(code, 0, out)
        self.assertEqual([r["ad_archive_id"] for r in self.ranked()["ads"]], ["3", "2", "1"])
        self.assertEqual(self.ranked()["ads"][0]["days_running"], 109)
        self.assertEqual(self.ranked()["ads"][0]["run_band"], "long (90+ days)")
        self.assertIn("does not prove", out)

    def test_same_text_counts_as_copies(self):
        self.write([ad(1, "2026-10-01", text="Same"), ad(2, "2026-10-02", text="Same"), ad(3, "2026-10-03", text="Same")])
        run(["rank", "--dir", str(self.d), "--today", TODAY])
        self.assertTrue(all(r["copies"] == 3 for r in self.ranked()["ads"]))

    def test_zero_ads_fails(self):
        (self.d / "research" / "ads-raw.json").write_text(json.dumps({"ads": []}))
        self.assertEqual(run(["rank", "--dir", str(self.d)])[0], 1)

    def test_missing_file_fails(self):
        self.assertEqual(run(["rank", "--dir", str(self.d)])[0], 1)

    def test_no_start_date_is_counted_and_all_missing_fails(self):
        a = ad(1, "2026-10-01")
        a["start_date"] = None
        self.write([a])
        code, out = run(["rank", "--dir", str(self.d), "--today", TODAY])
        self.assertEqual(code, 1)
        self.assertIn("no start date", out)

    def test_min_days_filters(self):
        self.write([ad(1, "2026-12-10"), ad(2, "2026-08-01", text="Old")])
        run(["rank", "--dir", str(self.d), "--today", TODAY, "--min-days", "60"])
        self.assertEqual([r["ad_archive_id"] for r in self.ranked()["ads"]], ["2"])

    def test_template_text_flagged(self):
        self.write([ad(1, "2026-08-01", text="{{product.name}}")])
        code, out = run(["rank", "--dir", str(self.d), "--today", TODAY])
        self.assertIn("catalog templates", out)
        self.assertTrue(self.ranked()["ads"][0]["template_text"])


class TestManual(Dir):
    def sheet(self, rows):
        run(["paste-sheet", "--dir", str(self.d)])
        with (self.d / "research" / "manual-ads.csv").open("a", newline="") as f:
            w = csv.writer(f)
            for r in rows:
                w.writerow(r)

    def row(self, **kw):
        base = dict(advertiser="Rival Dental", page_id="111", ad_library_id="999", start_date="2026-09-01", format="static",
                    primary_text="Free exam", headline="Free exam", cta="Book now", landing_url="https://r.example.com", copies="3",
                    ad_library_url="https://www.facebook.com/ads/library/?id=999", tier="direct", notes="")
        base.update(kw)
        return [base[c] for c in adlib.CSV_COLUMNS]

    def test_sheet_not_overwritten(self):
        run(["paste-sheet", "--dir", str(self.d)])
        self.assertEqual(run(["paste-sheet", "--dir", str(self.d)])[0], 1)

    def partial_pull(self):
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "1", "--confirm", "1", "--today", TODAY], Fake())
        self.assertEqual(code, adlib.PARTIAL, out)
        self.assertEqual(len(self.raw()["ads"]), 3)
        return self.raw()

    def test_a_paste_sheet_adds_to_a_partial_paid_pull_and_never_replaces_it(self):
        paid = self.partial_pull()
        state = (self.d / "research" / ".pull-state.json").read_text()
        self.sheet([self.row(), self.row(ad_library_id="11", primary_text="Same ad as the pull"),      # 11 is already in the pull
                    self.row(advertiser="Other Clinic", page_id="", ad_library_id="", primary_text="A second advertiser")])
        code, out = run(["import-manual", "--dir", str(self.d), "--today", TODAY])
        self.assertEqual(code, 0, out)
        raw = self.raw()
        ids = [x["ad_archive_id"] for x in raw["ads"]]
        self.assertEqual(ids[:3], [x["ad_archive_id"] for x in paid["ads"]])        # every pulled ad is still there, unchanged
        self.assertEqual(raw["ads"][:3], paid["ads"])
        self.assertEqual(len(ids), 5)                                               # 3 pulled + 2 new pasted, the repeat is not added twice
        self.assertEqual(len(set(ids)), 5)
        self.assertIn("Kept 3 ads from the earlier pull and added 2 pasted ads", out)
        self.assertIn("1 pasted rows were already in the pull", out)
        self.assertEqual(raw["source"], "manual+scrapecreators")
        rival = next(c for c in raw["competitors"] if c["name"] == "Rival Dental")
        self.assertIs(rival["complete"], False)                                     # pasted ads do not turn a partial pull into a full one
        self.assertTrue(rival["why_not_complete"])
        self.assertEqual(rival["ads_saved"], 4)
        self.assertEqual((self.d / "research" / ".pull-state.json").read_text(), state)   # the saved place to resume from is untouched

    def test_the_pull_resumes_after_a_paste_and_keeps_the_pasted_ads(self):
        self.partial_pull()
        self.sheet([self.row(), self.row(advertiser="Other Clinic", page_id="", ad_library_id="", primary_text="A second advertiser")])
        self.assertEqual(run(["import-manual", "--dir", str(self.d), "--today", TODAY])[0], 0)
        fake = Fake()
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "3", "--confirm", "2", "--today", TODAY], fake)
        self.assertEqual(code, 0, out)
        cursors = [p.get("cursor") for path, p in fake.log if "company/ads" in path]
        self.assertEqual(cursors, ["c2", "c3"])                                     # it went on from page 2, it did not start again
        raw = self.raw()
        self.assertEqual(len(raw["ads"]), 11)                                       # 9 pulled + 2 pasted
        self.assertEqual(sum(1 for x in raw["ads"] if x["source"] == "manual"), 2)
        self.assertIn("Other Clinic", [c["name"] for c in raw["competitors"]])

    def test_a_paid_pull_that_found_nothing_is_not_made_complete_by_a_pasted_ad(self):
        class Empty(Fake):
            def __call__(self, path, key, params=None):
                got = super().__call__(path, key, params)
                if "company/ads" in path:
                    got.update({"results": [], "searchResultsCount": 0, "cursor": None})
                return got
        self.sheet([self.row()])                                                    # page_id 111, the same competitor
        self.assertEqual(run(["import-manual", "--dir", str(self.d), "--today", TODAY])[0], 0)
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "1", "--confirm", "1", "--today", TODAY], Empty())
        self.assertEqual(code, adlib.PARTIAL, out)
        self.assertIn("found 0 ads", out)
        rival = next(c for c in self.raw()["competitors"] if c["name"] == "Rival Dental")
        self.assertIs(rival["complete"], False)
        self.assertEqual(len(self.raw()["ads"]), 1)                                 # the pasted ad is still there

    def test_a_pasted_ad_that_the_paid_pull_also_returns_does_not_hide_what_the_pull_found(self):
        self.sheet([self.row(ad_library_id="10", primary_text="Pasted copy of ad 10"), self.row(ad_library_id="11"), self.row(ad_library_id="12")])
        self.assertEqual(run(["import-manual", "--dir", str(self.d), "--today", TODAY])[0], 0)     # the 3 ads page 1 will return, pasted first
        code, out = run(["pull", "--dir", str(self.d), "--max-pages", "5", "--confirm", "5", "--today", TODAY], Fake())
        self.assertEqual(code, 0, out)                                              # a full pull is reported as full
        raw = self.raw()
        rival = next(c for c in raw["competitors"] if c["name"] == "Rival Dental")
        self.assertIs(rival["complete"], True)
        self.assertEqual(len(raw["ads"]), 9)
        self.assertEqual({x["source"] for x in raw["ads"]}, {"scrapecreators"})     # the pulled copies replaced the pasted ones
        self.assertNotIn("found 0 ads", out)

    def test_a_new_sheet_adds_to_ads_pasted_before_and_bad_rows_lose_nothing(self):
        self.partial_pull()
        self.sheet([self.row(), self.row(ad_library_id="", primary_text="Second pasted ad")])
        self.assertEqual(run(["import-manual", "--dir", str(self.d), "--today", TODAY])[0], 0)
        (self.d / "research" / "manual-ads.csv").unlink()                           # a fresh sheet for another competitor, with one bad row
        self.sheet([self.row(advertiser="Other Clinic", page_id="", ad_library_id="777", primary_text="Third pasted ad"),
                    self.row(ad_library_id="888", start_date="last week")])
        code, out = run(["import-manual", "--dir", str(self.d), "--today", TODAY])
        self.assertEqual(code, 1, out)                                              # the bad row is named
        self.assertIn("PROBLEM", out)
        self.assertIn("2 ads pasted earlier are kept", out)
        ids = {x["ad_archive_id"] for x in self.raw()["ads"] if x["source"] == "manual"}
        self.assertEqual(len(ids), 3)                                               # 2 from the first sheet + 1 good row from the second
        self.assertIn("999", ids)
        self.assertEqual(sum(1 for x in self.raw()["ads"] if x["source"] != "manual"), 3)
        code, out = run(["import-manual", "--dir", str(self.d), "--today", TODAY, "--drop-old-pasted"])
        self.assertEqual({x["ad_archive_id"] for x in self.raw()["ads"] if x["source"] == "manual"}, {"777"})   # dropping is asked for by name
        self.assertEqual(sum(1 for x in self.raw()["ads"] if x["source"] != "manual"), 3)

    def test_a_second_paste_redoes_the_pasted_rows_without_doubling_them(self):
        self.partial_pull()
        self.sheet([self.row()])
        for _ in range(2):
            self.assertEqual(run(["import-manual", "--dir", str(self.d), "--today", TODAY])[0], 0)
        self.assertEqual(len(self.raw()["ads"]), 4)

    def test_replace_starts_over_with_only_the_pasted_ads_and_forgets_the_saved_place(self):
        self.partial_pull()
        self.sheet([self.row()])
        code, out = run(["import-manual", "--dir", str(self.d), "--today", TODAY, "--replace"])
        self.assertEqual(code, 0, out)
        self.assertEqual([x["source"] for x in self.raw()["ads"]], ["manual"])
        self.assertFalse((self.d / "research" / ".pull-state.json").exists())

    def test_import_then_rank(self):
        self.sheet([self.row(), self.row(ad_library_id="", primary_text="Other text")])
        code, out = run(["import-manual", "--dir", str(self.d), "--today", TODAY])
        self.assertEqual(code, 0, out)
        self.assertEqual(len(self.raw()["ads"]), 2)
        self.assertEqual(self.raw()["ads"][0]["copies"], 3)
        self.assertEqual(run(["rank", "--dir", str(self.d), "--today", TODAY])[0], 0)

    def test_bad_rows_reported_and_exit_1(self):
        self.sheet([self.row(), self.row(start_date="Sept 1"), self.row(primary_text=""), self.row(tier="rival")])
        code, out = run(["import-manual", "--dir", str(self.d)])
        self.assertEqual(code, 1)
        self.assertEqual(out.count("PROBLEM"), 3)
        self.assertEqual(len(self.raw()["ads"]), 1)

    def test_empty_sheet_fails(self):
        self.sheet([])
        self.assertEqual(run(["import-manual", "--dir", str(self.d)])[0], 1)


GOOD = """# Competitor ad research: Bright Smile Dental

## Ranked ads

### Image ads

1. Rival Dental | static | 110 days | 5 copies | ID 3 | "Fix your smile" | https://www.facebook.com/ads/library?id=3 [VERIFIED]

### Video ads

- none found in this pull [VERIFIED]

## Breakdowns

""" + "\n".join(f"""### B{i}. Rival {i} ({'outside industry' if i == 5 else 'direct'})
- Hook: question first [VERIFIED]
- Offer: free exam [VERIFIED]
- Why it may work: names the fear [ESTIMATE]
- Link: https://www.facebook.com/ads/library?id={i}
""" for i in range(1, 6)) + """
## Buyer words

- "I was scared of the drill" (Reddit thread on dentist fear, https://www.reddit.com/r/example/comments/1) [VERIFIED]
- "I just want a price up front" (Google review of a rival, https://example.com/review/2) [VERIFIED]
- "Nobody could fit me in" (Reddit thread, https://www.reddit.com/r/example/comments/3) [VERIFIED]

## Limits of this research

- 2 video hooks were not watched. [VERIFIED]
"""


class TestCheckResearch(unittest.TestCase):
    ads = [{"ad_archive_id": "3", "start_date": "2026-09-01"}]

    def go(self, text, ads=True):
        return CR.check(text, self.ads if ads else None, date.fromisoformat(TODAY))

    def test_good_passes(self):
        self.assertEqual(self.go(GOOD)[0], [])

    def test_missing_label_fails(self):
        self.assertTrue(any("label" in e for e in self.go(GOOD.replace("- Offer: free exam [VERIFIED]", "- Offer: free exam", 1))[0]))

    def test_too_few_breakdowns_and_no_outside_fail(self):
        few = GOOD.split("### B4.")[0] + "## Buyer words" + GOOD.split("## Buyer words")[1]
        errs = self.go(few)[0]
        self.assertTrue(any("breakdowns" in e for e in errs))
        errs2 = self.go(GOOD.replace("outside industry", "direct"))[0]
        self.assertTrue(any("outside" in e for e in errs2))

    def test_wrong_days_fails(self):
        self.assertTrue(any("109 days" in e or "gives" in e for e in self.go(GOOD.replace("110 days", "60 days"))[0]))

    def test_unknown_id_fails(self):
        self.assertTrue(any("not in ads-raw" in e for e in self.go(GOOD.replace("ID 3", "ID 77"))[0]))

    def test_proof_claim_fails(self):
        bad = GOOD.replace("names the fear [ESTIMATE]", "it ran 110 days so it is profitable [VERIFIED]", 1)
        self.assertTrue(any("not proof" in e for e in self.go(bad)[0]))

    def test_buyer_quote_needs_link_and_quote(self):
        bad = GOOD.replace(" https://www.reddit.com/r/example/comments/1)", ")")
        self.assertTrue(any("no link" in e for e in self.go(bad)[0]))
        self.assertTrue(any("3 buyer quotes" in e or "buyer" in e for e in self.go(GOOD.split("- \"I just want")[0] + "\n## Limits\n")[0]))

    def test_long_dash_and_empty_fail(self):
        self.assertTrue(self.go(GOOD + "x " + chr(0x2014))[0])
        self.assertTrue(self.go("")[0])

    def test_long_quote_warns(self):
        long = " ".join(["word"] * 30)
        warns = self.go(GOOD.replace("question first", f'"{long}"', 1))[1]
        self.assertTrue(warns)


if __name__ == "__main__":
    unittest.main()
