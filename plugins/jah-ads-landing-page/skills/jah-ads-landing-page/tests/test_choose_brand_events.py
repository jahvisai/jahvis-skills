"""Tests for the choosing step, brand colors, the Meta event rules, text-message consent, the design brief and the machine-look check.
Run from this skill folder:  python3 -m unittest discover -s tests"""
import contextlib
import io
import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import ai_look as AL  # noqa: E402
import brand as B  # noqa: E402
import build_page as bp  # noqa: E402
import choose as CH  # noqa: E402

EXAMPLE = HERE / "example" / "bright-smile"
EVENTS = json.loads((HERE / "template" / "lib" / "events.json").read_text())


def run(argv):
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf), contextlib.redirect_stderr(buf):
        code = bp.main(argv)
    return code, buf.getvalue()


def write(p: Path, o):
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(o))


def client(tmp, name, industry, goal, offer="", extra=None, kpis=None, status="approved", hook="x"):
    c = Path(tmp) / name
    cj = {"name": name, "industry": industry, "goal": {"result": goal}, "offer": {"what": offer, "proof": ["a"]}, "privacy_url": "https://x.org/p", "phone": "(650) 555-3321"}
    cj.update(extra or {})
    write(c / "client.json", cj)
    write(c / "brief.json", {"ideas": [{"id": "i1", "name": "idea", "status": status, "hook": hook, "main_point": ""}]})
    if kpis:
        write(c / "kpis.json", kpis)
    return c


