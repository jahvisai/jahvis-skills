"""Tests for the page, the saved choices and the sending. Run: python3 -m unittest discover -s tests
Nothing is ever sent: every web reply is made up."""
import base64
import io
import json
import sys
import tempfile
import unittest
import urllib.error
import urllib.parse
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
sys.path.insert(0, str(SKILL / "tests"))
import choices  # noqa: E402
import deliver  # noqa: E402
import metaapi as m  # noqa: E402
import render  # noqa: E402
import report  # noqa: E402
import weekly  # noqa: E402
from test_report import NOW, TOKEN, FakeMeta, client_folder, row  # noqa: E402

KEYS = {"RESEND_API_KEY": "resend_not_real_1", "SLACK_BOT_TOKEN": "slack_not_real_2", "REPORT_PORTAL_KEY": "portal_not_real_3",
        "REPORT_PORTAL_URL": "https://portal.example.com/hook/private_path_4"}
TODAY = date(2026, 12, 16)


class FakeWeb:
    """Answers Resend, Slack and a portal. `broken` maps a piece of an address to an error."""

    def __init__(self, broken=None, upload="https://files.slack.com/upload/v1/abc"):
        self.reqs, self.broken, self.upload = [], broken or {}, upload

    def __call__(self, req, timeout=0):
        self.reqs.append(req)
        for piece, err in self.broken.items():
            if piece in req.full_url:
                if isinstance(err, dict):
                    return io.BytesIO(json.dumps(err).encode())
                raise err
        if "getUploadURLExternal" in req.full_url:
            return io.BytesIO(json.dumps({"ok": True, "upload_url": self.upload, "file_id": "F1"}).encode())
        if "api.resend.com" in req.full_url:
            return io.BytesIO(b'{"id": "mail_1"}')
        return io.BytesIO(b'{"ok": true}')

    def to(self, piece):
        return [r for r in self.reqs if piece in r.full_url]


def http(code, text):
    return urllib.error.HTTPError("https://x", code, "x", {}, io.BytesIO(text.encode()))


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.d = client_folder(self.tmp.name, records="date\n2026-12-08\n2026-12-09\n")
        (self.d / ".env").write_text("".join("%s=%s\n" % kv for kv in KEYS.items()))
        self.make([row("a1", 300, 20000, leads=12)])

    def tearDown(self):
        self.tmp.cleanup()

    def make(self, rows):
        api = m.MetaReadOnly(TOKEN, opener=FakeMeta(rows, rows), sleep=lambda s: None)
        _, self.folder = report.run(self.d, api, "act_1", now=NOW)

    def choose(self, to="file,email,slack,plan_page,portal", *more):
        args = ["--client", str(self.d), "--to", to, "--format", "html", "--email-to", "owner@example.com,Boss@example.com",
                "--email-from", "reports@example.com", "--slack-channel", "C0123456789", *more]
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = choices.main(args)
        return code, out.getvalue() + err.getvalue()

    def go(self, web, *args):
        with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()) as err:
            code = deliver.main(["--client", str(self.d), *args], opener=web, today=TODAY)
        return code, out.getvalue() + err.getvalue()


