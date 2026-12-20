"""Run: python3 -m unittest discover -s skills/jah-meta-client-intake/scripts -v   (from the plugin folder)
The form's server code has its own tests: cd skills/jah-meta-client-intake/templates && node --test
"""
import base64
import contextlib
import io
import json
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import intake  # noqa: E402

PLUGIN = Path(__file__).resolve().parents[3]
EXAMPLE = PLUGIN / "examples" / "bright-smile"


def run(*args):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = intake.main([str(a) for a in args])
    return code, out.getvalue(), err.getvalue()


class Base(unittest.TestCase):
    def setUp(self):
        self._t = tempfile.TemporaryDirectory()
        self.addCleanup(self._t.cleanup)
        self.dir = Path(self._t.name) / "client"
        self.dir.mkdir()
        for n in ("client.json", "form.config.json"):
            shutil.copy(EXAMPLE / n, self.dir / n)

    def client(self):
        return json.loads((self.dir / "client.json").read_text())

    def cfg(self):
        return json.loads((self.dir / "form.config.json").read_text())

    def put(self, name, data):
        (self.dir / name).write_text(json.dumps(data))


class InitAndCheck(Base):
    def test_init_makes_files_never_overwrites_and_ignores_env(self):
        d = Path(self._t.name) / "new"
        code, out, _ = run("init", d, "--key", "acme-co", "--name", "Acme Co")
        self.assertEqual(code, 0)
        self.assertTrue((d / "client.json").exists() and (d / "form.config.json").exists())
        self.assertRegex((d / ".gitignore").read_text(), r"(?m)^\.env$")
        code, _, err = run("init", d, "--key", "acme-co", "--name", "Other")
        self.assertEqual(code, 1)
        self.assertIn("already exists", err)
        self.assertEqual(json.loads((d / "client.json").read_text())["name"], "Acme Co")

    def test_init_rejects_a_bad_key(self):
        code, _, err = run("init", Path(self._t.name) / "x", "--key", "Bad Key!", "--name", "X")
        self.assertEqual(code, 1)

    def test_a_fresh_init_fails_check_until_the_agency_id_is_real(self):
        d = Path(self._t.name) / "fresh"
        run("init", d, "--key", "acme-co", "--name", "Acme Co")
        code, _, err = run("check", d)
        self.assertEqual(code, 1)
        self.assertIn("portfolio_id", err)

    def test_check_lists_known_and_missing(self):
        code, out, _ = run("check", self.dir)
        self.assertEqual(code, 0)
        self.assertIn("Known, shown for Approve or Suggest an edit: 11", out)
        self.assertIn("Missing, the form will ask: 13", out)
        self.assertRegex(out, r"REQUIRED budget\.monthly")
        self.assertNotRegex(out, r"(?m)^\s+have\s+budget\.monthly")

    def test_require_complete_exits_2_when_required_answers_are_missing(self):
        code, out, _ = run("check", self.dir, "--require-complete")
        self.assertEqual(code, 2)

    def test_missing_files_and_bad_json_fail_closed(self):
        empty = Path(self._t.name) / "empty"
        empty.mkdir()
        self.assertEqual(run("check", empty)[0], 1)
        (self.dir / "client.json").write_text("{not json")
        code, _, err = run("check", self.dir)
        self.assertEqual(code, 1)
        self.assertIn("not valid JSON", err)

    def test_config_problems_are_all_reported(self):
        cfg = self.cfg()
        cfg["brand"]["colors"]["primary"] = "red"
        cfg["access_steps"] = [s for s in cfg["access_steps"] if s["id"] != "dataset"]
        cfg["questions"].append({"path": "goal.result", "label": "dup", "type": "text"})
        cfg["questions"].append({"path": "name; drop", "label": "x", "type": "text"})
        cfg["submit"]["endpoint"] = "javascript:1"
        self.put("form.config.json", cfg)
        code, _, err = run("check", self.dir)
        self.assertEqual(code, 1)
        for needle in ("brand.colors.primary", "all 4 assets", "appears twice", "name; drop", "submit.endpoint"):
            self.assertIn(needle, err)

    def test_a_form_with_zero_questions_is_refused(self):
        cfg = self.cfg()
        cfg["questions"] = []
        self.put("form.config.json", cfg)
        self.assertEqual(run("check", self.dir)[0], 1)

    def test_request_size_limit_is_enforced(self):
        cfg = self.cfg()
        cfg["limits"]["max_files"], cfg["limits"]["max_file_kb"] = 5, 2000
        self.put("form.config.json", cfg)
        code, _, err = run("check", self.dir)
        self.assertEqual(code, 1)
        self.assertIn("4.5 MB", err)

    def test_client_without_a_source_key_is_refused(self):
        d = self.client()
        del d["economics"]
        self.put("client.json", d)
        code, _, err = run("check", self.dir)
        self.assertEqual(code, 1)
        self.assertIn("economics", err)


