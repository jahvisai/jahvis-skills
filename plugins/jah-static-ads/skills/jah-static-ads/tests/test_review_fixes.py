"""Pins for the review findings. Round 1: numbers keep their unit, the pick is checked against today's brief.json, a helpful stop for a folder
made before picks existed, and a paid request is held in the ledger before it goes out. Round 2: every drawn field is checked, a number needs the word it
counts, the ledger is locked, and a failed render never leaves a launchable picture. No network, no engine, no key, no browser."""
import json
import shutil
import subprocess
import unittest
from unittest import mock

from test_rebuild import HERE, Tmp, ads, advertiser, claims, engines, idea, quiet, staged
from test_reference_first import B64_IMG, REAL_JPG, FakeIO

FOUR = ["Private member forum", "Weekly live writing sprints", "Feedback on every chapter you post", "Live writing sprints"]
GEM = {"id": "gem-1", "steps": [{"type": "model_output", "content": [{"type": "image", "data": B64_IMG}]}]}
FAL_SUB = {"request_id": "fal-77", "status_url": "https://q/status", "response_url": "https://q/result"}


class TestNumbersKeepTheirUnit(Tmp):
    def problems(self, copy, **offer):
        ws = advertiser.locate(staged(self.root, []))
        adv = advertiser.load(ws)
        adv = {**adv, "offer": {**adv["offer"], **offer}}
        return claims.problems(ws, adv, copy, "x")

    def test_a_list_count_never_lets_money_through(self):
        for head in ("Save 4 million dollars", "Save $4", "Save 4%", "Done in 4 weeks", "Save 4"):
            with self.subTest(head=head):
                self.assertTrue(any("this number" in p for p in self.problems({"headline": head, "items": FOUR})))

    def test_a_phrase_that_counts_the_list_passes(self):
        for head in ("Get all 4", "Check for *these 4*", "4 reasons to join", "4 steps"):
            with self.subTest(head=head):
                self.assertEqual(self.problems({"headline": head, "items": FOUR}), [])
        self.assertTrue(self.problems({"headline": "Get all 4", "items": FOUR[:3]}))       # three lines are not four

    def test_a_mapped_line_needs_its_number_in_the_source_line(self):
        copy = {"headline": "Write", "items": ["99% cured"], "item_sources": {"99% cured": "offers a free estimate"}}
        out = self.problems(copy, proof=["offers a free estimate"])
        self.assertTrue(any("'99%'" in p for p in out), out)
        self.assertTrue(any('the line "99% cured"' in p for p in out), out)
        # the number is true somewhere else, but not in the line it is mapped to
        out = self.problems(copy, proof=["offers a free estimate", "99% of calls answered"])
        self.assertTrue(any('the line "99% cured"' in p for p in out), out)

    def test_a_piece_cut_out_of_a_bigger_number_is_not_a_source(self):
        out = self.problems({"headline": "Write", "items": ["9% repaired"], "item_sources": {"9% repaired": "9% of leaks fixed"}}, proof=["99% of leaks fixed"])
        self.assertTrue(any("'9%'" in p for p in out), out)

    def test_a_named_source_and_a_link_do_not_replace_proof(self):
        copy = {"headline": "of writers finish", "stat": "99%", "source": "A Survey, 2026", "source_url": "https://example.org/s"}
        self.assertTrue(any("'99%'" in p for p in self.problems(copy)))
        self.assertEqual(self.problems(copy, proof=["99 percent of writers finish (A Survey, 2026)"]), [])

    def test_a_number_matches_only_with_the_same_unit_in_one_line(self):
        proof = ["99 members", "Book in 6 weeks", "$4,000 in prizes", "12k words a month"]
        for head, ok in (("99 members", True), ("99% of members", False), ("$99", False), ("6 weeks", True), ("6-week plan", True), ("6 days", False),
                         ("$4000 in prizes", True), ("$4 million in prizes", False), ("12 thousand words", True), ("12 words", False), ("12 million words", False)):
            with self.subTest(head=head):
                self.assertEqual(self.problems({"headline": head}, proof=proof) == [], ok)

    def test_a_unit_in_the_stat_label_counts(self):
        copy = {"headline": "Write", "stat": "212", "stat_label": "days"}
        self.assertTrue(self.problems(copy))
        self.assertEqual(self.problems({**copy, "stat_label": "members"}), [])


