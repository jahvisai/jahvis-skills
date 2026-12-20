"""Tests for jah-ads-kpis. Run: python3 -m unittest discover -s tests (from the skill folder)."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
import kpis  # noqa: E402
import validate_kpis as V  # noqa: E402

TODAY = "2026-12-19"
URL = "https://www.wordstream.com/blog/facebook-ads-benchmarks-2026"

CLIENT = {
    "client_key": "bright-smile-dental", "name": "Bright Smile Dental",
    "goal": {"result": "New patient leads", "monthly_target": 30},
    "budget": {"monthly": 3000},
    "economics": {"revenue_per_customer": 1200, "cost_to_deliver": 500, "close_rate": 0.25},
}


def run(fn, argv):
    out = io.StringIO()
    with contextlib.redirect_stdout(out):
        code = fn(argv)
    return code, out.getvalue()


def bench_args(d, **over):
    base = {"--metric": "cost_per_lead", "--value": "61.56", "--unit": "usd", "--source": URL, "--year": "2026",
            "--measured": "Median cost per lead, leads campaigns, dentists, US", "--sample": "452 US campaigns",
            "--published": "2026-09-14", "--today": TODAY, "--dir": str(d)}
    base.update(over)
    args = ["add-benchmark"]
    for k, v in base.items():
        if v is not None:
            args += [k, v]
    return args


class ClientDir(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = Path(self.tmp.name)
        (self.d / "client.json").write_text(json.dumps(CLIENT))

    def tearDown(self):
        self.tmp.cleanup()


class TestMath(ClientDir):
    def test_lead_math(self):
        w = kpis.work_out(CLIENT, "lead")
        self.assertEqual(w["profit_per_customer"], 700)
        self.assertEqual(w["max_cost_per_result"], 175.0)
        self.assertEqual(w["target_cost_per_result"], 87.5)

    def test_sale_ignores_close_rate(self):
        w = kpis.work_out(CLIENT, "sale")
        self.assertEqual(w["max_cost_per_result"], 700.0)

    def test_close_rate_as_percent(self):
        c = json.loads(json.dumps(CLIENT))
        c["economics"]["close_rate"] = "25%"
        self.assertEqual(kpis.work_out(c, "lead")["max_cost_per_result"], 175.0)
        c["economics"]["close_rate"] = 25
        self.assertEqual(kpis.work_out(c, "lead")["max_cost_per_result"], 175.0)

    def test_money_strings(self):
        c = json.loads(json.dumps(CLIENT))
        c["economics"]["revenue_per_customer"] = "$1,200"
        self.assertEqual(kpis.work_out(c, "lead")["profit_per_customer"], 700)

    def test_fails_when_losing_money(self):
        c = json.loads(json.dumps(CLIENT))
        c["economics"]["cost_to_deliver"] = 1300
        with self.assertRaises(kpis.Fail):
            kpis.work_out(c, "lead")

    def test_fails_when_missing(self):
        c = json.loads(json.dumps(CLIENT))
        del c["economics"]["close_rate"]
        with self.assertRaises(kpis.Fail):
            kpis.work_out(c, "lead")

    def test_goal_event_detection(self):
        self.assertEqual(kpis.goal_event_from({"goal": {"result": "New patient leads"}}, None), "lead")
        self.assertEqual(kpis.goal_event_from({"goal": {"result": "Booked phone calls"}}, None), "call")
        self.assertEqual(kpis.goal_event_from({"goal": {"result": "Online sales"}}, None), "sale")
        with self.assertRaises(kpis.Fail):
            kpis.goal_event_from({"goal": {"result": "Growth"}}, None)


class TestNewNumbers(ClientDir):
    def test_break_even_roas(self):
        self.assertEqual(kpis.work_out(CLIENT, "lead")["break_even_roas"], 1.71)  # 1200 / 700
        c = json.loads(json.dumps(CLIENT))
        c["economics"].update(revenue_per_customer=100, cost_to_deliver=60)  # 40 percent margin
        self.assertEqual(kpis.work_out(c, "sale")["break_even_roas"], 2.5)

    def test_qualified_rate_sets_a_limit_only_when_given(self):
        self.assertIsNone(kpis.work_out(CLIENT, "lead")["max_cost_per_qualified_lead"])
        for q in ("60%", 60, 0.6):
            w = kpis.work_out(CLIENT, "lead", qualified_rate=q)
            self.assertEqual((w["max_cost_per_qualified_lead"], w["target_cost_per_qualified_lead"]), (291.67, 145.83))
        self.assertIsNone(kpis.work_out(CLIENT, "sale", qualified_rate=0.6)["max_cost_per_qualified_lead"])

    def test_qualified_rate_below_close_rate_is_refused(self):
        with self.assertRaises(kpis.Fail):
            kpis.work_out(CLIENT, "lead", qualified_rate=0.1)

    def test_why_the_stop_line_starts_at_five_times_the_target(self):
        self.assertAlmostEqual(kpis.chance_of_zero(437.5, 87.5), 0.67, places=2)  # truly at target
        self.assertAlmostEqual(kpis.chance_of_zero(437.5, 175), 8.21, places=2)   # truly at the maximum

    def test_build_writes_the_decided_rules_and_new_keys(self):
        code, out = run(kpis.main, ["build", "--dir", str(self.d), "--today", TODAY, "--qualified-rate", "0.6"])
        self.assertEqual(code, 0, out)
        k = json.loads((self.d / "kpis.json").read_text())
        self.assertEqual(k["rules"], {
            "stop_base_multiple": 5, "stop_per_result_multiple": 1.5, "min_days": 3, "ignore_recent_days": 2, "keep_min_results": 20,
            "keep_multiple": 1.2, "scale_min_results": 30, "scale_window_days": 28, "scale_step_pct": 20, "scale_every_days": 7,
            "fatigue_frequency": 3, "fatigue_ctr_drop_pct": 20, "fatigue_cost_rise_pct": 25})
        self.assertEqual((k["break_even_roas"], k["max_cost_per_qualified_lead"]), (1.71, 291.67))
        md = (self.d / "kpis.md").read_text()
        self.assertIn("our starting rules", md)
        self.assertIn("2 leads gives $437.50 + $262.50 = $700", md)
        self.assertIn("30 leads or more in the last 28 days", md)

    def test_a_sales_goal_leaves_out_3_days(self):
        code, out = run(kpis.main, ["build", "--dir", str(self.d), "--today", TODAY, "--goal-event", "sale"])
        self.assertEqual(code, 0, out)
        self.assertEqual(json.loads((self.d / "kpis.json").read_text())["rules"]["ignore_recent_days"], 3)


class TestBenchmarks(ClientDir):
    def test_saves_good_benchmark(self):
        code, out = run(kpis.main, bench_args(self.d))
        self.assertEqual(code, 0, out)
        saved = json.loads((self.d / "research" / "benchmarks.json").read_text())
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0]["kind"], "benchmark")

    def test_refuses_no_source(self):
        code, out = run(kpis.main, bench_args(self.d, **{"--source": ""}))
        self.assertEqual(code, 1)
        self.assertIn("no source", out)
        self.assertFalse((self.d / "research" / "benchmarks.json").exists())

    def test_refuses_no_year(self):
        code, out = run(kpis.main, bench_args(self.d, **{"--year": None}))
        self.assertEqual(code, 1)
        self.assertIn("year", out)

    def test_refuses_non_url_source(self):
        code, _ = run(kpis.main, bench_args(self.d, **{"--source": "a blog I read"}))
        self.assertEqual(code, 1)

    def test_refuses_no_sample_or_measure(self):
        self.assertEqual(run(kpis.main, bench_args(self.d, **{"--sample": ""}))[0], 1)
        self.assertEqual(run(kpis.main, bench_args(self.d, **{"--measured": ""}))[0], 1)

    def test_warns_when_old(self):
        code, out = run(kpis.main, bench_args(self.d, **{"--year": "2024", "--published": "2024-03-01"}))
        self.assertEqual(code, 0)
        self.assertIn("months old", out)

    def test_year_only_counts_from_july(self):
        b = {"metric": "cpc", "value": 1.8, "unit": "usd", "source": URL, "kind": "benchmark",
             "measured": "median CPC", "sample": "452 campaigns"}
        # July 2025 to 19 Dec 2026 is 17 months: no warning. July 2024 is 29 months: warning.
        self.assertEqual(V.check_benchmark(dict(b, year=2025), date(2026, 12, 19)), ([], []))
        errs, warns = V.check_benchmark(dict(b, year=2024), date(2026, 12, 19))
        self.assertEqual(errs, [])
        self.assertTrue(any("months old" in w for w in warns))

    def test_not_stated_sample_warns(self):
        code, out = run(kpis.main, bench_args(self.d, **{"--sample": "not stated"}))
        self.assertEqual(code, 0)
        self.assertIn("sample", out)

    def test_same_benchmark_replaces(self):
        run(kpis.main, bench_args(self.d))
        run(kpis.main, bench_args(self.d, **{"--value": "60"}))
        saved = json.loads((self.d / "research" / "benchmarks.json").read_text())
        self.assertEqual([b["value"] for b in saved], [60.0])


class TestBuild(ClientDir):
    def test_build_end_to_end(self):
        run(kpis.main, bench_args(self.d, **{"--segment": "Dentists & Dental Services"}))
        (self.d / "reference").mkdir()
        (self.d / "reference" / "numbers.json").write_text(json.dumps(
            {"period_end": "2026-12-15", "account_90d": {"results": 41, "cost_per_result": 58.54, "frequency": 2.1}}))
        code, out = run(kpis.main, ["build", "--dir", str(self.d), "--today", TODAY])
        self.assertEqual(code, 0, out)
        k = json.loads((self.d / "kpis.json").read_text())
        self.assertEqual(k["goal_event"], "lead")
        self.assertEqual(k["max_cost_per_result"], 175.0)
        kinds = sorted({b["kind"] for b in k["benchmarks"]})
        self.assertEqual(kinds, ["benchmark", "own"])
        md = (self.d / "kpis.md").read_text()
        self.assertIn("BENCHMARK", md)
        self.assertIn("our starting rules", md)
        self.assertNotIn(chr(0x2014), md)
        code, out = run(V.main, [str(self.d / "kpis.json"), "--today", TODAY])
        self.assertEqual(code, 0, out)

    def test_build_without_numbers_or_benchmarks_warns(self):
        code, out = run(kpis.main, ["build", "--dir", str(self.d), "--today", TODAY])
        self.assertEqual(code, 0, out)
        self.assertIn("benchmarks is empty", out)
        self.assertIn("no outside check", (self.d / "kpis.md").read_text())

    def test_build_fails_without_client_json(self):
        (self.d / "client.json").unlink()
        code, out = run(kpis.main, ["build", "--dir", str(self.d), "--today", TODAY])
        self.assertEqual(code, 1)
        self.assertIn("client.json", out)

    def test_low_max_warns(self):
        c = json.loads(json.dumps(CLIENT))
        c["economics"] = {"revenue_per_customer": 300, "cost_to_deliver": 250, "close_rate": 0.2}  # max per lead $10
        (self.d / "client.json").write_text(json.dumps(c))
        run(kpis.main, bench_args(self.d))
        code, out = run(kpis.main, ["build", "--dir", str(self.d), "--today", TODAY])
        self.assertEqual(code, 0)
        self.assertIn("under half", out)


class TestValidator(unittest.TestCase):
    def good(self):
        return {"goal_event": "lead", "target_cost_per_result": 50, "max_cost_per_result": 100,
                "benchmarks": [{"metric": "cpc", "value": 1.8, "unit": "usd", "source": URL, "year": 2026,
                                "kind": "benchmark", "measured": "median CPC", "sample": "452 campaigns"}],
                "rules": dict(kpis.DEFAULT_RULES)}

    def check(self, k):
        return V.validate(k, date(2026, 12, 19))

    def test_good(self):
        self.assertEqual(self.check(self.good()), ([], []))

    def test_a_file_with_the_old_rules_is_refused(self):
        k = self.good()
        k["rules"] = {"min_results": 10, "stop_spend_multiple": 2, "scale_step_pct": 20, "scale_every_days": 7, "fatigue_frequency": 3}
        self.assertTrue(any("Run jah-ads-kpis again" in e for e in self.check(k)[0]))
        for old in V.OLD_RULE_KEYS:  # one old key beside the new ones is refused too
            k = self.good()
            k["rules"][old] = 10
            self.assertTrue(any(old in e and "Run jah-ads-kpis again" in e for e in self.check(k)[0]), old)

    def test_fast_raises_warn(self):
        k = self.good()
        k["rules"]["scale_every_days"] = 4
        errs, warns = self.check(k)
        self.assertEqual(errs, [])
        self.assertTrue(any("under 7" in w for w in warns))

    def test_new_optional_keys_are_checked_when_present(self):
        k = self.good()
        k["rules"]["scale_min_results"] = 5
        self.assertTrue(any("more proof" in e for e in self.check(k)[0]))
        k = self.good()
        k["break_even_roas"] = -1
        self.assertTrue(any("break_even_roas" in e for e in self.check(k)[0]))
        k["break_even_roas"] = None
        self.assertEqual(self.check(k)[0], [])

    def test_empty_fails(self):
        self.assertTrue(self.check({})[0])

    def test_target_above_max_fails(self):
        k = self.good()
        k["target_cost_per_result"] = 200
        self.assertTrue(any("higher than max" in e for e in self.check(k)[0]))

    def test_missing_rules_key_fails(self):
        k = self.good()
        del k["rules"]["stop_base_multiple"]
        self.assertTrue(any("stop_base_multiple" in e for e in self.check(k)[0]))

    def test_benchmark_without_year_fails(self):
        k = self.good()
        del k["benchmarks"][0]["year"]
        self.assertTrue(any("year" in e for e in self.check(k)[0]))

    def test_empty_benchmarks_warns_not_fails(self):
        k = self.good()
        k["benchmarks"] = []
        errs, warns = self.check(k)
        self.assertEqual(errs, [])
        self.assertTrue(warns)

    def test_strict_fails_on_warning(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "kpis.json"
            k = self.good()
            k["benchmarks"] = []
            p.write_text(json.dumps(k))
            self.assertEqual(run(V.main, [str(p), "--today", TODAY])[0], 0)
            self.assertEqual(run(V.main, [str(p), "--today", TODAY, "--strict"])[0], 1)

    def test_bad_json_and_missing_file(self):
        with tempfile.TemporaryDirectory() as t:
            p = Path(t) / "kpis.json"
            p.write_text("{nope")
            self.assertEqual(run(V.main, [str(p)])[0], 1)
            self.assertEqual(run(V.main, [str(Path(t) / "none.json")])[0], 1)


if __name__ == "__main__":
    unittest.main()