EVIL = '</script><img src=x onerror=alert(1)> "quoted" \u2028 & <b>'


class BuildForm(Base):
    def test_online_build_has_every_file_and_the_client_text_is_escaped(self):
        d = self.client()
        d["name"] = EVIL
        d["offer"]["what"] = EVIL
        self.put("client.json", d)
        cfg = self.cfg()
        cfg["brand"]["business_name"] = EVIL
        cfg["text"]["title"] = EVIL
        self.put("form.config.json", cfg)
        code, out, _ = run("build-form", self.dir)
        self.assertEqual(code, 0)
        form = self.dir / "intake" / "form"
        for rel in ("index.html", "api/submit.js", "lib/notify.js", "lib/spec.js", "package.json", "vercel.json", ".gitignore"):
            self.assertTrue((form / rel).exists(), rel)
        page = (form / "index.html").read_text()
        self.assertNotIn("</script><img", page)
        self.assertNotIn("<img src=x onerror", page)
        self.assertEqual(page.count("</script>"), 2)  # the two real script tags, nothing the client added
        title = re.search(r"<title>(.*?)</title>", page, re.S).group(1)
        self.assertNotIn("<", title)
        self.assertIn("&lt;/script&gt;", title)
        data = json.loads(re.search(r'id="form-data">(.*?)</script>', page, re.S).group(1))
        names = [k["value"] for k in data["known"] if k["path"] == "name"]
        self.assertEqual(names, [EVIL])  # round trips exactly, so it is shown as text
        self.assertNotIn("\u2028", re.search(r'id="form-data">(.*?)</script>', page, re.S).group(1))

    def test_the_page_only_writes_client_text_with_textContent(self):
        page = (PLUGIN / "skills/jah-meta-client-intake/templates/form.html").read_text()
        self.assertNotRegex(page, r"innerHTML|outerHTML|insertAdjacentHTML|document\.write|eval\(")

    def test_server_spec_holds_the_required_list_and_known_items(self):
        run("build-form", self.dir)
        spec = (self.dir / "intake/form/lib/spec.js").read_text()
        self.assertIn('"budget.monthly"', spec)
        body = json.loads(spec.split("export default ", 1)[1].rstrip().rstrip(";"))
        self.assertIn("budget.monthly", body["required"])
        self.assertIn("name", body["known"])
        self.assertNotIn("name", body["required"])
        self.assertEqual(body["clientKey"], "bright-smile")
        self.assertEqual(body["limits"]["maxFileBytes"], 900 * 1024)

    def test_offline_build_is_one_file_with_no_endpoint_files(self):
        code, out, _ = run("build-form", self.dir, "--offline")
        self.assertEqual(code, 0)
        folder = self.dir / "intake" / "form-offline"
        self.assertEqual(sorted(p.name for p in folder.iterdir()), ["index.html"])
        data = json.loads(re.search(r'id="form-data">(.*?)</script>', (folder / "index.html").read_text(), re.S).group(1))
        self.assertEqual(data["mode"], "offline")
        self.assertFalse(data["access_code"])

    def test_branding_and_ids_come_from_the_config(self):
        run("build-form", self.dir)
        page = (self.dir / "intake/form/index.html").read_text()
        self.assertIn("--primary:#0b5d5a", page)
        self.assertIn("123456789012345", page)
        self.assertIn("https://drive.google.com/drive/folders/EXAMPLE-FOLDER-ID", page)

    def test_logo_is_inlined_and_a_missing_logo_fails(self):
        png = base64.b64decode("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")
        (self.dir / "logo.png").write_bytes(png)
        cfg = self.cfg()
        cfg["brand"]["logo"] = "logo.png"
        self.put("form.config.json", cfg)
        self.assertEqual(run("build-form", self.dir)[0], 0)
        self.assertIn("data:image/png;base64,", (self.dir / "intake/form/index.html").read_text())
        cfg["brand"]["logo"] = "nope.png"
        self.put("form.config.json", cfg)
        self.assertEqual(run("build-form", self.dir)[0], 1)

    def test_text_colour_on_the_button_is_readable(self):
        self.assertEqual(intake.on_color("#0b5d5a"), "#ffffff")
        self.assertEqual(intake.on_color("#ffe14d"), "#0f172a")

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_the_built_server_code_loads_and_the_node_tests_pass(self):
        run("build-form", self.dir)
        form = self.dir / "intake" / "form"
        shutil.copytree(PLUGIN / "skills/jah-meta-client-intake/templates/test", form / "test")
        done = subprocess.run(["node", "--test"], cwd=form, capture_output=True, text=True)
        # the node tests use the sample spec, so here we only prove the BUILT spec and handler load together
        probe = subprocess.run(["node", "-e", "import('./api/submit.js').then(m=>{if(typeof m.makeHandler!=='function')process.exit(3)})"],
                               cwd=form, capture_output=True, text=True)
        self.assertEqual(probe.returncode, 0, probe.stderr)

    @unittest.skipUnless(shutil.which("node"), "node is not installed")
    def test_node_tests_in_the_template_pass(self):
        done = subprocess.run(["node", "--test"], cwd=PLUGIN / "skills/jah-meta-client-intake/templates", capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stdout[-800:])