class TestEveryDrawnFieldIsChecked(Tmp):
    problems = TestNumbersKeepTheirUnit.problems

    def test_money_in_the_button_and_a_percent_in_the_left_column_fail(self):
        self.assertTrue(any("'$900'" in p for p in self.problems({"headline": "Write", "cta": "Save $900"})))
        self.assertTrue(any("'99%'" in p for p in self.problems({"headline": "Write", "compare": {"left": ["99% loss"], "right": ["Private member forum"]}})))

    def test_other_drawn_fields_and_a_brand_new_field_fail_too(self):
        for copy in ({"thread_title": "900 fans"}, {"problem_title": "900 fans"}, {"compare": {"left_title": "900 fans"}}, {"quote_by": "900 fans"},
                     {"notifications": [{"app": "900 fans"}]}, {"calendar": {"year": 2027, "month": 1, "day": 16}}, {"a_new_field": [{"deep": "900 fans"}]}):
            with self.subTest(copy=copy):
                self.assertTrue(self.problems({"headline": "Write", **copy}))

    def test_keys_that_are_never_drawn_are_skipped(self):
        self.assertEqual(self.problems({"headline": "Write", "_boost": 2, "source_url": "https://example.org/900", "callouts": [{"text": "Private member forum", "at": [0.5, 0.9]}],
                                        "calendar": {"year": 2027, "month": 1, "day": 15}}), [])

    def test_a_number_needs_the_word_it_counts(self):
        for head, line, ok in (("4 customers", "4 miles", False), ("4 miles", "4 miles", True), ("1 mile", "1 miles", True), ("4 million customers", "4 million miles", False),
                               ("4.8 out of 5", "4.8 out of 5 from 212 reviews", True), ("$4 today", "$4 off", True), ("Starts January 15 online", "January 15", True),
                               ("Starts May 15", "January 15", False)):
            with self.subTest(head=head, line=line):
                self.assertEqual(self.problems({"headline": head}, proof=[line], deadline="") == [], ok)

    def test_the_list_count_is_only_the_count(self):
        for head, ok in (("Get all 4", True), ("4 steps", True), ("Get all 4 free hours", False), ("all 4 doctors agree", False), ("4 steps, no dollars", False),
                         ("4 ways to save weeks", True), ("all 4 inches", False)):
            with self.subTest(head=head):
                self.assertEqual(self.problems({"headline": head, "items": FOUR}) == [], ok)

    def test_both_examples_plan_and_pass_the_claims_check(self):
        for name, at_least in (("trailmark", 10), ("bright-smile", 5)):
            c = self.root / name
            shutil.copytree(HERE / "example" / name, c)
            self.assertEqual(quiet(ads.main, ["plan", "--folder", str(c)])[0], 0)
            made = sorted(c.glob("creative/*/concept.json"))
            self.assertGreaterEqual(len(made), at_least)
            for p in made:
                d = json.loads(p.read_text())
                self.assertEqual(claims.problems(advertiser.locate(c), ads.facts(c), ads.drawn_copy(d), d["id"]), [])


class TestThePickIsCheckedAgainstTodaysBrief(Tmp):
    def after_plan(self, change):
        f = staged(self.root, [idea("a", "notes", "Write a book", items=["Private member forum"])])
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        p = f / "marketing" / "ads" / "2-creative" / "2026-12-23-batch" / "brief.json"
        brief = json.loads(p.read_text())
        change(brief)
        p.write_text(json.dumps(brief))
        with mock.patch.object(ads, "chrome_run", side_effect=AssertionError("the browser was started")):
            return quiet(ads.main, ["render", "--folder", str(f), "--check-only"])

    def test_a_cleared_pick_stops_render(self):
        code, out = self.after_plan(lambda b: b["ideas"][0].update(learns_from={}))
        self.assertEqual(code, 1)
        self.assertIn("a: the pick changed in brief.json. Run plan again.", out)

    def test_an_unknown_pick_stops_render(self):
        code, out = self.after_plan(lambda b: b["ideas"][0].update(learns_from={"pick": "nobody-picked-this"}))
        self.assertEqual(code, 1)
        self.assertIn("a: the pick changed in brief.json. Run plan again.", out)

    def test_an_idea_taken_out_of_the_brief_stops_render(self):
        code, out = self.after_plan(lambda b: b["ideas"][0].update(id="other"))
        self.assertEqual(code, 1)
        self.assertIn("a: its idea is no longer in brief.json. Run plan again.", out)