class ChoiceTests(Base):
    def test_saved_file_holds_names_never_keys(self):
        self.assertEqual(self.choose()[0], 0)
        text = (self.d / "delivery.json").read_text()
        for v in KEYS.values():
            self.assertNotIn(v, text)
        d = json.loads(text)
        self.assertEqual((d["send_mode"], d["auto_send_turned_on"]), ("draft", None))
        self.assertEqual([p["type"] for p in d["destinations"]], ["file", "email", "slack", "plan_page", "portal"])

    def test_a_bad_choice_saves_nothing(self):
        for bad in (["--email-to", "not-an-address"], ["--slack-channel", "#general"], ["--time", "25:00"], ["--day", "someday"],
                    ["--accent", "green"], ["--logo", "../../secret.png"], ["--portal-url-env", "https://portal.example.com/x"]):
            code, _ = self.choose("email,slack,portal", *bad)
            self.assertEqual(code, 2, bad)
            self.assertFalse((self.d / "delivery.json").exists(), bad)
        self.assertEqual(self.choose("fax")[0], 2)

    def test_auto_send_needs_the_flag_and_new_choices_turn_it_off(self):
        self.choose("email", "--auto-send")
        self.assertEqual(json.loads((self.d / "delivery.json").read_text())["send_mode"], "auto")
        self.choose("email")
        self.assertEqual(json.loads((self.d / "delivery.json").read_text())["send_mode"], "draft")
        d = json.loads((self.d / "delivery.json").read_text())
        d["send_mode"] = "auto"  # typed by hand, with no date
        self.assertTrue(any("auto_send_turned_on" in p for p in choices.problems(d)))

    def test_the_template_is_valid(self):
        self.assertEqual(choices.problems(json.loads((SKILL / "templates" / "delivery.example.json").read_text())), [])


