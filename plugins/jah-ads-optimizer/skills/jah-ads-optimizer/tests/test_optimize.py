"""Tests for jah-ads-optimizer. Run: python3 -m unittest discover -s tests   (from the skill folder)
All inputs are made-up files. The script never touches the network."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from datetime import date
from pathlib import Path

SKILL = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(SKILL / "scripts"))
import optimize as o  # noqa: E402

TODAY = date(2026, 12, 21)
KPIS = {"goal_event": "lead", "target_cost_per_result": 25, "max_cost_per_result": 40,
        "rules": dict(o.ad_rules.DEFAULTS)}


def ad(i, spend, results, freq=1.5, created="2026-11-10", adset="s1", prior=None):
    return {"ad_id": i, "ad": "Ad " + i, "ad_set_id": adset, "ad_set": "Set " + adset, "status": "ACTIVE", "created": created,
            "spend": spend, "results": results, "frequency": freq,
            "cost_per_result": round(spend / results, 2) if results else None, "prior": prior}


def report(start, ads, sets=None, goal="lead", end=None):
    s = date.fromisoformat(start)
    end = end or date.fromordinal(s.toordinal() + 6).isoformat()
    tot = sum(a["spend"] for a in ads)
    res = sum(a["results"] or 0 for a in ads)
    return {"week": {"start": start, "end": end, "timezone": "America/New_York"}, "account": {"id": "act_1", "currency": "USD"},
            "goal": {"action_type": goal}, "meta": {"spend": tot, "results": res, "cost_per_result": round(tot / res, 2) if res else None,
                                                    "verdict": "within target", "tracking_warning": None},
            "ads": ads, "ad_sets": sets if sets is not None else []}


def sets(**kw):
    base = {"ad_set_id": "s1", "ad_set": "Set s1", "status": "ACTIVE", "daily_budget": 50.0, "learning_status": "SUCCESS",
            "spend": 700, "results": 32, "cost_per_result": 21.88}
    base.update(kw)
    return base


def make(d, reports, kpis=KPIS, changes=None, info=None):
    d = Path(d)
    for r in reports:
        (d / "reports" / r["week"]["start"]).mkdir(parents=True)
        (d / "reports" / r["week"]["start"] / "numbers.json").write_text(json.dumps(r))
    if kpis is not None:
        (d / "kpis.json").write_text(json.dumps(kpis))
    if changes is not None:
        (d / "change-log.md").write_text(changes)
    if info:
        (d / "client.json").write_text(json.dumps(info))
    return d


def build(d, today=TODAY):
    return o.build(Path(d), today)


class CallTests(unittest.TestCase):
    def calls(self, ads, changes="", prior_weeks=()):
        with tempfile.TemporaryDirectory() as d:
            make(d, list(prior_weeks) + [report("2026-12-14", ads, [sets()])], changes=changes)
            code, why, r = build(d)
            self.assertEqual(code, 0, why)
            return {a["ad_id"]: r["calls"][a["ad_id"]] for a in ads}

    def test_each_call_carries_the_number_behind_it(self):
        c = self.calls([ad("keep", 300, 20), ad("between", 400, 14), ad("stop1", 700, 10), ad("stop2", 125, 0),
                        ad("early1", 100, 4), ad("early2", 124, 0)])
        self.assertEqual(c["keep"][0], "keep")
        self.assertIn("$15.00 per result on 20 results", c["keep"][1])
        self.assertEqual(c["between"][0], "too early")
        self.assertIn("under the stop line of $650.00", c["between"][1])
        self.assertEqual(c["stop1"][0], "stop")
        self.assertIn("$700.00 spent on 10 results, at or over the stop line of $500.00", c["stop1"][1])
        self.assertEqual(c["stop2"][0], "stop")
        self.assertIn("0 results", c["stop2"][1])
        self.assertEqual(c["early1"][0], "too early")
        self.assertIn("Keep needs 20 results at $30.00 or less", c["early1"][1])
        self.assertEqual(c["early2"][0], "too early")
        self.assertIn("under the stop line of $125.00", c["early2"][1])

    def test_no_result_data_is_too_early_never_a_zero_stop(self):
        c = self.calls([ad("x", 900, None)])
        self.assertEqual(c["x"][0], "too early")
        self.assertIn("no data", c["x"][1])

    def test_new_ad_waits_3_days_even_over_the_line(self):
        c = self.calls([ad("new", 500, 0, created="2026-12-19"), ad("old", 500, 0, created="2026-12-18")])
        self.assertEqual((c["new"][0], c["old"][0]), ("too early", "stop"))
        self.assertIn("live 2 days, our rule waits 3", c["new"][1])

    def test_recent_edit_makes_it_too_early(self):
        c = self.calls([ad("a", 300, 20)], changes="2026-12-18 | Ad set Set s1: changed the audience\n")
        self.assertEqual(c["a"][0], "too early")
        self.assertIn("edited 3 days ago", c["a"][1])

    def test_launch_date_from_change_log_beats_old_created_date(self):
        c = self.calls([ad("a", 300, 20)], changes="2026-12-19 | turned on Ad a again\n")
        self.assertEqual(c["a"][0], "too early")

    def tired_weeks(self, first_clicks=200, spend_now=300, freq=3.8):
        """4 weekly reports. Link CTR was 2% in the first week. Two weeks at $15, then the newest week."""
        week = lambda start, spend, clicks, f=1.5: report(start, [{**ad("a", spend, 10, freq=f, created="2026-11-24"), "impressions": 10000, "link_clicks": clicks}], [sets()])
        with tempfile.TemporaryDirectory() as d:
            make(d, [week("2026-11-23", 150, first_clicks), week("2026-11-30", 150, 190), week("2026-12-07", 150, 180), week("2026-12-14", spend_now, 150, freq)])
            return build(d)[2]["calls"]["a"]

    def test_tired_needs_all_three_signs(self):
        c = self.tired_weeks()
        self.assertEqual(c[0], "fix")
        self.assertIn("tired: each person saw it 3.8 times in 7 days, link CTR fell from 2% to 1.5%", c[1])
        self.assertEqual(self.tired_weeks(first_clicks=160)[0], "keep")  # clicks held up
        self.assertEqual(self.tired_weeks(freq=2.0)[0], "keep")          # the cost went up, alone
        self.assertEqual(self.tired_weeks(spend_now=150)[0], "keep")     # the cost did not go up

    def test_no_history_is_never_called_tired(self):
        c = self.calls([ad("a", 300, 20, freq=3.8)])["a"]
        self.assertEqual(c[0], "keep")
        self.assertIn("not enough data to call it tired", c[1])

    def test_daily_rows_leave_out_the_last_2_days(self):
        a = ad("a", 140, 0)
        a["daily"] = [{"date": "2026-12-%02d" % day, "spend": 20, "results": 0} for day in range(14, 21)]
        c = self.calls([a])["a"]  # 100 counted, under the 125 line. The 140 total is over it
        self.assertEqual(c[0], "too early")
        self.assertIn("$100.00 spent", c[1])

    def test_ads_are_added_up_over_the_reports(self):
        old = report("2026-12-07", [ad("a", 150, 10)])
        c = self.calls([ad("a", 250, 12)], prior_weeks=[old])
        self.assertEqual(c["a"][0], "keep")  # 400 / 22 = 18.18
        self.assertIn("$18.18 per result on 22 results", c["a"][1])


class BudgetTests(unittest.TestCase):
    def moves(self, set_, changes="", info=None, kpis=KPIS):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("a", 300, 20)], [set_])], kpis=kpis, changes=changes, info=info)
            code, why, r = build(d)
            self.assertEqual(code, 0, why)
            return r["moves"], r["holds"]

    def test_raise_by_the_kpis_step(self):
        mv, hold = self.moves(sets())
        self.assertEqual(len(mv), 1)
        self.assertEqual((mv[0]["old"], mv[0]["new"], mv[0]["cents"]), (50.0, 60.0, 6000))
        self.assertEqual(hold, [])

    def test_holds_with_a_reason(self):
        cases = [(sets(spend=1000), "above the target"), (sets(results=29, spend=500), "needs 30 in 28 days"), (sets(results=None), "not returned"),
                 (sets(learning_status="LEARNING"), "still learning"), (sets(daily_budget=None), "not set on this ad set")]
        for s, word in cases:
            mv, hold = self.moves(s)
            self.assertEqual(mv, [], word)
            self.assertIn(word, hold[0][1])

    def test_results_add_up_over_28_days_and_no_further(self):
        week = lambda start, n: report(start, [ad("a", 200, 8)], [sets(spend=200, results=n)])
        with tempfile.TemporaryDirectory() as d:
            make(d, [week(s, 8) for s in ("2026-11-23", "2026-11-30", "2026-12-07", "2026-12-14")])
            r = build(d)[2]
            self.assertEqual(len(r["moves"]), 1)  # 32 results in 4 weeks, 25.00 each
            self.assertIn("32 results in 4 week(s)", r["moves"][0]["why"])
        with tempfile.TemporaryDirectory() as d:  # the same 4 reports, but one is too old to count
            make(d, [week(s, 8) for s in ("2026-11-02", "2026-11-30", "2026-12-07", "2026-12-14")])
            r = build(d)[2]
            self.assertEqual(r["moves"], [])
            self.assertIn("24 results", r["holds"][0][1])

    def test_old_rules_are_refused_and_nothing_is_written(self):
        old = {**KPIS, "rules": {"min_results": 10, "stop_spend_multiple": 2, "scale_step_pct": 20, "scale_every_days": 7}}
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("a", 300, 20)], [sets()])], kpis=old)
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(o.main(["--client", d, "--today", "2026-12-21"]), 2)
            self.assertIn("Run jah-ads-kpis again", err.getvalue())
            self.assertFalse((Path(d) / "decisions").exists())

    def test_a_missing_rule_uses_our_default_and_says_so(self):
        k = json.loads(json.dumps(KPIS))
        del k["rules"]["scale_min_results"]
        mv, hold = self.moves(sets(results=20, spend=400), kpis=k)
        self.assertEqual(mv, [])
        self.assertIn("needs 30", hold[0][1])

    def test_metas_own_edit_date_also_holds_a_raise(self):
        mv, hold = self.moves(sets(last_significant_edit="2026-12-18"))
        self.assertEqual(mv, [])
        self.assertIn("last change 2026-12-18", hold[0][1])

    def test_waits_after_a_recent_change(self):
        mv, hold = self.moves(sets(), changes="2026-12-19 | Set s1 budget raised\n")
        self.assertEqual(mv, [])
        self.assertIn("rule waits 7", hold[0][1])

    def test_no_scale_rule_means_no_move(self):
        k = json.loads(json.dumps(KPIS))
        del k["rules"]["scale_step_pct"]
        mv, hold = self.moves(sets(), kpis=k)
        self.assertEqual(mv, [])
        self.assertIn("no scale_step_pct", hold[0][1])

    def test_monthly_budget_caps_the_raise(self):
        mv, hold = self.moves(sets(), info={"budget": {"monthly": 1500}})
        self.assertEqual(mv, [])
        self.assertIn("monthly budget", hold[0][1])
        mv, hold = self.moves(sets(), info={"budget": {"monthly": 2500}})
        self.assertEqual(len(mv), 1)

    def test_paused_ad_sets_are_left_alone(self):
        mv, hold = self.moves(sets(status="PAUSED"))
        self.assertEqual((mv, hold), ([], []))


def steps(spend=1000.0, views=50000, clicks=600, pages=480, results=40, **kw):
    """One week of one ad set. Before: CPM 20, link CTR 1.2%, 80% of pages open, 8.3% become a lead, 25.00 each."""
    return sets(spend=spend, impressions=views, link_clicks=clicks, landing_page_views=pages, results=results,
                cost_per_result=round(spend / results, 2) if results else None, **kw)


def ad_steps(i, part=1.0, **kw):
    s = steps(**kw)
    a = ad(i, s["spend"] * part, s["results"] * part if s["results"] is not None else None, freq=kw.get("frequency", 1.5))
    a.update({k: s[k] * part for k in ("impressions", "link_clicks", "landing_page_views")})
    return a


class LevelTests(unittest.TestCase):
    """What broke, and which level to change. One test for each branch."""

    def run_one(self, this_week, before=None, ads_now=None, ads_before=None, changes="", kpis=KPIS, **extra):
        with tempfile.TemporaryDirectory() as d:
            a = report("2026-12-07", ads_before or [ad_steps("a")], [before or steps()])
            b = report("2026-12-14", ads_now or [ad_steps("a")], [this_week])
            for key, val in extra.items():
                (b["meta"] if key == "tracking_warning" else b)[key] = val
            make(d, [a, b], changes=changes, kpis=kpis)
            code, why, r = build(d)
            self.assertEqual(code, 0, why)
            return r

    def level(self, this_week, **kw):
        r = self.run_one(this_week, **kw)
        return r["set_calls"]["s1"][0], r["set_calls"]["s1"][1], r

    def test_leave_it_when_the_cost_is_fine(self):
        lv, why, _ = self.level(steps())
        self.assertEqual(lv, "none")
        self.assertIn("at or under the target", why)

    def test_price_to_be_seen_means_the_ad_set(self):
        lv, why, _ = self.level(steps(views=25000, clicks=300, pages=240, results=20))
        self.assertEqual(lv, "ad set")
        self.assertIn("from $20.00 to $40.00", why)

    def test_fewer_clicks_means_the_ad(self):
        lv, why, _ = self.level(steps(clicks=300, pages=240, results=20))
        self.assertEqual(lv, "ad")
        self.assertIn("link CTR) went from 1.2% to 0.6%", why)

    def test_page_not_opening_means_the_page(self):
        lv, why, _ = self.level(steps(pages=240, results=20))
        self.assertEqual(lv, "page")
        self.assertIn("from 80% to 40%", why)

    def test_fewer_finishing_the_form_means_the_page(self):
        lv, why, _ = self.level(steps(results=20))
        self.assertEqual(lv, "page")
        self.assertIn("conversion rate", why)

    def test_the_step_that_moved_most_is_the_cause_and_a_tie_goes_to_the_earlier_one(self):
        big = o.diagnose(steps(views=38000, clicks=230, pages=184, results=15), steps())  # CPM x1.3, CTR x2
        self.assertEqual(big["cause"]["key"], "ctr")
        tie = o.diagnose(steps(clicks=300, pages=120, results=10), steps())  # CTR x2, page opening x2
        self.assertEqual(tie["cause"]["key"], "ctr")

    def test_a_small_move_or_little_data_is_never_blamed(self):
        self.assertIsNone(o.diagnose(steps(clicks=520, pages=416, results=35), steps())["cause"])
        little = o.diagnose(steps(spend=20, views=900, clicks=3, pages=1, results=0), steps())
        self.assertIsNone(little["cause"])
        self.assertEqual({s["state"] for s in little["steps"]}, {"not enough data"})

    def test_no_page_view_data_still_judges_the_rest(self):
        d = o.diagnose(steps(clicks=300, pages=None, results=20), steps(pages=None))
        self.assertEqual((d["cause"]["key"], d["steps"][2]["state"]), ("ctr", "not enough data"))

    def test_old_report_files_without_the_new_numbers_do_not_crash(self):
        r = self.run_one(sets(), before=sets(), ads_now=[ad("a", 700, 32)], ads_before=[ad("a", 700, 32)])
        self.assertEqual(r["set_calls"]["s1"][0], "none")

    def test_tired_people_means_new_ads_first(self):
        cfg = {**KPIS["rules"], "target": 25.0, "max": 40.0}
        week = steps(results=20)
        s = {"now": o.add_up([week]), "before": o.add_up([steps()]), "newest": week, "total": o.add_up([week]), "results": 20, "cpr": 50,
             "last_edit": None, "tired": True}
        lv, why, _ = o.judge_set(s, cfg, TODAY, [], None)
        self.assertEqual(lv, "ad")
        self.assertIn("people are tired", why)
        self.assertEqual(self.level(steps(results=20, frequency=3.4))[0], "page")  # seen often, but clicks held up

    def test_learning_means_wait(self):
        lv, why, _ = self.level(steps(results=20, learning_status="LEARNING"))
        self.assertEqual(lv, "none")
        self.assertIn("still learning", why)

    def test_learning_limited_is_a_problem_only_when_the_cost_is(self):
        dear = dict(results=30, learning_status="FAIL")
        lv, why, _ = self.level(steps(**dear), before=steps(**dear))
        self.assertEqual(lv, "ad set")
        self.assertIn("learning limited", why)
        lv, why, _ = self.level(steps(learning_status="FAIL"))
        self.assertEqual(lv, "none")
        self.assertIn("not a penalty", why)

    def test_recent_edit_names_the_day_to_come_back(self):
        lv, why, _ = self.level(steps(results=20, last_significant_edit="2026-12-17"))
        self.assertEqual(lv, "none")
        self.assertIn("2026-12-24", why)

    def test_page_views_and_no_results_on_any_ad_means_the_page(self):
        z = dict(results=0)
        lv, why, r = self.level(steps(**z), before=steps(**z), ads_now=[ad_steps("a", **z)], ads_before=[ad_steps("a", **z)])
        self.assertEqual(lv, "page")
        self.assertIn("960 people saw the page open", why)
        self.assertEqual((r["calls"]["a"][0], r["levels"]["a"][0]), ("stop", "page"))  # past the stop line: still stop paying

    def test_tracking_warning_comes_first(self):
        lv, why, _ = self.level(steps(results=0), tracking_warning="Meta recorded no lead events")
        self.assertEqual(lv, "page")
        self.assertIn("tracking", why)

    def test_a_broken_page_does_not_pause_the_ad(self):
        now = dict(results=6)
        r = self.run_one(steps(**now), ads_now=[ad_steps("a", **now)], ads_before=[ad_steps("a", results=10)])
        self.assertEqual(r["calls"]["a"][0], "fix")  # 2,000 spent is over the stop line of 725, but every ad lost at the form
        self.assertIn("Not paused", r["calls"]["a"][1])
        self.assertNotIn("--status PAUSED", o.to_markdown(r))

    def test_one_bad_ad_in_a_fine_ad_set_means_the_ad(self):
        good, bad0, bad1 = ad_steps("g", 0.8), ad_steps("b", 0.2, results=10), ad_steps("b", 0.2, clicks=300, pages=240, results=10)
        r = self.run_one(steps(), ads_now=[good, bad1], ads_before=[good, bad0])
        self.assertEqual((r["calls"]["b"][0], r["levels"]["b"][0]), ("stop", "ad"))
        self.assertIn("link CTR", r["levels"]["b"][1])
        self.assertEqual(r["levels"]["g"][0], "none")

    def test_new_goal_means_a_new_campaign_and_no_verdicts(self):
        lv, why, r = self.level(steps(), goal={"action_type": "lead", "text": "lead"}, kpis={**KPIS, "goal_event": "sale"})
        self.assertEqual(lv, "campaign")
        self.assertEqual((r["calls"]["a"][0], r["moves"]), ("too early", []))
        self.assertEqual(self.level(steps(), goal={"action_type": "lead", "text": "Leads"})[0], "none")  # same goal, other spelling


class AfterTheLeadTests(unittest.TestCase):
    def judge(self, count, qualified=None, customers=None, spend=1000):
        cfg = {**o.ad_rules.DEFAULTS, "max_customer": 160, "max_qualified": 60}
        return o.after_the_lead([{"client_records": {"count": count, "qualified": qualified, "customers": customers}, "meta": {"spend": spend}}], cfg)

    def test_good_leads_and_few_customers_means_the_follow_up(self):
        lv, why = self.judge(40, 30, 2)
        self.assertEqual(lv, "follow-up")
        self.assertIn("2 of 40 leads became customers ($500.00 each)", why)
        self.assertEqual(self.judge(40, 30, 0)[0], "follow-up")

    def test_wrong_people_means_the_form(self):
        self.assertEqual(self.judge(40, 5, 1)[0], "page")

    def test_fine_or_too_few_or_no_data_means_leave_it(self):
        self.assertEqual(self.judge(40, 30, 10)[0], "none")
        self.assertEqual(self.judge(12, None, 0)[0], "none")  # 12 leads are too few to blame the follow-up
        lv, why = self.judge(40)
        self.assertEqual(lv, "none")
        self.assertIn("no data", why)


class ProofAndBatchTests(unittest.TestCase):
    def test_tiers(self):
        cfg = dict(o.ad_rules.DEFAULTS)
        self.assertEqual([o.tier(n, cfg) for n in (None, 19, 20, 29, 30)],
                         ["not returned", "not enough to keep or scale", "enough to keep, not enough to scale",
                          "enough to keep, not enough to scale", "enough to scale"])

    def test_one_batch_of_new_ads_a_week(self):
        for log, held in (("2026-12-17 | Added new ads: Reel 4 and Reel 5\n", True), ("2026-12-14 | Added new ads: Reel 4 and Reel 5\n", False), ("", False)):
            with tempfile.TemporaryDirectory() as d:
                make(d, [report("2026-12-14", [ad("a", 300, 20)], [sets()])], changes=log)
                md = o.to_markdown(build(d)[2])
                self.assertEqual("Hold these until 2026-12-24" in md, held, log)
                self.assertEqual("as this week's one batch" in md, not held, log)

    def test_rules_say_whose_they_are(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("a", 300, 20)], [sets()])], kpis={**KPIS, "target_cost_per_result": 20})
            md = o.to_markdown(build(d)[2])
            self.assertIn("Our starting rules, from kpis.json, not Meta's", md)
            self.assertIn("$100.00 with 0 results, plus $30.00 for each result. At 2 results that is $160.00", md)
            self.assertIn("late results may be missing", md)
            self.assertIn("a new ad in the ad set, or a pause of 7 days or longer", md)


class OutputTests(unittest.TestCase):
    def test_file_has_commands_gaps_and_sources(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("win", 300, 20), ad("lose", 700, 10)], [sets()])])
            with redirect_stdout(io.StringIO()):
                self.assertEqual(o.main(["--client", d, "--today", "2026-12-21"]), 0)
            md = (Path(d) / "decisions" / "2026-12-21.md").read_text()
            self.assertIn("jah-meta ad update lose --status PAUSED", md)
            self.assertIn("jah-meta adset update s1 --daily-budget 6000", md)
            self.assertNotIn("jah-meta ad update win", md)
            self.assertIn("Base: **Ad win**", md)
            self.assertEqual(md.count("Changes only:"), 2)
            self.assertIn("Meta publishes no percentage", md)
            self.assertIn("**Our starting rules, from kpis.json, not Meta's:**", md)
            self.assertNotIn(chr(0x2014), md)
            with redirect_stdout(io.StringIO()):
                self.assertEqual(o.main(["--client", d, "--check"]), 1)  # gaps remain until Claude fills them
                p = Path(d) / "decisions" / "2026-12-21.md"
                p.write_text(md.replace(o.GAP, "(filled "))
                self.assertEqual(o.main(["--client", d, "--check"]), 0)

    def test_ideas_rotate_the_one_thing_changed(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("win", 300, 20)], [sets()])])
            (Path(d) / "decisions").mkdir()
            (Path(d) / "decisions" / "2026-12-14.md").write_text("1. Changes only: hook (x)\n2. Changes only: visual (y)\n")
            code, why, r = build(d)
            self.assertEqual([v[0] for v in r["variables"]], ["offer line", "visual"])

    def test_no_winner_says_so(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("a", 20, 0, created="2026-12-18")], [])])
            code, why, r = build(d)
            self.assertIsNone(r["base"])
            self.assertIn("no winner to copy", o.to_markdown(r))

    def test_fails_closed(self):
        with tempfile.TemporaryDirectory() as d:  # no reports
            make(d, [])
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(o.main(["--client", d, "--today", "2026-12-21"]), 1)
            self.assertFalse((Path(d) / "decisions").exists())
            self.assertIn("No decisions file was written", err.getvalue())
        with tempfile.TemporaryDirectory() as d:  # old report
            make(d, [report("2026-11-02", [ad("a", 300, 20)])])
            with redirect_stderr(io.StringIO()) as err:
                self.assertEqual(o.main(["--client", d, "--today", "2026-12-21"]), 1)
            self.assertIn("days ago", err.getvalue())
            self.assertFalse((Path(d) / "decisions").exists())
        with tempfile.TemporaryDirectory() as d:  # no kpis
            make(d, [report("2026-12-14", [ad("a", 300, 20)])], kpis=None)
            with redirect_stderr(io.StringIO()):
                self.assertEqual(o.main(["--client", d, "--today", "2026-12-21"]), 2)
        with tempfile.TemporaryDirectory() as d:  # no max cost
            make(d, [report("2026-12-14", [ad("a", 300, 20)])], kpis={"goal_event": "lead", "target_cost_per_result": 25})
            with redirect_stderr(io.StringIO()):
                self.assertEqual(o.main(["--client", d, "--today", "2026-12-21"]), 2)

    def test_reports_with_another_goal_are_left_out_and_said(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-07", [ad("a", 999, 1)], goal="purchase"), report("2026-12-14", [ad("a", 300, 20)])])
            code, why, r = build(d)
            self.assertEqual(r["skipped"], 1)
            self.assertIn("counted a different result", o.to_markdown(r))
            self.assertEqual(r["calls"]["a"][0], "keep")

    def test_odd_change_log_lines_are_counted(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("a", 300, 20)])], changes="# log\nsome note without a date\n2026-12-01 | ok\n")
            code, why, r = build(d)
            self.assertEqual((r["odd"], r["changes"]), (1, 1))

    def test_paused_ads_and_ads_that_did_not_run_get_no_call_or_command(self):
        with tempfile.TemporaryDirectory() as d:
            paused = ad("p", 900, 5)
            paused["status"] = "PAUSED"
            old = report("2026-12-07", [ad("gone", 900, 2)])
            make(d, [old, report("2026-12-14", [ad("a", 300, 20), paused], [])])
            code, why, r = build(d)
            self.assertEqual(set(r["calls"]), {"a"})
            self.assertEqual(r["inactive"], 2)
            self.assertNotIn("--status PAUSED", o.to_markdown(r))

    def test_script_cannot_reach_meta_or_run_commands(self):
        src = (SKILL / "scripts" / "optimize.py").read_text()
        for bad in ("urllib", "requests", "subprocess", "os.system", "socket", "access_token"):
            self.assertNotIn(bad, src)
        self.assertNotIn(chr(0x2014), src)
        self.assertFalse((SKILL / "scripts" / "metaapi.py").exists())


if __name__ == "__main__":
    unittest.main()
