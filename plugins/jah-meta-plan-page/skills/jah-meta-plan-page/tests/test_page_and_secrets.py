"""The KPI section, questions, ad pictures, review copies, rebuilds, the export from a store, and setting secrets. No network."""
import contextlib
import io
import json
import shutil
import subprocess
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "scripts"))
import build_plan  # noqa: E402
import export_answers  # noqa: E402
import kpi_block  # noqa: E402
import set_secrets  # noqa: E402
from test_build_plan import Base  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"0" * 64


class Page(Base):
    def plan(self, *extra):
        self.assertEqual(self.run_build(*extra), 0)
        return json.loads((self.tmp / "out" / "api" / "_plan-data.js").read_text().removeprefix("export default ").rstrip(";\n"))

    def sec(self, plan, sid):
        return next(s for s in plan["sections"] if s["id"] == sid)

    def test_kpi_section_shows_target_average_step_in_money_and_rules(self):
        md = self.sec(self.plan(), "kpis")["md"]
        for want in ("$45 or less", "$61.56 (2026)", "An ad spent $225 with 0 results. Each result adds $67.50", "That leaves $330", "About $198", "about 67 leads a month (estimate)",
                     "With 0 results, that is $225. With 2 results, that is $360.", "20 or more results at $54 or less each", "30 or more results in the last 28 days at $45 or less each: we raise its budget 20%, then wait 7 days", "Dr. Lee approves any extra money"):
            self.assertIn(want, md)

    def test_results_before_more_budget_can_be_changed(self):
        self.assertIn("30 or more results in the last 28 days", self.sec(self.plan(), "kpis")["md"])
        self.edit("kpis.json", lambda d: d["rules"].update(scale_min_results=45))
        p = self.plan()
        self.assertIn("45 or more results in the last 28 days", self.sec(p, "kpis")["md"])
        self.assertIn("only after 45 results", self.sec(p, "plan")["md"])
        self.edit("kpis.json", lambda d: d["rules"].update(scale_min_results="many"))
        self.assertEqual(self.run_build(), 1)

    def test_money_math_is_never_invented(self):
        self.edit("client.json", lambda d: d.update(economics={}))
        p = self.plan()
        self.assertNotIn("That leaves", self.sec(p, "kpis")["md"])
        self.assertIn("q-economics", [q["id"] for q in p["questions"]])

    def test_a_limit_that_loses_money_is_said_out_loud(self):
        client = {"economics": {"revenue_per_customer": 100, "cost_to_deliver": 50, "close_rate": 50}}
        kpi = {"goal_event": "lead", "target_cost_per_result": 20, "max_cost_per_result": 40}
        rows = dict(kpi_block.money_rows(client, kpi))
        self.assertIn("near this limit the first sale loses money", rows["What is the most we pay for 1 lead?"])
        self.assertIn("$25", rows["What is 1 lead worth to you?"])

    def test_questions_sit_in_a_section_and_section_key_wins(self):
        self.edit("client.json", lambda d: d["open_items"].append({"question": "Who answers the phone?", "owner": "Dr. Lee", "due": "", "section": "plan"}))
        where = {q["question"]: q["section"] for q in self.plan()["questions"]}
        self.assertEqual(where["Which phone number should the booking page show?"], "funnel")
        self.assertEqual(where["Can we use the front desk photo on the ads?"], "creatives")
        self.assertEqual(where["Who answers the phone?"], "plan")

    def test_your_own_notes_never_reach_the_client(self):
        self.edit("client.json", lambda d: d["open_items"].append({"question": "PRIVATE raise the price later", "owner": "you", "due": ""}))
        self.assertNotIn("PRIVATE", json.dumps(self.plan()))

    def test_pictures_are_copied_behind_the_password_and_missing_ones_are_listed(self):
        p = self.plan()
        self.assertIn("i01-4x5.png", p["media"])
        self.assertTrue((self.tmp / "out" / "private-media" / "i01-4x5.png").is_file())
        self.assertFalse(list((self.tmp / "out" / "public").rglob("*.png")))
        self.assertIn("/api/media?id=i01-4x5.png", p["ideas"][0]["html"])
        self.assertIn("Picture not made yet", p["ideas"][2]["html"])
        self.assertIn("No pain, no waiting", p["notes"][0]["question"])

    def test_a_picture_outside_the_client_folder_is_ignored(self):
        (self.tmp / "other.png").write_bytes(PNG)
        self.edit("launch-sheet.json", lambda d: d.append({"idea": "i03", "files": {"4x5": "../other.png"}}))
        self.assertIn("Picture not made yet", self.plan()["ideas"][2]["html"])

    def test_a_picture_over_4_mb_stops_the_build_and_a_big_video_does_not(self):
        d = self.client / "creative" / "i03"
        d.mkdir(parents=True)
        (d / "9x16.mp4").write_bytes(b"0" * 4_000_001)
        self.assertIn("too large for this page", self.plan()["ideas"][2]["html"])
        (d / "4x5.png").write_bytes(PNG + b"0" * 4_000_001)
        self.assertEqual(self.run_build(), 1)

    def test_review_copy_is_marked_and_the_live_copy_is_not(self):
        self.assertTrue(self.plan("--review")["review"])
        self.assertIn("Review copy", (self.tmp / "out" / "public" / "index.html").read_text())
        self.assertFalse(self.plan()["review"])
        self.assertNotIn("Review copy", (self.tmp / "out" / "public" / "index.html").read_text())

    def test_a_rebuild_keeps_the_link_to_the_host_and_drops_old_pictures(self):
        self.plan()
        out = self.tmp / "out"
        (out / ".vercel").mkdir()
        (out / ".vercel" / "project.json").write_text("{}")
        (out / "private-media" / "old.png").write_bytes(PNG)
        self.plan()
        self.assertTrue((out / ".vercel" / "project.json").exists())
        self.assertFalse((out / "private-media" / "old.png").exists())

    def test_any_brand_color_stays_readable(self):
        for color in ("#ffee00", "#101010", "#ffffff", "#eb008b", "#7fffd4"):
            css = dict(p.split(":") for p in build_plan.color_css({"accent": color})[6:-2].split(";"))
            self.assertGreaterEqual(build_plan.contrast(css["--button"], css["--on-button"]), 4.5)
            self.assertGreaterEqual(build_plan.contrast(css["--deep"], "#ffffff"), 4.5)
            self.assertGreaterEqual(build_plan.contrast(css["--glow"], "#262c33"), 4.5)


