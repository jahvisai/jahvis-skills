"""Reference-first tests: every engine and every fallback, with FAKE replies. No network, no paid call, no real Codex.

Run: python3 -m unittest discover -s tests   (from the skill folder)
"""
import base64
import struct
import zlib
import contextlib
import hashlib
import io as pyio
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import ads  # noqa: E402
import engines  # noqa: E402
import checks  # noqa: E402
import layouts  # noqa: E402
import refs  # noqa: E402
import rules  # noqa: E402

TRAILMARK = HERE / "example" / "trailmark"
REAL_JPG = (HERE / "example" / "bright-smile" / "brand" / "photos" / "front-desk.jpg").read_bytes()   # any real picture will do
B64_IMG = base64.b64encode(REAL_JPG).decode()


def have_chrome():
    try:
        ads.find_chrome()
        return True
    except ads.Fail:
        return False


class FakeIO:
    """Replaces the network and the shell. Replies are queued; a queued Exception is raised."""
    def __init__(self, posts=(), gets=None, runs=(), have=("codex",)):
        self.posts, self.runs, self.have, self.gets = list(posts), list(runs), set(have), gets or {}
        self.post_log, self.run_log, self.get_log = [], [], []

    def post(self, url, headers, body, timeout=0):
        self.post_log.append((url, headers, body))
        r = self.posts.pop(0)
        if isinstance(r, Exception):
            raise r
        return r

    def get(self, url, headers=None, timeout=0):
        self.get_log.append((url, headers))
        r = self.gets(url) if callable(self.gets) else self.gets[url]
        if isinstance(r, Exception):
            raise r
        return r

    def run(self, cmd, timeout=0, stdin=None):
        self.run_log.append((cmd, stdin))
        r = self.runs.pop(0)
        return r(cmd, stdin) if callable(r) else r

    def which(self, n):
        return "/fake/" + n if n in self.have else None

    def sleep(self, s):
        pass


def codex_writes_picture(cmd, stdin):
    """A fake Codex: finds 'save it as <path>.' in the prompt and writes a picture there."""
    path = re.search(r"save it as (\S+?)\. ", stdin).group(1)
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_bytes(REAL_JPG)
    return 0, "done", ""


def say(text, rc=1):
    return lambda cmd, stdin: (rc, text, "")


JOB = {"prompt": "a bottle on a rock", "refs": [], "aspect": "9:16"}


class Tmp(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.out = self.root / "out" / "a.png"
        self.ref = self.root / "ref.jpg"
        self.ref.write_bytes(REAL_JPG)
        patcher = mock.patch.object(Path, "home", return_value=self.root)   # never look in the real ~/.codex folder
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self):
        self.tmp.cleanup()


class TestSettingsBlock(unittest.TestCase):
    def test_ids_come_from_the_official_pages_and_old_ones_are_gone(self):
        S = engines.SETTINGS
        self.assertEqual(S["gemini"]["model"], "gemini-nano-banana-3")
        self.assertEqual(S["gemini"]["detail_model"], "gemini-3-pro-image")
        self.assertEqual(S["fal"]["model"], "fal-ai/nano-banana-2/edit")
        self.assertEqual(S["fal"]["backup_model"], "fal-ai/nano-banana-pro/edit")   # kept as the dearer backup
        self.assertEqual(S["fal"]["alt_model"], "openai/gpt-image-2.6/sunburst/edit")
        for k in ("gemini", "fal", "codex", "higgsfield"):
            self.assertTrue(any(str(v).startswith("https://") for v in S[k].values()), k)   # every engine cites its page
        text = "\n".join(p.read_text() for p in (HERE / "scripts").glob("*.py"))
        for gone in ("flux/schnell", "schnell", "gemini-2.5-flash-image", "generativelanguage.googleapis.com/v1beta/models/"):
            self.assertNotIn(gone, text, gone)

    def test_gemini_ratios_we_ask_for_are_listed_on_the_docs_page(self):
        r = engines.SETTINGS["gemini"]["ratios"]
        for want in engines.DEFAULT_CFG["gen_aspects"]:
            self.assertIn(want, r)

    def test_every_price_in_the_table_is_a_number(self):
        for m, sizes in engines.SETTINGS["gemini"]["usd_per_image"].items():
            for v in sizes.values():
                self.assertIsInstance(v, float, m)


class TestCodex(Tmp):
    def test_command_has_one_i_per_reference_and_the_prompt_goes_in_on_stdin(self):
        io = FakeIO(runs=[codex_writes_picture])
        cfg = {**engines.DEFAULT_CFG, "codex_model": "some-model"}
        engines.run_codex(cfg, {**JOB, "refs": [self.ref, self.ref]}, self.out, io)
        cmd, stdin = io.run_log[0]
        self.assertEqual(cmd[:2], ["codex", "exec"])
        self.assertEqual(cmd.count("-i"), 2)
        self.assertEqual(cmd[-1], "-")                 # a prompt after -i would be eaten as a file name
        self.assertIn("-m", cmd)
        self.assertIn("some-model", cmd)
        self.assertIn("a bottle on a rock", stdin)
        self.assertTrue(self.out.exists())

    def test_no_model_flag_unless_you_set_one(self):
        io = FakeIO(runs=[codex_writes_picture])
        engines.run_codex(engines.DEFAULT_CFG, JOB, self.out, io)
        self.assertNotIn("-m", io.run_log[0][0])

    def test_refusal_rate_limit_and_model_errors_are_told_apart(self):
        cases = [("I can't help with that: it breaks the content policy", "refusal"),
                 ("You've hit your usage limit. Try again in 3 hours", "rate_limit"),
                 ("ERROR: The 'x' model is not supported when using Codex with a ChatGPT account.", "config"),
                 ("something odd happened", "failure")]
        for text, kind in cases:
            with self.subTest(kind=kind):
                with self.assertRaises(engines.EngineError) as cm:
                    engines.run_codex(engines.DEFAULT_CFG, JOB, self.out, FakeIO(runs=[say(text)]))
                self.assertEqual(cm.exception.kind, kind)

    def test_picture_saved_in_codex_folder_is_taken_only_when_it_is_the_only_new_one(self):
        gen = self.root / ".codex" / "generated_images" / "s1"
        gen.mkdir(parents=True)

        def saves_elsewhere(n):
            def run(cmd, stdin):
                for i in range(n):
                    (gen / f"img{i}.png").write_bytes(REAL_JPG)
                return 0, "done", ""
            return run
        if True:
            engines.run_codex(engines.DEFAULT_CFG, JOB, self.out, FakeIO(runs=[saves_elsewhere(1)]))
            self.assertTrue(self.out.exists())
            self.out.unlink()
            for f in gen.glob("*"):
                f.unlink()
            with self.assertRaises(engines.EngineError) as cm:     # two new files: cannot tell whose is whose
                engines.run_codex(engines.DEFAULT_CFG, JOB, self.out, FakeIO(runs=[saves_elsewhere(2)]))
            self.assertIn("one picture at a time", str(cm.exception))


