import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SCRIPTS = HERE.parent / "scripts"
sys.path.insert(0, str(SCRIPTS))
import build_plan  # noqa: E402
import export_answers  # noqa: E402

EXAMPLE = HERE.parent / "example-client"


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.client = self.tmp / "client"
        shutil.copytree(EXAMPLE, self.client)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def edit(self, name, fn):
        p = self.client / name
        d = json.loads(p.read_text())
        fn(d)
        p.write_text(json.dumps(d))

    def run_build(self, *extra):
        return build_plan.main(["--client", str(self.client), "--out", str(self.tmp / "out"), *extra])


class TestBuild(Base):
    def test_hosted_build_ok_and_public_page_holds_no_plan_text(self):
        self.assertEqual(self.run_build(), 0)
        public = "".join(p.read_text() for p in (self.tmp / "out" / "public").rglob("*") if p.is_file())
        for secret in ("Whitening $199", "refund you in full", "front desk", "Dr. Lee", "WordStream", "brightsmile.example.com"):
            self.assertNotIn(secret, public)
        data = (self.tmp / "out" / "api" / "_plan-data.js").read_text()
        self.assertIn("refund you in full", data)
        self.assertNotIn("PLAN_PASSWORD=", data)

    def test_all_nine_sections_in_order(self):
        build_plan.main(["--client", str(self.client), "--out", str(self.tmp / "out")])
        text = (self.tmp / "out" / "api" / "_plan-data.js").read_text().removeprefix("export default ").rstrip(";\n")
        titles = [s["title"] for s in json.loads(text)["sections"]]
        self.assertEqual(titles, ["Overview", "Account Audit", "Research", "Creatives", "Campaigns", "Funnel", "30/60/90 Plan", "KPIs", "Still Open"])

    def test_missing_kpis_stops_the_build(self):
        (self.client / "kpis.json").unlink()
        self.assertEqual(self.run_build(), 1)
        self.assertFalse((self.tmp / "out").exists())

    def test_benchmark_without_source_stops_the_build(self):
        self.edit("kpis.json", lambda d: d["benchmarks"][0].pop("source"))
        self.assertEqual(self.run_build(), 1)

    def test_bad_kind_stops_the_build(self):
        self.edit("kpis.json", lambda d: d["benchmarks"][0].update(kind="guess"))
        self.assertEqual(self.run_build(), 1)

    def test_missing_rule_stops_the_build(self):
        self.edit("kpis.json", lambda d: d["rules"].pop("stop_base_multiple"))
        self.assertEqual(self.run_build(), 1)
        self.edit("kpis.json", lambda d: d["rules"].update(stop_base_multiple=5, min_results=10))  # an old key beside the new ones
        self.assertEqual(self.run_build(), 1)

    def test_zero_ideas_fails(self):
        self.edit("brief.json", lambda d: d.update(ideas=[]))
        self.assertEqual(self.run_build(), 1)

    def test_missing_audit_fails(self):
        for f in (self.client / "reference").glob("audit-*.md"):
            f.unlink()
        self.assertEqual(self.run_build(), 1)

    def test_newest_audit_is_used(self):
        (self.client / "reference" / "audit-2027-01-05.md").write_text("# Audit\n\nNEWEST-MARKER finding.\n")
        build_plan.main(["--client", str(self.client), "--out", str(self.tmp / "out")])
        self.assertIn("NEWEST-MARKER", (self.tmp / "out" / "api" / "_plan-data.js").read_text())

    def test_tool_name_in_plan_text_is_refused(self):
        (self.client / "research.md").write_text("# Research\n\nWe scraped these with Apify.\n")
        self.assertEqual(self.run_build(), 1)

    def test_em_dash_is_refused(self):
        (self.client / "research.md").write_text("# Research\n\nOne " + chr(8212) + " two.\n")
        self.assertEqual(self.run_build(), 1)

    def test_bad_idea_id_fails(self):
        self.edit("brief.json", lambda d: d["ideas"][0].update(id="Bad Id"))
        self.assertEqual(self.run_build(), 1)

    def test_offline_build_is_marked_and_holds_the_plan(self):
        self.assertEqual(self.run_build("--offline"), 0)
        page = (self.tmp / "out" / "index.html").read_text()
        self.assertIn("OFFLINE DEMO", page)
        self.assertIn("no password", page.lower())
        self.assertIn("refund you in full", page)

    def test_html_in_source_is_escaped(self):
        self.assertNotIn("<script", build_plan.md_to_html("hello <script>alert(1)</script>"))
        self.assertIn("&lt;script&gt;", build_plan.md_to_html("hello <script>alert(1)</script>"))
        self.assertNotIn('href="javascript:', build_plan.md_to_html("[x](javascript:alert(1))"))

    def test_missing_config_fails_with_exit_1(self):
        (self.client / "plan.config.json").unlink()
        self.assertEqual(self.run_build(), 1)


