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
            "fatigue_frequency": 3, "fatigue_ctr_drop_pct": 20, "fatigue_cost_rise_pct": 25, "watch_multiple": 2})
        self.assertEqual(set(k["rules_why"]), set(k["rules"]))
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


THREE_ADS = [  # made up: $668 / 30 results = $22.27, while the first ad alone costs $15
    {"ad": "Ad A", "spend": 300, "results": 20, "cost_per_result": 15, "impressions": 20000, "link_clicks": 300, "link_ctr_pct": 1.5},
    {"ad": "Ad B", "spend": 208, "results": 8, "cost_per_result": 26, "impressions": 15000, "link_clicks": 150, "link_ctr_pct": 1},
    {"ad": "Ad C", "spend": 160, "results": 2, "cost_per_result": 80, "impressions": 15000, "link_clicks": 50, "link_ctr_pct": 0.33},
]


class TestOwnAccountCost(ClientDir):
    def own(self, numbers):
        rows, _ = kpis.own_entries(numbers, date(2026, 12, 19))
        return {r["metric"]: r["value"] for r in rows}

    def build(self, numbers):
        (self.d / "reference").mkdir(exist_ok=True)
        (self.d / "reference" / "numbers.json").write_text(json.dumps(numbers))
        code, out = run(kpis.main, ["build", "--dir", str(self.d), "--today", TODAY])
        self.assertEqual(code, 0, out)
        return out

    def test_ads_are_added_up_then_divided(self):
        for numbers in (THREE_ADS, {"ads": THREE_ADS}, {"ads": {a["ad"]: a for a in THREE_ADS}},
                        {"campaigns": [{"name": "One", "ads": THREE_ADS[:1]}, {"name": "Two", "ads": THREE_ADS[1:]}]},
                        {"top_ad": THREE_ADS[0], "ads": THREE_ADS}):
            self.assertEqual(self.own(numbers)["cost_per_result"], 22.27)
        out = self.build({"ads": THREE_ADS})
        self.assertIn("Your own cost per result was $22.27", out)
        self.assertNotIn("$15", out)
        self.assertIn("30 results in the period, added up from 3 rows", (self.d / "kpis.md").read_text())

    def test_every_row_counts_and_ads_are_not_added_to_campaigns(self):
        self.assertEqual(self.own({"ads": THREE_ADS + [{"ad": "Ad D", "spend": 332, "results": 10}]})["cost_per_result"], 25)
        campaigns = [{"name": "One", "spend": 500, "results": 10}, {"name": "Two", "spend": 500, "results": 10}]
        self.assertEqual(self.own({"ads": THREE_ADS[:2], "campaigns": campaigns})["cost_per_result"], 50)

    def test_other_account_numbers_come_from_all_rows_not_the_first_ad(self):
        got = self.own({"ads": THREE_ADS})
        self.assertEqual((got["link_ctr"], got["cost_per_link_click"], got["cpm"]), (1.0, 1.34, 13.36))
        self.assertNotIn("frequency", got)  # it cannot be added up

    def test_an_account_total_wins_wherever_it_sits(self):
        total = {"spend": 900, "results": 30, "cost_per_result": 30, "frequency": 2.1}
        for numbers in ({"ads": THREE_ADS, "account": total}, {"account_90d": total, "ads": THREE_ADS}, {**total, "ads": THREE_ADS},
                        [*THREE_ADS, {"level": "account", **total}], {"ads": THREE_ADS, "account": {"cost_per_result": 30}}):
            self.assertEqual(self.own(numbers)["cost_per_result"], 30)
        self.assertEqual(self.own({"spend": {"total_spend": 668, "total_results": 30, "items": THREE_ADS}})["cost_per_result"], 22.27)

    def test_missing_spend_or_results_is_not_returned(self):
        no_results = [{"ad": "Ad A", "spend": 300}, {"ad": "Ad B", "spend": 200, "cost_per_result": 20}]
        one_gap = THREE_ADS[:2] + [{"ad": "Ad C", "spend": 160, "results": None}]
        spend_only = THREE_ADS[:2] + [{"ad": "Ad C", "spend": 160}]  # must not be skipped: its money counts
        no_spend = [{"ad": "Ad A", "results": 5, "cost_per_result": 9}, {"ad": "Ad B", "results": 5, "cost_per_result": 9}]
        audit = {"spend": {"total_spend": 668, "total_results": None, "items": [{**a, "results": None, "cost_per_result": None} for a in THREE_ADS]}}
        for numbers in ({"ads": no_results}, {"ads": one_gap}, {"ads": spend_only}, {"ads": no_spend}, audit):
            self.assertNotIn("cost_per_result", self.own(numbers))
            out = self.build(numbers)
            self.assertIn("Your own cost per result: not returned", out)
            self.assertNotIn("Your own cost per result was", out)
            self.assertIn("not returned", (self.d / "kpis.md").read_text())

    def test_a_top_ads_list_or_one_ad_alone_is_never_the_account(self):
        top = [{"ad": "Ad A", "spend": 100, "results": 10}, {"ad": "Ad B", "spend": 90, "results": 9}]
        for numbers in ({"top_ads": top}, {"best_ads": top}, {"spend": {"top_ads": top}}, {"top_ad": top[0]}, {"ad": top[0]},
                        {"top_ads": {"ads": top}}, {"top_ads": {"spend": 190, "results": 19}}, {"best": {"campaigns": {"items": top}}}):
            self.assertNotIn("cost_per_result", self.own(numbers))
            out = self.build(numbers)
            self.assertIn("Your own cost per result: not returned", out)
            self.assertIn("only some of the ads", out)
            self.assertNotIn("$10", out)
        self.assertEqual(self.own({"top_ads": top, "ads": THREE_ADS})["cost_per_result"], self.own({"ads": THREE_ADS})["cost_per_result"])
        self.assertEqual(self.own({"top_ads": top, "account": {"spend": 900, "results": 30}})["cost_per_result"], 30)

    def test_a_list_with_one_ad_says_it_is_one_ad(self):
        self.build({"ads": [{"ad_id": "1", "spend": 100, "results": 2}]})
        self.assertIn("from the 1 ad or campaign in the file: check that it is the whole account", (self.d / "kpis.md").read_text())

    def test_zero_results_is_not_a_cost_of_zero(self):
        out = self.build({"ads": [{"ad": "Ad A", "spend": 50, "results": 0}, {"ad": "Ad B", "spend": 40, "results": 0}]})
        self.assertIn("not returned. The account shows 0 results", out)