class TestGemini(Tmp):
    ENV = {"GEMINI_API_KEY": "SECRET-GEM"}

    def reply(self):
        return {"steps": [{"type": "model_output", "content": [{"type": "text", "text": "ok"}, {"type": "image", "mime_type": "image/png", "data": B64_IMG}]}]}

    def test_reference_pictures_go_in_inline_and_the_key_goes_in_a_header(self):
        io = FakeIO(posts=[self.reply()])
        meta = engines.run_gemini(self.ENV, engines.DEFAULT_CFG, {**JOB, "refs": [self.ref]}, self.out, io)
        url, headers, body = io.post_log[0]
        self.assertEqual(meta["model"], "gemini-nano-banana-3")
        self.assertEqual(url, "https://generativelanguage.googleapis.com/v1beta/interactions")
        self.assertNotIn("SECRET-GEM", url)
        self.assertEqual(headers["x-goog-api-key"], "SECRET-GEM")
        self.assertIn("Api-Revision", headers)
        self.assertEqual([p["type"] for p in body["input"]], ["text", "image"])
        self.assertEqual(body["input"][1]["data"], B64_IMG)
        self.assertEqual(body["response_format"]["aspect_ratio"], "9:16")
        self.assertEqual(self.out.read_bytes(), REAL_JPG)

    def test_the_older_candidates_reply_shape_is_read_too(self):
        io = FakeIO(posts=[{"candidates": [{"content": {"parts": [{"inlineData": {"data": B64_IMG}}]}}]}])
        engines.run_gemini(self.ENV, engines.DEFAULT_CFG, JOB, self.out, io)
        self.assertTrue(self.out.exists())

    def test_detail_model_is_used_on_request_and_priced(self):
        io = FakeIO(posts=[self.reply()])
        self.assertEqual(engines.run_gemini(self.ENV, engines.DEFAULT_CFG, JOB, self.out, io, detail=True)["model"], "gemini-3-pro-image")
        q = engines.quote("gemini", engines.DEFAULT_CFG, JOB, io, detail=True)
        self.assertAlmostEqual(q["usd"], 0.134)
        self.assertAlmostEqual(engines.quote("gemini", engines.DEFAULT_CFG, JOB, io)["usd"], 0.0504)

    def test_errors_are_sorted_into_kinds(self):
        for reply, kind in [(engines.HttpError(429, "RESOURCE_EXHAUSTED"), "rate_limit"), (engines.HttpError(403, "no"), "config"),
                            (engines.HttpError(400, "blocked by safety"), "refusal"), (engines.HttpError(500, "boom"), "failure"),
                            ({"steps": [{"type": "model_output", "content": [{"type": "text", "text": "blocked: safety"}]}]}, "refusal"),
                            ({"steps": []}, "failure")]:
            with self.subTest(kind=kind):
                with self.assertRaises(engines.EngineError) as cm:
                    engines.run_gemini(self.ENV, engines.DEFAULT_CFG, JOB, self.out, FakeIO(posts=[reply]))
                self.assertEqual(cm.exception.kind, kind)


class TestFal(Tmp):
    ENV = {"FAL_KEY": "SECRET-FAL"}

    def gets(self, status="COMPLETED", images=True):
        def g(url, headers=None):
            if url.endswith("status"):
                return json.dumps({"status": status}).encode()
            if url.endswith("result"):
                return json.dumps({"images": [{"url": "https://cdn/1.png"}] if images else []}).encode()
            return REAL_JPG
        return g

    def sub(self):
        return {"status_url": "https://q/status", "response_url": "https://q/result"}

    def test_edit_endpoint_takes_references_as_data_uris(self):
        io = FakeIO(posts=[self.sub()], gets=self.gets())
        meta = engines.run_fal(self.ENV, engines.DEFAULT_CFG, {**JOB, "refs": [self.ref]}, self.out, io)
        url, headers, body = io.post_log[0]
        self.assertEqual(meta["model"], "fal-ai/nano-banana-2/edit")
        self.assertEqual(url, "https://queue.fal.run/fal-ai/nano-banana-2/edit")
        self.assertNotIn("SECRET-FAL", url)
        self.assertEqual(headers["Authorization"], "Key SECRET-FAL")
        self.assertTrue(body["image_urls"][0].startswith("data:image/jpeg;base64,"))
        self.assertEqual((body["aspect_ratio"], body["resolution"]), ("9:16", "1K"))
        self.assertEqual(self.out.read_bytes(), REAL_JPG)

    def test_no_references_uses_the_text_endpoint(self):
        io = FakeIO(posts=[self.sub()], gets=self.gets())
        self.assertEqual(engines.run_fal(self.ENV, engines.DEFAULT_CFG, JOB, self.out, io)["model"], "fal-ai/nano-banana-2")
        self.assertNotIn("image_urls", io.post_log[0][2])

    def test_the_alternate_model_uses_its_own_field_names(self):
        io = FakeIO(posts=[self.sub()], gets=self.gets())
        cfg = {**engines.DEFAULT_CFG, "fal_model": "openai/gpt-image-2.6/sunburst/edit"}
        engines.run_fal(self.ENV, cfg, {**JOB, "refs": [self.ref]}, self.out, io)
        body = io.post_log[0][2]
        self.assertIn("image_size", body)
        self.assertEqual(body["quality"], "high")

    def test_failed_job_rate_limit_and_empty_result(self):
        for io, kind in [(FakeIO(posts=[self.sub()], gets=self.gets("FAILED")), "failure"),
                         (FakeIO(posts=[engines.HttpError(429, "")]), "rate_limit"),
                         (FakeIO(posts=[self.sub()], gets=self.gets(images=False)), "failure")]:
            with self.subTest(kind=kind), self.assertRaises(engines.EngineError) as cm:
                engines.run_fal(self.ENV, engines.DEFAULT_CFG, JOB, self.out, io)
            self.assertEqual(cm.exception.kind, kind)


class TestHiggsfield(Tmp):
    def test_command_and_reply(self):
        io = FakeIO(runs=[(0, json.dumps({"job": {"results": [{"url": "https://cdn/x.png"}]}}), "")], gets={"https://cdn/x.png": REAL_JPG}, have=("higgsfield",))
        meta = engines.run_higgsfield(engines.DEFAULT_CFG, {**JOB, "refs": [self.ref]}, self.out, io)
        cmd = io.run_log[0][0]
        self.assertEqual(cmd[:4], ["higgsfield", "generate", "create", "nano_banana_pro"])
        self.assertIn("--image-references", cmd)
        self.assertIn("--wait", cmd)
        self.assertEqual(meta["model"], "nano_banana_pro")
        self.assertTrue(self.out.exists())

    def test_price_is_read_in_credits_and_errors_are_sorted(self):
        q = engines.quote("higgsfield", engines.DEFAULT_CFG, JOB, FakeIO(runs=[(0, '{"credits": 2}', "")]))
        self.assertEqual(q["credits"], 2)
        for out, kind in [("please login first", "config"), ("not enough credits", "rate_limit"), ("blocked by moderation", "refusal")]:
            with self.subTest(kind=kind), self.assertRaises(engines.EngineError) as cm:
                engines.run_higgsfield(engines.DEFAULT_CFG, JOB, self.out, FakeIO(runs=[(1, out, "")]))
            self.assertEqual(cm.exception.kind, kind)