FAKE_SDK = """
const files = JSON.parse(require('fs').readFileSync(__dirname + '/files.json', 'utf8'));
const names = Object.keys(files);
exports.list = async ({ prefix, cursor }) => { const i = Number(cursor || 0); return { blobs: [{ pathname: names[i] }], hasMore: i + 1 < names.length, cursor: String(i + 1) }; };
exports.get = async (p) => ({ statusCode: 200, stream: new Blob([JSON.stringify(files[p])]).stream() });
"""


class Store(Base):
    """--from-blob with a fake copy of the storage package, 1 file per page."""
    def fake_store(self, records):
        site = self.client / "plan" / "site"
        pkg = site / "node_modules" / "@vercel" / "blob"
        pkg.mkdir(parents=True)
        (site / "package.json").write_text("{}")
        (pkg / "package.json").write_text('{"name": "@vercel/blob", "main": "index.js"}')
        (pkg / "index.js").write_text(FAKE_SDK)
        (pkg / "files.json").write_text(json.dumps({f"answers/{n}.json": r for n, r in enumerate(records)}))
        (site / ".env.local").write_text('BLOB_STORE_ID="store_x"\nVERCEL_OIDC_TOKEN="SECRET-TOKEN"\n')

    def export(self, *a):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = export_answers.main(["--client", str(self.client), "--from-blob", *a])
        return code, out.getvalue()

    def test_every_page_of_the_store_is_read_and_a_send_is_split_up(self):
        qid = next(iter(export_answers.question_words(self.client)))
        self.fake_store([{"type": "idea", "id": "i01", "choice": "yes", "at": "2026-12-20T10:00:00Z"},
                         {"type": "batch", "by": "Dr. Lee", "at": "2026-12-20T10:05:00Z", "items": [{"type": "question", "id": qid, "text": "555 0100"}, {"type": "comment", "section": "kpis", "text": "Fine"}]},
                         {"type": "approve", "name": "Dr. Lee", "at": "2026-12-20T11:00:00Z"}])
        code, out = self.export()
        self.assertEqual(code, 0, out)
        got = json.loads((self.client / "plan" / "answers.json").read_text())
        self.assertEqual(got["questions"][qid]["question"], "Which phone number should the booking page show?")
        self.assertEqual(got["questions"][qid]["by"], "Dr. Lee")
        self.assertEqual(got["comments"]["kpis"]["text"], "Fine")
        self.assertEqual(got["approved"]["name"], "Dr. Lee")
        self.assertNotIn("SECRET-TOKEN", out)

    def test_test_answers_prove_the_loop_and_never_change_the_brief(self):
        before = (self.client / "brief.json").read_text()
        self.fake_store([{"type": "idea", "id": "i01", "choice": "no", "at": "2026-12-20T10:00:00Z", "test": True}])
        self.assertEqual(self.export("--test")[0], 0)
        self.assertEqual(self.export()[0], 1)
        self.assertEqual((self.client / "brief.json").read_text(), before)

    def test_the_test_check_fails_when_no_test_answer_arrived(self):
        self.fake_store([{"type": "idea", "id": "i01", "choice": "no", "at": "2026-12-20T10:00:00Z"}])
        self.assertEqual(self.export("--test")[0], 1)


