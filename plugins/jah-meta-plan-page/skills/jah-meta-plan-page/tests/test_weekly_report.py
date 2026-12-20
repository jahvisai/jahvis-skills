"""The Weekly report section: when it shows, what it refuses, and that the plan and its approval stay as they were. No network."""
import contextlib
import io
import json
import shutil
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))
import export_answers  # noqa: E402
from test_build_plan import Base  # noqa: E402

SAMPLE = HERE / "fixtures" / "reports" / "latest.json"


class Weekly(Base):
    def setUp(self):
        super().setUp()
        (self.client / "reports").mkdir()
        shutil.copyfile(SAMPLE, self.client / "reports" / "latest.json")

    def plan(self, *extra):
        self.assertEqual(self.run_build(*extra), 0)
        return json.loads((self.tmp / "out" / "api" / "_plan-data.js").read_text().removeprefix("export default ").rstrip(";\n"))

    def refused(self):
        err = io.StringIO()
        with contextlib.redirect_stderr(err):
            self.assertEqual(self.run_build(), 1)
        self.assertFalse((self.tmp / "out").exists())
        return err.getvalue()

    def test_report_is_the_first_section_and_only_in_the_private_data(self):
        p = self.plan()
        self.assertEqual((p["sections"][0]["id"], p["sections"][0]["title"], len(p["sections"])), ("weekly", "Weekly report", 10))
        self.assertEqual(p["weekly_report"]["numbers"]["spend"], 1000)
        self.assertIsNone(p["weekly_report"]["numbers"]["roas"])
        public = "".join(f.read_text() for f in (self.tmp / "out" / "public").rglob("*") if f.is_file())
        for secret in ("13 leads last week", "Free cleaning offer", "76.92"):
            self.assertNotIn(secret, public)

    def test_no_report_file_means_no_section(self):
        shutil.rmtree(self.client / "reports")
        p = self.plan()
        self.assertNotIn("weekly_report", p)
        self.assertEqual((len(p["sections"]), p["sections"][0]["id"]), (9, "overview"))

    def test_a_new_report_changes_nothing_else_in_the_plan(self):
        with_report = self.plan()
        shutil.rmtree(self.client / "reports")
        without = self.plan()
        with_report.pop("weekly_report")
        with_report["sections"].pop(0)
        self.assertEqual(with_report, without)

    def test_bad_or_unknown_schema_is_refused_with_the_reason(self):
        for change in ({"schema": "ads-report/2"}, {"schema": None}):
            self.edit("reports/latest.json", lambda d: d.update(change))
            msg = self.refused()
            self.assertIn("this page reads ads-report/1", msg)
        self.assertIn("null", msg)
        for text in ("{not json", "[]"):
            (self.client / "reports" / "latest.json").write_text(text)
            self.assertIn("reports/latest.json", self.refused())

    def test_wrong_shapes_are_named(self):
        self.edit("reports/latest.json", lambda d: (d["numbers"].update(spend="a lot", cpm=float("nan")), d.update(headline="", meanings={}, next_steps=[1]),
                                                    d["best_ad"].pop("name"), d["history"][0].update(week_start="last week")))
        msg = self.refused()
        for want in ("numbers.spend must be a number", "numbers.cpm must be a number", "headline must be text", "meanings must be a list",
                     "next_steps must be a list of sentences", "best_ad.name must be text", "week_start must look like"):
            self.assertIn(want, msg)

    def test_missing_numbers_and_ads_build_fine(self):
        self.edit("reports/latest.json", lambda d: d.update(numbers={}, best_ad=None, worst_ad=None, meanings=[], history=[], next_steps=[], currency=None))
        w = self.plan()["weekly_report"]
        self.assertIsNone(w["best_ad"])
        self.assertEqual(set(w["numbers"].values()), {None})

    def test_a_tool_name_or_em_dash_in_the_report_points_at_the_report(self):
        self.edit("reports/latest.json", lambda d: d["best_ad"].update(name="Canva test " + chr(8212) + " v2"))
        msg = self.refused()
        self.assertIn("reports/latest.json names a tool: Canva", msg)
        self.assertIn("reports/latest.json has an em-dash", msg)
        self.assertNotIn("the plan text", msg)

    def test_approval_and_feedback_on_the_report_still_export(self):
        answers = self.tmp / "a.json"
        answers.write_text(json.dumps({"records": [
            {"type": "approve", "name": "Dr. Lee", "at": "2026-12-20T11:00:00Z"},
            {"type": "comment", "section": "weekly", "text": "Good week", "by": "Dr. Lee", "at": "2026-12-28T11:00:00Z"}]}))
        self.plan()
        self.assertEqual(export_answers.main(["--client", str(self.client), "--from-file", str(answers)]), 0)
        got = json.loads((self.client / "plan" / "answers.json").read_text())
        self.assertEqual(got["approved"]["name"], "Dr. Lee")
        self.assertEqual(got["comments"]["weekly"]["text"], "Good week")


if __name__ == "__main__":
    unittest.main()
