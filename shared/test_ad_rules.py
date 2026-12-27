"""Tests for the shared rule that judges one ad. The target is $20 a result in every example."""
import sys
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # in shared/ the rule file sits next to this test
import ad_rules as R  # noqa: E402

T = 20
RULES = R.load_rules({"goal_event": "lead"})[0]


def call(spend, results, **kw):
    return R.judge(spend, results, T, RULES, **kw)[0]


class JudgeTests(unittest.TestCase):
    def test_stop_line_with_no_results(self):
        self.assertEqual(call(100, 0), "stop")
        self.assertEqual(call(99, 0), "wait")

    def test_no_result_at_twice_the_target_is_a_wait_that_says_watch_it(self):
        call_, why = R.judge(45, 0, T, RULES)
        self.assertEqual(call_, "wait")
        self.assertIn("Watch it: over 2 x target with no result yet", why)
        self.assertNotIn("Watch it", R.judge(39, 0, T, RULES)[1])          # under 2 x target
        self.assertNotIn("Watch it", R.judge(45, 1, T, RULES)[1])          # it has a result
        looser = R.load_rules({"rules": {"watch_multiple": 4}})[0]
        self.assertNotIn("Watch it", R.judge(45, 0, T, looser)[1])         # the advertiser's own number wins
        self.assertEqual(R.load_rules({})[1]["watch_multiple"], R.DEFAULT_SOURCE)

    def test_stop_line_moves_up_with_each_result(self):
        self.assertEqual(R.stop_line(T, 3, RULES), 190)
        self.assertEqual(call(190, 3), "stop")
        self.assertEqual(call(189, 3), "wait")
        self.assertEqual(call(300, 10), "wait")
        self.assertEqual(call(400, 10), "stop")

    def test_keep_needs_20_results_near_the_target(self):
        self.assertEqual(call(440, 20), "keep")
        self.assertEqual(call(480, 20), "keep")  # exactly 1.2 x the target
        self.assertEqual(call(500, 20), "wait")
        self.assertEqual(call(190, 19), "wait")  # cheap, but too few to be sure

    def test_scale_is_for_the_ad_set_only(self):
        self.assertEqual(call(32 * 19, 32, level="ad set"), "scale")
        self.assertEqual(call(32 * 19, 32), "keep")
        self.assertEqual(call(32 * 21, 32, level="ad set"), "keep")
        self.assertEqual(call(29 * 19, 29, level="ad set"), "keep")

    def test_a_new_or_edited_ad_waits_even_over_the_line(self):
        self.assertEqual(call(500, 0, days_live=2), "wait")
        self.assertEqual(call(500, 0, days_live=3), "stop")
        self.assertEqual(call(500, 0, days_live=30, days_since_edit=6), "wait")
        self.assertEqual(call(500, 0, days_live=30, days_since_edit=7), "stop")

    def test_a_tired_ad_over_the_line_still_stops(self):
        self.assertEqual(call(500, 0, is_tired=True), "stop")
        self.assertEqual(call(440, 20, is_tired=True), "tired")

    def test_missing_numbers_never_get_a_verdict(self):
        self.assertEqual(call(900, None), "wait")
        self.assertEqual(call(None, 3), "wait")
        self.assertEqual(R.judge(900, 0, None, RULES)[0], "wait")

    def test_campaign_budget_never_stops_one_ad_set(self):
        self.assertEqual(call(900, 0, level="ad set", campaign_budget=True), "wait")
        self.assertEqual(call(900, 0, level="campaign", campaign_budget=True), "stop")


class TiredTests(unittest.TestCase):
    def test_needs_all_three(self):
        self.assertIs(R.tired(3.2, 1.5, 1.2, 20, 25, RULES)[0], True)
        self.assertIs(R.tired(1.4, 1.5, 1.5, 20, 30, RULES)[0], False)  # the cost rose 25% or more, alone
        self.assertIs(R.tired(3.2, 1.5, 1.5, 20, 30, RULES)[0], False)
        self.assertIs(R.tired(3.2, 1.5, 1.0, 20, 24, RULES)[0], False)

    def test_missing_history_is_not_enough_data(self):
        for args in ((None, 1.5, 1.0, 20, 30), (3.2, None, 1.0, 20, 30), (3.2, 1.5, None, 20, 30), (3.2, 1.5, 1.0, None, 30)):
            state, why = R.tired(*args, RULES)
            self.assertIsNone(state)
            self.assertIn("not enough data", why)


class CountedTests(unittest.TestCase):
    DAILY = [{"date": "2026-12-%02d" % d, "spend": 20, "results": 1} for d in range(15, 21)]

    def test_the_last_days_are_left_out_of_spend_and_results(self):
        self.assertEqual(R.counted(120, 6, self.DAILY, date(2026, 12, 21), RULES)[:2], (80, 4))
        sales = R.load_rules({"goal_event": "sale"})[0]
        self.assertEqual(R.counted(120, 6, self.DAILY, date(2026, 12, 21), sales)[:2], (60, 3))

    def test_totals_only_say_late_results_may_be_missing(self):
        spend, results, note = R.counted(120, 6, None, date(2026, 12, 21), RULES)
        self.assertEqual((spend, results), (120, 6))
        self.assertIn("late results may be missing", note)


class RulesFileTests(unittest.TestCase):
    def test_a_file_with_an_old_key_is_refused(self):
        for old in ("min_results", "stop_spend_multiple", "min_results_to_scale"):
            rules, _, why = R.load_rules({"goal_event": "lead", "rules": {old: 10, "scale_step_pct": 20}})
            self.assertIsNone(rules)
            self.assertIn(old, why)
            self.assertIn("jah-ads-kpis again", why)

    def test_a_bad_number_is_refused(self):
        for bad in ("5", 0, -1, True):
            self.assertIn("stop_base_multiple", R.load_rules({"rules": {"stop_base_multiple": bad}})[2])

    def test_defaults_and_sources(self):
        rules, sources, why = R.load_rules({"goal_event": "lead", "rules": {"min_days": 5}})
        self.assertIsNone(why)
        self.assertEqual((rules["min_days"], rules["keep_min_results"], rules["ignore_recent_days"]), (5, 20, 2))
        self.assertEqual((sources["min_days"], sources["keep_min_results"]), ("kpis.json", "our default (estimate)"))


if __name__ == "__main__":
    unittest.main()