class TestFolderMadeBeforePicks(Tmp):
    def test_plan_names_every_idea_and_says_how_to_fix_it(self):
        (self.root / "client.json").write_text(json.dumps({"name": "Night Shift Writers", "website": "https://example.com",
                                                           "offer": {"what": "A writing community", "price": "$25", "proof": []}}))
        (self.root / "brief.json").write_text(json.dumps({"ideas": [idea("first", "notes", "Write", lf={}), idea("second", "notes", "Write more", lf={})]}))
        code, out = quiet(ads.main, ["plan", "--folder", str(self.root)])
        self.assertNotEqual(code, 0)
        self.assertIn("These ideas name no picked ad: first, second.", out)
        self.assertIn('"learns_from": {"pick": "pick-N"}', out)
        self.assertIn("Run ads.py winners", out)
        self.assertFalse((self.root / "creative").exists())


class TestSpendIsHeldFirst(Tmp):
    def go(self, chain, io, **cfg):
        return engines.generate(self.root, chain, {"GEMINI_API_KEY": "k", "FAL_KEY": "k"}, {**engines.DEFAULT_CFG, **cfg},
                                {"prompt": "a desk", "refs": [], "aspect": "9:16"}, self.root / "a.png", io, True, "idea")

    def rows(self):
        return json.loads(engines.ledger_path(self.root).read_text())

    @staticmethod
    def fal_gets(picture=REAL_JPG, status="COMPLETED"):
        def g(url):
            if url.endswith("status"):
                return status if isinstance(status, Exception) else json.dumps({"status": status}).encode()
            return json.dumps({"images": [{"url": "https://cdn/1.png"}]}).encode() if url.endswith("result") else picture
        return g

    def test_a_timeout_stays_held_stops_the_chain_and_counts_toward_the_cap(self):
        io = FakeIO(posts=[TimeoutError("timed out"), FAL_SUB], gets=self.fal_gets())
        with self.assertRaises(engines.Uncertain) as e:
            self.go(["gemini", "fal"], io)
        self.assertIn("$0.0504 was reserved", str(e.exception))
        self.assertIn("check the provider before retrying", str(e.exception))
        self.assertEqual(len(io.post_log), 1)                       # fal was never called
        self.assertEqual([r["status"] for r in self.rows()], ["uncertain"])
        again = FakeIO(posts=[GEM])
        with self.assertRaises(engines.OverCap):
            self.go(["gemini"], again, spend_cap_usd=0.06)          # just above the $0.0504 already held
        self.assertEqual(again.post_log, [])

    def test_a_400_is_released_and_the_chain_falls_through(self):
        r = self.go(["gemini", "fal"], FakeIO(posts=[engines.HttpError(400, "bad request"), FAL_SUB], gets=self.fal_gets()))
        self.assertEqual(r["engine"], "fal")
        self.assertEqual([x["status"] for x in self.rows()], ["released", "spent"])
        self.assertEqual(engines.ledger_total(self.root)["usd"], 0.08)

    def test_the_entry_is_written_before_the_request_goes_out(self):
        seen = []
        io = FakeIO(posts=[GEM])
        real = io.post
        io.post = lambda *a, **k: (seen.append(self.rows()[0]["status"]), real(*a, **k))[1]
        self.go(["gemini"], io)
        self.assertEqual(seen, ["reserved"])
        self.assertEqual(self.rows()[0]["status"], "spent")

    def test_a_server_error_or_a_lost_download_keeps_the_job_id(self):
        for gets in (self.fal_gets(picture=engines.HttpError(404)), self.fal_gets(picture=TimeoutError()), self.fal_gets(status=engines.HttpError(502))):
            engines.ledger_path(self.root).unlink(missing_ok=True)
            io = FakeIO(posts=[FAL_SUB, GEM], gets=gets)
            with self.assertRaises(engines.Uncertain) as e:
                self.go(["fal", "gemini"], io)
            self.assertIn("fal-77", str(e.exception))
            self.assertEqual((self.rows()[0]["status"], self.rows()[0]["job_id"], len(io.post_log)), ("uncertain", "fal-77", 1))
        engines.ledger_path(self.root).unlink()
        with self.assertRaises(engines.Uncertain):
            self.go(["gemini", "fal"], FakeIO(posts=[engines.HttpError(500), FAL_SUB], gets=self.fal_gets()))

    def test_a_higgsfield_timeout_holds_credits(self):
        def slow(cmd, stdin):
            raise subprocess.TimeoutExpired(cmd, 900)
        cost = (0, '{"credits": 2}', "")
        with self.assertRaises(engines.Uncertain) as e:
            self.go(["higgsfield", "gemini"], FakeIO(runs=[cost, slow], posts=[GEM]))
        self.assertIn("2 credits were reserved", str(e.exception))
        with self.assertRaises(engines.OverCap):
            self.go(["higgsfield"], FakeIO(runs=[cost]), credit_cap=3)

    def test_an_old_ledger_counts_as_spent_and_doctor_shows_uncertain_on_its_own_line(self):
        f = staged(self.root / "biz", [])
        folder = f / "marketing" / "ads"
        path = engines.ledger_path(folder)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps([{"engine": "gemini", "usd": 1.0, "credits": None}]))
        engines.settle(engines.reserve(folder, {"engine": "fal", "usd": 0.08, "credits": None}), "uncertain", "fal-77")
        engines.settle(engines.reserve(folder, {"engine": "fal", "usd": 0.5, "credits": None}), "released")
        self.assertEqual(engines.ledger_total(folder)["usd"], 1.08)
        with mock.patch.object(ads, "IO_FACTORY", lambda: FakeIO(have=())):
            code, out = quiet(ads.main, ["doctor", "--folder", str(folder)])
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertTrue(any(x.startswith("Spent so far: $1.00") for x in lines), out)
        self.assertTrue(any(x.startswith("Uncertain spend: $0.08") for x in lines), out)