class Choose(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def pick(self, *a, **k):
        return CH.choose(client(self.tmp.name, *a, **k), "i1")

    def test_example_dentist_gets_visit_and_lead(self):
        r = CH.choose(EXAMPLE, "new-patient-99")
        self.assertEqual((r["decision"], r["template"], r["style"], r["event"]["name"]), ("build", "visit", "a", "Lead"))
        self.assertTrue(r["regulated"])
        self.assertEqual(r["business_type"]["id"], "dentist")

    def test_same_files_give_the_same_answer(self):
        self.assertEqual(CH.choose(EXAMPLE, "saturday-open"), CH.choose(EXAMPLE, "saturday-open"))

    def test_plumber_who_wants_a_price_gets_quote(self):
        r = self.pick("Northside Plumbing", "plumbing", "instant repair price", "Free repair estimate")
        self.assertEqual((r["template"], r["event"]["name"]), ("quote", "Lead"))

    def test_nonprofit_gets_donate_with_a_value_and_an_honest_note(self):
        r = self.pick("Food Bank", "nonprofit food bank", "monthly gifts", "Give a gift")
        self.assertEqual(r["template"], "donate")
        self.assertEqual(r["event"]["name"], "InitiateCheckout")
        self.assertIn("amount", r["event"]["value"])
        self.assertTrue(any("gift started" in n for n in r["notes"]))
        self.assertTrue(any("donation page" in m for m in r["missing"]))

    def test_app_waitlist_gets_app(self):
        r = self.pick("Pocket", "mobile app", "join the waitlist", "A budgeting app")
        self.assertEqual(r["template"], "app")

    def test_gym_free_class_reports_start_trial(self):
        r = self.pick("Iron Gym", "gym", "free class for new members", "First class free")
        self.assertEqual((r["template"], r["event"]["name"]), ("trial", "StartTrial"))

    def test_webinar_reports_complete_registration(self):
        r = self.pick("Acme Summit", "event", "register for the webinar", "A live workshop")
        self.assertEqual((r["template"], r["event"]["name"]), ("event", "CompleteRegistration"))

    def test_product_page_never_reports_purchase(self):
        r = self.pick("Oak Coffee", "ecommerce", "buy a bag", "Fresh coffee", extra={"checkout_url": "https://shop.test/cart"})
        self.assertEqual(r["template"], "product")
        self.assertEqual(r["event"]["name"], "InitiateCheckout")
        self.assertTrue(r["event"]["browser_only"])
        self.assertTrue(any("Purchase" in n for n in r["notes"]))
        self.assertNotIn("Purchase", r["event"]["can_also_be"])

    def test_when_not_to_build_a_page(self):
        cases = [("Chat", "get messages on WhatsApp", None, "message ad"), ("Call", "get phone calls", None, "call ad"),
                 ("Form", "grow the newsletter", None, "instant form"), ("Inst", "get app installs", None, "app install")]
        for n, goal, extra, word in cases:
            r = self.pick(n, "gym", goal, "x")
            self.assertEqual(r["decision"], "skip", n)
            self.assertIn(word, r["instead"])
        r = self.pick("Has", "gym", "free class", "x", extra={"existing_page": {"url": "https://a.test", "converts": True}})
        self.assertEqual(r["decision"], "skip")
        r = self.pick("Has2", "gym", "free class", "x", extra={"existing_page": {"url": "https://a.test", "converts": False}})
        self.assertEqual(r["decision"], "build")

    def test_asks_instead_of_guessing(self):
        r = self.pick("Mystery", "", "", "")
        self.assertEqual(r["decision"], "ask")
        self.assertEqual(len(r["questions"]), 2)

    def test_unapproved_or_unknown_idea_stops(self):
        self.assertEqual(self.pick("A", "gym", "free class", "x", status="proposed")["decision"], "stop")
        self.assertEqual(CH.choose(client(self.tmp.name, "B", "gym", "x"), "nope")["decision"], "stop")

    def test_missing_facts_are_listed_never_invented(self):
        r = self.pick("Bare", "plumbing", "instant repair price", "", extra={"privacy_url": "", "phone": ""})
        text = " ".join(r["missing"])
        for must in ("privacy", "phone", "photo", "price"):
            self.assertIn(must, text.lower())

    def test_goal_event_that_disagrees_is_called_out(self):
        r = self.pick("Iron Gym", "gym", "free class", "x", kpis={"goal_event": "Lead"})
        self.assertTrue(any("StartTrial" in n and "Lead" in n for n in r["notes"]))

    def test_brand_color_picks_a_style_that_suits_it(self):
        pale = self.pick("Cafe", "restaurant", "claim a coupon", "Free taco", extra={"brand": {"colors": ["#fbe9b7"]}})
        self.assertEqual(pale["template"], "voucher")
        self.assertIn("pale", pale["style_reason"])

    def test_cli_prints_text_and_json_and_stops_with_exit_1(self):
        code, out = run(["choose", "--client", str(EXAMPLE), "--idea", "new-patient-99"])
        self.assertEqual(code, 0)
        self.assertIn("Template: visit", out)
        code, out = run(["choose", "--client", str(EXAMPLE), "--idea", "new-patient-99", "--json"])
        self.assertEqual(json.loads(out)["template"], "visit")
        code, out = run(["choose", "--client", str(EXAMPLE), "--idea", "whitening-offer"])
        self.assertEqual(code, 1)
        self.assertIn("STOP:", out)


class Brand(unittest.TestCase):
    TOK = {k: "#000000" for k in B.TOKENS}
    LIGHT = dict(TOK, bg="#f4f0e8")
    DARK = dict(TOK, bg="#0d0d0d")
    COLORS = ["#0f6e7a", "#ffe8a3", "#f4e3c1", "#0b1f4d", "#ff2d95", "#777777", "#ffffff", "#000000", "#1e90ff", "#ffd400", "#6b8e23", "#fefefe"]

    def test_every_brand_color_passes_every_text_pair_in_both_modes(self):
        for c in self.COLORS:
            for base in (self.LIGHT, self.DARK):
                t, _ = B.derive(base, {"primary": c})
                for a, b in (("ink", "bg"), ("muted", "bg"), ("muted", "surface"), ("ink", "surface"), ("accent_ink", "accent"), ("accent2", "bg"), ("accent2", "surface"), ("dark_ink", "dark")):
                    self.assertGreaterEqual(B.contrast(t[a], t[b]), 4.5, f"{c} {a} on {b} ({base['bg']})")

    def test_a_chromatic_button_stands_out_from_the_page(self):
        for c in self.COLORS:
            if c in ("#777777", "#ffffff", "#000000", "#fefefe"):
                continue
            for base in (self.LIGHT, self.DARK):
                t, _ = B.derive(base, {"primary": c})
                self.assertGreaterEqual(B.contrast(t["accent"], t["bg"]), 3.0, f"{c} {base['bg']}")

    def test_a_good_color_is_kept_and_a_pale_one_is_changed_and_explained(self):
        t, notes = B.derive(self.LIGHT, {"primary": "#0f6e7a"})
        self.assertEqual(t["accent"], "#0f6e7a")
        self.assertIn("as it is", notes[-1])
        t, notes = B.derive(self.LIGHT, {"primary": "#ffe8a3"})
        self.assertNotEqual(t["accent"], "#ffe8a3")
        self.assertTrue(any("ffe8a3" in n and "changed" in n for n in notes))

    def test_hue_is_kept_when_lightness_moves(self):
        t, _ = B.derive(self.LIGHT, {"primary": "#ffe8a3"})
        self.assertAlmostEqual(B.hls("#ffe8a3")[0], B.hls(t["accent"])[0], delta=0.03)

    def test_mode_follows_the_style(self):
        self.assertFalse(B.is_dark(B.derive(self.LIGHT, {"primary": "#0f6e7a"})[0]["bg"]))
        self.assertTrue(B.is_dark(B.derive(self.DARK, {"primary": "#0f6e7a"})[0]["bg"]))

    def test_only_keys_the_style_has_are_replaced(self):
        base = {"bg": "#ffffff", "ink": "#000000", "paper": "#abcdef"}
        t, _ = B.derive(base, {"primary": "#0f6e7a"})
        self.assertEqual(t["paper"], "#abcdef")
        self.assertNotIn("accent", t)

    def test_read_brand_shapes(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d)
            self.assertEqual(B.read_brand(c, {"brand": {"colors": ["#0F6E7A", "#fb0"]}})[0], {"primary": "#0f6e7a", "accent": "#ffbb00"})
            self.assertEqual(B.read_brand(c, {"brand": {"colors": {"primary": "#112233", "bg": "#fff"}}})[0], {"primary": "#112233", "bg": "#ffffff"})
            self.assertIsNone(B.read_brand(c, {})[0])
            colors, where, problems = B.read_brand(c, {"brand": {"colors": ["red", "#abcdef"]}})
            self.assertIsNone(colors)  # the first color is the primary and it is not a hex
            write(c / "brand" / "brand.json", {"colors": {"primary": "#445566"}})
            self.assertEqual(B.read_brand(c, {"brand": {"colors": ["#112233"]}})[0]["primary"], "#445566")  # brand.json wins

    def build(self, c, **page):
        p = json.loads((c / "landing" / "page.json").read_text())
        p.update(page)
        write(c / "landing" / "page.json", p)
        return run(["build", "--regulated-ok", "--client", str(c), "--idea", "new-patient-99", "--pixel-id", "123456789012345"])

    def setup_client(self, tmp, colors):
        c = Path(tmp) / "c"
        shutil.copytree(EXAMPLE, c)
        (c / "brand" / "brand.json").unlink()
        cj = json.loads((c / "client.json").read_text())
        cj["brand"]["colors"] = colors
        write(c / "client.json", cj)
        return c

    def test_build_uses_the_client_colors_and_says_what_changed(self):
        with tempfile.TemporaryDirectory() as d:
            c = self.setup_client(d, ["#fbe9b7"])
            code, out = self.build(c)
            self.assertEqual(code, 0, out)
            h = (c / "landing" / "index.html").read_text()
            accent = re.search(r"--accent:(#[0-9a-f]{6})", h).group(1)
            self.assertNotEqual(accent, "#fbe9b7")
            self.assertIn("fbe9b7 was changed", out)
            self.assertGreaterEqual(B.contrast(accent, re.search(r"--bg:(#[0-9a-f]{6})", h).group(1)), 3.0)

    def test_page_theme_wins_over_brand_colors(self):
        with tempfile.TemporaryDirectory() as d:
            c = self.setup_client(d, ["#0f6e7a"])
            code, out = self.build(c, theme={"accent": "#7a1f1f", "accent_ink": "#ffffff", "nope": "#000000"})
            self.assertEqual(code, 0, out)
            self.assertIn("--accent:#7a1f1f", (c / "landing" / "index.html").read_text())
            self.assertIn("theme.nope was ignored", out)

    def test_page_theme_that_breaks_contrast_or_is_not_a_hex_stops(self):
        with tempfile.TemporaryDirectory() as d:
            c = self.setup_client(d, ["#0f6e7a"])
            code, out = self.build(c, theme={"accent": "#ffe8a3", "accent_ink": "#ffffff"})
            self.assertEqual(code, 1)
            self.assertIn("contrast", out)
            code, out = self.build(c, theme={"accent": "red"})
            self.assertEqual(code, 1)
            self.assertIn("#rrggbb", out)

    def test_no_brand_colors_keeps_the_template_palette_and_so_does_use_brand_colors_false(self):
        tpl = json.loads((HERE / "templates" / "visit" / "template.json").read_text())["styles"]["a"]["tokens"]
        with tempfile.TemporaryDirectory() as d:
            c = self.setup_client(d, [])
            self.assertEqual(self.build(c)[0], 0)
            self.assertIn(f"--accent:{tpl['accent']}", (c / "landing" / "index.html").read_text())
            c2 = self.setup_client(d + "/x" if False else tempfile.mkdtemp(dir=d), ["#d4145a"])
            self.assertEqual(self.build(c2, use_brand_colors=False)[0], 0)
            self.assertIn(f"--accent:{tpl['accent']}", (c2 / "landing" / "index.html").read_text())


class Events(unittest.TestCase):
    def test_event_list_is_meta_standard_and_purchase_is_never_allowed(self):
        self.assertEqual(len(EVENTS["standard"]), 17)
        for n in EVENTS["on_save"] + EVENTS["browser_click"]:
            self.assertIn(n, EVENTS["standard"])
        for n in ("Purchase", "Subscribe", "AddPaymentInfo", "Donate"):
            self.assertNotIn(n, EVENTS["on_save"] + EVENTS["browser_click"])
            self.assertIn(n, EVENTS["never_from_page"])

    def test_every_template_has_an_honest_event(self):
        want = {"quote": "Lead", "visit": "Lead", "quiz": "Lead", "trial": "StartTrial", "consult": "Lead", "product": "InitiateCheckout",
                "saas": "StartTrial", "event": "CompleteRegistration", "voucher": "Lead", "donate": "InitiateCheckout", "app": "Lead"}
        for t, name in want.items():
            ev = json.loads((HERE / "templates" / t / "template.json").read_text())["event"]
            self.assertEqual(ev["name"], name, t)
            self.assertIn(name, ev["allowed"])
            self.assertTrue(ev["why"])
            for n in ev["allowed"]:
                self.assertIn(n, EVENTS["on_save"] + EVENTS["browser_click"], t)

    def tpl(self, t):
        return json.loads((HERE / "templates" / t / "template.json").read_text())

    def test_purchase_and_unknown_names_stop(self):
        page = json.loads((HERE / "library" / "page-json" / "trial.json").read_text())
        for name, word in (("Purchase", "sale"), ("Subscribe", "payment"), ("Bogus", "standard event")):
            page["event"] = {"name": name}
            bad = bp.check_event(bp.event_config(self.tpl("trial"), page, page.get("flow")), self.tpl("trial"), page, page.get("flow"))
            self.assertTrue(any(word in b for b in bad), (name, bad))
        page["event"] = {"name": "Schedule"}
        bad = bp.check_event(bp.event_config(self.tpl("trial"), page, page.get("flow")), self.tpl("trial"), page, page.get("flow"))
        self.assertTrue(any("can honestly report" in b for b in bad), bad)

    def test_bad_value_currency_and_amount_param_stop(self):
        page = json.loads((HERE / "library" / "page-json" / "quote.json").read_text())
        t = self.tpl("quote")
        for ev in ({"value": -1}, {"value": "30"}, {"value": 5, "currency": "usd"}, {"amount_param": "A B"}):
            page["event"] = ev
            self.assertTrue(bp.check_event(bp.event_config(t, page, page.get("flow")), t, page, page.get("flow")), ev)
        page["event"] = {"value": 30, "currency": "USD"}
        self.assertEqual(bp.check_event(bp.event_config(t, page, page.get("flow")), t, page, page.get("flow")), [])

    def test_donate_amounts_come_from_the_page_options(self):
        page = json.loads((HERE / "library" / "page-json" / "donate.json").read_text())
        cfg = bp.event_config(self.tpl("donate"), page, page["flow"])
        self.assertEqual(cfg["amounts"], {"25": 25.0, "50": 50.0, "100": 100.0, "250": 250.0})
        self.assertEqual(cfg["other_value"], "other")
        self.assertEqual(cfg["amount_param"], "amount")
        self.assertEqual(bp.check_event(cfg, self.tpl("donate"), page, page["flow"]), [])
        del page["flow"]["steps"][1]  # the text step the "other" option needs
        cfg = bp.event_config(self.tpl("donate"), page, page["flow"])
        self.assertTrue(any("amount_other" in b for b in bp.check_event(cfg, self.tpl("donate"), page, page["flow"])))

    def test_product_page_needs_a_checkout_link_and_marks_the_button(self):
        s = tempfile.mkdtemp()
        code, out = run(["sample", "--template", "product", "--style", "a", "--out", s])
        self.assertEqual(code, 0, out)
        self.assertIn('data-browser-event="InitiateCheckout"', (Path(s) / "index.html").read_text())
        page = json.loads((HERE / "library" / "page-json" / "product.json").read_text())
        del page["checkout_url"]
        t = self.tpl("product")
        self.assertTrue(any("checkout_url" in b for b in bp.check_event(bp.event_config(t, page, None), t, page, None)))


def real_donate_client(tmp, **edit):
    """The donate sample turned into a real (not sample) client page."""
    raw = (HERE / "library" / "page-json" / "donate.json").read_text()
    raw = re.sub(r"example\.(com|org)", "riverside.test", raw)
    raw = re.sub(r"\s*\(sample[^)]*\)", "", raw)
    raw = raw.replace("made-up sample figures, not a real report", "2025 annual report, page 9").replace("made-up sample figures", "2025 annual report, page 11")
    raw = raw.replace("Sample page: the organization and its numbers are made up.", "A registered nonprofit.").replace("Sample numbers for a made-up organization.", "From the 2025 annual report.")
    raw = raw.replace("Sample page for a made-up food pantry.", "Give to the pantry.")
    raw = raw.replace("(555) 010-0177", "(650) 555-3321")
    page = json.loads(raw)
    page["sample"] = False
    page.update(edit)
    c = Path(tmp) / "donor"
    write(c / "landing" / "page.json", page)
    headline = page["sections"][0]["headline"].replace("*", "")
    write(c / "client.json", {"name": "Riverside Community Pantry", "privacy_url": "https://riverside.test/privacy", "phone": "(650) 555-3321", "address": "40 Mill Street", "brand": {"colors": ["#0e6b66"]}})
    write(c / "brief.json", {"ideas": [{"id": "gift", "status": "approved", "hook": headline, "copy": {"on_image_line": headline}}]})
    write(c / "landing" / "design-brief.json", {"audience": "Neighbors who want to help local families", "feeling": "warm", "signature": {"kind": "number", "text": "72%", "label": "of each dollar buys food", "source": "2025 annual report"}, "must_be_real": ["price"]})
    return c


class InitAndBrief(unittest.TestCase):
    def test_init_uses_client_facts_warns_about_samples_and_brief_fills_the_empty_file(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d)
            write(c / "client.json", {"name": "Oak Coffee", "phone": "(212) 555-0190", "checkout_url": "https://shop.oakcoffee.test/cart"})
            code, out = run(["init", "--client", d, "--template", "product"])
            self.assertEqual(code, 0, out)
            page = json.loads((c / "landing" / "page.json").read_text())
            self.assertEqual((page["brand"]["name"], page["checkout_url"]), ("Oak Coffee", "https://shop.oakcoffee.test/cart"))
            self.assertIn("made-up numbers", out)
            args = ["brief", "--client", d, "--audience", "People who drink coffee at home", "--feeling", "warm", "--signature-kind", "promise", "--signature-text", "Roasted the week you order"]
            self.assertEqual(run(args)[0], 0)
            code, out = run(args)                      # a filled brief is never replaced by accident
            self.assertEqual(code, 1)
            self.assertIn("--force", out)


class RealDonate(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.tmp.cleanup()

    def build(self, c):
        return run(["build", "--client", str(c), "--idea", "gift", "--pixel-id", "123456789012345"])

    def test_a_real_donate_page_builds_with_the_event_in_routing_and_no_card_fields(self):
        c = real_donate_client(self.tmp.name)
        code, out = self.build(c)
        self.assertEqual(code, 0, out)
        L = c / "landing"
        r = json.loads((L / "lib" / "routing.json").read_text())
        self.assertEqual(r["event"]["name"], "InitiateCheckout")
        self.assertEqual(r["event"]["currency"], "USD")
        self.assertEqual(r["event"]["custom"], {"field": "amount_other", "min": 5, "max": 5000})
        self.assertTrue((L / "lib" / "events.json").exists())
        self.assertIn("Meta event: InitiateCheckout", out)
        self.assertIn("gift started", out)
        h = (L / "index.html").read_text()
        self.assertEqual(re.findall(r"<input[^>]*(?:card|cvc|cvv|expir)[^>]*>", h.lower()), [])
        self.assertNotIn("<iframe", h.lower())
        self.assertIn("sig-n", h)  # the design brief's signature idea
        self.assertEqual(bp.check_built(L), [])

    def test_funds_must_add_to_100_and_name_a_source(self):
        c = real_donate_client(self.tmp.name)
        p = json.loads((c / "landing" / "page.json").read_text())
        p["sections"][1]["items"][0]["pct"] = 60
        write(c / "landing" / "page.json", p)
        code, out = self.build(c)
        self.assertEqual(code, 1)
        self.assertIn("add to 88", out)
        p["sections"][1]["items"][0]["pct"] = 72
        del p["sections"][1]["source"]
        write(c / "landing" / "page.json", p)
        code, out = self.build(c)
        self.assertEqual(code, 1)
        self.assertIn("name the report", out)

    def test_donate_cannot_claim_purchase_and_lead_drops_the_value(self):
        c = real_donate_client(self.tmp.name, event={"name": "Purchase"})
        code, out = self.build(c)
        self.assertEqual(code, 1)
        self.assertIn("cannot come from this page", out)
        c2 = real_donate_client(tempfile.mkdtemp(dir=self.tmp.name), event={"name": "Lead"})
        self.assertEqual(self.build(c2)[0], 0)
        self.assertNotIn("amounts", json.loads((c2 / "landing" / "lib" / "routing.json").read_text())["event"])

    def test_store_button_must_be_https(self):
        raw = (HERE / "library" / "page-json" / "app.json").read_text()
        page = json.loads(raw)
        page["stores"] = []
        t = json.loads((HERE / "templates" / "app" / "template.json").read_text())
        page["sections"][0]["stores"][0]["url"] = "http://insecure.test"
        bad = bp.check_page(page, t, dict(t["styles"]["a"]["tokens"]), True)
        self.assertTrue(any("https://" in b for b in bad), bad)


class Sms(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = Path(self.tmp.name) / "c"
        shutil.copytree(EXAMPLE, self.c)

    def tearDown(self):
        self.tmp.cleanup()

    def edit(self, fn):
        p = json.loads((self.c / "landing" / "page.json").read_text())
        fn(p)
        write(self.c / "landing" / "page.json", p)

    def build(self):
        return run(["build", "--regulated-ok", "--client", str(self.c), "--idea", "new-patient-99", "--pixel-id", "123456789012345"])

    def test_no_box_unless_asked_and_a_note_when_the_page_talks_about_texting(self):
        self.edit(lambda p: p["flow"]["contact"].pop("sms_consent", None))
        code, out = self.build()
        self.assertEqual(code, 0, out)
        self.assertNotIn('name="sms_consent"', (self.c / "landing" / "index.html").read_text())
        self.assertNotIn("sms_consent_text", (self.c / "landing" / "lib" / "routing.json").read_text())

    def test_the_box_is_separate_optional_unticked_and_saved_with_its_wording(self):
        self.edit(lambda p: p["flow"]["contact"].update(sms_consent=True))
        code, out = self.build()
        self.assertEqual(code, 0, out)
        h = (self.c / "landing" / "index.html").read_text()
        box = re.search(r'<label class="consent sms-consent">(.*?)</label>', h).group(1)
        self.assertIn('name="sms_consent"', box)
        self.assertNotIn("checked", box)
        self.assertNotIn("required", box)
        self.assertIn("Reply STOP", box)
        self.assertIn("optional", box)
        main = re.search(r'<label class="consent"><input type="checkbox" name="consent" required>', h)
        self.assertTrue(main)  # the main consent box is still there and still its own box
        self.assertIn("Reply STOP", json.loads((self.c / "landing" / "lib" / "routing.json").read_text())["sms_consent_text"])

    def test_wording_must_say_stop_and_a_phone_field_must_exist(self):
        self.edit(lambda p: p["flow"]["contact"].update(sms_consent="Text me."))
        code, out = self.build()
        self.assertEqual(code, 1)
        self.assertIn("STOP", out)
        def no_phone(p):
            p["flow"]["contact"].update(sms_consent=True)
            p["flow"]["contact"]["fields"].pop("phone", None)
        self.edit(no_phone)
        code, out = self.build()
        self.assertEqual(code, 1)
        self.assertIn("phone field", out)


class Design(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.c = Path(self.tmp.name) / "c"
        shutil.copytree(EXAMPLE, self.c)
        self.brief = self.c / "landing" / "design-brief.json"

    def tearDown(self):
        self.tmp.cleanup()

    def build(self):
        return run(["build", "--regulated-ok", "--client", str(self.c), "--idea", "new-patient-99", "--pixel-id", "123456789012345"])

    def edit(self, fn):
        b = json.loads(self.brief.read_text())
        fn(b)
        write(self.brief, b)

    def test_no_brief_stops_and_names_the_command(self):
        self.brief.unlink()
        code, out = self.build()
        self.assertEqual(code, 1)
        self.assertIn("design brief", out)
        self.assertIn("build_page.py brief", out)

    def test_each_part_of_the_brief_is_required(self):
        for fn, word in ((lambda b: b.update(audience="x"), "audience"), (lambda b: b.update(feeling="loud"), "feeling"),
                         (lambda b: b["signature"].update(text=""), "signature"), (lambda b: b.update(must_be_real=[]), "must_be_real"),
                         (lambda b: b["signature"].update(kind="quote", text="Great", source=""), "source")):
            self.setUp()
            self.edit(fn)
            code, out = self.build()
            self.assertEqual(code, 1, word)
            self.assertIn(word, out)

    def test_the_brief_changes_the_page(self):
        self.assertEqual(self.build()[0], 0)
        h = (self.c / "landing" / "index.html").read_text()
        self.assertIn("You see the price before you sit down.", h)
        self.assertIn("sig-t", h)
        self.assertIn("body[data-style]{--r-btn:14px", h)  # calm
        self.edit(lambda b: b.update(feeling="precise"))
        self.build()
        self.assertIn("body[data-style]{--r-btn:2px", (self.c / "landing" / "index.html").read_text())

    def test_signature_comes_right_after_the_hero(self):
        self.build()
        h = (self.c / "landing" / "index.html").read_text()
        self.assertLess(h.index('<section class="hero"'), h.index('<p class="sig-t"'))
        self.assertLess(h.index('<p class="sig-t"'), h.index('<section class="sec steps'))

    def test_must_be_real_is_enforced(self):
        pj = self.c / "landing" / "page.json"
        page = json.loads(pj.read_text())
        page["sections"][0].pop("image")
        write(pj, page)
        self.edit(lambda b: b.update(must_be_real=["photo"]))
        code, out = self.build()
        self.assertEqual(code, 1)
        self.assertIn("photo must be real", out)
        self.edit(lambda b: b.update(must_be_real=["reviews"]))
        code, out = self.build()
        self.assertEqual(code, 1)
        self.assertIn("reviews must be real", out)
        self.edit(lambda b: b.update(must_be_real=["price", "address", "phone"]))
        self.assertEqual(self.build()[0], 0)

    def test_the_brief_command_writes_a_complete_brief(self):
        self.brief.unlink()
        code, out = run(["brief", "--client", str(self.c), "--audience", "Busy parents near the school", "--feeling", "warm", "--signature-kind", "promise",
                         "--signature-text", "Open until 7 on Tuesdays", "--real", "price,address"])
        self.assertEqual(code, 0, out)
        self.assertIn("OK: wrote", out)
        self.assertEqual(self.build()[0], 0)
        code, out = run(["brief", "--client", str(self.c)])
        self.assertEqual(code, 1)  # exists already

    def test_init_writes_an_empty_brief_that_stops_the_build_until_filled(self):
        shutil.rmtree(self.c / "landing")
        self.assertEqual(run(["init", "--client", str(self.c), "--template", "quote", "--style", "a"])[0], 0)
        self.assertTrue(self.brief.exists())
        code, out = run(["build", "--client", str(self.c), "--idea", "new-patient-99", "--allow-sample-photos"])
        self.assertEqual(code, 1)
        self.assertIn("design brief", out)

    def test_the_brief_is_not_shipped(self):
        self.build()
        self.assertIn("design-brief.json", (self.c / "landing" / ".vercelignore").read_text())


class MachineLook(unittest.TestCase):
    BAD = {"sections": [
        {"c": "hero.quote", "headline": "Elevate your business with seamless, cutting-edge solutions", "sub": "Lorem ipsum, your company name"},
        {"c": "features", "kicker": "WHY US", "title": "Why us", "items": [{"t": "a"}, {"t": "b"}, {"t": "c"}]},
        {"c": "tiles", "kicker": "WHAT", "title": "What", "items": [{"t": "a"}, {"t": "b"}, {"t": "c"}]},
        {"c": "steps", "kicker": "HOW", "title": "How", "items": [{"t": "a"}, {"t": "b"}, {"t": "c"}]},
        {"c": "faq", "kicker": "ASK", "title": "Ask", "items": []},
        {"c": "cta", "title": "Go", "headline": "Ready? \U0001F680 Click here", "sub": "Coming soon"}]}

    def rules(self, w):
        return {x["rule"] for x in w}

    def test_flags_every_kind_of_machine_look_with_a_reason(self):
        w = AL.look(self.BAD)
        self.assertEqual(self.rules(w), {"generic-phrase", "emoji", "placeholder", "labels", "same-grid"})
        self.assertTrue(all(len(x["reason"]) > 25 for x in w))

    def test_palettes_are_flagged_only_when_they_are_not_the_clients_own(self):
        cream = {"bg": "#f4ede2", "accent": "#c4552d"}
        neon = {"bg": "#0a0a0a", "accent": "#39ff14"}
        purple = {"bg": "#ffffff", "accent": "#7c3aed"}
        for t in (cream, neon, purple):
            self.assertIn("palette", self.rules(AL.look({"sections": []}, t)), t)
            self.assertNotIn("palette", self.rules(AL.look({"sections": []}, t, brand_colors=True)), t)
        self.assertEqual(AL.look({"sections": []}, {"bg": "#f6f8f5", "accent": "#0e6b66"}), [])

    def test_the_new_templates_are_clean_on_every_text_rule(self):
        for t in ("donate", "app"):
            page = json.loads((HERE / "library" / "page-json" / f"{t}.json").read_text())
            self.assertEqual(AL.look(page), [], t)
            for s in "ab":
                tok = json.loads((HERE / "templates" / t / "template.json").read_text())["styles"][s]["tokens"]
                self.assertEqual(AL.palette_flags(tok), [], f"{t}-{s}")

    def test_it_warns_but_never_blocks_a_build(self):
        with tempfile.TemporaryDirectory() as d:
            c = Path(d) / "c"
            shutil.copytree(EXAMPLE, c)
            p = json.loads((c / "landing" / "page.json").read_text())
            p["sections"][0]["sub"] = "Elevate your smile with seamless care."
            write(c / "landing" / "page.json", p)
            code, out = run(["build", "--regulated-ok", "--client", str(c), "--idea", "new-patient-99"])
            self.assertEqual(code, 0, out)
            self.assertIn("looks machine-made (generic-phrase)", out)
            code, out = run(["look", "--client", str(c)])
            self.assertEqual(code, 0)
            self.assertIn("WARN (generic-phrase)", out)


class Samples(unittest.TestCase):
    def test_new_samples_are_built_and_have_thumbs_and_gallery_entries(self):
        gallery = (HERE / "library" / "gallery.html").read_text()
        idx = json.loads((HERE / "library" / "index.json").read_text())
        for t in ("donate", "app"):
            for s in "ab":
                self.assertTrue((HERE / "library" / "samples" / f"{t}-{s}" / "index.html").exists())
                self.assertTrue((HERE / "library" / "thumbs" / f"{t}-{s}.jpg").exists())
            self.assertIn(f"thumbs/{t}-a.jpg", gallery)
        self.assertIn("The eleven templates", gallery)
        self.assertEqual(len(idx["templates"]), 11)
        self.assertEqual({b["best"] for b in idx["businesses"]} >= {"donate", "app"}, True)

    def test_every_choose_keyword_target_exists(self):
        data = json.loads((HERE / "library" / "choose.json").read_text())
        idx = json.loads((HERE / "library" / "index.json").read_text())
        ids = {b["id"] for b in idx["businesses"]}
        self.assertEqual(set(data["business_keywords"]), ids)
        self.assertTrue(set(data["goal_words"]) <= set(idx["templates"]))


if __name__ == "__main__":
    unittest.main()