class TestFallbackMoneyAndCap(Tmp):
    GEM = {"steps": [{"type": "model_output", "content": [{"type": "image", "data": B64_IMG}]}]}

    def go(self, chain, io, env=None, cfg=None, yes=False, out=None):
        (out or self.out).unlink(missing_ok=True)
        return engines.generate(self.root, chain, env or {"GEMINI_API_KEY": "k", "FAL_KEY": "k"}, {**engines.DEFAULT_CFG, **(cfg or {})},
                                JOB, out or self.out, io, yes, "idea")

    def test_a_free_engine_runs_without_a_yes(self):
        r = self.go(["codex"], FakeIO(runs=[codex_writes_picture]))
        self.assertEqual(r["engine"], "codex")
        self.assertFalse(engines.ledger_path(self.root).exists())

    def test_fallback_on_refusal_goes_to_the_paid_engine_only_with_a_yes(self):
        with self.assertRaises(engines.NeedYes) as cm:
            self.go(["codex", "gemini"], FakeIO(runs=[say("I can't help with that, content policy")]))
        self.assertIn("codex: Codex refused", str(cm.exception))
        self.assertIn("$0.0504", str(cm.exception))
        self.assertFalse(self.out.exists())
        io = FakeIO(runs=[say("I can't help with that, content policy")], posts=[self.GEM])
        r = self.go(["codex", "gemini"], io, yes=True)
        self.assertEqual(r["engine"], "gemini")
        self.assertEqual(r["log"][0]["kind"], "refusal")
        self.assertEqual(engines.ledger_total(self.root)["usd"], 0.0504)

    def test_fallback_on_rate_limit_and_on_failure(self):
        for first, kind in [(say("usage limit reached, try again later"), "rate_limit"), (say("odd"), "failure")]:
            with self.subTest(kind=kind):
                r = self.go(["codex", "gemini"], FakeIO(runs=[first], posts=[self.GEM]), yes=True)
                self.assertEqual((r["engine"], r["log"][0]["kind"]), ("gemini", kind))

    def test_chain_gemini_then_fal(self):
        gets = lambda url, headers=None: (json.dumps({"status": "COMPLETED"}).encode() if url.endswith("status") else
                                          json.dumps({"images": [{"url": "https://cdn/1.png"}]}).encode() if url.endswith("result") else REAL_JPG)
        io = FakeIO(posts=[engines.HttpError(429, "quota"), {"status_url": "https://q/status", "response_url": "https://q/result"}], gets=gets)
        r = self.go(["gemini", "fal"], io, yes=True)
        self.assertEqual(r["engine"], "fal")
        self.assertEqual(r["log"][0]["kind"], "rate_limit")
        self.assertEqual(engines.ledger_total(self.root)["usd"], 0.08)     # only the engine that made a picture is charged

    def test_every_engine_failing_stops_with_every_reason(self):
        io = FakeIO(runs=[say("odd")], posts=[engines.HttpError(400, "")])      # a clear no: nothing was charged
        with self.assertRaises(engines.AllFailed) as cm:
            self.go(["codex", "gemini"], io, yes=True)
        self.assertIn("codex (failure)", str(cm.exception))
        self.assertIn("gemini (failure)", str(cm.exception))
        self.assertEqual(engines.ledger_total(self.root)["usd"], 0)        # a failed run costs nothing

    def test_spend_cap_stops_the_third_picture(self):
        cfg = {"spend_cap_usd": 0.11}
        for i in range(2):
            self.go(["gemini"], FakeIO(posts=[self.GEM]), cfg=cfg, yes=True, out=self.root / f"o{i}.png")
        with self.assertRaises(engines.OverCap):
            self.go(["gemini"], FakeIO(posts=[self.GEM]), cfg=cfg, yes=True, out=self.root / "o3.png")
        self.assertEqual(engines.ledger_total(self.root)["rows"], 2)

    def test_credit_cap_for_higgsfield(self):
        cfg = {"credit_cap": 3}
        cost = (0, '{"credits": 2}', "")
        hf_ok = (0, json.dumps({"url": "https://cdn/x.png"}), "")
        io = FakeIO(runs=[cost, hf_ok], gets={"https://cdn/x.png": REAL_JPG}, have=("higgsfield",))
        self.go(["higgsfield"], io, cfg=cfg, yes=True)
        with self.assertRaises(engines.OverCap):
            self.go(["higgsfield"], FakeIO(runs=[cost]), cfg=cfg, yes=True, out=self.root / "b.png")

    def test_no_engine_is_a_clear_stop_and_unknown_names_are_refused(self):
        with self.assertRaises(engines.AllFailed):
            self.go([], FakeIO())
        with self.assertRaises(ValueError):
            engines.build_chain({}, {"engines": ["flux"]}, FakeIO())

    def test_chain_follows_your_keys_and_your_order(self):
        io = FakeIO(have=("codex",))
        self.assertEqual(engines.build_chain({"GEMINI_API_KEY": "x"}, engines.DEFAULT_CFG, io), ["codex", "gemini"])
        self.assertEqual(engines.build_chain({"FAL_KEY": "x"}, {"engines": ["fal", "codex"]}, io), ["fal", "codex"])
        self.assertEqual(engines.build_chain({}, engines.DEFAULT_CFG, FakeIO(have=())), [])
        self.assertEqual(engines.build_chain({"GEMINI_API_KEY": "x"}, engines.DEFAULT_CFG, io, first="gemini"), ["gemini", "codex"])