class TestTheLedgerIsLocked(Tmp):
    ROW = {"engine": "gemini", "usd": 0.05, "credits": None}

    def test_a_held_lock_stops_reserve_and_settle_with_a_clear_message(self):
        held = engines.reserve(self.root, self.ROW)
        before = engines.ledger_path(self.root).read_text()
        with engines.ledger_lock(self.root), mock.patch.object(engines, "LOCK_WAIT", 0.1):
            for step in (lambda: engines.reserve(self.root, self.ROW), lambda: engines.settle(held, "spent")):
                with self.assertRaises(engines.LedgerBusy) as e:
                    step()
                self.assertIn("another run is using the spend file", str(e.exception))
        self.assertEqual(engines.ledger_path(self.root).read_text(), before)
        engines.settle(held, "spent")               # the lock was let go

    def test_two_reserves_over_the_cap_leave_one(self):
        cfg = {**engines.DEFAULT_CFG, "spend_cap_usd": 0.08}
        engines.reserve(self.root, self.ROW, cfg)
        with self.assertRaises(engines.OverCap):
            engines.reserve(self.root, self.ROW, cfg)
        self.assertEqual(engines.ledger_total(self.root)["reserved"]["rows"], 1)

    def test_the_cap_is_read_under_the_lock(self):
        real, seen = engines.ledger_total, []

        def total(client):
            with mock.patch.object(engines, "LOCK_WAIT", 0):
                try:
                    with engines.ledger_lock(client):
                        seen.append("free")
                except engines.LedgerBusy:
                    seen.append("locked")
            return real(client)
        with mock.patch.object(engines, "ledger_total", total):
            engines.reserve(self.root, self.ROW)
        self.assertEqual(seen, ["locked"])

    def test_a_crash_while_writing_leaves_the_old_ledger_whole(self):
        engines.reserve(self.root, self.ROW)
        path = engines.ledger_path(self.root)
        before = path.read_text()
        with mock.patch.object(engines.os, "replace", side_effect=RuntimeError("crash")), self.assertRaises(RuntimeError):
            engines.reserve(self.root, self.ROW)
        self.assertEqual(path.read_text(), before)
        self.assertEqual(sorted(p.name for p in path.parent.iterdir()), ["spend.json", "spend.lock"])