class TestKeptRules(ClientDir):
    def build(self, *extra):
        return run(kpis.main, ["build", "--dir", str(self.d), "--today", TODAY, *extra])

    def saved(self):
        return json.loads((self.d / "kpis.json").read_text())

    def edit(self, **rules):
        k = self.saved()
        k["rules"].update(rules)
        (self.d / "kpis.json").write_text(json.dumps(k))

    def test_first_build_uses_the_starting_rules(self):
        code, out = self.build()
        self.assertEqual((code, self.saved()["rules"]), (0, kpis.DEFAULT_RULES))
        self.assertEqual(self.saved()["rules_why"], {k: kpis.RULE_WHY[k] for k in kpis.DEFAULT_RULES})
        self.assertNotIn("Kept your rule", out)

    def test_an_edited_rule_survives_every_rebuild(self):
        self.build()
        self.edit(stop_base_multiple=4, min_days=5)
        for _ in range(2):
            code, out = self.build()
            self.assertEqual(code, 0, out)
            self.assertEqual(self.saved()["rules"], {**kpis.DEFAULT_RULES, "stop_base_multiple": 4, "min_days": 5})
            self.assertIn("Kept your rule: stop_base_multiple = 4 (the starting rule is 5).", out)
            self.assertIn("Kept your rule: min_days = 5 (the starting rule is 3).", out)
        self.assertIn("start with 4 times your target", (self.d / "kpis.md").read_text())
        self.assertIn("Your own number", self.saved()["rules_why"]["stop_base_multiple"])

    def test_reset_rules_goes_back_to_the_start(self):
        self.build()
        self.edit(stop_base_multiple=4)
        code, out = self.build("--reset-rules")
        self.assertEqual((code, self.saved()["rules"]), (0, kpis.DEFAULT_RULES))
        self.assertNotIn("Kept your rule", out)

    def test_a_changed_goal_is_not_taken_for_an_edit(self):
        self.build()
        code, out = self.build("--goal-event", "sale")
        self.assertEqual((code, self.saved()["rules"]["ignore_recent_days"]), (0, 3))
        self.assertNotIn("Kept your rule", out)

    def test_bad_edits_are_named_and_old_rules_are_replaced(self):
        self.build()
        self.edit(min_days="soon")
        code, out = self.build()
        self.assertEqual((code, self.saved()["rules"]["min_days"]), (0, 3))
        self.assertIn("Did not keep your rule min_days", out)
        self.edit(stop_spend_multiple=2, scale_every_days=4)
        code, out = self.build()
        self.assertEqual((code, self.saved()["rules"]), (0, {**kpis.DEFAULT_RULES, "scale_every_days": 4}))  # only the old rule goes
        self.assertIn("Dropped the old kind of rule (stop_spend_multiple)", out)
        self.assertIn("Kept your rule: scale_every_days = 4", out)
        self.assertNotIn("stop_spend_multiple", self.saved()["rules"])

    def test_a_broken_kpis_json_is_never_overwritten(self):
        (self.d / "kpis.json").write_text('{"rules": {')
        code, out = self.build()
        self.assertEqual((code, (self.d / "kpis.json").read_text()), (1, '{"rules": {'))
        self.assertIn("--reset-rules", out)
        self.assertEqual(self.build("--reset-rules")[0], 0)