FAKE_VERCEL = """import json, sys
from pathlib import Path
log = Path(sys.argv[1]); seen = json.loads(log.read_text()) if log.exists() else []
seen.append({"args": sys.argv[2:], "input": sys.stdin.read()}); log.write_text(json.dumps(seen))
if len(seen) == FAIL_AT: print("refused " + seen[-1]["input"], file=sys.stderr); sys.exit(1)
"""


class Secrets(Base):
    def go(self, *a, fail_at=0, link=True):
        if link:
            (self.client / "plan" / "site" / ".vercel").mkdir(parents=True, exist_ok=True)
            (self.client / "plan" / "site" / ".vercel" / "project.json").write_text("{}")
        fake, self.log = self.tmp / "fake_vercel.py", self.tmp / "log.json"
        fake.write_text(FAKE_VERCEL.replace("FAIL_AT", str(fail_at)))
        r = subprocess.run([sys.executable, str(HERE.parent / "scripts" / "set_secrets.py"), "--client", str(self.client), "--vercel", f"{sys.executable} {fake} {self.log}", *a], capture_output=True, text=True)
        return r.returncode, r.stdout + r.stderr

    def test_makes_and_sets_both_without_printing_them(self):
        code, out = self.go()
        self.assertEqual(code, 0, out)
        have = set_secrets.read_env(self.client / ".env")
        calls = json.loads(self.log.read_text())
        self.assertEqual([c["args"][:4] for c in calls], [["env", "add", "PLAN_PASSWORD", "production"], ["env", "add", "PLAN_SECRET", "production"]])
        self.assertEqual([c["input"] for c in calls], [have["PLAN_PASSWORD"], have["PLAN_SECRET"]])
        for v in have.values():
            self.assertNotIn(v, out)
            self.assertNotIn(v, json.dumps([c["args"] for c in calls]))
        self.assertEqual((self.client / ".env").stat().st_mode & 0o777, 0o600)

    def test_keeps_what_is_there_and_sends_notice_settings_only_when_asked(self):
        (self.client / ".env").write_text("OTHER=keep\nPLAN_PASSWORD=mine-already\nNOTICE_SLACK_WEBHOOK=https://hooks.slack.com/" "services/x\n")
        self.assertEqual(self.go("--notice")[0], 0)
        self.assertEqual([c["args"][2] for c in json.loads(self.log.read_text())], ["PLAN_PASSWORD", "PLAN_SECRET", "NOTICE_SLACK_WEBHOOK"])
        have = set_secrets.read_env(self.client / ".env")
        self.assertEqual((have["OTHER"], have["PLAN_PASSWORD"]), ("keep", "mine-already"))

    def test_stops_when_env_is_not_ignored_not_linked_or_refused(self):
        code, out = self.go(fail_at=1)
        self.assertEqual(code, 1)
        self.assertNotIn(set_secrets.read_env(self.client / ".env")["PLAN_PASSWORD"], out)
        shutil.rmtree(self.client / "plan")
        self.assertIn("not linked", self.go(link=False)[1])
        (self.client / ".gitignore").write_text("plan/\n")
        code, out = self.go()
        self.assertEqual(code, 1)
        self.assertIn(".gitignore", out)


del Base  # imported for reuse, not to run its tests again

if __name__ == "__main__":
    unittest.main()