class DeliverTests(Base):
    def test_dry_run_is_the_default_and_sends_nothing(self):
        self.choose()
        web = FakeWeb()
        code, out = self.go(web)
        self.assertEqual((code, web.reqs), (0, []))
        self.assertIn("Nothing is sent", out)
        self.assertFalse((self.folder / "deliveries.json").exists())
        self.assertFalse((self.d / "reports" / "latest.json").exists())

    def test_send_reaches_every_place_once(self):
        self.choose()
        web = FakeWeb()
        code, out = self.go(web, "--send")
        self.assertEqual(code, 0, out)
        self.assertEqual((len(web.to("api.resend.com")), len(web.to("portal.example.com")), len(web.to("slack.com"))), (2, 1, 3))
        again = FakeWeb()
        code, out = self.go(again, "--send")
        self.assertEqual((code, again.reqs), (0, []))
        self.assertIn("already sent for this week", out)

    def test_email_carries_the_file_the_edited_words_and_a_once_key(self):
        self.choose("email")
        draft = self.folder / "email-draft.txt"
        draft.write_text(draft.read_text().replace("Hi,", "Hi Sam,"))
        web = FakeWeb()
        self.go(web, "--send")
        r = web.reqs[0]
        body = json.loads(r.data)
        self.assertEqual(body["to"], ["owner@example.com"])
        self.assertIn("Hi Sam,", body["text"])
        self.assertNotIn("DRAFT", body["text"] + body["subject"])
        self.assertEqual(base64.b64decode(body["attachments"][0]["content"]), (self.folder / "report.html").read_bytes())
        self.assertEqual(body["attachments"][0]["filename"], "ads-report-2026-12-07.html")
        self.assertTrue(r.get_header("Idempotency-key"))
        self.assertNotIn("urllib", r.get_header("User-agent").lower())

    def test_slack_uses_the_three_step_upload(self):
        self.choose("slack")
        web = FakeWeb()
        self.assertEqual(self.go(web, "--send")[0], 0)
        a, b, c = web.reqs
        size = (self.folder / "report.html").stat().st_size
        self.assertEqual(urllib.parse.parse_qs(a.data.decode())["length"], [str(size)])
        self.assertEqual((b.full_url, len(b.data)), (web.upload, size))
        self.assertIsNone(b.get_header("Authorization"))  # the key never goes to the upload address
        done = json.loads(c.data)
        self.assertEqual((done["channel_id"], done["files"][0]["id"]), ("C0123456789", "F1"))

    def test_slack_upload_address_must_be_slack(self):
        self.choose("slack")
        web = FakeWeb(upload="https://slack.com.evil.example/upload")
        code, out = self.go(web, "--send")
        self.assertEqual((code, len(web.reqs)), (1, 1))
        self.assertIn("not on slack.com", out)

    def test_each_place_fails_alone_and_can_be_tried_again(self):
        self.choose()
        web = FakeWeb({"completeUploadExternal": {"ok": False, "error": "not_in_channel"}, "api.resend.com": http(403, '{"message":"domain is not verified"}')})
        code, out = self.go(web, "--send")
        self.assertEqual(code, 1)
        self.assertIn("invite the app to the channel", out)
        self.assertIn("domain is not verified", out)
        self.assertIn("portal (REPORT_PORTAL_URL): sent", out)
        fixed = FakeWeb()
        self.assertEqual(self.go(fixed, "--send")[0], 0)
        self.assertEqual((len(fixed.to("api.resend.com")), len(fixed.to("portal.example.com"))), (2, 0))

    def test_a_dropped_connection_is_unknown_and_never_sent_again_by_itself(self):
        self.choose("email")
        for err in (urllib.error.URLError(TimeoutError("timed out")), http(502, "bad gateway")):
            (self.folder / "deliveries.json").unlink(missing_ok=True)
            code, out = self.go(FakeWeb({"api.resend.com": err}), "--send")
            self.assertEqual(code, 1)
            self.assertIn("UNKNOWN", out)
            web = FakeWeb()
            self.assertEqual((self.go(web, "--send")[0], web.reqs), (1, []))
        web = FakeWeb()
        self.assertEqual(self.go(web, "--send", "--retry-unknown")[0], 0)
        self.assertEqual(len(web.reqs), 2)

    def test_missing_key_fails_that_place_only(self):
        (self.d / ".env").write_text("SLACK_BOT_TOKEN=%s\n" % KEYS["SLACK_BOT_TOKEN"])
        self.choose("email,slack")
        code, out = self.go(FakeWeb(), "--send")
        self.assertEqual(code, 1)
        self.assertIn("RESEND_API_KEY is not set", out)
        self.assertIn("slack channel C0123456789: sent", out)

    def test_auto_send_works_but_holds_when_the_count_looks_broken(self):
        self.choose("email", "--auto-send")
        web = FakeWeb()
        self.assertEqual(self.go(web)[0], 0)
        self.assertEqual(len(web.reqs), 2)
        (self.folder / "deliveries.json").unlink()
        web = FakeWeb()
        self.go(web, "--dry-run")
        self.assertEqual(web.reqs, [])
        self.make([row("a1", 300, 20000, leads=0)])  # two weeks of spend and no events
        code, out = self.go(web)
        self.assertEqual((code, web.reqs), (1, []))
        self.assertIn("HELD", out)

    def test_no_key_or_private_address_is_ever_printed_or_saved(self):
        self.choose()
        leak = " ".join(KEYS.values())
        _, out = self.go(FakeWeb({"api.resend.com": http(401, leak), "slack.com": http(401, leak), "portal.example.com": http(500, leak)}), "--send")
        out += (self.folder / "deliveries.json").read_text()
        for v in KEYS.values():
            self.assertNotIn(v, out)
        self.assertNotIn("owner@example.com", out)

    def test_old_report_is_not_sent_by_accident(self):
        self.choose("email")
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(deliver.main(["--client", str(self.d), "--send"], opener=FakeWeb(), today=date(2027, 1, 20)), 2)
        self.assertIn("days ago", out.getvalue())

    def test_portal_must_be_https_and_two_runs_at_once_are_refused(self):
        (self.d / ".env").write_text("REPORT_PORTAL_URL=http://portal.example.com/x\n")
        self.choose("portal")
        code, out = self.go(FakeWeb(), "--send")
        self.assertEqual(code, 1)
        self.assertIn("https", out)
        (self.d / "reports" / ".deliver.lock").touch()
        self.assertIn("Another delivery is running", self.go(FakeWeb(), "--send")[1])

    def test_latest_json_is_client_safe(self):
        self.choose("plan_page")
        self.assertEqual(self.go(FakeWeb(), "--send")[0], 0)
        text = (self.d / "reports" / "latest.json").read_text()
        v = json.loads(text)
        self.assertEqual(v["schema"], "ads-report/1")
        self.assertEqual(v["numbers"]["results"], 12)
        for private in ("act_1", "ad_id", "numbers.json", "customer-records"):
            self.assertNotIn(private, text)