class TestRefusals(Tmp):
    def client(self):
        c = self.root / "c"
        shutil.copytree(TRAILMARK, c)
        return c

    def test_an_ai_person_cannot_play_a_customer_or_staff(self):
        c = self.client()
        for role in ("customer", "patient", "owner", "founder", "dentist", "reviewer"):
            with self.subTest(role=role), self.assertRaises(rules.Refuse):
                rules.check_person(c, {"type": "ai", "role": role}, True)
        rules.check_person(c, {"type": "ai", "role": "hiker"}, True)

    def test_an_ai_person_is_refused_for_any_role_that_means_a_customer_reviewer_or_member(self):
        c = self.client()
        for role in ("happy customer", "Happy Customers", "a real client of ours", "five-star reviewer", "our members", "community member, smiling",
                     "long-time subscriber", "satisfied buyer", "team member", "co-founder", "the CEO", "new student", "case study"):
            with self.subTest(role=role), self.assertRaises(rules.Refuse) as e:
                rules.check_person(c, {"type": "ai", "role": role}, True)
            self.assertIn("REFUSED", str(e.exception))
        for role in ("hiker", "woman in her 30s on a trail", "runner", "barista", "person at a desk", ""):      # a look, not a claim about who they are
            with self.subTest(ok=role):
                rules.check_person(c, {"type": "ai", "role": role}, True)
        self.assertEqual(rules.fake_role("teamwork poster on a wall"), None)        # a whole word only, never a part of a longer word
        self.assertEqual(rules.fake_role("remember the trail"), None)

    def test_an_ai_person_tied_to_the_business_in_other_words_is_refused(self):
        c = self.client()
        for role in ("purchaser", "our patrons", "our workforce", "clientele", "a real fan", "one of your regulars", "my neighbour who uses it",
                     "satisfied shopper", "loyal follower", "a paying guest", "long-time regular"):
            with self.subTest(role=role), self.assertRaises(rules.Refuse):
                rules.check_person(c, {"type": "ai", "role": role}, True)
        with self.assertRaises(rules.Refuse):                                   # the business's own name ties the person to it
            rules.check_person(c, {"type": "ai", "role": "a Trailmark hiker"}, True, adv={"name": "Trailmark"})
        rules.check_person(c, {"type": "ai", "role": "a hiker on a ridge"}, True, adv={"name": "Trailmark"})
        self.assertIn("not the rule", rules.fake_role.__doc__)                  # the code says plainly that a word check is a net

    def test_a_real_face_needs_a_written_ok_and_for_ai_scenes_the_ok_must_say_so(self):
        c = self.client()
        with self.assertRaises(rules.Refuse):
            rules.check_person(c, {"type": "real", "name": "Pat Nobody"}, False)
        with self.assertRaises(rules.Refuse):
            rules.check_person(c, {"type": "real"}, False)
        rules.check_person(c, {"type": "real", "name": "Sam Example"}, False)       # listed in people
        rules.check_person(c, {"type": "real", "name": "Sam Example"}, True)

    def _rules(self, c, **switch):
        lines = {"ai_people": "People made from their reference photos", "consent_required": "Written OK on file before any real person is shown"}
        (c / "rules.md").write_text("## AI pictures\n\n" + "".join(f"- {lines[k]}: {'yes' if v else 'no'}\n" for k, v in switch.items()))

    def _list(self, c, *people):
        cj = json.loads((c / "client.json").read_text())
        cj["people"] = list(people)
        (c / "client.json").write_text(json.dumps(cj))

    def test_a_written_ok_file_does_not_stand_in_for_the_people_list(self):
        for required in (False, True):                                               # the hole was with the written OK rule switched on
            with self.subTest(consent_required=required):
                c = self.root / f"c{int(required)}"
                shutil.copytree(TRAILMARK, c)
                self._rules(c, consent_required=required)
                (c / "brand/references/consent/lee-unlisted.md").write_text("Lee Unlisted agrees to photos and AI-made pictures of Lee in ads, signed 2026-12-19.\n")
                for is_ai in (False, True):
                    with self.assertRaises(rules.Refuse) as e:
                        rules.check_person(c, {"type": "real", "name": "Lee Unlisted"}, is_ai)
                    self.assertIn("not listed in people", str(e.exception))
                    self.assertIn("does not stand in for the list", str(e.exception))
                self._list(c, {"name": "Lee Unlisted", "role": "owner"})
                rules.check_person(c, {"type": "real", "name": "Lee Unlisted"}, True)

    def test_no_ai_pictures_of_people_is_checked_even_when_a_written_ok_is_on_file(self):
        c = self.client()
        self._rules(c, ai_people=False, consent_required=True)
        with self.assertRaises(rules.Refuse) as e:                                   # Sam is listed and Sam's OK says AI: the rules.md switch still wins
            rules.check_person(c, {"type": "real", "name": "Sam Example"}, True)
        self.assertIn("switches off AI pictures of people", str(e.exception))
        rules.check_person(c, {"type": "real", "name": "Sam Example"}, False)        # a real photo of Sam is still fine
        self._rules(c, ai_people=False)
        with self.assertRaises(rules.Refuse):
            rules.check_person(c, {"type": "real", "name": "Sam Example"}, True)

    def test_ai_ok_false_is_checked_even_when_a_written_ok_is_on_file(self):
        c = self.client()
        self._rules(c, consent_required=True)
        self._list(c, {"name": "Sam Example", "role": "founder", "ai_ok": False})
        with self.assertRaises(rules.Refuse) as e:
            rules.check_person(c, {"type": "real", "name": "Sam Example"}, True)
        self.assertIn("ai_ok false", str(e.exception))
        rules.check_person(c, {"type": "real", "name": "Sam Example"}, False)

    def test_with_the_written_ok_rule_on_the_ok_must_be_there_and_must_say_ai(self):
        c = self.client()
        self._rules(c, consent_required=True)
        self._list(c, {"name": "Sam Example", "role": "founder"}, {"name": "Lee No-Ai", "role": "staff"}, {"name": "Kim No-Paper", "role": "staff"})
        with self.assertRaises(rules.Refuse) as e:
            rules.check_person(c, {"type": "real", "name": "Kim No-Paper"}, False)
        self.assertIn("consent/kim-no-paper.md", str(e.exception))
        (c / "brand/references/consent/lee-no-ai.md").write_text("Lee agrees to photos of Lee in ads for one year, signed 2026-12-19.\n")
        rules.check_person(c, {"type": "real", "name": "Lee No-Ai"}, False)
        with self.assertRaises(rules.Refuse) as e:
            rules.check_person(c, {"type": "real", "name": "Lee No-Ai"}, True)
        self.assertIn("does not say they agree to AI-made pictures", str(e.exception))

    def test_results_customers_and_before_after_cannot_be_asked_of_the_picture_model(self):
        for scene in ("a happy customer holding the bottle", "before and after of a stained bottle", "a patient smiling after treatment",
                      "amazing results", "weight loss transformation"):
            with self.subTest(scene=scene), self.assertRaises(rules.Refuse):
                rules.check_scene_text({"type": "scene", "scene": scene})
        rules.check_scene_text({"type": "hero", "scene": "the bottle on a granite ledge at sunrise"})

    def test_the_product_needs_a_product_reference(self):
        pack = {"photos": [{"file": "a.jpg", "kind": "place"}, {"file": "b.jpg", "kind": "product"}]}
        # only when the advertiser's rules.md says "Product only from a real photo of it: yes"
        with self.assertRaises(rules.Refuse):
            rules.check_product({"needs_product": True, "refs": ["a.jpg"]}, pack, real_only=True)
        with self.assertRaises(rules.Refuse):
            rules.check_product({"needs_product": True, "refs": []}, pack, real_only=True)
        rules.check_product({"needs_product": True, "refs": ["b.jpg"]}, pack, real_only=True)
        rules.check_product({"needs_product": False, "refs": []}, pack, real_only=True)
        rules.check_product({"needs_product": True, "refs": []}, pack)          # the default: drawn from the scene text is allowed

    def test_stat_needs_a_source_and_a_link(self):
        for copy in ({"stat": "9 in 10"}, {"stat": "9 in 10", "source": "Someone"}, {"stat": "9", "source": "x", "source_url": "http://x"}):
            with self.assertRaises(rules.Refuse):
                rules.check_claims(copy, {})
        rules.check_claims({"stat": "9", "source": "x, 2026", "source_url": "https://x.example/y"}, {})

    def test_a_customer_cannot_praise_you_in_a_drawn_chat(self):
        with self.assertRaises(rules.Refuse):
            rules.check_thread({"thread": [{"from": "them", "text": "I love it, best bottle ever"}]})
        with self.assertRaises(rules.Refuse):
            rules.check_thread({})
        rules.check_thread({"thread": [{"from": "them", "text": "Will it fit a side pocket?"}, {"from": "us", "text": "Yes, it is the best fit we make."}]})

    def test_before_after_is_real_photos_only_with_consent_and_a_policy_check(self):
        c = self.client()
        ba = json.loads((c / "brief.json").read_text())["ideas"][-1]["static_design"]["before_after"]
        good = {"photo_source": "client", "before_after": ba}
        rules.check_before_after(c, good, {})
        for change in ({"photo_source": "ai"}, {"before_after": {**ba, "policy_checked": False}}, {"before_after": {**ba, "date": ""}},
                       {"before_after": {**ba, "consent": "Nobody Known"}}):
            with self.subTest(change=list(change)), self.assertRaises(rules.Refuse):
                rules.check_before_after(c, {**good, **change}, {})
        with self.assertRaises(rules.Refuse):
            rules.check_before_after(c, good, {"rules": ["no before and after"]})

    def test_weight_loss_style_pictures_are_refused(self):
        with self.assertRaises(rules.Refuse):
            rules.check_scene_text({"type": "scene", "scene": "a slim person after a diet"})


