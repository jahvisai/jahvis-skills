"""Own business and old client folders, the default reader, "not returned", your own count beside Meta's, and spend
by country and placement. Meta is never called: every response is made up."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_report import NOW, TOKEN, FakeMeta, client_folder, row  # noqa: E402
import choices  # noqa: E402
import metaapi as m  # noqa: E402
import report  # noqa: E402

KPIS = {"goal_event": "lead", "target_cost_per_result": 25, "max_cost_per_result": 40, "rules": dict(report.ad_rules.DEFAULTS)}


def with_splits(fake, country=None, placement=None):
    def opener(req, timeout=0):
        if "breakdowns=country" in req.full_url and country is not None:
            return io.StringIO(json.dumps({"data": country}))
        if "breakdowns=publisher_platform" in req.full_url and placement is not None:
            return io.StringIO(json.dumps({"data": placement}))
        return fake(req, timeout)
    return opener


def staged(root, facts, kpis=KPIS):
    ads = Path(root) / "marketing" / "ads"
    for st in ("1-research", "2-creative", "3-launches", "4-reports"):
        (ads / st).mkdir(parents=True)
    (ads / "advertiser.json").write_text(json.dumps(facts))
    (ads / "1-research" / "kpis.json").write_text(json.dumps(kpis))
    return ads


def go(folder, opener, **kw):
    api = m.MetaReadOnly(TOKEN, opener=opener, sleep=lambda s: None)
    with redirect_stderr(io.StringIO()) as err:
        code, out = report.run(Path(folder), api, "act_1", now=NOW, **kw)
    return code, out, err.getvalue()


class TestFolders(unittest.TestCase):
    def test_own_business_staged_folder_reads_1_research_and_writes_4_reports(self):
        with tempfile.TemporaryDirectory() as t:
            ads = staged(t, {"type": "own", "name": "Rye Bakery Shop"})
            code, folder, err = go(ads, FakeMeta([row("a1", 300, 20000, leads=12)], []))
            self.assertEqual(code, 0, err)
            self.assertEqual(folder.resolve(), (ads / "4-reports" / "2026-12-07").resolve())
            self.assertIn("(Rye Bakery Shop)", (folder / "report.md").read_text())

    def test_main_finds_the_ads_folder_from_the_work_folder(self):
        with tempfile.TemporaryDirectory() as t:
            ads = staged(t, {"type": "own", "name": "Rye Bakery Shop"})
            self.assertEqual(report.folders.ads(t), ads.resolve())
            self.assertEqual(report.folders.place(t, "kpis.json"), ads.resolve() / "1-research" / "kpis.json")

    def test_old_flat_client_json_folder_still_works(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            code, folder, err = go(d, FakeMeta([row("a1", 300, 20000, leads=12)], []))
            self.assertEqual((code, folder.parent.resolve()), (0, (Path(d) / "reports").resolve()), err)


class TestReader(unittest.TestCase):
    def save(self, folder, *extra):
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            code = choices.main(["--folder", str(folder), "--to", "file", *extra])
        return code, json.loads(choices.folders.place(folder, "delivery.json").read_text())

    def test_own_business_reader_defaults_to_me(self):
        with tempfile.TemporaryDirectory() as t:
            ads = staged(t, {"type": "own", "name": "x"})
            self.assertEqual(self.save(ads)[1]["reader"], "me")
            self.assertEqual(self.save(ads, "--reader", "client")[1]["reader"], "client")  # still a valid choice

    def test_client_folder_reader_defaults_to_client(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            self.assertEqual(self.save(Path(d))[1]["reader"], "client")


class TestNotReturnedAndCounts(unittest.TestCase):
    def test_a_missing_metric_prints_not_returned(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            bare = row("a1", 300, 20000)
            del bare["actions"]  # Meta sent no actions list at all, so the count is not returned (not 0)
            code, folder, err = go(d, FakeMeta([bare], []))
            self.assertEqual(code, 0, err)
            rep = (folder / "report.md").read_text()
            self.assertIn("Results: not returned", rep)
            self.assertIn("Meta counted not returned", rep)

    def test_my_count_sits_beside_meta_with_the_gap(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            code, folder, err = go(d, FakeMeta([row("a1", 300, 20000, leads=12)], []), my_count=9)
            n = json.loads((folder / "numbers.json").read_text())
            self.assertEqual((n["client_records"]["count"], n["gap"]), (9, 3))
            self.assertIn("Meta counted 12. Your own count is 9. Gap: 3.", (folder / "report.md").read_text())

    def test_my_weekly_counts_in_kpis_json(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d, kpis={**KPIS, "my_weekly_counts": {"2026-12-07": 12}})
            code, folder, err = go(d, FakeMeta([row("a1", 300, 20000, leads=12)], []))
            self.assertIn("Your own count is 12. They match.", (folder / "report.md").read_text())

    def test_a_records_file_wins_over_my_count(self):
        self.assertEqual(report.own_count({"count": 3}, 9)["count"], 3)
        self.assertEqual(report.own_count({"count": None}, None, "x")["count"], None)


class TestSpendSplit(unittest.TestCase):
    def test_spend_outside_named_countries_is_flagged(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d, kpis={**KPIS, "countries": ["US"]})
            fake = with_splits(FakeMeta([row("a1", 300, 20000, leads=12)], []),
                               country=[{"country": "US", "spend": "250"}, {"country": "BR", "spend": "50"}],
                               placement=[{"publisher_platform": "facebook", "platform_position": "feed", "spend": "300"}])
            code, folder, err = go(d, fake)
            n = json.loads((folder / "numbers.json").read_text())
            self.assertEqual(n["spend_split"]["outside_spend"], 50)
            self.assertEqual(n["spend_split"]["by_placement"][0]["placement"], "facebook feed")
            self.assertIn("$50.00 went to countries you did not name (BR)", (folder / "report.md").read_text())

    def test_no_breakdown_in_the_data_is_not_returned(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d, kpis={**KPIS, "countries": ["US"]})
            code, folder, err = go(d, FakeMeta([row("a1", 300, 20000, leads=12)], []))
            n = json.loads((folder / "numbers.json").read_text())
            self.assertIsNone(n["spend_split"]["by_country"])
            self.assertNotIn("countries you did not name", (folder / "report.md").read_text())


if __name__ == "__main__":
    unittest.main()