class TestAFailedRenderIsNotLaunchable(Tmp):
    def render(self, f, fit=1, boom=None, *flags):
        """Render with a fake browser: the page measures as fit or not, and the picture is a tiny file."""
        page = {"fit": fit, "outside": 0, "hit": [], "clash": [], "items": [], "which": "", "bg": "", "band": 1.0}
        shot = mock.Mock(side_effect=boom or (lambda html, out, w, h: out.write_bytes(b"new")))
        with mock.patch.object(ads, "measure_page", lambda *a: dict(page)), mock.patch.object(ads, "screenshot", shot), \
                mock.patch.object(ads.checks, "contrast_problems", lambda *a, **k: []), mock.patch.object(ads.brandkit, "problems", lambda *a, **k: []):
            return quiet(ads.main, ["render", "--folder", str(f), "--sizes", "4x5", *flags])

    def folder(self):
        f = staged(self.root, [idea("a", "notes", "Write a book", items=["Private member forum"])])
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        return f, self.root / "marketing/ads/2-creative/2026-12-23-batch/drafts/a"

    def test_a_failed_size_is_kept_aside_and_a_pass_clears_it(self):
        f, d = self.folder()
        self.assertEqual(self.render(f)[0], 0)
        self.assertTrue((d / "4x5.png").exists())
        code, out = self.render(f, 0)
        self.assertEqual(code, 1)
        self.assertEqual(sorted(p.name for p in d.glob("*.png")), ["4x5.failed.png"])     # the older passing picture is gone too
        self.assertIn("4x5.failed.png", out)
        self.assertIn("so you can look at it", out)
        self.assertEqual(self.render(f)[0], 0)
        self.assertEqual(sorted(p.name for p in d.glob("*.png")), ["4x5.png"])

    def test_a_claim_or_headline_problem_fails_the_picture_too(self):
        for change in (lambda c: c["copy"].update(cta="Save $900"), lambda c: c["ad"].update(headlines=["x" * 90])):
            f, d = self.folder()
            p = d / "concept.json"
            c = json.loads(p.read_text())
            change(c)
            c["copy"]["button_text"] = ""             # so the button shows copy.cta
            p.write_text(json.dumps(c))
            self.assertEqual(self.render(f)[0], 1)
            self.assertEqual([x.name for x in d.glob("*.png")], ["4x5.failed.png"])
            shutil.rmtree(d)

    def test_a_crash_or_a_check_only_run_leaves_no_half_picture(self):
        f, d = self.folder()
        self.render(f)
        self.assertEqual(self.render(f, 0, None, "--check-only")[0], 1)
        self.assertEqual([x.name for x in d.glob("*.png")], ["4x5.png"])                   # check only never touches pictures
        self.assertEqual(self.render(f, 1, RuntimeError("Chrome stopped"))[0], 1)
        self.assertEqual(list(d.glob("*.png")), [])

    def test_a_stop_before_drawing_sets_the_older_pictures_aside(self):
        f = staged(self.root, [idea(i, "notes", "Write a book", items=["Private member forum"]) for i in ("a", "b", "c")])
        self.assertEqual(quiet(ads.main, ["plan", "--folder", str(f)])[0], 0)
        drafts = self.root / "marketing/ads/2-creative/2026-12-23-batch/drafts"
        for i in "abc":
            for s in ("1x1", "4x5", "9x16"):
                (drafts / i / f"{s}.png").write_bytes(b"old")
        p = drafts.parent / "brief.json"
        brief = json.loads(p.read_text())
        brief["ideas"][0]["learns_from"] = {}
        del brief["ideas"][1]
        p.write_text(json.dumps(brief))
        names = lambda i: sorted(x.name for x in (drafts / i).glob("*.png"))
        kept = ["1x1.png", "4x5.png", "9x16.png"]
        for cmd in (["render", "--check-only"], ["brandcheck"]):          # read-only
            self.assertEqual(quiet(ads.main, [*cmd, "--folder", str(f)])[0], 1)
            self.assertEqual(names("a"), kept)
        (drafts / "a" / "4x5.failed.png").write_bytes(b"older")
        code, out = self.render(f)
        self.assertEqual(code, 1)
        for i in "ab":                                                      # both stopped ads, not only the first one
            self.assertEqual(names(i), ["1x1.failed.png", "4x5.failed.png", "9x16.failed.png"])
            self.assertIn(f"The older pictures for {i} were set aside as *.failed.png.", out)
        self.assertEqual((drafts / "a" / "4x5.failed.png").read_bytes(), b"old")
        self.assertEqual(names("c"), kept)                                  # nothing is wrong with this one

    def test_a_brand_stop_sets_the_older_pictures_aside(self):
        f, d = self.folder()
        (d / "4x5.png").write_bytes(b"old")
        with mock.patch.object(ads.brandkit, "load_brand", side_effect=ads.brandkit.BrandError("no brand colors")):
            code, out = self.render(f)
        self.assertEqual((code, [x.name for x in d.glob("*.png")]), (1, ["4x5.failed.png"]))
        self.assertIn("set aside", out)

    def test_the_sheet_and_the_launch_step_ignore_a_failed_picture(self):
        f, d = self.folder()
        for s in ("1x1", "4x5", "9x16"):
            (d / f"{s}.failed.png").write_bytes(b"x")
        for cmd in (["sheet"], ["sheet", "--variants", "a"], ["launch"]):
            code, out = quiet(ads.main, [*cmd, "--folder", str(f)])
            self.assertEqual(code, 1)
            self.assertIn("Render first", out)


if __name__ == "__main__":
    unittest.main()