class PageTests(Base):
    def view(self):
        return render.public_view(json.loads((self.folder / "numbers.json").read_text()))

    def test_page_shows_the_parts_and_loads_nothing_from_the_web(self):
        page = (self.folder / "report.html").read_text()
        for words in ("12 leads last week at $25 each", "Cost per lead", "target $25", "Best and weakest ad", "What we change next week", "Your records show 2"):
            self.assertIn(words, page)
        for bad in ("http://", "https://", "<script", chr(0x2014)):
            self.assertNotIn(bad, page)

    def test_names_cannot_break_the_page_or_the_sheet(self):
        n = json.loads((self.folder / "numbers.json").read_text())
        n["ads"][0]["ad"] = "<img src=x onerror=1>"
        n["best_ad"] = n["ads"][0]
        self.assertNotIn("<img", render.to_html(render.public_view(n), {"detail": "full"}))
        n["ads"][0]["ad"] = "=HYPERLINK(1)"
        self.assertIn("'=HYPERLINK(1)", render.to_csv(n))

    def test_headline_for_each_case(self):
        n = json.loads((self.folder / "numbers.json").read_text())
        cases = [({"no_delivery": True}, "No ads ran"), ({"results": None}, "could not count"), ({"results": 0}, "brought no leads yet"),
                 ({"results": 3, "verdict": "no verdict (x)"}, "Too early"), ({"cost_per_result": 30.0, "verdict": "above target"}, "still inside our $40 limit"),
                 ({"cost_per_result": 50.0, "verdict": "over the maximum"}, "over our $40 limit"), ({"results": 1, "cost_per_result": 25.0}, "1 lead last week at $25.")]
        for change, words in cases:
            x = json.loads(json.dumps(n))
            x["meta"].update(change)
            self.assertIn(words, render.headline(x))

    def test_color_text_and_logo(self):
        self.assertEqual((render.readable_on("#1f4b3f"), render.readable_on("#f2b705")), ("#ffffff", "#14181b"))
        (self.d / "brand").mkdir()
        (self.d / "brand" / "logo.png").write_bytes(b"png")
        self.assertIn("data:image/png;base64,", render.to_html(self.view(), {"logo": "brand/logo.png", "accent": "red;}"}, self.d))
        self.assertEqual(render.logo_tag({"logo": ".env"}, self.d), "")

    def test_no_browser_falls_back_to_html_and_says_so(self):
        real, render.find_browser = render.find_browser, lambda: None
        try:
            path, note = render.make_file(self.folder, "pdf")
        finally:
            render.find_browser = real
        self.assertEqual(path.name, "report.html")
        self.assertIn("instead of a PDF", note)

    @unittest.skipUnless(render.find_browser(), "no Chrome, Edge or Chromium on this computer")
    def test_real_pdf(self):
        path, note = render.make_file(self.folder, "pdf")
        self.assertIsNone(note)
        self.assertTrue(path.read_bytes().startswith(b"%PDF"))

    def test_finds_the_browser_on_windows(self):
        edge = "C:\\PF\\Microsoft\\Edge\\Application\\msedge.exe"
        self.assertEqual(render.find_browser("win32", {"PROGRAMFILES": "C:\\PF"}, lambda n: None, lambda p: p == edge), edge)


class WeeklyTests(Base):
    def test_failed_report_is_never_delivered(self):
        sent = []
        with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
            self.assertEqual(weekly.main(["--client", str(self.d)], lambda a: 1, lambda a: sent.append(a) or 0), 1)
            self.assertEqual(weekly.main(["--client", str(self.d)], lambda a: 0, lambda a: sent.append(a) or 0), 0)
            self.assertEqual(sent, [])  # nothing saved yet: files only
            self.choose("email")
            self.assertEqual(weekly.main(["--client", str(self.d)], lambda a: 0, lambda a: sent.append(a) or 0), 0)
        self.assertEqual(len(sent), 1)


if __name__ == "__main__":
    unittest.main()
