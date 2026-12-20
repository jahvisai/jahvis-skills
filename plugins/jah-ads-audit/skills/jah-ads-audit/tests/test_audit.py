"""Tests for jah-ads-audit. Run: python3 -m unittest discover -s tests   (from the skill folder)
Meta is never called: every response is a made-up one."""
import io
import json
import re
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path
from unittest import mock

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import ad_rules  # noqa: E402
import audit  # noqa: E402
import metaapi as m  # noqa: E402
import pull_account as pa  # noqa: E402

TOKEN = "TESTTOKEN_abc123_not_real"


def ins(ad, spend, imp, freq=1.5, leads=None, clicks=None, adset="s1", camp="c1"):
    r = {"ad_id": ad, "ad_name": "Ad " + ad, "adset_id": adset, "adset_name": "Set " + adset, "campaign_id": camp,
         "campaign_name": "Camp " + camp, "spend": str(spend), "impressions": str(imp), "frequency": str(freq),
         "inline_link_clicks": str(clicks if clicks is not None else imp // 50)}
    if leads is not None:
        r["actions"] = [{"action_type": "lead", "value": str(leads)}, {"action_type": "link_click", "value": "5"}]
    return r


def make_raw(**over):
    raw = {
        "account": {"id": "act_1", "name": "Bright Smile Dental", "account_status": 1, "currency": "USD",
                    "timezone_name": "America/New_York", "amount_spent": "500000", "spend_cap": "0",
                    "funding_source": "123"},
        "campaigns": {"data": [{"id": "c1", "name": "Camp c1", "effective_status": "ACTIVE", "objective": "OUTCOME_LEADS"},
                               {"id": "c2", "name": "Idle campaign", "effective_status": "ACTIVE", "objective": "OUTCOME_LEADS"}]},
        "adsets": {"data": [{"id": "s1", "name": "Set s1", "campaign_id": "c1", "effective_status": "ACTIVE",
                             "optimization_goal": "OFFSITE_CONVERSIONS", "daily_budget": "1000",
                             "promoted_object": {"pixel_id": "p1", "custom_event_type": "LEAD"},
                             "learning_stage_info": {"status": "FAIL"}}]},
        "ads": {"data": [{"id": "a1", "name": "Ad a1", "adset_id": "s1", "effective_status": "ACTIVE", "created_time": "2026-11-01T00:00:00+0000"},
                         {"id": "a2", "name": "Ad a2", "adset_id": "s1", "effective_status": "DISAPPROVED", "created_time": "2026-12-01T00:00:00+0000"}]},
        "pixels": {"data": [{"id": "p1", "name": "Main pixel", "last_fired_time": "2026-12-18T10:00:00+0000"}]},
        "pages": {"data": [{"id": "pg1", "name": "Page"}]},
        "activities": {"data": [{"event_type": "update_ad_run_status"}]},
        "ins_30d_ad": {"data": [ins("a1", 300, 20000, leads=20), ins("a2", 150, 9000, leads=0), ins("a3", 40, 2000, leads=2)]},
        "ins_last7_ad": {"data": [ins("a1", 60, 4000, freq=3.4, leads=3, clicks=50)]},
        "ins_last14_ad": {"data": [ins("a1", 120, 8000, freq=4.2, leads=6, clicks=100)]},
        "ins_prev14_ad": {"data": [ins("a1", 100, 8000, freq=2.0, leads=12, clicks=240)]},
        "pixel_events": {"p1": {"data": [{"data": [{"value": "PageView", "count": 900}, {"value": "Lead", "count": 14}]}]}},
        "dates": {"today": "2026-12-19", "window_days": 30, "window": ["2026-11-19", "2026-12-18"],
                  "last14": ["2026-12-05", "2026-12-18"], "prev14": ["2026-11-21", "2026-12-04"],
                  "timezone": "America/New_York"},
    }
    raw.update(over)
    return raw


def analyze(raw, **cfg):
    base = {"goal_text": "lead", "rules": dict(ad_rules.DEFAULTS), "rules_from": {k: "t" for k in ad_rules.DEFAULTS}, "target": 20, "max_cost": 30, "kpis_found": True}
    base.update(cfg)
    return audit.analyze(raw, base, "2026-12-19")


class ReadOnlyTests(unittest.TestCase):
    def test_every_request_is_a_get_with_no_body_and_no_token_in_the_url(self):
        seen = []

        def opener(req, timeout=0):
            seen.append(req)
            body = {"data": [], "paging": {"cursors": {"after": "X"}, "next": "https://example/next?access_token=" + TOKEN}} \
                if len(seen) == 1 else {"data": []}
            return io.StringIO(json.dumps(body))

        api = m.MetaReadOnly(TOKEN, opener=opener, secret="SECRET_xyz")
        api.get("act_1/campaigns", fields="id")
        pa.pull(api, "act_1", date(2026, 12, 19))
        self.assertGreater(len(seen), 8)
        for r in seen:
            self.assertEqual(r.get_method(), "GET")
            self.assertIsNone(r.data)
            self.assertNotIn(TOKEN, r.full_url)
            self.assertNotIn("SECRET_xyz", r.full_url)
            self.assertNotIn("access_token", r.full_url)
            self.assertEqual(r.get_header("Authorization"), "Bearer " + TOKEN)
        self.assertIn("after=X", seen[1].full_url)  # paging uses the cursor, not Meta's next link

    def test_source_has_no_write_calls(self):
        for f in (SKILL / "scripts").glob("*.py"):
            src = f.read_text()
            self.assertNotRegex(src, r'method\s*=\s*["\'](?!GET)', f.name)
            self.assertNotRegex(src, r"requests\.(post|put|delete|patch)", f.name)
            self.assertNotRegex(src, r"Request\([^)]*data\s*=", f.name)
            if f.name != "metaapi.py":
                self.assertNotIn("urlopen", src, f.name)  # only metaapi.py talks to Meta
            self.assertNotIn(chr(0x2014), src, f.name)

    def test_error_text_never_shows_the_token(self):
        import urllib.error

        def opener(req, timeout=0):
            raise urllib.error.HTTPError(req.full_url, 400, "bad", {}, io.BytesIO(
                json.dumps({"error": {"code": 190, "message": "bad token " + TOKEN}}).encode()))

        out = m.MetaReadOnly(TOKEN, opener=opener, sleep=lambda s: None).get("act_1")
        self.assertNotIn(TOKEN, json.dumps(out))
        self.assertIn("[hidden]", out["error"]["message"])


class AnalysisTests(unittest.TestCase):
    def test_spend_with_no_results_is_computed_from_real_spend(self):
        n = analyze(make_raw())
        items = {i["ad_id"]: i for i in n["spend"]["items"]}
        self.assertEqual(items["a2"]["verdict"], "stop")  # 150 spent, the line is 100
        self.assertEqual(n["spend"]["spent_on_ads_with_no_results"], 150.0)
        p1 = [f for f in n["fix_list"] if f["id"] == "P1"][0]
        self.assertEqual(p1["spend_involved"], 150.0)
        self.assertEqual(p1["minutes_kind"], "estimate")

    def test_under_the_stop_line_means_wait(self):
        n = analyze(make_raw())
        v = {i["ad_id"]: i["verdict"] for i in n["spend"]["items"]}
        self.assertEqual(v["a3"], "wait")  # 40 spent on 2 results, the line is 160
        self.assertEqual(v["a1"], "keep")  # 300 / 20 results = 15, target 20

    def test_no_goal_event_means_results_are_no_data_not_zero(self):
        n = analyze(make_raw(), goal_text=None)
        self.assertIsNone(n["spend"]["total_results"])
        for i in n["spend"]["items"]:
            self.assertIsNone(i["results"])
            self.assertEqual(i["verdict"], "no data")
        self.assertFalse([f for f in n["fix_list"] if f["id"] == "P1"])
        self.assertIn("No goal event", n["spend"]["results_note"])

    def test_event_never_recorded_is_not_read_as_zero_results(self):
        raw = make_raw(ins_30d_ad={"data": [ins("a1", 300, 20000, leads=0), ins("a2", 150, 9000, leads=0)]})
        n = analyze(raw)
        self.assertIsNone(n["spend"]["total_results"])
        self.assertTrue(all(i["results"] is None for i in n["spend"]["items"]))
        self.assertIn("either no conversions or no tracking", n["spend"]["results_note"])

    def test_missing_actions_is_none(self):
        self.assertIsNone(m.action_value({"spend": "1"}, "lead"))
        self.assertEqual(m.action_value({"actions": []}, "lead"), 0.0)

    def test_without_the_first_week_an_ad_is_never_called_tired(self):
        n = analyze(make_raw())
        self.assertIn("not enough data to call it tired", n["fatigue"]["ads"][0]["verdict"])
        self.assertEqual([f["severity"] for f in n["fix_list"] if f["id"] == "A1"], ["low"])
        raw = make_raw(ins_last14_ad={"data": [ins("a1", 120, 8000, freq=4.2, leads=12, clicks=240)]})
        self.assertEqual(analyze(raw)["fatigue"]["ads"][0]["verdict"], "not tired")  # the cost did not go up enough
        raw = make_raw(ins_last14_ad={"data": [ins("a1", 5, 400, freq=9.0, leads=1)]})
        self.assertTrue(analyze(raw)["fatigue"]["ads"][0]["verdict"].startswith("no verdict"))

    def test_fatigue_uses_the_last_7_days(self):
        raw = make_raw(ins_last7_ad={"data": [ins("a1", 60, 4000, freq=2.2, leads=3)]})
        self.assertEqual(analyze(raw)["fatigue"]["ads"][0]["verdict"], "not tired")  # 4.2 over 14 days is not the rule
        raw = make_raw()
        del raw["ins_last7_ad"]  # data saved by an older version
        self.assertEqual(analyze(raw)["fatigue"]["ads"][0]["verdict"], "no data")

    def test_stop_line_is_five_times_the_target_plus_each_result(self):
        j = lambda *a, **k: audit.judge(*a, ad_rules.DEFAULTS, **k)[0]
        self.assertEqual((j(100, 0, 20), j(99, 0, 20), j(190, 3, 20)), ("stop", "wait", "stop"))
        self.assertEqual(j(500, 0, 20, days_live=2), "wait")
        self.assertEqual((j(500, None, 20), j(500, 0, None), j(500, 3, 20, target_is_own_average=True)), ("no data", "no target set", "no target set"))

    def test_a_new_ad_and_a_fresh_edit_wait(self):
        raw = make_raw()
        raw["ads"]["data"][1]["created_time"] = "2026-12-17T00:00:00+0000"
        self.assertEqual([i["verdict"] for i in analyze(raw)["spend"]["items"] if i["ad_id"] == "a2"], ["wait"])
        raw = make_raw()
        raw["adsets"]["data"][0]["learning_stage_info"]["last_sig_edit_ts"] = 1797292800  # 2026-12-15
        self.assertEqual({i["verdict"] for i in analyze(raw)["spend"]["items"]}, {"wait"})

    def test_output_says_the_rules_are_ours(self):
        md = audit.to_markdown(analyze(make_raw()))
        self.assertIn("our starting rules, not Meta's", md)
        self.assertIn("30 results in 28 days", md)
        self.assertIn("late results may be missing", md)

    def test_delivery_findings(self):
        n = analyze(make_raw())
        ids = {f["id"] for f in n["fix_list"]}
        self.assertTrue({"D1", "D2", "C1"} <= ids, ids)
        self.assertEqual(n["delivery"]["learning_limited_ad_sets"], ["Set s1"])

    def test_tracking_goal_event_missing(self):
        raw = make_raw(pixel_events={"p1": {"data": [{"data": [{"value": "PageView", "count": 900}]}]}})
        ids = {f["id"] for f in analyze(raw)["fix_list"]}
        self.assertIn("T3", ids)

    def test_unreadable_pixel_stats_is_no_data_not_a_failure_finding(self):
        raw = make_raw(pixel_events={"p1": {"error": {"message": "no permission"}}})
        n = analyze(raw)
        self.assertIsNone(n["tracking"]["events_last_7d"])
        self.assertNotIn("T3", {f["id"] for f in n["fix_list"]})

    def test_fix_list_is_ranked_high_first_with_owner_and_minutes(self):
        fl = analyze(make_raw())["fix_list"]
        self.assertEqual([f["rank"] for f in fl], list(range(1, len(fl) + 1)))
        sev = [audit.SEV[f["severity"]] for f in fl]
        self.assertEqual(sev, sorted(sev))
        for f in fl:
            self.assertIn(f["owner"], ("You", "Client"))
            self.assertIsInstance(f["minutes"], int)

    def test_empty_account_is_a_setup_only_audit(self):
        raw = make_raw(campaigns={"data": []}, adsets={"data": []}, ads={"data": []}, ins_30d_ad={"data": []},
                       ins_last14_ad={"data": []}, ins_prev14_ad={"data": []}, pixels={"data": []}, pixel_events={})
        n = analyze(raw)
        self.assertTrue(n["empty_account"])
        for k in ("structure", "spend", "fatigue", "delivery"):
            self.assertIn("not applicable", n["section_status"][k])
        self.assertIn("T1", {f["id"] for f in n["fix_list"]})
        self.assertIn("setup check only", audit.to_markdown(n))

    def test_read_error_on_one_section_says_no_data(self):
        raw = make_raw(pixels={"error": {"message": "denied"}}, pages={"error": {"message": "denied"}})
        n = analyze(raw)
        self.assertEqual(n["section_status"]["tracking"], "no data")
        self.assertIsNone(n["setup"]["pages_connected"])
        self.assertIn("pixels", n["read_errors"])
        self.assertIn("What this audit cannot see", audit.to_markdown(n))


class FilesAndExitCodes(unittest.TestCase):
    def test_writes_both_files_and_markdown_is_clean(self):
        with tempfile.TemporaryDirectory() as d:
            code, n = audit.run(make_raw(), Path(d))
            self.assertEqual(code, 0)
            md = (Path(d) / "reference" / "audit-2026-12-19.md").read_text()
            js = json.loads((Path(d) / "reference" / "numbers.json").read_text())
            self.assertEqual(js["generated"], "2026-12-19")
            self.assertNotIn(chr(0x2014), md)
            for head in ("## Ranked fix list", "## What this audit cannot see", "## 4. Spend with no results"):
                self.assertIn(head, md)

    def test_failed_core_read_writes_nothing_and_exits_1(self):
        with tempfile.TemporaryDirectory() as d, redirect_stderr(io.StringIO()) as err:
            code, n = audit.run(make_raw(ads={"error": {"message": "x"}}), Path(d))
            self.assertEqual(code, 1)
            self.assertIsNone(n)
            self.assertFalse((Path(d) / "reference").exists())
            self.assertIn("Nothing was written", err.getvalue())

    def test_kpis_json_sets_the_rules(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "kpis.json").write_text(json.dumps({"goal_event": "lead", "target_cost_per_result": 10,
                                                           "max_cost_per_result": 12, "rules": {"min_days": 4}}))
            cfg = audit.load_cfg(Path(d), None)
            self.assertEqual((cfg["goal_text"], cfg["rules"]["min_days"], cfg["max_cost"]), ("lead", 4, 12))
            self.assertEqual(audit.load_cfg(Path(d) / "none", None)["rules"], ad_rules.DEFAULTS)

    def test_old_rules_are_refused_and_nothing_is_written(self):
        with tempfile.TemporaryDirectory() as d, redirect_stderr(io.StringIO()) as err:
            (Path(d) / "kpis.json").write_text(json.dumps({"goal_event": "lead", "target_cost_per_result": 10, "rules": {"min_results": 10}}))
            self.assertEqual(audit.run(make_raw(), Path(d)), (2, None))
            self.assertEqual(audit.main(["--client", d]), 2)  # before any key is read or any pull starts
            self.assertIn("Run jah-ads-kpis again", err.getvalue())
            self.assertFalse((Path(d) / "reference").exists())

    def test_missing_key_exits_2_and_prints_names_not_values(self):
        with tempfile.TemporaryDirectory() as d, mock.patch.dict("os.environ", {}, clear=True), \
                redirect_stderr(io.StringIO()) as err:
            self.assertEqual(audit.main(["--client", d]), 2)
            self.assertIn("META_ACCESS_TOKEN", err.getvalue())

    def test_main_with_raw_folder(self):
        with tempfile.TemporaryDirectory() as d, tempfile.TemporaryDirectory() as r:
            for k, v in make_raw().items():
                (Path(r) / (k + ".json")).write_text(json.dumps(v))
            with redirect_stdout(io.StringIO()):
                self.assertEqual(audit.main(["--client", d, "--raw", r, "--goal-event", "lead"]), 0)
            self.assertTrue((Path(d) / "reference" / "numbers.json").exists())

    def test_env_file_is_read_and_token_not_printed(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / ".env").write_text('META_ACCESS_TOKEN="%s"\nMETA_AD_ACCOUNT_ID=123\n' % TOKEN)
            api, act = pa.connect(Path(d))
            self.assertEqual(act, "act_123")
            self.assertNotIn(TOKEN, repr(vars(api).get("base")))

    def test_goal_words_map_to_one_action_type(self):
        self.assertEqual(m.goal_action("Leads")[0], "lead")
        self.assertEqual(m.goal_action("sales")[0], "purchase")
        self.assertEqual(m.goal_action("offsite_conversion.custom.123")[0], "offsite_conversion.custom.123")
        self.assertIsNone(m.goal_action(None)[0])


if __name__ == "__main__":
    unittest.main()