class TestReferencePack(Tmp):
    def test_pack_lists_photos_keeps_what_you_filled_and_flags_gaps(self):
        c = self.root / "c"
        (c / "brand/references").mkdir(parents=True)
        (c / "brand/references/a.jpg").write_bytes(REAL_JPG)
        (c / "brand/references/notes.txt").write_text("not a photo")
        pack = refs.update_pack(c)
        self.assertEqual([e["file"] for e in pack["photos"]], ["brand/references/a.jpg"])
        self.assertEqual(len(refs.pack_problems(pack)), 2)           # no kind, no description
        pack["photos"][0].update(kind="product", shows="a bottle", must_stay_exact=["label"])
        (c / "brand/references/pack.json").write_text(json.dumps(pack))
        again = refs.update_pack(c)
        self.assertEqual(again["photos"][0]["shows"], "a bottle")
        self.assertEqual(refs.pack_problems(again), [])
        (c / "brand/references/a.jpg").unlink()
        self.assertEqual(refs.update_pack(c)["photos"], [])

    def test_a_person_in_a_photo_needs_a_name(self):
        pack = {"photos": [{"file": "p.jpg", "kind": "team", "shows": "Sam at the desk", "person": {"present": True, "name": ""}}]}
        self.assertTrue(any("person.name" in p for p in refs.pack_problems(pack)))

    def test_prompt_anchors_the_reference_lists_what_must_stay_and_forbids_extra_words(self):
        c = self.root / "t"
        shutil.copytree(TRAILMARK, c)
        pack = refs.load_pack(c)
        shot = {"type": "hero", "scene": "on a ledge", "refs": ["brand/references/bottle-front.jpg"], "person": {"type": "none"}}
        prompt, paths = refs.build_prompt(c, shot, pack, ratio="9:16", layout="photo")
        self.assertEqual(len(paths), 1)
        for needle in ("Image 1 is the real reference", "cream wraparound label", "No people", "Never include", "extra logos", "Tall 9:16"):
            self.assertIn(needle, prompt)
        p2, _ = refs.build_prompt(c, shot, pack, ["label text did not match the reference"], ratio="4:5", layout="photo")
        self.assertIn("The last attempt failed", p2)
        self.assertIn("4:5 portrait", p2)
        with self.assertRaises(ValueError):
            refs.build_prompt(c, {**shot, "refs": ["brand/references/nope.jpg"]}, pack)

    def test_hands_shots_never_show_a_face_and_ai_people_are_made_up(self):
        c = self.root / "t"
        shutil.copytree(TRAILMARK, c)
        pack = refs.load_pack(c)
        p, _ = refs.build_prompt(c, {"type": "hands", "scene": "", "refs": [], "person": {"type": "ai"}}, pack, layout="native")
        self.assertIn("No face", p)


class FakeResolver:
    def __init__(self, ip):
        self.ip = ip

    def __call__(self, host, port):
        return [(0, 0, 0, "", (self.ip, 0))]


PAGE = """<html><head><title>Trailmark bottle</title><meta property="og:image" content="/img/hero.jpg">
<meta property="og:description" content="A 750 ml steel bottle.">
<script type="application/ld+json">{"@type":"Product","name":"Trailmark 750","image":["/img/two.jpg"],"offers":{"@type":"Offer","price":"34.00","priceCurrency":"USD"}}</script>
</head><body><img src="/img/three.jpg" alt="x"><img src="/img/sprite.svg"><img src="data:image/gif;base64,AAA"></body></html>"""
BIG = REAL_JPG + b"\0" * 9000


