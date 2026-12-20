"""Tests for the objective, retired interest, audience and planned budget checks, and the strategy file.
Run: python3 -m unittest discover -s tests   (from the skill folder). Meta is never called."""
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_audit import analyze, make_raw  # noqa: E402

import audit  # noqa: E402

SECTIONS = ["Setup", "Tracking", "Structure", "Spend with no results", "Ad fatigue", "Delivery limits"]


def ids(n):
    return {f["id"] for f in n["fix_list"]}


def dormant(**over):
    """An account like a dormant one: traffic campaigns only, nothing spent, a paused ad set with an old interest."""
    raw = make_raw(
        campaigns={"data": [{"id": "c%d" % i, "name": "Old %d" % i, "effective_status": "PAUSED",
                             "objective": "OUTCOME_TRAFFIC"} for i in range(5)]},
        adsets={"data": [{"id": "s1", "name": "Set s1", "campaign_id": "c1", "effective_status": "PAUSED",
                          "daily_budget": "1000", "targeting": {"flexible_spec": [{"interests": [
                              {"id": "111", "name": "Old interest"}, {"id": "222", "name": "Good interest"}]}]}}]},
        ins_30d_ad={"data": []}, ins_last7_ad={"data": []}, ins_last14_ad={"data": []}, ins_prev14_ad={"data": []},
        audiences={"data": []}, saved_audiences={"data": []},
        interest_check={"data": [{"id": "111", "valid": False}, {"id": "222", "valid": True}]})
    raw.update(over)
    return raw


class NewChecksFire(unittest.TestCase):
    def test_no_campaign_aimed_at_the_goal_is_high_even_with_no_spend(self):
        n = analyze(dormant())
        f = [x for x in n["fix_list"] if x["id"] == "C5"][0]
        self.assertEqual(f["severity"], "high")
        self.assertIn("0 of 5", f["title"])
        self.assertEqual(n["section_status"]["structure"], "needs fixing")

    def test_retired_interest_is_named(self):
        n = analyze(dormant())
        self.assertIn("C6", ids(n))
        self.assertEqual(n["structure"]["retired_interests"], ["Old interest"])

    def test_no_audiences_at_all(self):
        self.assertIn("C7", ids(analyze(dormant())))

    def test_planned_budget_too_small_with_no_spend(self):
        n = analyze(dormant(), target=20)  # needs 20 x 50 / 7 = 142.86 a day, has 10
        self.assertIn("D4", ids(n))
        self.assertEqual(n["delivery"]["planned_budget_checks"][0]["needed_for_50_a_week"], 142.86)


class NewChecksStayQuiet(unittest.TestCase):
    def test_good_account_has_none_of_them(self):
        raw = make_raw(audiences={"data": [{"id": "1", "subtype": "CUSTOM"}]}, saved_audiences={"data": []})
        raw["adsets"]["data"][0]["daily_budget"] = "20000"
        self.assertFalse(ids(analyze(raw)) & {"C5", "C6", "C7", "D4"})

    def test_unread_audiences_and_interests_are_no_data(self):
        raw = dormant(audiences={"error": {"message": "x"}}, interest_check={"error": {"message": "x"}})
        n = analyze(raw)
        self.assertIsNone(n["structure"]["audiences"])
        self.assertIsNone(n["structure"]["retired_interests"])
        self.assertFalse(ids(n) & {"C6", "C7"})

    def test_no_target_means_no_budget_verdict(self):
        n = analyze(dormant(), target=None)
        self.assertNotIn("D4", ids(n))
        self.assertIn("no target set", audit.to_markdown(n))


class FilesKeptAsPromised(unittest.TestCase):
    def test_six_sections_two_files_and_strategy_reference(self):
        with tempfile.TemporaryDirectory() as d:
            code, n = audit.run(dormant(), Path(d), target_arg=20)
            self.assertEqual(code, 0)
            ref = Path(d) / "reference"
            md = (ref / "audit-2026-12-19.md").read_text()
            for name in SECTIONS:
                self.assertIn("- **%s:**" % name, md)
            self.assertTrue((ref / "numbers.json").exists())
            st = (ref / "ad-strategy-reference.md").read_text()
            for head in ("## Account snapshot", "## What works", "## What does not work", "## Open gaps"):
                self.assertIn(head, st)
            self.assertIn("Owner:", st)

    def test_strategy_notes_survive_a_rerun(self):
        with tempfile.TemporaryDirectory() as d:
            audit.run(dormant(), Path(d))
            p = Path(d) / "reference" / "ad-strategy-reference.md"
            p.write_text(p.read_text().replace("Write your own notes here. The audit keeps them.", "Owner wants calls."))
            audit.run(dormant(), Path(d))
            self.assertIn("Owner wants calls.", p.read_text())


if __name__ == "__main__":
    unittest.main()