class TestExport(Base):
    def records(self):
        return [
            {"type": "idea", "id": "i01", "choice": "yes", "note": "", "at": "2026-12-20T10:00:00Z"},
            {"type": "idea", "id": "i02", "choice": "no", "note": "", "at": "2026-12-20T10:01:00Z"},
            {"type": "idea", "id": "i02", "choice": "change", "note": "Say 30 days", "at": "2026-12-20T10:05:00Z"},
            {"type": "idea", "id": "ghost", "choice": "yes", "at": "2026-12-20T10:06:00Z"},
            {"type": "comment", "section": "kpis", "text": "Fine", "at": "2026-12-20T10:07:00Z"},
            {"type": "approve", "name": "Dr. Lee", "at": "2026-12-20T11:00:00Z"},
        ]

    def test_latest_answer_wins_and_brief_status_updates(self):
        f = self.tmp / "answers.json"
        f.write_text(json.dumps({"records": self.records()}))
        self.assertEqual(export_answers.main(["--client", str(self.client), "--from-file", str(f)]), 0)
        brief = {i["id"]: i for i in json.loads((self.client / "brief.json").read_text())["ideas"]}
        self.assertEqual(brief["i01"]["status"], "approved")
        self.assertEqual(brief["i02"]["status"], "change")
        self.assertEqual(brief["i02"]["client_note"], "Say 30 days")
        self.assertEqual(brief["i03"]["status"], "proposed")  # never answered, unchanged
        out = json.loads((self.client / "plan" / "answers.json").read_text())
        self.assertEqual(out["approved"]["name"], "Dr. Lee")
        self.assertEqual(out["comments"]["kpis"]["text"], "Fine")

    def test_zero_answers_is_a_failure_and_changes_nothing(self):
        before = (self.client / "brief.json").read_text()
        f = self.tmp / "empty.json"
        f.write_text(json.dumps({"records": []}))
        self.assertEqual(export_answers.main(["--client", str(self.client), "--from-file", str(f)]), 1)
        self.assertEqual((self.client / "brief.json").read_text(), before)
        self.assertFalse((self.client / "plan" / "answers.json").exists())

    def test_offline_download_format_is_accepted(self):
        f = self.tmp / "answers-offline.json"
        f.write_text(json.dumps({"mode": "offline", "records": self.records()[:1]}))
        self.assertEqual(export_answers.main(["--client", str(self.client), "--from-file", str(f)]), 0)

    def test_blob_mode_without_token_refuses_without_printing_anything_secret(self):
        with self.assertRaises(SystemExit) as cm:
            import os
            os.environ.pop("BLOB_READ_WRITE_TOKEN", None)
            export_answers.main(["--client", str(self.client), "--from-blob"])
        self.assertIn("BLOB_READ_WRITE_TOKEN", str(cm.exception))


class TestHelp(unittest.TestCase):
    def test_scripts_have_help(self):
        for s in ("build_plan.py", "export_answers.py"):
            r = subprocess.run([sys.executable, str(SCRIPTS / s), "--help"], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0)
            self.assertIn("usage", r.stdout.lower())


if __name__ == "__main__":
    unittest.main()