class TestFromUrl(Tmp):
    def site(self, page=PAGE, robots=""):
        pages = {"https://shop.example/robots.txt": robots.encode(), "https://shop.example/p": page.encode()}
        for n in ("hero", "two", "three"):
            pages[f"https://shop.example/img/{n}.jpg"] = BIG
        return FakeIO(gets=lambda u, h=None: pages.get(u, Exception("404")) if not isinstance(pages.get(u), Exception) else pages[u])

    def test_without_a_yes_nothing_is_saved(self):
        c = self.root / "c"
        r = refs.from_url(c, "https://shop.example/p", self.site(), "", resolver=FakeResolver("93.184.216.34"))
        self.assertEqual(r["saved"], 0)
        self.assertEqual(r["found"], 3)
        self.assertEqual(r["source"]["facts"]["price"], "34.00")
        self.assertFalse(c.exists())

    def test_with_the_owners_yes_photos_and_the_provenance_are_saved(self):
        c = self.root / "c"
        r = refs.from_url(c, "https://shop.example/p", self.site(), "Owner Name", resolver=FakeResolver("93.184.216.34"))
        self.assertEqual(r["saved"], 3)
        self.assertEqual(len(list((c / "brand/references").glob("url-*.jpg"))), 3)
        src = json.loads((c / "brand/references/source.json").read_text())
        self.assertEqual(src["rights_confirmed_by"], "Owner Name")
        self.assertEqual(src["facts"]["product_name"], "Trailmark 750")
        self.assertEqual(len(json.loads((c / "brand/references/pack.json").read_text())["photos"]), 3)   # ready to describe

    def test_private_addresses_login_pages_robots_and_empty_pages_are_refused(self):
        c = self.root / "c"
        with self.assertRaises(ValueError):
            refs.from_url(c, "https://shop.example/p", self.site(), "x", resolver=FakeResolver("127.0.0.1"))
        with self.assertRaises(ValueError):
            refs.from_url(c, "file:///etc/passwd", self.site(), "x", resolver=FakeResolver("93.184.216.34"))
        with self.assertRaises(ValueError):
            refs.from_url(c, "https://shop.example/p", self.site(page='<form><input type="password"></form>'), "x", resolver=FakeResolver("93.184.216.34"))
        with self.assertRaises(ValueError):
            refs.from_url(c, "https://shop.example/p", self.site(robots="User-agent: *\nDisallow: /"), "x", resolver=FakeResolver("93.184.216.34"))
        with self.assertRaises(ValueError):
            refs.from_url(c, "https://shop.example/p", self.site(page="<html><body>no pictures</body></html>"), "x", resolver=FakeResolver("93.184.216.34"))

    def test_tiny_or_fake_pictures_are_skipped(self):
        c = self.root / "c"
        pages = {"https://shop.example/robots.txt": b"", "https://shop.example/p": PAGE.encode(), "https://shop.example/img/hero.jpg": b"<html>not a picture</html>" * 500,
                 "https://shop.example/img/two.jpg": REAL_JPG[:100], "https://shop.example/img/three.jpg": BIG}
        r = refs.from_url(c, "https://shop.example/p", FakeIO(gets=lambda u, h=None: pages[u]), "x", resolver=FakeResolver("93.184.216.34"))
        self.assertEqual(r["saved"], 1)