def write_folder(root, facts, staged=False, name="advertiser.json"):
    root = Path(root)
    ads = root / "marketing" / "ads" if staged else root
    if staged:
        for st in ("1-research", "2-creative", "3-launches", "4-reports"):
            (ads / st).mkdir(parents=True, exist_ok=True)
    ads.mkdir(parents=True, exist_ok=True)
    (ads / name).write_text(json.dumps(facts))
    return ads


MEMBERSHIP = {"type": "own", "name": "Calm Coders Club", "goal": {"result": "paid community joins"},
              "offer": {"what": "A coding membership", "price": "$25 a month", "billing": "monthly"},
              "economics": {"price_per_month": 25, "months_kept": 6}, "budget": {"monthly": 900}}
STORE = {"type": "own", "name": "Rye Bakery Shop", "goal": {"result": "online sales"},
         "offer": {"what": "A sourdough starter kit", "price": "$34", "billing": "one_time"},
         "economics": {"cost_to_deliver": 14}}


class TestThreeKindsOfBusiness(unittest.TestCase):
    def test_membership_25_a_month_kept_6_months_is_150_and_needs_no_close_rate(self):
        w = kpis.work_out(MEMBERSHIP, kpis.goal_event_from(MEMBERSHIP, None))
        self.assertEqual((w["business_kind"], w["goal_event"]), ("membership", "sale"))
        self.assertEqual(w["value_per_customer"], 150)
        self.assertEqual(w["max_cost_per_result"], 150)
        self.assertIsNone(w["close_rate"])
        self.assertTrue(any("no close rate" in s for s in w["steps"]))

    def test_membership_monthly_cost_is_taken_off_each_month(self):
        c = json.loads(json.dumps(MEMBERSHIP))
        c["economics"]["cost_to_deliver"] = 5
        self.assertEqual(kpis.work_out(c, "sale")["max_cost_per_result"], 120)  # (25 - 5) x 6

    def test_membership_without_months_kept_asks_and_never_guesses(self):
        c = json.loads(json.dumps(MEMBERSHIP))
        del c["economics"]["months_kept"]
        with self.assertRaises(kpis.Fail) as e:
            kpis.work_out(c, "sale")
        self.assertIn("months_kept", str(e.exception))
        self.assertIn("never guessed", str(e.exception))
        floor = kpis.work_out(c, "sale", months_floor=True)
        self.assertTrue(floor["estimate"])
        self.assertEqual(floor["max_cost_per_result"], 25)
        self.assertTrue(any("ESTIMATE" in s for s in floor["steps"]))

    def test_membership_with_a_free_trial_asks_for_the_trial_to_paid_rate(self):
        c = json.loads(json.dumps(MEMBERSHIP))
        c["goal"]["result"] = "free trial signups"
        with self.assertRaises(kpis.Fail) as e:
            kpis.work_out(c, kpis.goal_event_from(c, None))
        self.assertIn("trial_to_paid_rate", str(e.exception))
        c["economics"]["trial_to_paid_rate"] = 0.4
        self.assertEqual(kpis.work_out(c, "lead")["max_cost_per_result"], 60)  # 150 x 0.4

    def test_one_time_34_product_with_14_cost_gives_20_and_no_close_rate(self):
        w = kpis.work_out(STORE, kpis.goal_event_from(STORE, None))
        self.assertEqual((w["business_kind"], w["max_cost_per_result"], w["close_rate"]), ("direct", 20, None))

    def test_a_lead_business_still_needs_close_rate(self):
        c = json.loads(json.dumps(CLIENT))
        del c["economics"]["close_rate"]
        c["offer"] = {"price": "$1,200", "billing": "one_time"}
        with self.assertRaises(kpis.Fail) as e:
            kpis.work_out(c, kpis.goal_event_from(c, None))
        self.assertIn("close_rate", str(e.exception))

    def test_a_lower_max_cost_per_result_wins_and_is_named(self):
        c = json.loads(json.dumps(CLIENT))
        c["economics"]["max_cost_per_result"] = 100
        w = kpis.work_out(c, "lead")
        self.assertEqual((w["max_cost_per_result"], w["target_cost_per_result"], w["max_cost_source"]), (100, 50, "advertiser"))
        self.assertTrue(any("lower than the math ($175)" in s and "$100 is used" in s for s in w["steps"]))
        c["economics"]["max_cost_per_result"] = 500
        w = kpis.work_out(c, "lead")
        self.assertEqual((w["max_cost_per_result"], w["max_cost_source"]), (175, "math"))
        self.assertTrue(any("the math is used" in s for s in w["steps"]))

    def test_own_business_staged_folder_builds_into_1_research(self):
        with tempfile.TemporaryDirectory() as t:
            ads = write_folder(t, MEMBERSHIP, staged=True)
            code, out = run(kpis.main, ["build", "--folder", t, "--today", TODAY])
            self.assertEqual(code, 0, out)
            k = json.loads((ads / "1-research" / "kpis.json").read_text())
            self.assertEqual((k["business_kind"], k["max_cost_per_result"], k["target_cost_per_result"]), ("membership", 150, 75))
            self.assertEqual(k["rules"]["watch_multiple"], 2)
            md = (ads / "1-research" / "kpis.md").read_text()
            self.assertIn("monthly membership", md)
            self.assertIn("change any number in kpis.json", md)
            self.assertNotIn("the client", md.lower())
            self.assertNotIn(chr(0x2014), md)
            self.assertFalse((ads / "kpis.json").exists())
            self.assertEqual(run(V.main, [str(ads / "1-research" / "kpis.json"), "--today", TODAY])[0], 0)

    def test_build_says_which_defaults_it_used(self):
        with tempfile.TemporaryDirectory() as t:
            write_folder(t, STORE)
            code, out = run(kpis.main, ["build", "--client", t, "--today", TODAY])
            self.assertEqual(code, 0, out)
            self.assertIn("Defaults used:", out)
            self.assertIn("change them there", out)

    def test_old_flat_client_json_folder_still_works(self):
        with tempfile.TemporaryDirectory() as t:
            write_folder(t, CLIENT, name="client.json")
            code, out = run(kpis.main, ["build", "--dir", t, "--today", TODAY])
            self.assertEqual(code, 0, out)
            k = json.loads((Path(t) / "kpis.json").read_text())
            self.assertEqual((k["business_kind"], k["max_cost_per_result"]), ("lead", 175.0))

    def test_missing_facts_message_names_both_files(self):
        with tempfile.TemporaryDirectory() as t:
            code, out = run(kpis.main, ["math", "--folder", t])
            self.assertEqual(code, 1)
            self.assertIn("advertiser.json (or an old client.json)", out)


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

    def test_new_shapes(self):
        k = self.good()
        k.update(business_kind="membership", close_rate=None, months_kept=6, price_per_month=25, value_per_customer=150)
        k["rules"]["watch_multiple"] = 2
        self.assertEqual(self.check(k)[0], [])
        k["business_kind"] = "shop"
        self.assertTrue(any("business_kind" in e for e in self.check(k)[0]))
        k = self.good()
        k.update(business_kind="lead", close_rate=None)
        self.assertTrue(any("close_rate" in e for e in self.check(k)[0]))
        k = self.good()
        k["rules"]["watch_multiple"] = 0
        self.assertTrue(any("watch_multiple" in e for e in self.check(k)[0]))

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
