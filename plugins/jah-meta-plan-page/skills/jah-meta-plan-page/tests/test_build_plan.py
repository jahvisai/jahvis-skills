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

    def test_idea_that_names_a_pick_shows_who_it_learned_from(self):
        (self.client / "research").mkdir(exist_ok=True)
        (self.client / "research" / "picked.md").write_text(
            "# Picked ads\n\n## pick-1\n- ad_id: 900\n- advertiser: Pick Maker Co\n- link: https://example.com/ad/900\n- why: long runner\n")
        self.edit("brief.json", lambda d: d["ideas"][0].update(learns_from={"pick": "pick-1"}))
        self.assertEqual(self.run_build(), 0)
        data = (self.tmp / "out" / "api" / "_plan-data.js").read_text()
        self.assertIn("Learned from", data)
        self.assertIn("Pick Maker Co", data)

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


import advertiser  # noqa: E402

OWN = {"schema": 1, "type": "own", "name": "Evening Writers Club",
       "offer": {"what": "A monthly writing membership", "price": "$29 a month", "reason_to_act": "", "proof": ["148 members (counted 2026-01-05)"]},
       "goal": {"result": "sales"}, "economics": {"max_cost_per_result": 45},
       "open_items": [{"question": "Pick the photo for the first ad", "owner": "you"}]}


class TestOwnMode(unittest.TestCase):
    """Your own business: one local plan.md, no website, no votes, never refused for a missing input."""

    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.own = self.tmp / "own"
        self.own.mkdir()
        (self.own / "advertiser.json").write_text(json.dumps(OWN))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def build(self):
        return build_plan.main(["--client", str(self.own), "--out", str(self.tmp / "out")])

    def test_own_mode_writes_plan_md_and_builds_no_site_with_kpis_and_audit_missing(self):
        self.assertEqual(self.build(), 0)  # no kpis.json, no audit, no research, no brief, no plan.config.json
        self.assertFalse((self.tmp / "out").exists())
        self.assertFalse((self.own / "plan" / "site").exists())
        text = (self.own / "plan" / "plan.md").read_text()
        for want in ("Evening Writers Club", "A monthly writing membership", "$29 a month", "148 members", "none, and none is invented",
                     "Most you can pay for 1 result: $45", "Not made yet: the account audit", "Not made yet: the targets", "Pick the photo for the first ad"):
            self.assertIn(want, text)
        for never in ("Approve", "Yes / Change it / No", "PLAN_PASSWORD", chr(8212)):
            self.assertNotIn(never, text)

    def test_own_mode_in_a_staged_folder_shows_picked_ads_and_ideas(self):
        for d in ("1-research", "2-creative/2026-01-10-first"):
            (self.own / d).mkdir(parents=True)
        ws = advertiser.locate(self.own)
        ws.picked_file.write_text(advertiser.PICKED_HEAD + "\n" + advertiser.format_pick(
            {"id": "p1", "advertiser": "Example Novel Lab", "format": "image", "days_running": 90, "why": "Plain words, a real member"}))
        ws.file("brief.json").write_text(json.dumps({"ideas": [{"id": "i01", "name": "First draft in 90 days", "status": "proposed", "learns_from": {"pick": "p1"}}]}))
        ws.file("kpis.json").write_text("{broken")
        self.assertEqual(self.build(), 0)
        f = ws.file("plan/plan.md")
        self.assertIn("2026-01-10-first", str(f))
        text = f.read_text()
        self.assertIn("Example Novel Lab", text)
        self.assertIn("First draft in 90 days: proposed", text)
        self.assertIn("learns from p1", text)
        self.assertIn("not valid JSON", text)

    def test_client_mode_still_refuses_without_its_inputs(self):
        c = self.tmp / "client"
        shutil.copytree(EXAMPLE, c)
        (c / "kpis.json").unlink()
        for f in (c / "reference").glob("audit-*.md"):
            f.unlink()
        self.assertEqual(build_plan.main(["--client", str(c), "--out", str(self.tmp / "out")]), 1)
        self.assertFalse((self.tmp / "out").exists())
        self.assertFalse((c / "plan" / "plan.md").exists())

    def test_client_advertiser_json_builds_the_site(self):
        c = self.tmp / "client"
        shutil.copytree(EXAMPLE, c)
        d = json.loads((c / "client.json").read_text())
        d["type"] = "client"
        (c / "advertiser.json").write_text(json.dumps(d))
        (c / "client.json").unlink()
        self.assertEqual(build_plan.main(["--client", str(c), "--out", str(self.tmp / "out")]), 0)
        self.assertTrue((self.tmp / "out" / "api" / "_plan-data.js").exists())

    def test_picked_ads_show_on_the_client_research_section(self):
        c = self.tmp / "client"
        shutil.copytree(EXAMPLE, c)
        (c / "research").mkdir()
        (c / "research" / "picked.md").write_text(advertiser.PICKED_HEAD + "\n" + advertiser.format_pick(
            {"id": "p1", "advertiser": "Example Clinic", "format": "image", "why": "PICK-MARKER clear offer"}))
        self.assertEqual(build_plan.main(["--client", str(c), "--out", str(self.tmp / "out")]), 0)
        self.assertIn("PICK-MARKER", (self.tmp / "out" / "api" / "_plan-data.js").read_text())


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