@unittest.skipUnless(have_chrome(), "Chrome not installed")
class TestFlow(Tmp):
    """The whole path on the Trailmark sample, with a fake Codex that writes a real picture."""
    def setUp(self):
        super().setUp()
        self.c = self.root / "trailmark"
        shutil.copytree(TRAILMARK, self.c)
        ads.IO_FACTORY = lambda: self.io
        self.io = FakeIO(runs=[codex_writes_picture] * 8)
        self.addCleanup(lambda: setattr(ads, "IO_FACTORY", engines.IO))
        self.assertEqual(self.cmd("plan"), 0)

    def cmd(self, *a):
        buf = pyio.StringIO()
        with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
            rc = ads.main([*a, "--client", str(self.c)])
        self.out = buf.getvalue()
        return rc

    def sha(self, rel):
        return hashlib.sha256((self.c / rel).read_bytes()).hexdigest()

    def test_generate_check_confirm_render_launch(self):
        i = "hero-summit"
        self.assertEqual(self.cmd("generate", "--idea", i), 0, self.out)
        lk = json.loads((self.c / "creative" / i / "likeness.json").read_text())["attempts"][0]
        self.assertEqual(sorted(lk["files"]), ["4x5", "9x16"])
        self.assertTrue((self.c / "creative" / i / "compare-1.png").exists())
        self.assertEqual(len(self.io.run_log), 2)                          # one picture per ratio
        self.assertIn("Image 1 is the real reference", self.io.run_log[0][1])
        # not checked yet: generate again and render both stop
        self.assertEqual(self.cmd("generate", "--idea", i), 1)
        self.assertIn("has not been checked", self.out)
        self.assertEqual(self.cmd("render", "--idea", i), 1)
        self.assertIn("needs a passed likeness check", self.out)
        # a passed check still needs a person
        self.assertEqual(self.cmd("likeness", "--idea", i, "--attempt", "1", "--confirm", "Someone"), 1)
        self.assertEqual(self.cmd("likeness", "--idea", i, "--attempt", "1", "--pass", "--na", "hands,face"), 0)
        self.assertEqual(self.cmd("render", "--idea", i), 1)
        self.assertEqual(self.cmd("likeness", "--idea", i, "--attempt", "1", "--confirm", "Test Owner"), 0)
        self.assertEqual(self.cmd("render", "--idea", i, "--check-only"), 1)
        self.assertIn("no product box", self.out)
        self.assertEqual(self.cmd("box", "--idea", i, "--size", "4x5", "--box", "0.40,0.30,0.60,0.80"), 0, self.out)
        self.assertEqual(self.cmd("box", "--idea", i, "--size", "9x16", "--box", "0.42,0.52,0.58,0.95"), 0, self.out)
        self.assertTrue((self.c / "creative" / i / "box-1-4x5.png").exists())
        before = {k: self.sha(v) for k, v in lk["files"].items()}
        self.assertEqual(self.cmd("render", "--idea", i), 0, self.out)
        for s, (w, h) in ads.SIZES.items():
            f = self.c / "creative" / i / f"{s}.png"
            self.assertEqual(ads.png_size(f), (w, h))
            self.assertIn(b"ai-disclosure", f.read_bytes())               # the finished file says it uses an AI picture
        self.assertEqual({k: self.sha(v) for k, v in lk["files"].items()}, before)   # the original picture is never touched
        self.assertEqual(self.cmd("launch", "--idea", i, "--campaign", "t"), 0, self.out)
        row = json.loads((self.c / "launch-sheet.json").read_text())[0]
        self.assertTrue(row["ai"]["generated"])
        self.assertEqual(row["ai"]["likeness_confirmed_by"], "Test Owner")
        self.assertIn("AI info", row["ai"]["note"])
        self.assertFalse(row["approved"])
        self.assertEqual(self.cmd("check"), 0, self.out)
        row["ai"]["likeness_confirmed_by"] = ""
        (self.c / "launch-sheet.json").write_text(json.dumps([row]))
        self.assertEqual(self.cmd("check"), 1)

    def test_redo_adds_what_failed_and_stops_after_two_redos(self):
        i = "hero-summit"
        for n in (1, 2, 3):
            self.assertEqual(self.cmd("generate", "--idea", i), 0, self.out)
            self.assertEqual(self.cmd("likeness", "--idea", i, "--attempt", str(n), "--fail", "label_text,scene", "--note", "TRAILMARK was spelled wrong"), 0)
        self.assertIn("The last attempt failed", self.io.run_log[2][1])
        self.assertIn("label text did not match", self.io.run_log[2][1])
        self.assertIn("TRAILMARK was spelled wrong", self.io.run_log[2][1])
        self.assertEqual(self.cmd("generate", "--idea", i), 1)
        self.assertIn("Stop. Use a real photo", self.out)

    def test_paid_fallback_waits_for_yes_and_writes_the_ledger(self):
        (self.c / ".env").write_text("GEMINI_API_KEY=SECRET-GEM\n")
        gem = {"steps": [{"type": "model_output", "content": [{"type": "image", "data": B64_IMG}]}]}
        self.io = FakeIO(runs=[say("I can't help with that, content policy"), say("I can't help with that, content policy")], posts=[gem, gem])
        i = "hero-summit"
        self.assertEqual(self.cmd("generate", "--idea", i), 2)
        self.assertIn("Next is Gemini gemini-nano-banana-3", self.out)
        self.assertFalse(list((self.c / "creative" / i).glob("source/*")))
        self.assertEqual(self.cmd("doctor"), 0)
        self.assertNotIn("SECRET-GEM", self.out)
        self.io.runs = [say("I can't help with that, content policy")] * 2
        self.assertEqual(self.cmd("generate", "--idea", i, "--yes"), 0, self.out)
        self.assertIn("fallback: codex refusal", self.out)
        self.assertAlmostEqual(engines.ledger_total(self.c)["usd"], 0.1008)          # two pictures, 9:16 and 4:5
        self.assertNotIn("SECRET-GEM", self.out)

    def test_refused_ideas_never_reach_an_engine(self):
        d = json.loads((self.c / "creative/hands-trail/concept.json").read_text())
        d["shot"]["person"] = {"type": "ai", "role": "customer"}
        (self.c / "creative/hands-trail/concept.json").write_text(json.dumps(d))
        self.assertEqual(self.cmd("generate", "--idea", "hands-trail"), 1)
        self.assertIn("REFUSED", self.out)
        self.assertEqual(self.io.run_log, [])
        self.assertEqual(self.cmd("shotplan"), 1)

    def test_a_product_shot_with_no_reference_is_refused(self):
        d = json.loads((self.c / "creative/hero-summit/concept.json").read_text())
        d["shot"]["refs"] = []
        (self.c / "creative/hero-summit/concept.json").write_text(json.dumps(d))
        self.assertEqual(self.cmd("generate", "--idea", "hero-summit"), 1)
        self.assertIn("no product reference", self.out)

    def test_text_only_scene_without_a_product_is_allowed(self):
        d = json.loads((self.c / "creative/hero-summit/concept.json").read_text())
        d["shot"] = {"type": "scene", "scene": "a quiet mountain lake at dawn", "refs": [], "needs_product": False, "person": {"type": "none"}}
        (self.c / "creative/hero-summit/concept.json").write_text(json.dumps(d))
        self.assertEqual(self.cmd("generate", "--idea", "hero-summit"), 0, self.out)
        self.assertNotIn("Image 1", self.io.run_log[0][1])

    def test_the_other_styles_render_in_all_sizes(self):
        for i in ("review-quote", "us-vs-them", "offer-card", "problem-fix", "text-thread", "checklist", "founder", "stat", "before-after"):
            with self.subTest(idea=i):
                self.assertEqual(self.cmd("render", "--idea", i, "--check-only"), 0, self.out)     # every check, no saved pictures: fast

    def test_parallel_render_makes_every_file_and_reports_in_order(self):
        ids = ["checklist", "stat", "us-vs-them"]
        for i in ids:
            self.assertEqual(self.cmd("render", "--idea", i, "--sizes", "4x5,1x1", "--jobs", "3"), 0, self.out)
            for s in ("4x5", "1x1"):
                self.assertEqual(ads.png_size(self.c / "creative" / i / f"{s}.png"), ads.SIZES[s])

    def test_an_edit_checks_todays_rules_again_before_the_approved_picture_is_sent_out(self):
        i, v = "hero-summit", "hero-summit-b"
        self.cmd("generate", "--idea", i)
        self.cmd("likeness", "--idea", i, "--attempt", "1", "--pass", "--na", "hands,face")
        self.cmd("likeness", "--idea", i, "--attempt", "1", "--confirm", "Test Owner")
        parent = self.c / "creative" / i / "concept.json"
        was = json.loads(parent.read_text())
        (self.c / "creative" / v).mkdir()

        def variant(change):
            c = dict(was, id=v, variant_of=i, edit={"keep": ["the bottle and its label"], "change": change})
            (self.c / "creative" / v / "concept.json").write_text(json.dumps(c))

        sent = len(self.io.run_log)
        variant("add a happy customer holding the bottle")                 # the change asks for what a new picture may not show
        self.assertEqual(self.cmd("generate", "--idea", v, "--edit"), 1)
        self.assertIn("REFUSED", self.out)
        variant("make the sky a little darker")
        gone = json.loads(json.dumps(was))
        gone["shot"]["person"] = {"type": "real", "name": "Someone No Longer Listed", "role": "founder"}
        parent.write_text(json.dumps(gone))                                # the person in version 1 is not on the people list today
        self.assertEqual(self.cmd("generate", "--idea", v, "--edit"), 1)
        self.assertIn("not listed in people", self.out)
        self.assertEqual(len(self.io.run_log), sent)                       # nothing was sent to a picture tool either time
        parent.write_text(json.dumps(was))
        self.assertEqual(self.cmd("generate", "--idea", v, "--edit"), 0, self.out)
        self.assertGreater(len(self.io.run_log), sent)

    def test_words_on_the_product_fail_the_build(self):
        i = "hero-summit"
        self.cmd("generate", "--idea", i)
        self.cmd("likeness", "--idea", i, "--attempt", "1", "--pass", "--na", "hands,face")
        self.cmd("likeness", "--idea", i, "--attempt", "1", "--confirm", "Test Owner")
        self.cmd("box", "--idea", i, "--size", "4x5", "--box", "0.40,0.30,0.60,0.80")
        self.cmd("box", "--idea", i, "--size", "9x16", "--box", "0.42,0.52,0.58,0.95")
        self.assertEqual(self.cmd("render", "--idea", i, "--check-only"), 0, self.out)
        # now say the product is where the headline is: the build must fail on every size
        self.cmd("box", "--idea", i, "--size", "4x5", "--box", "0.05,0.30,0.95,0.80")
        self.cmd("box", "--idea", i, "--size", "9x16", "--box", "0.05,0.10,0.95,0.50")
        self.assertEqual(self.cmd("render", "--idea", i, "--check-only"), 1)
        self.assertIn("sit on the product", self.out)

    def test_a_product_the_frame_cuts_off_fails_unless_it_is_a_planned_closeup(self):
        i = "hero-summit"
        self.cmd("generate", "--idea", i)
        self.cmd("likeness", "--idea", i, "--attempt", "1", "--pass", "--na", "hands,face")
        self.cmd("likeness", "--idea", i, "--attempt", "1", "--confirm", "Test Owner")
        self.cmd("box", "--idea", i, "--size", "4x5", "--box", "0.40,0.30,1.0,0.80")      # touches the picture edge
        self.cmd("box", "--idea", i, "--size", "9x16", "--box", "0.42,0.52,0.58,0.95")
        self.assertEqual(self.cmd("render", "--idea", i, "--check-only"), 1)
        self.assertIn("touches the edge", self.out)
        p = self.c / "creative" / i / "concept.json"
        d = json.loads(p.read_text())
        d["shot"]["closeup"] = True
        p.write_text(json.dumps(d))
        self.assertNotIn("touches the edge", (self.cmd("render", "--idea", i, "--check-only"), self.out)[1])

    def test_refused_styles_do_not_render(self):
        def edit(i, fn):
            p = self.c / "creative" / i / "concept.json"
            d = json.loads(p.read_text())
            fn(d)
            p.write_text(json.dumps(d))
        edit("stat", lambda d: d["copy"].pop("source_url"))
        self.assertEqual(self.cmd("render", "--idea", "stat"), 1)
        edit("text-thread", lambda d: d["copy"]["thread"].insert(0, {"from": "them", "text": "Best bottle, I love it"}))
        self.assertEqual(self.cmd("render", "--idea", "text-thread"), 1)
        edit("before-after", lambda d: d.__setitem__("photo_source", "ai"))
        self.assertEqual(self.cmd("render", "--idea", "before-after"), 1)
        edit("founder", lambda d: d["shot"]["person"].__setitem__("name", "Pat Nobody"))
        self.assertEqual(self.cmd("render", "--idea", "founder"), 1)
        self.assertIn("not listed in people", self.out)
        edit("review-quote", lambda d: d["copy"].__setitem__("headline", "Best bottle ever made, a total life changer"))
        self.assertEqual(self.cmd("render", "--idea", "review-quote"), 1)

    def test_refs_command_and_from_url_command(self):
        self.assertEqual(self.cmd("refs"), 0)
        self.assertEqual(self.cmd("refs", "--require"), 0)
        shutil.rmtree(self.c / "brand/references")
        self.assertEqual(self.cmd("refs"), 0)
        self.assertEqual(self.cmd("refs", "--require"), 1)

    def test_styles_library_has_at_least_ten_styles_with_reasons_layouts_and_examples(self):
        styles = ads.load_styles()
        self.assertGreaterEqual(len(styles), 10)
        import layouts
        for s in styles.values():
            self.assertTrue(s["why"] and s["layout"] in layouts.LAYOUTS and s["needs"] and s["rules"], s["id"])
            plugin = HERE.parents[1]  # example pictures ship with the plugin, not the installed skill folder
            if (plugin / ".claude-plugin").is_dir():
                self.assertTrue((plugin / s["example"]).exists(), s["example"])
        md = (HERE / "references" / "styles.md").read_text()
        for s in styles.values():
            self.assertIn(s["name"], md)