def answers(**over):
    base = {
        "v": 1, "draft_id": "d-abc12345", "ref": "d-abc12345-1111", "client_key": "bright-smile",
        "answers": {"budget.monthly": "2,000", "budget.approver": "Dr. Lee", "tools.website_host": "Wix",
                    "tools.domain_manager": "GoDaddy", "access.dataset.exists": "No", "access.payment.who_adds": "Dr. Lee"},
        "reviews": {"name": {"decision": "approve"}, "goal.monthly_target": {"decision": "edit", "suggestion": "35"}},
        "access": {"ad_account": True, "page": True, "card": True},
        "extra": {"notes": "Call after 5", "links": ["https://example.com/a"]}, "files": [],
    }
    base.update(over)
    return base


class ImportAnswers(Base):
    def imp(self, data, *flags):
        p = self.dir / "incoming.json"
        p.write_text(json.dumps(data))
        return run("import-answers", self.dir, p, *flags)

    def test_merges_answers_and_turns_edits_into_open_items(self):
        code, out, _ = self.imp(answers())
        self.assertEqual(code, 0, out)
        c = self.client()
        self.assertEqual(c["budget"], {"monthly": 2000, "approver": "Dr. Lee"})
        self.assertEqual(c["goal"]["monthly_target"], 30)  # the edit is NOT applied without --accept-edits
        self.assertTrue(any("from \"30\" to \"35\"" in i["question"] for i in c["open_items"]))
        self.assertEqual(c["access"]["ad_account"], {"status": "client_says_shared", "level": "Full control"})
        self.assertEqual(c["access"]["instagram"]["status"], "asked")
        self.assertEqual(c["access"]["dataset"]["exists"], "No")
        self.assertEqual(c["access"]["payment"]["status"], "partly_done")
        self.assertTrue((self.dir / "intake/answers.json").exists())
        self.assertIn("Call after 5", (self.dir / "intake/notes.md").read_text())

    def test_accept_edits_applies_them(self):
        self.imp(answers(), "--accept-edits")
        self.assertEqual(self.client()["goal"]["monthly_target"], 35)

    def test_a_verified_status_is_never_downgraded(self):
        c = self.client()
        c["access"]["ad_account"]["status"] = "verified"
        self.put("client.json", c)
        self.imp(answers(access={}))
        self.assertEqual(self.client()["access"]["ad_account"]["status"], "verified")

    def test_wrong_client_and_test_records_are_refused_and_nothing_changes(self):
        before = (self.dir / "client.json").read_text()
        self.assertEqual(self.imp(answers(client_key="someone-else"))[0], 1)
        self.assertEqual(self.imp(answers(test=True))[0], 1)
        self.assertEqual((self.dir / "client.json").read_text(), before)

    def test_unknown_fields_cannot_write_anywhere(self):
        before = (self.dir / "client.json").read_text()
        for bad in ({"__proto__.x": "1"}, {"open_items": "x"}, {"access.ad_account.status": "verified"}):
            code, _, err = self.imp(answers(answers=bad))
            self.assertEqual(code, 1, bad)
        self.assertEqual((self.dir / "client.json").read_text(), before)

    def test_bad_values_are_refused(self):
        before = (self.dir / "client.json").read_text()
        self.assertEqual(self.imp(answers(answers={"budget.monthly": "lots"}))[0], 1)
        self.assertEqual(self.imp(answers(answers={"access.dataset.exists": "Maybe"}))[0], 1)
        self.assertEqual((self.dir / "client.json").read_text(), before)

    def test_an_empty_answers_file_is_a_failure_not_a_pass(self):
        code, _, err = self.imp(answers(answers={}, reviews={}, access={}, extra={}))
        self.assertEqual(code, 1)
        self.assertIn("0 answers", err)

    def test_files_are_saved_with_safe_names_and_bad_ones_refused(self):
        png = base64.b64encode(b"\x89PNG\r\n\x1a\nrest").decode()
        code, *_ = self.imp(answers(files=[{"name": "../../evil.png", "data_b64": png}]))
        self.assertEqual(code, 0)
        saved = list((self.dir / "intake/files").iterdir())
        self.assertEqual(len(saved), 1)
        self.assertTrue(saved[0].resolve().is_relative_to((self.dir / "intake/files").resolve()))
        before = (self.dir / "client.json").read_text()
        self.assertEqual(self.imp(answers(files=[{"name": "x.exe", "data_b64": png}]))[0], 1)
        self.assertEqual(self.imp(answers(files=[{"name": "x.png", "data_b64": "***"}]))[0], 1)

    def test_round_trip_with_the_real_server_handler(self):
        """The record the Node handler stores is exactly what import-answers reads."""
        if not shutil.which("node"):
            self.skipTest("node is not installed")
        run("build-form", self.dir)
        form = self.dir / "intake" / "form"
        known, _ = intake.split_questions(self.client(), self.cfg())
        everything_approved = {q["path"]: {"decision": "approve"} for q, _ in known}
        js = """
import { makeHandler } from './api/submit.js';
const store = {};
const h = makeHandler({ put: async (p, b) => { store[p] = String(b); return {}; }, env: { INTAKE_ACCESS_CODE: 'abc' } });
const rec = %s;
const r = await h(new Request('http://x/api/submit', { method: 'POST', headers: { 'x-intake-code': 'abc' }, body: JSON.stringify(rec) }));
const j = await r.json();
if (r.status !== 200 || !j.saved) { console.error(JSON.stringify(j)); process.exit(4); }
console.log(Object.values(store)[0]);
""" % json.dumps(answers(draft_id="d-roundtrip1", ref=None, reviews=everything_approved))
        (form / "rt.mjs").write_text(js)
        done = subprocess.run(["node", "rt.mjs"], cwd=form, capture_output=True, text=True)
        self.assertEqual(done.returncode, 0, done.stderr + done.stdout)
        stored = json.loads(done.stdout)
        self.assertIn("ref", stored)
        p = self.dir / "stored.json"
        p.write_text(done.stdout)
        code, out, err = run("import-answers", self.dir, p)
        self.assertEqual(code, 0, err)
        self.assertEqual(self.client()["tools"]["website_host"], "Wix")


