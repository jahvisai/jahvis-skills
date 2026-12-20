"""Tests for jah-ads-report. Run: python3 -m unittest discover -s tests   (from the skill folder)
Meta is never called: every response is made up."""
import io
import json
import plistlib
import subprocess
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
import metaapi as m  # noqa: E402
import report  # noqa: E402
import schedule  # noqa: E402

TOKEN = "TESTTOKEN_report_not_real"


def row(ad, spend, imp, leads=None, freq=1.4, adset="s1", camp="c1"):
    r = {"ad_id": ad, "ad_name": "Ad " + ad, "adset_id": adset, "adset_name": "Set " + adset, "campaign_id": camp,
         "campaign_name": "Camp", "spend": str(spend), "impressions": str(imp), "frequency": str(freq),
         "inline_link_clicks": str(imp // 40)}
    r["actions"] = [{"action_type": "link_click", "value": "9"}] + (
        [{"action_type": "lead", "value": str(leads)}] if leads is not None else [])
    return r


class FakeMeta:
    """Answers by path. `fail` names a path to break. Records every request."""

    def __init__(self, week_rows, prior_rows, fail=None, tz="America/New_York"):
        self.reqs, self.week_rows, self.prior_rows, self.fail, self.tz = [], week_rows, prior_rows, fail, tz

    def __call__(self, req, timeout=0):
        self.reqs.append(req)
        url = urllib.parse.urlparse(req.full_url)
        q = urllib.parse.parse_qs(url.query)
        path = url.path.split("/", 2)[2]
        if self.fail and self.fail in path:
            raise urllib.error.HTTPError(req.full_url, 400, "x", {}, io.BytesIO(
                json.dumps({"error": {"code": 100, "message": "denied " + TOKEN}}).encode()))
        if path.endswith("/insights"):
            since = json.loads(q["time_range"][0])["since"]
            body = {"data": self.week_rows if since == self.week_since else self.prior_rows}
        elif path.endswith("/ads"):
            body = {"data": [{"id": "a1", "name": "Ad a1", "effective_status": "ACTIVE", "created_time": "2026-11-20T00:00:00+0000"}]}
        elif path.endswith("/adsets"):
            body = {"data": [{"id": "s1", "name": "Set s1", "effective_status": "ACTIVE", "daily_budget": "5000",
                              "learning_stage_info": {"status": "SUCCESS"}}]}
        else:
            body = {"id": "act_1", "name": "Bright Smile Dental", "currency": "USD", "timezone_name": self.tz,
                    "account_status": 1}
        return io.StringIO(json.dumps(body))

    week_since = "2026-12-07"


def client_folder(d, kpis=None, records=None, changes=None):
    d = Path(d)
    (d / "kpis.json").write_text(json.dumps(kpis if kpis is not None else {
        "goal_event": "lead", "target_cost_per_result": 25, "max_cost_per_result": 40, "rules": dict(report.ad_rules.DEFAULTS)}))
    (d / "client.json").write_text(json.dumps({"name": "Bright Smile Dental"}))
    if records:
        (d / "customer-records.csv").write_text(records)
    if changes:
        (d / "change-log.md").write_text(changes)
    return d


NOW = date(2026, 12, 16)  # a Wednesday in the account's time zone


class WeekTests(unittest.TestCase):
    def test_last_full_monday_to_sunday(self):
        (s, e), (ps, pe) = report.week_bounds(date(2026, 12, 16))
        self.assertEqual((s.isoformat(), e.isoformat(), ps.isoformat(), pe.isoformat()),
                         ("2026-12-07", "2026-12-13", "2026-11-30", "2026-12-06"))
        self.assertEqual(report.week_bounds(date(2026, 12, 14))[0][0].isoformat(), "2026-12-07")  # on a Monday
        self.assertEqual(report.week_bounds(date(2026, 12, 13))[0][0].isoformat(), "2026-11-30")  # on the Sunday
        self.assertEqual(report.week_bounds(date(2026, 12, 20))[0][0].isoformat(), "2026-12-07")

    def test_week_start_must_be_a_monday(self):
        with self.assertRaises(ValueError):
            report.week_bounds(NOW, date(2026, 12, 8))
        self.assertEqual(report.week_bounds(NOW, date(2026, 11, 30))[0][1].isoformat(), "2026-12-06")

    def test_today_comes_from_the_account_time_zone(self):
        d, known = m.account_today("Pacific/Auckland")
        self.assertTrue(known)
        self.assertIsInstance(d, date)
        self.assertFalse(m.account_today("Not/AZone")[1])


class RunTests(unittest.TestCase):
    def go(self, d, fake, **kw):
        api = m.MetaReadOnly(TOKEN, opener=fake, sleep=lambda s: None)
        with redirect_stderr(io.StringIO()) as err:
            code, folder = report.run(Path(d), api, "act_1", now=NOW, **kw)
        return code, folder, err.getvalue()

    def test_full_run_writes_every_file_and_only_gets(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d, records="date,ad\n2026-12-08,Ad a1\n2026-12-09,Ad a1\n2026-12-10,Ad a1\n2026-12-20,Ad a1\n")
            fake = FakeMeta([row("a1", 300, 20000, leads=12)], [row("a1", 280, 18000, leads=10)])
            code, folder, err = self.go(d, fake)
            self.assertEqual(code, 0, err)
            self.assertEqual(folder.name, "2026-12-07")
            n = json.loads((folder / "numbers.json").read_text())
            self.assertEqual((n["week"]["start"], n["week"]["end"]), ("2026-12-07", "2026-12-13"))
            self.assertEqual((n["meta"]["results"], n["client_records"]["count"], n["gap"]), (12, 3, 9))
            self.assertEqual(n["meta"]["cost_per_result"], 25.0)
            self.assertEqual(n["meta"]["verdict"], "within target")
            self.assertEqual(n["ads"][0]["client_count"], 3)
            self.assertEqual(n["ad_sets"][0]["daily_budget"], 50.0)
            self.assertTrue(all(r.get_method() == "GET" and r.data is None and TOKEN not in r.full_url for r in fake.reqs))
            rep = (folder / "report.md").read_text()
            self.assertIn("Meta counted 12", rep)
            self.assertIn("Your records show 3", rep)
            self.assertLess(len(rep.split()), 150)
            em = (folder / "email-draft.txt").read_text()
            self.assertTrue(em.startswith("DRAFT. NOT SENT."))
            self.assertNotIn(chr(0x2014), rep + em)
            self.assertFalse(list(folder.glob("*.tmp")))

    def test_failed_pull_writes_nothing_and_exits_1(self):
        for broken in ("/insights", "/ads", "/adsets"):
            with tempfile.TemporaryDirectory() as d:
                client_folder(d)
                fake = FakeMeta([row("a1", 1, 100, leads=1)], [], fail=broken)
                code, folder, err = self.go(d, fake)
                self.assertEqual(code, 1, broken)
                self.assertIsNone(folder)
                self.assertFalse((Path(d) / "reports").exists(), broken)
                self.assertIn("No report was written", err)
                self.assertNotIn(TOKEN, err)

    def test_no_goal_event_or_no_kpis_exits_2_without_a_report(self):
        for kp in ({}, {"target_cost_per_result": 20}):
            with tempfile.TemporaryDirectory() as d:
                client_folder(d, kpis=kp)
                code, folder, err = self.go(d, FakeMeta([], []))
                self.assertEqual(code, 2)
                self.assertFalse((Path(d) / "reports").exists())

    def test_too_few_results_gives_no_verdict(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            code, folder, _ = self.go(d, FakeMeta([row("a1", 100, 9000, leads=3)], []))
            n = json.loads((folder / "numbers.json").read_text())
            self.assertTrue(n["meta"]["verdict"].startswith("no verdict"))
            self.assertIn("Too few to judge", (folder / "report.md").read_text())
            self.assertIn("That takes 20 leads near the target", (folder / "report.md").read_text())

    def test_no_records_file_is_no_data_never_zero(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            code, folder, _ = self.go(d, FakeMeta([row("a1", 100, 9000, leads=12)], []))
            n = json.loads((folder / "numbers.json").read_text())
            self.assertIsNone(n["client_records"]["count"])
            self.assertIsNone(n["gap"])
            self.assertIn("Your records: no data", (folder / "report.md").read_text())

    def test_stale_records_file_is_no_data(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d, records="date\n2026-11-01\n2026-11-02\n")
            code, folder, _ = self.go(d, FakeMeta([row("a1", 100, 9000, leads=12)], []))
            n = json.loads((folder / "numbers.json").read_text())
            self.assertIsNone(n["client_records"]["count"])
            self.assertIn("before this week", n["client_records"]["note"])

    def test_records_with_a_real_zero_week_count_zero(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d, records="date\n2026-12-01\n2026-12-15\n")
            code, folder, _ = self.go(d, FakeMeta([row("a1", 100, 9000, leads=12)], []))
            self.assertEqual(json.loads((folder / "numbers.json").read_text())["client_records"]["count"], 0)

    def test_bad_dates_are_counted_not_hidden(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d, records="date\n2026-12-08\nlast tuesday\n2026-13-45\n")
            code, folder, _ = self.go(d, FakeMeta([row("a1", 100, 9000, leads=12)], []))
            self.assertEqual(json.loads((folder / "numbers.json").read_text())["client_records"]["rows_skipped"], 2)

    def test_two_weeks_with_spend_and_no_events_warns_about_tracking(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            fake = FakeMeta([row("a1", 100, 9000, leads=0)], [row("a1", 100, 9000, leads=0)])
            code, folder, _ = self.go(d, fake)
            self.assertIn("Check tracking", (folder / "report.md").read_text())

    def test_no_delivery_week(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            code, folder, _ = self.go(d, FakeMeta([], [row("a1", 100, 9000, leads=5)]))
            self.assertEqual(code, 0)
            self.assertIn("No ads delivered this week", (folder / "report.md").read_text())

    def test_report_stays_under_150_words_with_many_changes(self):
        with tempfile.TemporaryDirectory() as d:
            ch = "\n".join("2026-12-0%d | Raised the budget on ad set number %d after a long review of results" % (8 + i % 2, i) for i in range(12))
            client_folder(d, changes=ch)
            rows = [row("a%d" % i, 50, 4000, leads=11) for i in range(3)]
            code, folder, _ = self.go(d, FakeMeta(rows, rows))
            self.assertLessEqual(len((folder / "report.md").read_text().split()), 150)

    def test_never_sends(self):
        for f in (SKILL / "scripts").glob("*.py"):
            src = f.read_text()
            if f.name != "deliver.py":  # the only script that can send
                for bad in ("smtplib", "sendmail", "api.resend.com", "slack.com/api", 'method="POST"', "urlopen("):
                    if not (f.name == "metaapi.py" and bad == "urlopen("):
                        self.assertNotIn(bad, src, f.name)
            self.assertNotIn(chr(0x2014), src)
        self.assertEqual(report.main(["--client", tempfile.gettempdir() + "/none-xyz"]), 2)

    def test_missing_key_exits_2(self):
        with tempfile.TemporaryDirectory() as d, redirect_stderr(io.StringIO()) as err:
            import os
            old = {k: os.environ.pop(k, None) for k in ("META_ACCESS_TOKEN", "META_AD_ACCOUNT_ID")}
            try:
                self.assertEqual(report.main(["--client", d]), 2)
            finally:
                os.environ.update({k: v for k, v in old.items() if v})
            self.assertIn("META_ACCESS_TOKEN", err.getvalue())


class NumbersTests(unittest.TestCase):
    """The rates the lessons and the optimizer read."""

    def full_row(self):
        r = row("a1", 100, 5000, leads=2)
        r["inline_link_clicks"] = "60"
        r["actions"] += [{"action_type": "landing_page_view", "value": "48"}, {"action_type": "video_view", "value": "1250"}]
        r["video_thruplay_watched_actions"] = [{"action_type": "video_view", "value": "400"}]
        r["action_values"] = [{"action_type": "purchase", "value": "300"}]
        return r

    def test_rates_by_hand(self):
        s = report.ad_stats(self.full_row(), "lead")
        self.assertEqual((s["cpm"], s["link_ctr_pct"], s["cost_per_link_click"]), (20.0, 1.2, 1.67))
        self.assertEqual((s["lpv_rate_pct"], s["conversion_rate_pct"]), (80.0, 4.17))
        self.assertEqual((s["hook_rate_pct"], s["hold_rate_pct"], s["roas"]), (25.0, 32.0, 3.0))

    def test_an_image_ad_has_no_video_rates_never_zero(self):
        s = report.ad_stats(row("a1", 100, 5000, leads=2), "lead")
        for k in ("hook_rate_pct", "hold_rate_pct", "landing_page_views", "lpv_rate_pct", "roas"):
            self.assertIsNone(s[k], k)
        self.assertEqual(s["conversion_counted_from"], "link clicks")

    def test_video_rate_ignores_the_views_of_image_ads(self):
        t = report.total_counts([self.full_row(), row("a2", 100, 5000, leads=1)], "lead")
        self.assertEqual(t["hook_rate_pct"], 25.0)
        self.assertEqual(t["impressions"], 10000)

    def test_learning_status_and_last_edit_reach_the_ad_set(self):
        self.assertEqual(report.edit_day({"last_sig_edit_ts": 1796083200}), "2026-12-01")
        self.assertIsNone(report.edit_day({"status": "LEARNING"}))
        self.assertIsNone(report.edit_day(None))
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            api = m.MetaReadOnly(TOKEN, opener=FakeMeta([row("a1", 300, 20000, leads=12)], []), sleep=lambda s: None)
            _, folder = report.run(Path(d), api, "act_1", now=NOW)
            s = json.loads((folder / "numbers.json").read_text())["ad_sets"][0]
            self.assertEqual((s["learning_status"], s["learning_in_words"], s["last_significant_edit"]), ("SUCCESS", "out of learning", None))

    def test_qualified_and_customer_columns(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d, records="date,ad,qualified,customer\n2026-12-08,x,Yes,yes\n2026-12-09,x,yes,no\n2026-12-10,x,no,\n")
            api = m.MetaReadOnly(TOKEN, opener=FakeMeta([row("a1", 300, 20000, leads=12)], []), sleep=lambda s: None)
            _, folder = report.run(Path(d), api, "act_1", now=NOW)
            c = json.loads((folder / "numbers.json").read_text())["client_records"]
            self.assertEqual((c["count"], c["qualified"], c["customers"]), (3, 2, 1))
            self.assertEqual((c["cost_per_qualified_lead"], c["cost_per_customer"]), (150.0, 300.0))

    def test_a_list_that_starts_after_the_week_is_no_data_not_zero(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "r.csv"
            f.write_text("date,qualified,customer\n2026-12-15,yes,yes\n")
            c = report.read_records(f, date(2026, 12, 7), date(2026, 12, 13), set())
            self.assertEqual((c["count"], c["qualified"], c["customers"]), (None, None, None))
            self.assertIn("after this week", c["note"])

    def test_ads_are_ranked_over_the_saved_reports(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            fake = FakeMeta([row("a1", 250, 9000, leads=10), row("a2", 65, 4000, leads=0)], [])
            api = m.MetaReadOnly(TOKEN, opener=fake, sleep=lambda s: None)
            fake.week_since = "2026-11-30"
            _, one = report.run(Path(d), api, "act_1", now=date(2026, 12, 9))
            self.assertIsNone(json.loads((one / "numbers.json").read_text())["best_ad"])
            fake.week_since = "2026-12-07"
            _, two = report.run(Path(d), api, "act_1", now=NOW)
            n = json.loads((two / "numbers.json").read_text())
            self.assertEqual((n["best_ad"]["results"], n["best_ad"]["cost_per_result"]), (20, 25.0))
            self.assertEqual((n["worst_ad"]["spend"], n["worst_ad"]["results"]), (130, 0))  # past 5 x 25 with 0
            self.assertIn("Pause", n["next_steps"][0])
            self.assertEqual(len(n["history"]), 2)
            self.assertIn("late results may be missing", (two / "report.md").read_text())

    def test_old_rules_are_refused_before_any_pull(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d, kpis={"goal_event": "lead", "target_cost_per_result": 25, "rules": {"min_results": 10, "stop_spend_multiple": 2}})
            fake = FakeMeta([row("a1", 300, 20000, leads=12)], [])
            with redirect_stderr(io.StringIO()) as err:
                code, folder = report.run(Path(d), m.MetaReadOnly(TOKEN, opener=fake, sleep=lambda s: None), "act_1", now=NOW)
            self.assertEqual((code, folder, fake.reqs), (2, None, []))
            self.assertIn("Run jah-ads-kpis again", err.getvalue())

    def test_an_ad_with_results_past_its_line_is_paused_and_one_under_it_waits(self):
        for spend, words in ((500, "It spent $500 for 10 leads. Our stop line is $500."), (499, "No ad has spent enough to judge yet")):
            with tempfile.TemporaryDirectory() as d:
                client_folder(d)
                api = m.MetaReadOnly(TOKEN, opener=FakeMeta([row("a1", spend, 20000, leads=10)], []), sleep=lambda s: None)
                _, folder = report.run(Path(d), api, "act_1", now=NOW)
                self.assertIn(words, " ".join(json.loads((folder / "numbers.json").read_text())["next_steps"]))

    def test_own_plan_and_redraw_change_words_not_numbers(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            api = m.MetaReadOnly(TOKEN, opener=FakeMeta([row("a1", 300, 20000, leads=12)], []), sleep=lambda s: None)
            _, folder = report.run(Path(d), api, "act_1", now=NOW)
            before = json.loads((folder / "numbers.json").read_text())
            (folder / "next-week.txt").write_text("- Film a new opening for the cleaning ad\n")
            with redirect_stdout(io.StringIO()):
                self.assertEqual(report.main(["--client", d, "--redraw"]), 0)
            after = json.loads((folder / "numbers.json").read_text())
            self.assertEqual(after["next_steps"], ["Film a new opening for the cleaning ad"])
            self.assertIn("Film a new opening", (folder / "report.html").read_text())
            self.assertEqual(before["meta"], after["meta"])

    def test_failed_optional_read_is_null_and_named(self):
        with tempfile.TemporaryDirectory() as d:
            client_folder(d)
            fake = FakeMeta([row("a1", 300, 20000, leads=12)], [])

            def opener(req, timeout=0):
                if "level=account" in req.full_url:
                    raise urllib.error.HTTPError(req.full_url, 400, "x", {}, io.BytesIO(b'{"error":{"code":100,"message":"no"}}'))
                return fake(req, timeout)
            code, folder = report.run(Path(d), m.MetaReadOnly(TOKEN, opener=opener, sleep=lambda s: None), "act_1", now=NOW)
            n = json.loads((folder / "numbers.json").read_text())
            self.assertEqual((code, n["meta"]["frequency"], n["optional_reads_failed"]), (0, None, ["ins_account"]))


class ScheduleTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.client = Path(self.tmp.name).resolve() / "bright-smile"
        self.client.mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def test_plist_is_monday_and_lints(self):
        data = schedule.launchd_plist(self.client, "/usr/bin/python3", 7, 0)
        p = plistlib.loads(data)
        self.assertEqual(p["StartCalendarInterval"], {"Weekday": 1, "Hour": 7, "Minute": 0})
        self.assertEqual(p["ProgramArguments"][1:], [str(Path(schedule.__file__).resolve().parent / "weekly.py"),
                                                     "--client", str(self.client)])
        f = self.client / "x.plist"
        f.write_bytes(data)
        if sys.platform == "darwin":
            r = subprocess.run(["plutil", "-lint", str(f)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout)

    def test_cron_line_add_replace_remove(self):
        label = schedule.label_for(self.client)
        line = schedule.cron_line(self.client, "/usr/bin/python3", 6, 30)
        self.assertTrue(line.startswith("30 6 * * 1 "))
        once = schedule.cron_add("0 1 * * * other-job\n", line, label)
        twice = schedule.cron_add(once, line, label)
        self.assertEqual(once, twice)  # installing twice never doubles the job
        self.assertIn("other-job", twice)
        gone = schedule.cron_remove(twice, label)
        self.assertEqual(gone, "0 1 * * * other-job\n")
        self.assertEqual(schedule.cron_remove("", label), "")

    def test_day_and_time_come_from_the_saved_choices(self):
        (self.client / "delivery.json").write_text(json.dumps({"day": "friday", "time": "06:15", "send_mode": "draft"}))
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(schedule.main(["--client", str(self.client), "--system", "Linux"]), 0)
        self.assertIn("every Friday at 06:15", out.getvalue())
        self.assertTrue(schedule.cron_line(self.client, "py", 6, 15, 5).startswith("15 6 * * 5 "))
        self.assertEqual(plistlib.loads(schedule.launchd_plist(self.client, "py", 6, 15, 0))["StartCalendarInterval"]["Weekday"], 0)

    def test_install_and_remove_on_windows_with_a_fake_schtasks(self):
        calls = []

        def fake(cmd, **kw):
            calls.append(cmd)
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(schedule.do_install("Windows", self.client, r"C:\Py\python.exe", 7, 0, runner=fake, day=1), 0)
            c = calls[0]
            self.assertEqual(c[:7], ["schtasks", "/Create", "/F", "/SC", "WEEKLY", "/D", "MON"])
            self.assertEqual(c[c.index("/ST") + 1], "07:00")
            self.assertLess(len(schedule.CMD_FILE), 40)
            body = (self.client / schedule.CMD_FILE).read_text()
            self.assertIn("weekly.py", body)
            self.assertIn('"C:\\Py\\python.exe"', body)
            self.assertEqual(schedule.do_remove("Windows", self.client, runner=fake), 0)
        self.assertEqual(calls[1][:3], ["schtasks", "/Delete", "/F"])
        self.assertFalse((self.client / schedule.CMD_FILE).exists())

    def test_two_clients_get_two_labels(self):
        other = self.client.parent / "bright-smile-2"
        self.assertNotEqual(schedule.label_for(self.client), schedule.label_for(other))

    def test_install_and_remove_on_linux_with_a_fake_crontab(self):
        store = {"tab": "0 1 * * * other-job\n"}

        def fake(cmd, **kw):
            if cmd == ["crontab", "-l"]:
                return subprocess.CompletedProcess(cmd, 0, store["tab"], "")
            store["tab"] = kw["input"]
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(schedule.do_install("Linux", self.client, "/usr/bin/python3", 7, 0, runner=fake), 0)
            self.assertIn("weekly.py", store["tab"])
            self.assertIn("other-job", store["tab"])
            self.assertEqual(schedule.do_remove("Linux", self.client, runner=fake), 0)
        self.assertEqual(store["tab"], "0 1 * * * other-job\n")

    def test_install_and_remove_on_mac_with_a_fake_launchctl(self):
        calls, plist_dir = [], self.client / "agents"

        def fake(cmd, **kw):
            calls.append(cmd[:2])
            return subprocess.CompletedProcess(cmd, 0, "", "")
        with redirect_stdout(io.StringIO()):
            self.assertEqual(schedule.do_install("Darwin", self.client, "/usr/bin/python3", 7, 0, runner=fake, plist_dir=plist_dir), 0)
            plist = plist_dir / (schedule.label_for(self.client) + ".plist")
            self.assertTrue(plist.exists())
            self.assertIn(["launchctl", "bootstrap"], calls)
            self.assertEqual(schedule.do_remove("Darwin", self.client, runner=fake, plist_dir=plist_dir), 0)
            self.assertFalse(plist.exists())

    def test_default_changes_nothing(self):
        with redirect_stdout(io.StringIO()) as out:
            self.assertEqual(schedule.main(["--client", str(self.client), "--system", "Linux"]), 0)
        self.assertIn("Nothing was changed", out.getvalue())
        self.assertFalse((self.client / "logs").exists())

    def test_bad_time_is_refused(self):
        with redirect_stderr(io.StringIO()):
            for t in ("25:00", "7", "07:75", "mon"):
                self.assertEqual(schedule.main(["--client", str(self.client), "--time", t]), 2)

    def test_failed_system_command_exits_1(self):
        def fake(cmd, **kw):
            return subprocess.CompletedProcess(cmd, 1, "", "denied")
        with redirect_stderr(io.StringIO()), redirect_stdout(io.StringIO()):
            self.assertEqual(schedule.do_install("Linux", self.client, "py", 7, 0, runner=fake), 1)


if __name__ == "__main__":
    unittest.main()