def make_png(path, w, h, rgb):
    raw = b"".join(b"\x00" + bytes(rgb) * w for _ in range(h))
    def chunk(t, b):
        return struct.pack(">I", len(b)) + t + b + struct.pack(">I", zlib.crc32(t + b) & 0xFFFFFFFF)
    Path(path).write_bytes(b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)) + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


class TestPixelChecks(Tmp):
    def item(self, color, fs=40, fw=400, o=1.0):
        return {"t": "Hello", "x": 10, "y": 10, "w": 80, "h": 40, "c": color, "fs": fs, "fw": fw, "o": o}

    def test_contrast_limits_are_4_5_for_small_text_and_3_for_large(self):
        png = self.root / "bg.png"
        make_png(png, 100, 100, (119, 119, 119))             # mid grey: white on it is about 4.5 to 1 on the edge
        for color, fs, ok in [("rgb(0, 0, 0)", 40, True), ("rgb(255, 255, 255)", 40, False), ("rgb(255, 255, 255)", 120, True),
                              ("rgb(150, 150, 150)", 40, False), ("rgb(150, 150, 150)", 120, False)]:
            with self.subTest(color=color, fs=fs):
                self.assertEqual(not checks.contrast_problems([self.item(color, fs)], png, 100, 100), ok)

    def test_amber_on_white_fails(self):
        png = self.root / "white.png"
        make_png(png, 100, 100, (255, 255, 255))
        self.assertTrue(checks.contrast_problems([self.item("rgb(242, 180, 65)", 60, 700)], png, 100, 100))

    def test_half_transparent_text_is_judged_as_it_looks(self):
        png = self.root / "w.png"
        make_png(png, 100, 100, (255, 255, 255))
        self.assertFalse(checks.contrast_problems([self.item("rgb(0, 0, 0)", 40)], png, 100, 100))
        self.assertTrue(checks.contrast_problems([self.item("rgb(0, 0, 0)", 40, o=0.3)], png, 100, 100))

    def test_png_reader_works_without_pillow(self):
        png = self.root / "a.png"
        make_png(png, 7, 5, (10, 20, 30))
        with mock.patch.dict(sys.modules, {"PIL": None, "PIL.Image": None}):
            w, h, rows = checks.read_png_rows(png)
        self.assertEqual((w, h, rows[2][:3]), (7, 5, bytes((10, 20, 30))))

    def test_box_is_mapped_through_cover_and_focus(self):
        # 800x1000 picture into a 1440x1800 canvas: scale 1.8, no crop
        cb, cut = checks.map_box([0.5, 0.2, 0.9, 0.8], (800, 1000), (0, 0, 1440, 1800), "50% 50%")
        self.assertEqual([round(v) for v in cb], [720, 360, 1296, 1440])
        self.assertFalse(cut)
        # the same picture into a square: the top is kept (focus 0%), so the box moves up and the bottom of the product is cut
        cb, cut = checks.map_box([0.5, 0.2, 0.9, 0.95], (800, 1000), (0, 0, 1440, 1440), "50% 0%")
        self.assertEqual(round(cb[1]), 360)
        self.assertTrue(cut)
        cb, cut = checks.map_box([0.5, 0.2, 0.9, 0.7], (800, 1000), (0, 0, 1440, 1440), "50% 0%")
        self.assertFalse(cut)

    def test_the_type_led_picture_sits_in_its_own_rectangle(self):
        self.assertEqual(layouts.photo_rect("typeled", 1440, 1800), (720, 0, 720, 1800))
        self.assertEqual(layouts.photo_rect("typeled", 1440, 2560), (0, 1024, 1440, 1536))
        self.assertEqual(layouts.photo_rect("editorial", 1440, 1800), (0, 0, 1440, 1800))

    def test_image_size_reads_png_and_jpeg(self):
        png = self.root / "s.png"
        make_png(png, 12, 9, (1, 2, 3))
        self.assertEqual(checks.image_size(png), (12, 9))
        self.assertEqual(checks.image_size(self.ref)[0] > 0, True)


class TestHouseRules(unittest.TestCase):
    def test_no_em_dashes_and_no_secrets_in_the_plugin(self):
        root = HERE.parents[1]
        for p in root.rglob("*"):
            if p.is_file() and p.suffix in (".py", ".md", ".json", ".svg", ".html") and "__pycache__" not in str(p):
                t = p.read_text(errors="ignore")
                self.assertNotIn("\u2014", t, str(p))
                self.assertIsNone(re.search(r"(AIza[0-9A-Za-z_-]{20,}|sk-[A-Za-z0-9]{20,})", t), str(p))


if __name__ == "__main__":
    unittest.main()
