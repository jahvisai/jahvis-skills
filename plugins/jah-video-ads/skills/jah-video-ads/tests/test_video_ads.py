"""Run: python3 -m unittest discover -s tests   (from the skill folder)
Every paid route is tested against a fake local server: no money is spent and no key is used.
Set RUN_RENDER=1 to also run one real HyperFrames render (needs Node and a network). A skipped test is not a pass."""
import contextlib
import copy
import io
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import unittest.mock
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import routes  # noqa: E402
import video_ads as va  # noqa: E402

HAVE_FFMPEG = bool(shutil.which("ffmpeg") and shutil.which("ffprobe"))
EXAMPLE = HERE / "example" / "oto-kettle"
SECRET = "SECRETKEY-do-not-print-123"


def run(*args):
    """Run the CLI in this process. Returns (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        try:
            code = va.main([str(a) for a in args])
        except SystemExit as e:
            code = e.code or 0
    return code, out.getvalue(), err.getvalue()


def ff(*args):
    subprocess.run(["ffmpeg", "-v", "error", "-y", *args], check=True)


def make_client(tmp: Path) -> Path:
    c = tmp / "client"
    (c / "brand" / "photos").mkdir(parents=True)
    ff("-f", "lavfi", "-i", "color=c=white:s=200x200", "-vf", "drawbox=x=50:y=50:w=100:h=100:color=0x336644:t=fill,drawbox=x=90:y=90:w=20:h=20:color=white:t=fill", "-frames:v", "1", str(c / "brand/photos/ref.png"))
    (c / "client.json").write_text(json.dumps({"client_key": "demo", "name": "Demo Co (made up)", "website": "https://demo.example", "goal": {"result": "sales"},
                                               "offer": {"what": "Widget", "price": "$64"}, "product_facts": ["pours slowly", "has a dial"]}))
    (c / "brief.json").write_text(json.dumps({"client_key": "demo", "ideas": [{"id": "i1", "status": "approved", "format": "video", "hook": "Is it too fast?", "main_point": "It pours slowly.",
                                              "learns_from": {"pick": "w1"},
                                              "copy": {"primary_texts": ["Text $64"], "headlines": ["H"], "descriptions": ["Order now"], "cta": "Shop Now", "on_image_line": "Slow down"}}]}))
    (c / "research").mkdir()
    (c / "research/picked.md").write_text("# Picked ads\n\n## w1\n- ad_id: 111\n- format: video\n- why: ran 90 days\n- look: a hand pours from the spout, close up\n")
    (c / ".env").write_text(f"FAL_KEY={SECRET}\nOPENAI_API_KEY={SECRET}\nELEVENLABS_API_KEY={SECRET}\n")
    return c


def add_approved_still(c: Path, sid="s1"):
    ff("-f", "lavfi", "-i", "color=c=0x445566:s=270x480", "-frames:v", "1", str(c / "stills" / f"{sid}.png")) if (c / "stills").exists() else None


def good_video(c: Path) -> dict:
    ff("-f", "lavfi", "-i", "color=c=0x556677:s=540x960", "-frames:v", "1", str(c / "brand/photos/real1.jpg"))
    return {"idea": "i1", "format": "product-demo", "length": 6, "brand": {"primary": "#2f4a3a", "accent": "#e9b44c", "ink": "#16231c", "font": "Montserrat"},
            "facts": ["pours slowly"],
            "scenes": [{"id": "hook", "kind": "photo", "duration": 2, "media": "brand/photos/real1.jpg", "title": "Slow down", "caption": "Is it too fast?", "spoken": "Is it too fast?"},
                       {"id": "mid", "kind": "photo", "duration": 2, "media": "brand/photos/real1.jpg", "title": "Pours slowly", "caption": "Easy, steady flow.", "spoken": "Easy, steady flow."},
                       {"id": "cta", "kind": "cta", "duration": 2, "title": "Shop", "button": "Shop Now", "caption": "Order now", "sub": "demo.example"}],
            "ad": {"primary_texts": ["Text $64"], "headlines": ["H"], "descriptions": ["D"], "cta": "SHOP_NOW"}}


class Fake(BaseHTTPRequestHandler):
    """A pretend provider: fal queue, OpenAI speech, ElevenLabs speech. Records every call it gets."""
    calls: list = []
    fail_next = False
    png = b""
    mp4 = b""

    def log_message(self, *a):
        pass

    def _send(self, code, body, ctype="application/json"):
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        n = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(n)
        Fake.calls.append({"path": self.path, "headers": dict(self.headers), "body": body})
        if Fake.fail_next:
            Fake.fail_next = False
            return self._send(500, b'{"detail":"boom"}')
        host = f"http://127.0.0.1:{self.server.server_port}"
        if self.path.startswith("/v1/audio/speech"):
            return self._send(200, Fake.wav, "audio/wav")
        if self.path.startswith("/v1/text-to-speech/"):
            return self._send(200, Fake.wav, "audio/mpeg")
        if self.path.startswith("/storage/upload/initiate"):
            return self._send(200, json.dumps({"upload_url": f"{host}/put/f", "file_url": f"{host}/uploaded/f"}).encode())
        job = "job1"
        self._send(200, json.dumps({"request_id": job, "status_url": f"{host}/status/{job}", "response_url": f"{host}/result/{job}"}).encode())

    def do_PUT(self):
        n = int(self.headers.get("Content-Length", 0))
        Fake.calls.append({"path": self.path, "headers": dict(self.headers), "body": self.rfile.read(n)})
        self._send(200, b"{}")

    def do_GET(self):
        host = f"http://127.0.0.1:{self.server.server_port}"
        Fake.calls.append({"path": self.path, "headers": dict(self.headers), "body": b""})
        if self.path.startswith("/status/"):
            return self._send(200, b'{"status":"COMPLETED"}')
        if self.path.startswith("/result/"):
            return self._send(200, json.dumps({"images": [{"url": f"{host}/file.png"}], "video": {"url": f"{host}/file.mp4"}}).encode())
        if self.path == "/file.png":
            return self._send(200, Fake.png, "image/png")
        if self.path == "/file.mp4":
            return self._send(200, Fake.mp4, "video/mp4")
        self._send(404, b"{}")


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg is needed")
class Base(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = Path(tempfile.mkdtemp())
        cls.media = cls.tmp / "media"
        cls.media.mkdir()
        ff("-f", "lavfi", "-i", "color=c=0x334455:s=270x480", "-frames:v", "1", str(cls.media / "a.png"))
        ff("-f", "lavfi", "-i", "color=c=0x334455:s=270x480:d=1:r=10", "-pix_fmt", "yuv420p", str(cls.media / "a.mp4"))
        ff("-f", "lavfi", "-i", "sine=f=300:d=1", str(cls.media / "a.wav"))
        Fake.png, Fake.mp4, Fake.wav = (cls.media / "a.png").read_bytes(), (cls.media / "a.mp4").read_bytes(), (cls.media / "a.wav").read_bytes()
        cls.srv = HTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{cls.srv.server_port}"
        os.environ.update({"VIDEO_ADS_FAL_BASE": base, "VIDEO_ADS_FAL_STORAGE_BASE": base, "VIDEO_ADS_OPENAI_BASE": base, "VIDEO_ADS_ELEVEN_BASE": base,
                           "VIDEO_ADS_POLL_SECONDS": "0", "VIDEO_ADS_POLLS": "3"})

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        self.c = make_client(Path(tempfile.mkdtemp(dir=self.tmp)))
        Fake.calls.clear()
        Fake.fail_next = False


class TestFiles(unittest.TestCase):
    def test_settings_are_complete(self):
        st = routes.settings()
        for role in ("still", "still_backup", "still_alt", "clip_draft", "clip", "clip_ref", "clip_final", "clip_backup", "presenter", "presenter_backup", "presenter_alt", "voice", "voice_placeholder", "still_free"):
            self.assertIn(role, st["routes"])
        for name, r in st["routes"].items():
            if r["kind"].startswith("fal") or r["kind"].startswith("tts"):
                self.assertTrue(r.get("source", "").startswith("https://"), name)
                self.assertTrue(r["price"] is None or r["price"] > 0, name)
        self.assertEqual(st["routes"]["voice"]["model"], "eleven_multilingual_v2")
        self.assertEqual(st["routes"]["voice"]["price"], 0.08)
        self.assertEqual(st["routes"]["voice"]["unit"], "1000 characters")
        self.assertEqual(st["routes"]["voice_alt"]["shutdown"], "2027-01-06", "the OpenAI voice model carries its shutdown date")

    def test_formats_beats_add_up_for_every_length(self):
        fm = json.loads((HERE / "references" / "formats.json").read_text())
        self.assertEqual(len(fm["formats"]), 14)
        for name, f in fm["formats"].items():
            for L in (6, 15, 30):
                beats = [b for b in f["beats"] if L in b["lens"]]
                self.assertGreaterEqual(len(beats), 3, f"{name} at {L}s")
                self.assertEqual(beats[0]["role"], "hook")
                self.assertEqual(beats[-1]["role"], "cta")

    def test_skill_text_has_no_long_dash_or_private_path(self):
        for p in HERE.rglob("*"):
            if p.is_file() and p.suffix in (".md", ".json", ".py"):
                t = p.read_text(errors="ignore")
                self.assertNotIn(chr(0x2014), t, p.name)
                self.assertNotIn("/" + "Users/", t, p.name)


class TestValidate(Base):
    def v(self, **ch):
        v = good_video(self.c)
        v.update(ch)
        return v

    def errs(self, v):
        return va.validate(v, self.c)

    def test_good_video_passes(self):
        self.assertEqual(self.errs(self.v()), [])

    def test_missing_caption_and_unknown_kind(self):
        v = self.v()
        v["scenes"][1]["caption"] = ""
        v["scenes"][0]["kind"] = "magic"
        e = " ".join(self.errs(v))
        self.assertIn("caption is empty", e)
        self.assertIn("kind 'magic'", e)

    def test_length_must_match_declared(self):
        v = self.v(length=15)
        self.assertIn("total length", " ".join(self.errs(v)))
        self.assertIn("length must be one of", " ".join(self.errs(self.v(length=20))))

    def test_number_not_in_client_files_is_refused(self):
        v = self.v()
        v["scenes"][1]["title"] = "Save 70%"
        self.assertIn("'70%' on screen", " ".join(self.errs(v)))
        v["scenes"][1]["title"] = "Only $64"
        self.assertEqual(self.errs(v), [])

    def test_unfilled_placeholder_blocks(self):
        v = self.v()
        v["scenes"][1]["title"] = "<<fill: the point>>"
        self.assertIn("unfilled text", " ".join(self.errs(v)))

    def test_testimonial_needs_quote_name_and_proof(self):
        v = self.v()
        v["scenes"][1].update({"kind": "testimonial"})
        e = " ".join(self.errs(v))
        for k in ("quote", "name", "proof"):
            self.assertIn(f"testimonial needs {k}", e)

    def test_presenter_must_speak_for_the_business_not_as_a_customer(self):
        v = self.v(format="ugc-presenter", presenter={"role": "customer", "label": ""})
        e = " ".join(self.errs(v))
        self.assertIn("business-presenter", e)
        self.assertIn("presenter.label", e)
        v = self.v(format="ugc-presenter", presenter={"role": "business-presenter", "label": "AI presenter", "likeness": "synthetic"})
        v["scenes"][0]["spoken"] = "I tried it and I lost five pounds"
        self.assertIn("never as someone who used it", " ".join(self.errs(v)))
        v["scenes"][0]["spoken"] = "We built it to pour slowly"
        self.assertEqual(self.errs(v), [])

    def test_real_person_presenter_needs_permission_file(self):
        v = self.v(format="ugc-presenter", presenter={"role": "business-presenter", "label": "AI presenter", "likeness": "owner"})
        self.assertIn("written permission", " ".join(self.errs(v)))
        (self.c / "perm.txt").write_text("I agree. Signed, the owner.")
        v["presenter"]["permission"] = "perm.txt"
        self.assertNotIn("written permission", " ".join(self.errs(v)))

    def test_result_needs_real_proof_and_banned_categories_are_refused(self):
        v = self.v(format="before-after", category="weight-loss")
        v["scenes"][1].update({"shows": "result"})
        e = " ".join(self.errs(v))
        self.assertIn("result_proof", e)
        (self.c / "real-after.jpg").write_bytes(b"x")
        v["scenes"][1]["result_proof"] = "real-after.jpg"
        self.assertIn("not allowed for category", " ".join(self.errs(v)))

    def test_prompt_with_a_child_is_refused(self):
        v = self.v()
        v["scenes"][1]["still_prompt"] = "a kid holding the widget"
        self.assertIn("child or minor", " ".join(self.errs(v)))

    def test_clone_needs_consent(self):
        v = self.v(voice={"kind": "clone"})
        self.assertIn("voice.consent", " ".join(self.errs(v)))

    def test_hooks_are_picture_spoken_and_onscreen_and_differ(self):
        v = self.v(hooks=[{"id": "h1", "picture": "brand/photos/real1.jpg", "spoken": "Slow down", "on_screen": "Slow down!"},
                          {"id": "h2", "picture": "brand/photos/real1.jpg", "spoken": "", "on_screen": "x"}])
        v["scenes"][0]["hook"] = True
        e = " ".join(self.errs(v))
        self.assertIn("same words", e)
        self.assertIn("spoken is empty", e)
        v["hooks"] = v["hooks"][:1]
        self.assertIn("Plan 3 to 5", " ".join(self.errs(v)))

    def test_ai_still_needs_a_person_and_a_claim(self):
        (self.c / "stills").mkdir()
        ff("-i", str(self.media / "a.png"), "-frames:v", "1", str(self.c / "stills/s1.png"))
        routes.register_still(self.c, "s1", "stills/s1.png", ["brand/photos/ref.png"], "p", "still_free")
        v = self.v()
        v["scenes"][1].update({"media": "stills/s1.png", "shows": "product"})
        e = " ".join(self.errs(v))
        self.assertIn("not been approved by a person", e)
        self.assertIn("say what the product is shown doing", e)
        routes.likeness_sheet(self.c, "s1")
        routes.approve_still(self.c, "s1", "Pat", routes.LIKENESS_ITEMS)
        v["scenes"][1]["claim"] = "flies to the moon"
        self.assertIn("not in the product facts", " ".join(self.errs(v)))
        v["scenes"][1]["claim"] = "pours slowly"
        self.assertEqual(self.errs(v), [])
        self.assertTrue(v["scenes"][1]["ai"])
        self.assertEqual(v["scenes"][1]["ai_label"], "AI-generated")
        v["scenes"][1]["shows"] = "result"
        self.assertIn("AI cannot show a result", " ".join(self.errs(v)))


class TestStills(Base):
    def prep(self):
        (self.c / "stills").mkdir(exist_ok=True)
        ff("-i", str(self.media / "a.png"), "-frames:v", "1", str(self.c / "stills/s1.png"))

    def test_redo_limit_and_reference_rules(self):
        self.prep()
        with self.assertRaises(routes.Stop):
            routes.register_still(self.c, "s1", "stills/s1.png", [], "p", "still_free")
        for _ in range(3):
            routes.register_still(self.c, "s1", "stills/s1.png", ["brand/photos/ref.png"], "p", "still_free")
        with self.assertRaisesRegex(routes.Stop, "3 attempts"):
            routes.register_still(self.c, "s1", "stills/s1.png", ["brand/photos/ref.png"], "p", "still_free")

    def test_person_reference_needs_permission(self):
        self.prep()
        with self.assertRaisesRegex(routes.Stop, "written permission"):
            routes.register_still(self.c, "s1", "stills/s1.png", ["brand/photos/ref.png"], "p", "still_free", person_ref=True)
        (self.c / "ok.txt").write_text("yes")
        routes.register_still(self.c, "s1", "stills/s1.png", ["brand/photos/ref.png"], "p", "still_free", person_ref=True, permission="ok.txt")

    def test_approval_needs_sheet_a_name_and_every_item(self):
        self.prep()
        routes.register_still(self.c, "s1", "stills/s1.png", ["brand/photos/ref.png"], "p", "still_free")
        with self.assertRaisesRegex(routes.Stop, "comparison sheet"):
            routes.approve_still(self.c, "s1", "Pat", routes.LIKENESS_ITEMS)
        sheet = routes.likeness_sheet(self.c, "s1")
        self.assertTrue(sheet.exists() and sheet.stat().st_size > 100)
        with self.assertRaisesRegex(routes.Stop, "pass --by"):
            routes.approve_still(self.c, "s1", " ", routes.LIKENESS_ITEMS)
        with self.assertRaisesRegex(routes.Stop, "Missing: scale"):
            routes.approve_still(self.c, "s1", "Pat", routes.LIKENESS_ITEMS[:-1])
        self.assertEqual(routes.approve_still(self.c, "s1", "Pat", routes.LIKENESS_ITEMS)["status"], "approved")

    def test_a_child_in_a_prompt_is_refused(self):
        self.prep()
        with self.assertRaisesRegex(routes.Stop, "child or minor"):
            routes.register_still(self.c, "s1", "stills/s1.png", ["brand/photos/ref.png"], "a baby with the widget", "still_free")


class TestPaidRoutes(Base):
    """Every paid route, against a fake provider."""

    def go(self, *args):
        return run(*args)

    def test_price_shown_and_nothing_bought_without_yes(self):
        code, out, _ = self.go("still", "make", "--client", self.c, "--id", "s1", "--ref", "brand/photos/ref.png", "--prompt", "a scene")
        self.assertEqual(code, 0)
        self.assertIn("$0.12", out)
        self.assertIn("Nothing bought", out)
        self.assertEqual(Fake.calls, [])
        self.assertFalse((self.c / "spend.json").exists())

    def test_still_default_route_end_to_end(self):
        code, out, err = self.go("still", "make", "--client", self.c, "--id", "s1", "--ref", "brand/photos/ref.png", "--prompt", "a scene", "--yes")
        self.assertEqual(code, 0, err)
        post = Fake.calls[0]
        self.assertEqual(post["path"], "/fal-ai/nano-banana-2/edit")
        self.assertEqual(post["headers"]["Authorization"], f"Key {SECRET}")
        body = json.loads(post["body"])
        self.assertEqual(body["aspect_ratio"], "9:16")
        self.assertTrue(body["image_urls"][0].startswith("data:image/png;base64,"))
        self.assertTrue((self.c / "stills/s1.png").exists())
        led = routes.ledger(self.c)
        self.assertEqual(led["spent"][0]["amount"], 0.12)
        self.assertNotIn(SECRET, out + err + json.dumps(led))
        self.assertTrue(all(SECRET not in c["path"] for c in Fake.calls), "a key must never be in a web address")

    def test_still_backup_route_uses_its_own_model_and_price(self):
        code, out, err = self.go("still", "make", "--client", self.c, "--route", "still_backup", "--id", "s2", "--ref", "brand/photos/ref.png", "--prompt", "x", "--yes")
        self.assertEqual(code, 0, err)
        self.assertEqual(Fake.calls[0]["path"], "/fal-ai/nano-banana-pro/edit")
        self.assertEqual(routes.ledger(self.c)["spent"][0]["amount"], 0.15)

    def test_spend_cap_blocks_before_any_call(self):
        self.go("spend", "cap", "0.20", "--client", self.c)
        self.assertEqual(self.go("still", "make", "--client", self.c, "--id", "a", "--ref", "brand/photos/ref.png", "--prompt", "x", "--yes")[0], 0)
        n = len(Fake.calls)
        code, out, err = self.go("still", "make", "--client", self.c, "--id", "b", "--ref", "brand/photos/ref.png", "--prompt", "x", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("spend cap", err)
        self.assertEqual(len(Fake.calls), n)

    def test_failed_route_records_nothing_and_names_the_next_route(self):
        Fake.fail_next = True
        code, out, err = self.go("still", "make", "--client", self.c, "--id", "s1", "--ref", "brand/photos/ref.png", "--prompt", "x", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("500", err)
        self.assertIn("still_backup", out)
        self.assertFalse((self.c / "spend.json").exists() and routes.ledger(self.c)["spent"])

    def test_missing_key_stops_before_the_call(self):
        (self.c / ".env").write_text("")
        env = {k: v for k, v in os.environ.items() if k != "FAL_KEY"}
        with unittest.mock.patch.dict(os.environ, env, clear=True):
            code, out, err = self.go("still", "make", "--client", self.c, "--id", "s1", "--ref", "brand/photos/ref.png", "--prompt", "x", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("no FAL_KEY", err)

    def approved_still(self, sid="s1"):
        (self.c / "stills").mkdir(exist_ok=True)
        ff("-i", str(self.media / "a.png"), "-frames:v", "1", str(self.c / "stills" / f"{sid}.png"))
        routes.register_still(self.c, sid, f"stills/{sid}.png", ["brand/photos/ref.png"], "p", "still_free")
        routes.likeness_sheet(self.c, sid)
        routes.approve_still(self.c, sid, "Pat", routes.LIKENESS_ITEMS)

    def test_clip_needs_an_approved_still_then_runs_every_clip_route(self):
        code, out, err = self.go("clip", "make", "--client", self.c, "--route", "clip", "--still", "nope", "--prompt", "slow push", "--seconds", 5, "--out", "clips/a.mp4", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("not approved", err)
        self.approved_still()
        expect = {"clip_draft": ("/minimax/h3-max/image-to-video", 3, 0.05 * 3), "clip": ("/minimax/h3-max/image-to-video", 5, 0.08 * 5),
                  "clip_ref": ("/meta/muse-video-2/reference-to-video", 4, 0.08 * 4), "clip_final": ("/bytedance/seedance-2.5/reference-to-video", 5, 0.473 * 5),
                  "clip_backup": ("/fal-ai/kling-video/v3/pro/image-to-video", 5, 0.112 * 5)}
        for role, (path, secs, price) in expect.items():
            Fake.calls.clear()
            self.approved_still("st_" + role)
            code, out, err = self.go("clip", "make", "--client", self.c, "--route", role, "--still", "st_" + role, "--prompt", "slow push", "--seconds", secs, "--out", f"clips/{role}.mp4", "--yes", "--cap", 50)
            self.assertEqual(code, 0, f"{role}: {err}")
            self.assertEqual(Fake.calls[0]["path"], path)
            body = json.loads(Fake.calls[0]["body"])
            field = {"clip_ref": "reference_image_urls", "clip_final": "image_urls", "clip_backup": "start_image_url"}.get(role, "image_url")
            self.assertIn(field, body, role)
            self.assertEqual(body["duration"], str(secs) if role in ("clip_final", "clip_backup") else secs, role)
            if role in ("clip_ref", "clip_final"):
                self.assertEqual(len(body[field]), 2, "the approved still, then the real product photo")
                self.assertIn("@Image1 is the approved scene", body["prompt"])
                self.assertIn("@Image2 shows the real product", body["prompt"])
            item = next(i for i in routes.load_clips(self.c)["items"] if i["file"] == f"clips/{role}.mp4")
            self.assertTrue(item["ai"], "a bought clip is on the AI list at once")
            self.assertEqual(item["approved_by"], "", "nobody has watched it yet")
            self.assertTrue((self.c / "clips" / f"{role}.mp4").exists())
            self.assertTrue((self.c / "clips" / "original" / f"{role}.mp4").exists(), "the untouched original is kept")
            self.assertAlmostEqual(routes.ledger(self.c)["spent"][-1]["amount"], round(price, 4), places=3)

    def test_clip_redo_limit(self):
        self.approved_still()
        for _ in range(3):
            self.assertEqual(self.go("clip", "make", "--client", self.c, "--route", "clip_draft", "--still", "s1", "--prompt", "x", "--seconds", 3, "--out", "clips/x.mp4", "--yes", "--cap", 50)[0], 0)
        code, _, err = self.go("clip", "make", "--client", self.c, "--route", "clip_draft", "--still", "s1", "--prompt", "x", "--seconds", 3, "--out", "clips/x.mp4", "--yes", "--cap", 50)
        self.assertEqual(code, 1)
        self.assertIn("redo limit", err)

    def test_clip_length_limits(self):
        self.approved_still()
        code, _, err = self.go("clip", "make", "--client", self.c, "--route", "clip_draft", "--still", "s1", "--prompt", "x", "--seconds", 2, "--out", "clips/x.mp4", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("3 to 15", err)

    def presenter_video(self):
        """An approved presenter still and two hooks: h1 opens on the presenter, h2 opens on a real product photo."""
        self.approved_still("pres")
        v = good_video(self.c)
        v.update(format="ugc-presenter", voice={"kind": "ai"}, presenter={"role": "business-presenter", "label": "AI presenter", "likeness": "synthetic", "talking": True, "clips": {}})
        v["scenes"][0].update(media="stills/pres.png", presenter=True, caption_from="spoken", spoken="Do you pour it too fast?", hook=True)
        v["scenes"][1].update(media="stills/pres.png", presenter=True, caption_from="spoken", spoken="You can slow the pour down.", title="")
        v["hooks"] = [{"id": "h1", "picture": "stills/pres.png", "spoken": "Do you pour it too fast?", "on_screen": "Slow down"},
                      {"id": "h2", "picture": "brand/photos/real1.jpg", "presenter": False, "spoken": "Look at this pour.", "on_screen": "Nice and easy"}]
        p = self.c / "video.json"
        p.write_text(json.dumps(v))
        for h in ("h1", "h2"):
            d = self.c / "voice" / f"i1-{h}"
            d.mkdir(parents=True)
            ff("-f", "lavfi", "-i", "sine=f=300:d=6", str(d / "voice.wav"))
            (d / "timing.json").write_text(json.dumps({"kind": "ai", "placeholder": False, "lines": []}))
        return p

    def test_presenter_clip_is_made_from_the_voice_labeled_and_must_be_approved(self):
        p = self.presenter_video()
        errs = va.validate(json.loads(p.read_text()), self.c)
        self.assertTrue(any("mouth does not move" in e for e in errs), errs)
        code, out, err = self.go("presenter", p, "--still", "pres", "--hook", "h1")
        self.assertEqual((code, Fake.calls), (0, []), "the price is shown and nothing is bought")
        self.assertIn("$0.08 per second, 5 seconds = $0.40", out)
        for h in ("h1", "h2"):
            code, out, err = self.go("presenter", p, "--still", "pres", "--hook", h, "--yes")
            self.assertEqual(code, 0, err)
        self.assertEqual(Fake.calls[0]["path"], "/minimax/h3-max/lip-sync/image-to-video")
        body = json.loads(Fake.calls[0]["body"])
        self.assertTrue(body["audio_url"].startswith("data:audio/"))
        self.assertEqual(body["resolution"], "768P")
        self.assertAlmostEqual(routes.total_spent(routes.ledger(self.c)), 0.8)
        v = json.loads(p.read_text())
        self.assertTrue(any("has not been approved" in e for e in va.validate(v, self.c)))
        for h in ("h1", "h2"):
            self.assertEqual(self.go("clip", "approve", "--client", self.c, "--file", f"clips/presenter-{h}.mp4", "--by", "Pat")[0], 0)
        self.assertEqual(va.validate(v, self.c), [])
        w1, w2 = (w for _, w in va.variants(v))
        self.assertEqual([s["kind"] for s in w1["scenes"]], ["clip", "clip", "cta"])
        self.assertEqual([s["kind"] for s in w2["scenes"]], ["photo", "clip", "cta"], "h2 opens on the product")
        self.assertEqual([w1["scenes"][0]["media_start"], w1["scenes"][1]["media_start"]], [0, 2], "one clip runs under both scenes, in step with the voice")
        self.assertEqual(w2["scenes"][1]["media_start"], 1.0, "the cut starts at 1s because the tool needs 5 seconds of voice and the voice is 6")
        for s in w1["scenes"][:2]:
            self.assertEqual(s["ai_label"], "AI presenter")
        ff("-f", "lavfi", "-i", "sine=f=500:d=6", str(self.c / "voice/i1-h1/voice.wav"))
        self.assertTrue(any("lips no longer match" in e for e in va.validate(v, self.c)), "a new voice needs a new clip")

    def test_presenter_refuses_placeholder_voice_missing_voice_and_many_hooks_at_once(self):
        p = self.presenter_video()
        self.assertIn("one hook at a time", self.go("presenter", p, "--still", "pres", "--yes")[2])
        (self.c / "voice/i1-h1/timing.json").write_text(json.dumps({"placeholder": True}))
        self.assertIn("placeholder", self.go("presenter", p, "--still", "pres", "--hook", "h1", "--yes")[2])
        shutil.rmtree(self.c / "voice/i1-h1")
        self.assertIn("make the voice first", self.go("presenter", p, "--still", "pres", "--hook", "h1", "--yes")[2])
        self.assertEqual(Fake.calls, [])

    def test_presenter_backup_routes_and_the_long_voice_price(self):
        p = self.presenter_video()
        for role, path in (("presenter_backup", "/heygen/avatar-6/turbo/image-to-video"), ("presenter_alt", "/veed/fabric-1.0")):
            Fake.calls.clear()
            self.assertEqual(self.go("presenter", p, "--still", "pres", "--hook", "h1", "--route", role, "--yes")[0], 0)
            job = [c for c in Fake.calls if c["path"] == path]
            self.assertEqual(len(job), 1)
            sent = json.loads(job[0]["body"])
            if role == "presenter_backup":      # HeyGen answers 500 to packed files: they go to fal storage first
                self.assertTrue(sent["image_url"].endswith("/uploaded/f") and sent["audio_url"].endswith("/uploaded/f"))
                self.assertEqual(sum(1 for c in Fake.calls if c["path"] == "/put/f"), 2)
            else:
                self.assertTrue(sent["image_url"].startswith("data:"))
        r = routes.settings()["routes"]["presenter"]
        self.assertEqual(routes.price_for(r, 15, None)[0], 1.2)
        self.assertEqual(routes.price_for(r, 20, None)[0], 1.92, "over 15 seconds costs 1.2 times as much")

    def test_a_failed_route_never_offers_itself_again(self):
        st = routes.settings()
        hint = routes.fallback_hint("presenter", "presenter_backup", st)
        self.assertNotIn("presenter_backup (", hint)
        self.assertIn("presenter_alt (", hint)

    def test_a_bought_clip_cannot_lose_its_ai_label(self):
        self.approved_still()
        self.go("clip", "make", "--client", self.c, "--route", "clip", "--still", "s1", "--prompt", "slow push", "--seconds", 3, "--out", "clips/a.mp4", "--yes")
        v = good_video(self.c)
        v["scenes"][1].update(kind="clip", media="clips/a.mp4")
        self.assertTrue(any("clip approve" in e for e in va.validate(copy.deepcopy(v), self.c)))
        self.go("clip", "approve", "--client", self.c, "--file", "clips/a.mp4", "--by", "Pat")
        ok = copy.deepcopy(v)
        self.assertEqual(va.validate(ok, self.c), [])
        self.assertEqual(ok["scenes"][1]["ai_label"], "AI-generated")
        for bad in ("Dramatization", ".", "Paid ad"):
            w = copy.deepcopy(v)
            w["scenes"][1].update(ai=False, ai_label=bad)
            self.assertTrue(any("must say AI" in e for e in va.validate(w, self.c)), bad)

    def video_with_speech(self):
        v = good_video(self.c)
        (self.c / "video.json").write_text(json.dumps(v))
        return self.c / "video.json"

    def test_voice_elevenlabs_default_and_openai_second_route(self):
        vp = self.video_with_speech()
        # the default AI voice is ElevenLabs, priced per 1,000 characters, and needs a voice id
        code, out, err = self.go("voice", vp, "--route", "voice", "--yes", "--cap", 50)
        self.assertEqual(code, 1)
        self.assertIn("voice-id", err + out)
        self.assertEqual(Fake.calls, [])
        code, out, err = self.go("voice", vp, "--route", "voice", "--voice", "VOICEID", "--yes", "--cap", 50)
        self.assertEqual(code, 0, err)
        self.assertIn("per 1000 characters", out)
        eleven = [c for c in Fake.calls if c["path"].startswith("/v1/text-to-speech/VOICEID")]
        self.assertEqual(len(eleven), 2)
        self.assertEqual({k.lower(): v for k, v in eleven[0]["headers"].items()}["xi-api-key"], SECRET)
        self.assertEqual(json.loads(eleven[0]["body"])["model_id"], "eleven_multilingual_v2")
        self.assertTrue((self.c / "voice" / "i1" / "voice.wav").exists())
        self.assertEqual(json.loads((self.c / "voice/i1/timing.json").read_text())["kind"], "ai")
        self.assertNotIn(SECRET, out + err)
        Fake.calls.clear()
        # the OpenAI route still works before its shutdown date, with a warning
        os.environ["VIDEO_ADS_TODAY"] = "2026-12-20"
        try:
            code, out, err = self.go("voice", vp, "--route", "voice_alt", "--yes", "--cap", 50)
        finally:
            del os.environ["VIDEO_ADS_TODAY"]
        self.assertEqual(code, 0, err)
        self.assertIn("shuts down on 2027-01-06", err)
        posts = [c for c in Fake.calls if c["path"] == "/v1/audio/speech"]
        self.assertEqual(len(posts), 2)
        self.assertEqual(json.loads(posts[0]["body"])["model"], "gpt-4o-mini-tts")
        self.assertEqual(posts[0]["headers"]["Authorization"], f"Bearer {SECRET}")

    def test_dated_model_guard_refuses_after_shutdown_and_warns_within_60_days(self):
        vp = self.video_with_speech()
        cases = [("2027-01-06", 1, "shut down on 2027-01-06"), ("2027-02-01", 1, "shut down on"), ("2026-12-20", 0, "shuts down on"), ("2026-11-10", 0, "shuts down on"), ("2026-10-01", 0, "")]
        for today, want, text in cases:
            Fake.calls.clear()
            os.environ["VIDEO_ADS_TODAY"] = today
            try:
                code, out, err = self.go("voice", vp, "--route", "voice_alt", "--yes", "--cap", 50)
            finally:
                del os.environ["VIDEO_ADS_TODAY"]
            self.assertEqual(code, want, f"{today}: {err}")
            if text:
                self.assertIn(text, err, today)
            else:
                self.assertNotIn("shuts down", err, today)
            if want:
                self.assertEqual(Fake.calls, [], "a refused route sends nothing")

    def test_headline_and_caption_must_not_say_the_same_thing(self):
        v = good_video(self.c)
        v["scenes"][1].update(title="Pours slowly and steadily", caption="It pours slowly and steadily.")
        e = va.validate(v, self.c)
        self.assertTrue(any("nearly the same thing" in x for x in e), e)

    def test_caption_over_a_headline_or_key_part_is_caught(self):
        v = good_video(self.c)
        v["scenes"][1]["key"] = [0.1, 0.5, 0.8, 0.2]
        e = va.validate(v, self.c)
        self.assertTrue(any("key part" in x for x in e), e)
        v["scenes"][1].update(key=None, title="A long headline that wraps onto many lines of the picture today", cap_at="top")
        e = va.validate(v, self.c)
        self.assertTrue(any("on the headline" in x for x in e), e)

    def test_caption_longer_than_six_words_fails(self):
        v = good_video(self.c)
        v["scenes"][1]["caption"] = "One two three four five six seven"
        self.assertTrue(any("7 words" in x for x in va.validate(v, self.c)))

    def test_voice_without_yes_buys_nothing(self):
        vp = self.video_with_speech()
        code, out, err = self.go("voice", vp, "--route", "voice")
        self.assertEqual(code, 0)
        self.assertIn("Nothing bought", out)
        self.assertEqual(Fake.calls, [])

    def test_a_key_is_never_sent_over_plain_http_to_another_host(self):
        with unittest.mock.patch.dict(os.environ, {"VIDEO_ADS_FAL_BASE": "http://example.com"}):
            code, out, err = self.go("still", "make", "--client", self.c, "--id", "s1", "--ref", "brand/photos/ref.png", "--prompt", "x", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("never sent over plain http", err)

    def test_spend_add_records_money_spent_in_an_app(self):
        self.go("spend", "add", "higgsfield", "3.5", "--what", "5 credits clip", "--client", self.c)
        self.assertEqual(routes.total_spent(routes.ledger(self.c)), 3.5)

    def test_manual_route_clip_is_registered_as_ai_and_needs_a_person(self):
        (self.c / "clips").mkdir()
        shutil.copy(self.media / "a.mp4", self.c / "clips/h.mp4")
        self.assertEqual(self.go("clip", "add", "--client", self.c, "--file", "clips/h.mp4", "--made-with", "higgsfield")[0], 0)
        v = good_video(self.c)
        v["scenes"][1].update({"kind": "clip", "media": "clips/h.mp4"})
        self.assertIn("not been approved by a person", " ".join(va.validate(v, self.c)))
        self.assertEqual(self.go("clip", "add", "--client", self.c, "--file", "clips/h.mp4", "--made-with", "higgsfield", "--approved-by", "Pat")[0], 0)
        self.assertNotIn("approved by a person", " ".join(va.validate(v, self.c)))


class TestPlanAndCost(Base):
    def test_plan_every_format_and_length_adds_up_and_blocks_until_filled(self):
        fm = json.loads((HERE / "references" / "formats.json").read_text())
        for name in fm["formats"]:
            for L in (6, 15, 30):
                out = self.c / f"v-{name}-{L}.json"
                code, o, e = run("plan", self.c / "brief.json", "--idea", "i1", "--format", name, "--length", L, "--hooks", 3, "--client", self.c, "--out", out)
                self.assertEqual(code, 0, f"{name} {L}: {e}")
                v = json.loads(out.read_text())
                self.assertAlmostEqual(sum(s["duration"] for s in v["scenes"]), L, places=3, msg=f"{name} {L}")
                self.assertEqual(v["scenes"][-1]["kind"], "cta")
                self.assertTrue(v["scenes"][0]["hook"])
                self.assertEqual(len(v["hooks"]), 3)
                self.assertTrue(va.validate(v, self.c), "a fresh plan must not pass: it has unfilled words and no media")

    def test_plan_refuses_unapproved_or_static_idea(self):
        b = json.loads((self.c / "brief.json").read_text())
        b["ideas"][0]["status"] = "proposed"
        (self.c / "brief.json").write_text(json.dumps(b))
        code, _, err = run("plan", self.c / "brief.json", "--idea", "i1", "--client", self.c, "--out", self.c / "x.json")
        self.assertEqual(code, 1)
        self.assertIn("approved", err)

    def test_presenter_format_adds_a_labeled_business_presenter(self):
        run("plan", self.c / "brief.json", "--idea", "i1", "--format", "ugc-presenter", "--client", self.c, "--out", self.c / "p.json")
        p = json.loads((self.c / "p.json").read_text())["presenter"]
        self.assertEqual(p["role"], "business-presenter")
        self.assertTrue(p["label"])

    def test_cost_counts_stills_clips_voice_and_writes_estimate(self):
        v = good_video(self.c)
        v["scenes"][1].update({"media": "", "still_prompt": "a scene", "motion_source": "ai_clip", "duration": 2})
        (self.c / "video.json").write_text(json.dumps(v))
        code, out, err = run("cost", self.c / "video.json", "--tier", "draft")
        self.assertEqual(code, 0, err)
        e = json.loads((self.c / "estimate.json").read_text())
        steps = {r["step"]: r for r in e["rows"]}
        self.assertEqual(steps["stills"]["dollars"], 0.12)
        self.assertEqual(steps["AI clips"]["dollars"], round(0.05 * 3, 2))   # a draft clip is the 3 second minimum
        self.assertGreater(e["worst_case"], e["expected"])
        code, out, err = run("cost", self.c / "video.json", "--cap", 0.2)
        self.assertIn("WARNING", out)


class TestPlanCounts(Base):
    """Found by the practice jobs in evals/: the cost table counted stills that nobody has to make, and "Free" became "$Free"."""

    def plan_for(self, fmt, hooks=3):
        self.assertEqual(run("plan", self.c / "brief.json", "--client", self.c, "--idea", "i1", "--format", fmt, "--length", 15, "--hooks", hooks,
                                 "--out", self.c / "v.json", "--force")[0], 0)
        return json.loads((self.c / "v.json").read_text())

    def test_own_footage_needs_no_stills(self):
        for fmt in ("service-walkthrough", "real-customer", "app-demo"):
            self.assertEqual(va.stills_to_make(self.plan_for(fmt), self.c), [], fmt)

    def test_each_hook_picture_is_counted_once_and_a_presenter_needs_one_still(self):
        v = self.plan_for("product-in-hand")
        need = va.stills_to_make(v, self.c)
        self.assertEqual([x for x in need if x.startswith("hook")], ["hook h1", "hook h2", "hook h3"])
        self.assertEqual(len(need), 3 + sum(1 for s in v["scenes"] if s.get("still_prompt") and not s.get("hook")))
        self.assertEqual(va.stills_to_make(self.plan_for("ugc-presenter"), self.c).count("presenter"), 1)

    def test_plan_does_not_write_captions_its_own_check_refuses(self):
        for fmt in json.loads((HERE / "references/formats.json").read_text())["formats"]:
            v = self.plan_for(fmt)
            for s in v["scenes"]:
                said = s["spoken"] if s.get("caption_from") == "spoken" else s.get("caption", "")
                if s.get("caption_from") != "spoken" and s["kind"] != "cta":
                    self.assertLessEqual(len(said.split()), va.MAX_CAP_WORDS, (fmt, s["id"]))
                self.assertFalse(s["title"] and said and va.same_words(s["title"], said), (fmt, s["id"]))

    def test_one_hook_is_refused_at_plan_time(self):
        code, _, err = run("plan", self.c / "brief.json", "--client", self.c, "--idea", "i1", "--format", "offer", "--length", 15, "--hooks", 1, "--out", self.c / "v.json")
        self.assertNotEqual(code, 0)
        self.assertIn("--hooks 2 or more", err)

    def test_price_words(self):
        for offer, want in (({"price": "64"}, "$64"), ({"price": "$64"}, "$64"), ({"what": "Free inspection", "price": "Free"}, ""), ({"what": "A consult", "price": "Free"}, "Free"), ({}, "")):
            self.assertEqual(va.price_words(offer), want)


class TestCaptionsAndScript(Base):
    def test_spoken_captions_show_every_word_in_short_groups(self):
        words = "You pour it, it runs too fast, and the cup tastes thin.".split()
        groups = va.caption_chunks(words)
        self.assertEqual([k for g in groups for k in g], list(range(len(words))), "no word is lost or repeated")
        self.assertTrue(all(2 <= len(g) <= va.MAX_CAP_WORDS for g in groups), groups)
        v = good_video(self.c)
        v["scenes"][1].update(duration=4, caption_from="spoken", spoken=" ".join(words), title="")
        v["scenes"][0]["duration"] = 1.5
        v["scenes"][2]["duration"] = 2
        self.assertEqual(va.validate(v, self.c), [])
        plan = va.build_one(v, self.c, "9x16", self.c / "hf")
        mine = [c for c in plan["captions"] if 1.5 <= c["start"] < 5.5]
        self.assertEqual(" ".join(c["text"] for c in mine), " ".join(words))
        self.assertTrue(all(x["end"] <= y["start"] + 1e-6 for x, y in zip(mine, mine[1:])), "groups never overlap")

    def test_too_many_words_for_the_seconds_is_refused(self):
        v = good_video(self.c)
        v["scenes"][1].update(caption_from="spoken", spoken="one two three four five six seven eight nine ten", title="")
        self.assertTrue(any("too fast to say" in e for e in va.validate(v, self.c)))

    def test_feature_list_script_gets_a_warning_not_a_failure(self):
        v = {"scenes": [{"kind": "photo", "spoken": x} for x in ("Gooseneck spout.", "Walnut handle.", "Dial in lid.")] + [{"kind": "cta", "spoken": "Order now"}]}
        w = va.script_warnings(v)
        self.assertTrue(any("feature list" in x for x in w) and any("never says 'you'" in x for x in w), w)
        v["scenes"][1]["spoken"] = "The thin spout lets you pour slowly without a shaky wrist."
        self.assertEqual(va.script_warnings(v), [])

    def test_real_customer_needs_written_permission_and_no_ai_person(self):
        v = good_video(self.c)
        v["format"] = "real-customer"
        self.assertTrue(any("'customer' block" in e for e in va.validate(v, self.c)))
        (self.c / "ok.txt").write_text("yes")
        v["customer"] = {"name": "Sam P.", "permission": "ok.txt"}
        self.assertEqual(va.validate(v, self.c), [])


class TestCutoutAndQC(Base):
    def test_cutout_keeps_white_inside_and_clears_the_edge(self):
        out = self.c / "cut.png"
        code, o, e = run("cutout", "--image", self.c / "brand/photos/ref.png", "--out", out)
        self.assertEqual(code, 0, e)
        raw = subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-vf", "format=rgba", "-f", "rawvideo", "-"], capture_output=True).stdout
        px = lambda x, y: raw[(y * 200 + x) * 4 + 3]
        self.assertEqual(px(5, 5), 0)          # outside: gone
        self.assertEqual(px(100, 100), 255)    # the white square inside the product: kept
        self.assertEqual(px(60, 60), 255)

    def test_cutout_refuses_a_busy_background(self):
        ff("-f", "lavfi", "-i", "testsrc=s=200x200", "-frames:v", "1", str(self.c / "busy.png"))
        code, _, err = run("cutout", "--image", self.c / "busy.png", "--out", self.c / "no.png")
        self.assertEqual(code, 1)
        self.assertIn("did not work", err)

    def plan_for(self, w, h, dur, bounds, cap_box):
        return {"width": w, "height": h, "duration": dur, "length": 6, "captions": [{"start": 0.2, "end": dur - .1, "text": "Hello"}], "caption_box": cap_box,
                "title_box": {"x": 60, "y": 300, "w": 900, "h": 200}, "accent": "#e9b44c", "scene_bounds": bounds, "cta_start": dur - 2,
                "texts": ["Hello there"], "spell_ok": [], "ai_scenes": [], "voice_kind": "none"}

    def test_qc_fails_a_black_silent_frozen_video_with_no_text(self):
        mp4 = self.c / "bad.mp4"
        ff("-f", "lavfi", "-i", "color=c=black:s=1080x1920:d=6:r=30", "-pix_fmt", "yuv420p", str(mp4))
        r = va.qc(mp4, self.plan_for(1080, 1920, 6, [], {"x": 65, "y": 1000, "w": 950, "h": 190}))
        st = {c["name"]: c["status"] for c in r["checks"]}
        for name in ("captions", "first second", "black frames", "frozen frames", "end card"):
            self.assertEqual(st[name], "fail", name)
        self.assertEqual(st["loudness"], "skip", "a silent video is skipped, never passed")

    def test_qc_catches_a_wrong_size_and_a_one_frame_flash(self):
        mp4 = self.c / "flash.mp4"
        ff("-f", "lavfi", "-i", "testsrc2=s=720x1280:d=6:r=30", "-vf", "drawbox=enable='between(t,3,3.04)':x=0:y=0:w=720:h=1280:color=white:t=fill", "-pix_fmt", "yuv420p", str(mp4))
        r = va.qc(mp4, self.plan_for(1080, 1920, 6, [], {"x": 65, "y": 1000, "w": 950, "h": 190}))
        st = {c["name"]: c for c in r["checks"]}
        self.assertEqual(st["size"]["status"], "fail")
        self.assertEqual(st["glitch frames"]["status"], "fail")
        self.assertIn("3.0", st["glitch frames"]["detail"])

    def test_longest_hold_check_fails_a_still_picture_and_passes_a_moving_one(self):
        still, moving = self.c / "still.mp4", self.c / "moving.mp4"
        ff("-f", "lavfi", "-i", "color=c=0x336699:s=1080x1920:d=6:r=30", "-pix_fmt", "yuv420p", str(still))
        ff("-f", "lavfi", "-i", "mandelbrot=s=1080x1920:r=30", "-t", "6", "-pix_fmt", "yuv420p", str(moving))
        longest, bad = va.hold_problems(still, [[0, 3], [3, 6]])
        self.assertTrue(any("almost no motion" in b for b in bad), bad)
        self.assertTrue(any("in its first second" in b for b in bad), bad)
        longest, bad = va.hold_problems(moving, [[0, 2], [2, 4], [4, 6]])
        self.assertEqual(bad, [], bad)
        longest, bad = va.hold_problems(moving, [[0, 5], [5, 6]])
        self.assertTrue(any("no cut" in b for b in bad), bad)
        self.assertTrue(any("first 6 seconds" in b for b in bad), bad)

    def test_qc_has_14_checks_including_hold_and_caption_overlap(self):
        mp4 = self.c / "m.mp4"
        ff("-f", "lavfi", "-i", "mandelbrot=s=1080x1920:r=30", "-t", "6", "-pix_fmt", "yuv420p", str(mp4))
        plan = self.plan_for(1080, 1920, 6, [2.0, 4.0], {"x": 65, "y": 1000, "w": 950, "h": 190})
        plan["scene_spans"] = [[0, 2], [2, 4], [4, 6]]
        plan["ai_scenes"] = ["a"]
        plan["scene_boxes"] = [{"id": "a", "caption": [0.1, 0.5, 0.8, 0.1], "title": [0.05, 0.5, 0.9, 0.1], "key": None}]
        r = va.qc(mp4, plan)
        st = {c["name"]: c for c in r["checks"]}
        self.assertEqual(len(r["checks"]), 14)
        self.assertEqual(st["longest hold"]["status"], "pass")
        self.assertEqual(st["caption overlap"]["status"], "fail")

    def test_spelling_check_catches_a_typo_and_allows_brand_words(self):
        bad, n = va.spelling_problems(["A thin, steady stream", "Wlanut handle", "Visit Otogear"], ["otogear"])
        if n < 0:
            self.skipTest("no dictionary on this computer")
        self.assertEqual(bad, ["Wlanut"])

    def test_sheet_makes_a_picture(self):
        mp4 = self.c / "s.mp4"
        ff("-f", "lavfi", "-i", "testsrc2=s=360x640:d=4:r=30", "-pix_fmt", "yuv420p", str(mp4))
        self.assertEqual(run("sheet", mp4, "--frames", 8, "--cols", 4)[0], 0)
        self.assertGreater((self.c / "s-sheet.png").stat().st_size, 1000)


class TestMixAndLaunch(Base):
    def test_mix_sets_loudness_and_writes_the_ai_note(self):
        silent = self.c / "silent.mp4"
        ff("-f", "lavfi", "-i", "testsrc2=s=270x480:d=4:r=30", "-pix_fmt", "yuv420p", str(silent))
        voice, music = self.c / "v.wav", self.c / "m.wav"
        ff("-f", "lavfi", "-i", "sine=f=440:d=3", str(voice))
        ff("-f", "lavfi", "-i", "sine=f=110:d=2", str(music))
        out = self.c / "mixed.mp4"
        va.mix(silent, voice, music, -17, 4.0, out, "AI-generated content. Test.")
        i, p = va.loudness(out)
        self.assertTrue(-18.5 <= i <= -14.5, i)
        self.assertLessEqual(p, -1.0)
        tags = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_format", "-of", "json", str(out)], capture_output=True, text=True).stdout)["format"]["tags"]
        self.assertIn("AI-generated", tags["comment"])

    def test_launch_makes_one_unapproved_row_per_hook_and_refuses_a_failed_check(self):
        v = good_video(self.c)
        v["hooks"] = [{"id": "h1", "picture": "brand/photos/real1.jpg", "spoken": "Is it too fast?", "on_screen": "Slow down"},
                      {"id": "h2", "picture": "brand/photos/real1.jpg", "spoken": "Know it is ready.", "on_screen": "Water temp, at a glance"}]
        v["scenes"][0]["hook"] = True
        vp = self.c / "video.json"
        vp.write_text(json.dumps(v))
        for h in ("h1", "h2"):
            for size in va.SIZES:
                d = self.c / "creative" / f"i1-{h}"
                d.mkdir(parents=True, exist_ok=True)
                (d / f"{size}.mp4").write_bytes(b"x")
                (d / f"qc-{size}.json").write_text(json.dumps({"file": f"{size}.mp4", "checks": [{"name": "size", "status": "pass", "detail": ""}]}))
        code, out, err = run("launch", vp, "--client", self.c, "--campaign", "demo-sales")
        self.assertEqual(code, 0, err)
        rows = json.loads((self.c / "launch-sheet.json").read_text())
        self.assertEqual([r["ad_name"] for r in rows], ["i1 | video | h1", "i1 | video | h2"])
        for r in rows:
            self.assertFalse(r["approved"])
            self.assertEqual(set(r["files"]) - {"video"}, {"1x1", "4x5", "9x16"})
            self.assertEqual(r["cta"], "SHOP_NOW")
            self.assertEqual(r["test"], {"variable": "hook", "versions": ["h1", "h2"], "same_body": True})
        (self.c / "creative/i1-h2/1x1.mp4").write_bytes(b"x")
        (self.c / "creative/i1-h2/qc-1x1.json").write_text(json.dumps({"file": "x", "checks": [{"name": "size", "status": "fail", "detail": "bad"}]}))
        code, out, err = run("launch", vp, "--client", self.c)
        self.assertEqual(code, 1)
        self.assertIn("failed its checks", err)


class TestVoiceCommand(Base):
    def test_own_voice_with_word_times_and_a_line_too_long(self):
        v = good_video(self.c)
        (self.c / "video.json").write_text(json.dumps(v))
        ff("-f", "lavfi", "-i", "sine=f=200:d=6", str(self.c / "mine.wav"))
        words = [{"w": w, "s": round(0.2 + i * .3, 2), "e": round(0.45 + i * .3, 2)} for i, w in enumerate("Is it too fast It pours slowly".split())]
        (self.c / "words.json").write_text(json.dumps(words))
        code, out, err = run("voice", self.c / "video.json", "--route", "own", "--file", self.c / "mine.wav", "--words", self.c / "words.json")
        self.assertEqual(code, 0, err)
        t = json.loads((self.c / "voice/i1/timing.json").read_text())
        self.assertEqual(t["kind"], "own")
        self.assertEqual(t["lines"][0]["words"][0], {"w": "Is", "s": 0.2, "e": 0.45})
        (self.c / "words.json").write_text(json.dumps(words[:3]))
        self.assertEqual(run("voice", self.c / "video.json", "--route", "own", "--file", self.c / "mine.wav", "--words", self.c / "words.json")[0], 1)

    @unittest.skipUnless(shutil.which("say"), "macOS say is needed")
    def test_placeholder_voice_is_labeled_and_too_long_lines_stop(self):
        v = good_video(self.c)
        (self.c / "video.json").write_text(json.dumps(v))
        code, out, err = run("voice", self.c / "video.json", "--route", "voice_placeholder")
        self.assertEqual(code, 0, err)
        self.assertIn("PLACEHOLDER", out)
        t = json.loads((self.c / "voice/i1/timing.json").read_text())
        self.assertTrue(t["placeholder"])
        v["scenes"][1]["spoken"] = "This line has far too many words to be spoken inside a two second scene at all"
        (self.c / "video.json").write_text(json.dumps(v))
        code, out, err = run("voice", self.c / "video.json", "--route", "voice_placeholder")
        self.assertEqual(code, 1)
        self.assertIn("Shorten the words", err)


class TestReviewFixes(Base):
    """Codex review: a competitor file must never reach a model, a testimonial must be real words, and person checks run before any upload."""

    def go(self, *args):
        return run(*args)

    def approved_still(self, sid="s1"):
        (self.c / "stills").mkdir(exist_ok=True)
        ff("-i", str(self.media / "a.png"), "-frames:v", "1", str(self.c / "stills" / f"{sid}.png"))
        routes.register_still(self.c, sid, f"stills/{sid}.png", ["brand/photos/ref.png"], "p", "still_free")
        routes.likeness_sheet(self.c, sid)
        routes.approve_still(self.c, sid, "Pat", routes.LIKENESS_ITEMS)

    def repoint(self, sid="s1"):
        shutil.copy(self.media / "a.png", self.c / "research" / "their-ad.png")
        d = routes.load_stills(self.c)
        routes.find_still(d, sid)["file"] = "research/their-ad.png"
        routes.save_stills(self.c, d)

    def test_a_still_file_under_research_is_refused_at_registration(self):
        shutil.copy(self.media / "a.png", self.c / "research" / "their-ad.png")
        with self.assertRaisesRegex(routes.Stop, "competitor's ad"):
            routes.register_still(self.c, "s1", "research/their-ad.png", ["brand/photos/ref.png"], "p", "still_free")

    def test_a_still_repointed_to_research_is_refused_before_a_clip_upload(self):
        self.approved_still()
        self.repoint()
        Fake.calls.clear()
        code, out, err = self.go("clip", "make", "--client", self.c, "--route", "clip", "--still", "s1", "--prompt", "slow push", "--seconds", 5,
                                 "--out", "clips/a.mp4", "--yes", "--cap", 50)
        self.assertEqual(code, 1)
        self.assertIn("never sent to a model", err)
        self.assertEqual(Fake.calls, [])

    def test_a_still_repointed_to_research_is_refused_before_a_presenter_upload(self):
        self.approved_still()
        self.repoint()
        ff("-f", "lavfi", "-i", "sine=f=300:d=6", str(self.c / "v.wav"))
        Fake.calls.clear()
        with self.assertRaisesRegex(routes.Stop, "competitor's ad"):
            routes.make_presenter(self.c, "s1", "v.wav", "clips/p.mp4", True, 50, None, self.c / ".env")
        self.assertEqual(Fake.calls, [])

    def own_person(self, ai_ok=True, rules=""):
        cj = json.loads((self.c / "client.json").read_text())
        (self.c / "advertiser.json").write_text(json.dumps({**cj, "type": "own", "people": [
            {"name": "Sam Owner", "is_owner": True, "may_appear": True, "ai_ok": ai_ok, "references": ["brand/photos/ref.png"]}]}))
        if rules:
            (self.c / "rules.md").write_text("## AI pictures\n\n" + rules + "\n")

    def make_person_still(self):
        return self.go("still", "make", "--client", self.c, "--id", "p1", "--ref", "brand/photos/ref.png", "--prompt", "Sam at the bench",
                       "--person-ref", "--person", "Sam Owner", "--send-photo-ok", "--yes")

    def test_person_with_ai_ok_false_is_refused_before_the_provider_is_called(self):
        self.own_person(ai_ok=False)
        code, out, err = self.make_person_still()
        self.assertEqual(code, 1)
        self.assertIn("only in real footage", err)
        self.assertEqual(Fake.calls, [])

    def test_rules_md_with_ai_people_off_is_refused_before_the_provider_is_called(self):
        self.own_person(rules="- People made from their reference photos: no")
        code, out, err = self.make_person_still()
        self.assertEqual(code, 1)
        self.assertIn("only in real footage", err)
        self.assertEqual(Fake.calls, [])
        self.own_person()
        (self.c / "rules.md").unlink()
        self.assertEqual(self.make_person_still()[0], 0)
        self.assertTrue(Fake.calls)

    def _testimonial(self, quote, name, proof):
        v = good_video(self.c)
        v["scenes"][1].update({"kind": "testimonial", "quote": quote, "name": name, "proof": proof})
        return v

    def test_an_invented_quote_with_an_unrelated_file_fails(self):
        (self.c / "unrelated.txt").write_text("Order 1182 shipped on Monday.")
        e = " ".join(va.validate(self._testimonial("Best widget I ever bought", "Jo P.", "unrelated.txt"), self.c))
        self.assertIn("not found word for word", e)
        self.assertIn("offer.proof", e)
        shutil.copy(self.media / "a.png", self.c / "shot.png")
        self.assertIn("not text", " ".join(va.validate(self._testimonial("Best widget I ever bought", "Jo P.", "shot.png"), self.c)))

    def test_a_real_quote_in_offer_proof_or_a_text_proof_file_passes(self):
        cj = json.loads((self.c / "client.json").read_text())
        cj["offer"]["proof"] = ["Jo P.: \"Best widget I ever bought\""]
        (self.c / "client.json").write_text(json.dumps(cj))
        shutil.copy(self.media / "a.png", self.c / "shot.png")
        self.assertEqual(va.validate(self._testimonial("best  widget I ever bought", "Jo P.", "shot.png"), self.c), [])
        self.assertTrue(va.validate(self._testimonial("Best widget I ever bought", "Sam Q.", "shot.png"), self.c), "the name must be with the quote")
        (self.c / "msg.txt").write_text("From Ana R.\nIt pours slowly and I love it.")
        self.assertEqual(va.validate(self._testimonial("It pours slowly and I love it.", "Ana R.", "msg.txt"), self.c), [])


class TestReviewRound2(Base):
    """Round 2: the customer's name is bound to the quote, the advertiser-wide AI rule comes first, and the bytes sent are the bytes checked."""

    def go(self, *args):
        return run(*args)

    def _testimonial(self, quote, name, proof):
        v = good_video(self.c)
        v["scenes"][1].update({"kind": "testimonial", "quote": quote, "name": name, "proof": proof})
        return v

    def _set_proof(self, lines):
        cj = json.loads((self.c / "client.json").read_text())
        cj["offer"]["proof"] = lines
        (self.c / "client.json").write_text(json.dumps(cj))

    def test_a_name_inside_another_name_does_not_count(self):
        self._set_proof(["Joanne: This worked"])
        shutil.copy(self.media / "a.png", self.c / "shot.png")
        self.assertTrue(va.validate(self._testimonial("This worked", "Ann", "shot.png"), self.c))
        (self.c / "msg.txt").write_text("Joanne: This worked")
        self.assertTrue(va.validate(self._testimonial("This worked", "Ann", "msg.txt"), self.c))
        self.assertEqual(va.validate(self._testimonial("This worked", "Joanne", "msg.txt"), self.c), [])

    def test_one_customers_quote_cannot_borrow_another_customers_name(self):
        (self.c / "two.txt").write_text("Ana R. wrote:\nIt pours slowly.\n\nBen T. wrote:\nThe dial is great.\n")
        self.assertTrue(va.validate(self._testimonial("It pours slowly.", "Ben T.", "two.txt"), self.c))
        self.assertEqual(va.validate(self._testimonial("It pours slowly.", "Ana R.", "two.txt"), self.c), [])
        self._set_proof(["Ana R.: It pours slowly.", "Ben T.: The dial is great."])
        shutil.copy(self.media / "a.png", self.c / "shot.png")
        self.assertTrue(va.validate(self._testimonial("The dial is great.", "Ana R.", "shot.png"), self.c))
        self.assertEqual(va.validate(self._testimonial("The dial is great.", "Ben T.", "shot.png"), self.c), [])

    def test_rules_md_people_off_beats_a_permission_file_and_nothing_is_sent(self):
        cj = json.loads((self.c / "client.json").read_text())
        (self.c / "advertiser.json").write_text(json.dumps({**cj, "type": "own", "people": []}))
        (self.c / "rules.md").write_text("## AI pictures\n\n- People made from their reference photos: no\n")
        (self.c / "ok.txt").write_text("Lee agrees to be in the ad.")
        code, out, err = self.go("still", "make", "--client", self.c, "--id", "p1", "--ref", "brand/photos/ref.png", "--prompt", "Lee at the desk",
                                 "--person-ref", "--person", "Lee Stranger", "--permission", "ok.txt", "--send-photo-ok", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("turns off AI pictures of people", err)
        self.assertEqual(Fake.calls, [])

    def _research_file(self):
        ff("-f", "lavfi", "-i", "color=c=red:s=64x64", "-frames:v", "1", str(self.c / "research" / "their-ad.png"))
        return self.c / "research" / "their-ad.png"

    def test_a_link_that_points_into_research_is_refused(self):
        os.symlink(self._research_file(), self.c / "brand/photos/link.png")
        with self.assertRaisesRegex(routes.Stop, "competitor's ad"):
            routes.outgoing(self.c, "brand/photos/link.png")
        code, out, err = self.go("still", "make", "--client", self.c, "--id", "s1", "--ref", "brand/photos/link.png", "--prompt", "x", "--yes")
        self.assertEqual(code, 1)
        self.assertEqual(Fake.calls, [])

    def test_the_bytes_sent_are_the_checked_file_even_if_the_link_is_swapped_after_the_gate(self):
        theirs = self._research_file()
        link = self.c / "brand/photos/link.png"
        os.symlink(self.c / "brand/photos/ref.png", link)
        real_gate, calls = routes.outgoing, []

        def gate_then_swap(client, rel):
            item = real_gate(client, rel)
            calls.append(rel)
            if len(calls) == 2:                     # the gate that feeds the upload: swap the link right after it
                link.unlink()
                os.symlink(theirs, link)
            return item

        with unittest.mock.patch.object(routes, "outgoing", gate_then_swap):
            code, out, err = self.go("still", "make", "--client", self.c, "--id", "s1", "--ref", "brand/photos/link.png", "--prompt", "x", "--yes")
        self.assertEqual(code, 1, "after the upload, registration checks the link again and refuses the swapped one")
        self.assertIn("competitor's ad", err)
        sent = json.loads(Fake.calls[0]["body"])["image_urls"][0]
        self.assertEqual(sent, routes.data_uri(routes.Outgoing("ref.png", (self.c / "brand/photos/ref.png").read_bytes())))
        self.assertNotIn(__import__("base64").b64encode(theirs.read_bytes()).decode(), sent)


def builder_errors_for_rows(rows):
    """Run the launch rows through the ad-builder skill's own validator, if that plugin sits next to this one (the repo does).
    Returns the errors that name an ad. None means the ad builder is not here."""
    base = HERE.parents[2] / "jah-ad-builder" / "skills" / "jah-ad-builder"
    if not (base / "scripts" / "ad_package.py").exists():
        return None
    sys.path.insert(0, str(base / "scripts"))
    import ad_package
    pkg = json.loads((base / "templates" / "ad-package.example.json").read_text())
    ads = []
    for r in rows:
        ad = {k: v for k, v in r.items() if k not in ("idea", "format", "approved", "ai_labels", "test")}
        ad["name"] = ad.pop("ad_name")
        ads.append(ad)
    pkg["ads"] = ads
    err, _warn = ad_package.check(pkg, None)
    return [e for e in err if e.startswith("ads[")]


class TestExampleAndTemplate(unittest.TestCase):
    def test_the_shipped_example_passes_validate(self):
        v = json.loads((EXAMPLE / "video.json").read_text())
        self.assertEqual(va.validate(v, EXAMPLE), [])
        self.assertEqual(len(v["hooks"]), 2)
        self.assertEqual(v["length"], 15)

    def test_the_example_stills_are_approved_by_a_person_with_a_likeness_check(self):
        items = routes.load_stills(EXAMPLE)["items"]
        self.assertEqual(len(items), 16)
        for it in items:
            self.assertEqual(it["status"], "approved")
            self.assertTrue(it["approved_by"])
            self.assertTrue(all(it["likeness"]["checked"].values()))
            self.assertTrue((EXAMPLE / it["file"]).exists())

    def test_template_is_a_valid_start(self):
        tmp = Path(tempfile.mkdtemp())
        shutil.copy(HERE / "template" / "video.json", tmp / "video.json")
        errs = va.validate(json.loads((tmp / "video.json").read_text()), tmp)
        self.assertEqual(errs, [], errs)

    def test_face_band_blocks_a_title_on_a_face_and_low_title_fixes_it(self):
        tmp = Path(tempfile.mkdtemp())
        v = json.loads((HERE / "template" / "video.json").read_text())
        v["scenes"][1].update({"face": {"9x16": [0.1, 0.3]}, "title": "A title over the face"})
        self.assertTrue(any("title would cover the face" in e for e in va.validate(v, tmp)))
        v["scenes"][1].update({"title_at": "low", "face": {"9x16": [0.05, 0.25]}})
        self.assertFalse(any("title would cover" in e for e in va.validate(v, tmp)))
        v["scenes"][1]["face"] = {"9x16": [0.3, 0.9]}
        self.assertTrue(any("caption would cover the face" in e for e in va.validate(v, tmp)))

    def test_caption_and_title_never_overlap_in_any_size(self):
        for size in va.SIZES:
            for kind in ("photo", "card", "cta"):
                s = {"kind": kind, "title": "Pour slower. Brew better.", "cutout": kind == "card"}
                L = va.layout_for(size, s)
                self.assertLess(L["title_bottom"], L["cap_top"], f"{size} {kind}")
                self.assertLessEqual(L["cap_top"] + L["cap_h"], L["st"] + L["sh"] + 40, f"{size} {kind}")

    def test_launch_rows_are_valid_for_the_ad_builder(self):
        tmp = Path(tempfile.mkdtemp())
        shutil.copytree(EXAMPLE, tmp / "c")
        c = tmp / "c"
        for h in ("h1", "h2"):
            for size in va.SIZES:
                d = c / "creative" / f"kettle-pour-{h}"
                d.mkdir(parents=True, exist_ok=True)
                (d / f"{size}.mp4").write_bytes(b"x")
                (d / f"qc-{size}.json").write_text(json.dumps({"file": "x", "checks": [{"name": "size", "status": "pass", "detail": ""}]}))
        (c / "client.json").write_text(json.dumps({**json.loads((c / "client.json").read_text())}))
        code, out, err = run("launch", c / "video.json", "--client", c, "--campaign", "oto-sales")
        self.assertEqual(code, 0, err)
        rows = json.loads((c / "launch-sheet.json").read_text())
        self.assertEqual([r["ai_labels"]["scenes"] for r in rows][0], ["hook", "spout", "pour", "dial", "cup", "cta"])
        errs = builder_errors_for_rows(rows)
        if errs is None:
            self.skipTest("the ad-builder plugin is not next to this one")
        self.assertEqual(errs, [])


@unittest.skipUnless(os.environ.get("RUN_RENDER") and shutil.which("npx"), "set RUN_RENDER=1 for the real HyperFrames render (a skipped test is not a pass)")
class TestRender(unittest.TestCase):
    def test_render_example_one_hook_all_sizes(self):
        tmp = Path(tempfile.mkdtemp())
        shutil.copytree(EXAMPLE, tmp / "ex")
        code, out, err = run("render", tmp / "ex" / "video.json", "--hooks", "h1")
        self.assertEqual(code, 0, out + err)
        self.assertIn("longest hold", out)
        self.assertIn("caption overlap", out)
        for size in va.SIZES:
            self.assertTrue((tmp / "ex" / "creative" / "kettle-pour-h1" / f"{size}.mp4").exists())


if __name__ == "__main__":
    unittest.main()