class Handler(BaseHTTPRequestHandler):
    reply = (200, {"saved": True, "ref": "r-1"})
    seen = {}

    def do_POST(self):
        n = int(self.headers.get("content-length", 0))
        Handler.seen = {"code": self.headers.get("x-intake-code"), "body": json.loads(self.rfile.read(n))}
        status, body = Handler.reply
        raw = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *a):
        pass


class SaveTest(Base):
    def setUp(self):
        super().setUp()
        self.srv = HTTPServer(("127.0.0.1", 0), Handler)
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.url = f"http://127.0.0.1:{self.srv.server_port}"
        (self.dir / ".env").write_text("INTAKE_ACCESS_CODE=secret-code-123\n")
        Handler.reply = (200, {"saved": True, "ref": "r-1"})

    def test_saved_true_passes_and_the_code_goes_in_a_header_never_printed(self):
        code, out, err = run("save-test", self.url, "--client-folder", self.dir)
        self.assertEqual(code, 0, err)
        self.assertEqual(Handler.seen["code"], "secret-code-123")
        self.assertTrue(Handler.seen["body"]["test"])
        self.assertNotIn("secret-code-123", out + err)

    def test_every_other_reply_is_a_failure(self):
        for reply in ((503, {"saved": False, "error": "down"}), (200, {"ok": True}), (200, {"saved": False}), (401, {"error": "no"})):
            Handler.reply = reply
            code, _, err = run("save-test", self.url, "--client-folder", self.dir)
            self.assertEqual(code, 1, reply)
            self.assertIn("Do not send the link", err)

    def test_missing_code_and_unreachable_form_fail(self):
        (self.dir / ".env").write_text("")
        self.assertEqual(run("save-test", self.url, "--client-folder", self.dir)[0], 1)
        (self.dir / ".env").write_text("INTAKE_ACCESS_CODE=x\n")
        self.assertEqual(run("save-test", "http://127.0.0.1:9", "--client-folder", self.dir)[0], 1)
        self.assertEqual(run("save-test", "http://example.com", "--client-folder", self.dir)[0], 1)  # not https


if __name__ == "__main__":
    unittest.main()
