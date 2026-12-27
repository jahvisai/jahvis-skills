"""The choose step: which ad type wins for which business, what is ruled out, and what is asked. No network, no money."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import choose  # noqa: E402
import routes  # noqa: E402
import video_ads as va  # noqa: E402

DATA = choose.load_types()


NEUTRAL_LOOK = "a short upright video with bold words"


def picked(c: Path, look: str = NEUTRAL_LOOK, fmt: str = "video", why: str = "ran for 90 days", rel: str = "research/picked.md") -> None:
    """A picked winner, the way the research skill saves it."""
    f = c / rel
    f.parent.mkdir(parents=True, exist_ok=True)
    f.write_text(choose.advertiser.PICKED_HEAD + "\n" + choose.advertiser.format_pick(
        {"id": "w1", "ad_id": "111", "advertiser": "Some Competitor", "format": fmt, "days_running": "90", "why": why, "look": look}))


def client(what: str, price: str = "", photos: int = 0, hook: str = "A plain hook", look: str = NEUTRAL_LOOK, learns_from=None, **extra) -> Path:
    c = Path(tempfile.mkdtemp())
    (c / "brand/photos").mkdir(parents=True)
    for k in range(photos):
        (c / f"brand/photos/p{k}.jpg").write_bytes(b"x")
    offer = {"what": what, "price": price, "deadline": extra.pop("deadline", "")}
    (c / "client.json").write_text(json.dumps({"name": "Demo (made up)", "offer": offer, **extra}))
    lf = {"pick": "w1"} if learns_from is None else learns_from
    (c / "brief.json").write_text(json.dumps({"ideas": [{"id": "i1", "status": "approved", "format": "video", "hook": hook, "main_point": "One point.", "learns_from": lf},
                                                        {"id": "no", "status": "proposed", "format": "video"}]}))
    picked(c, look)
    return c


def pick(c: Path, have=(), no=(), kind=None, audience=None) -> dict:
    return choose.choose(c, "i1", list(have), list(no), kind, audience)


class TestPick(unittest.TestCase):
    """One row per business: what they have, and the ad type that should win."""

    def test_the_winner_for_eleven_businesses(self):
        rows = [
            ("plumber with phone clips", client("Free plumbing inspection and leak repair"), ["work-clips"], "service-walkthrough", "local-service"),
            ("painter with a real pair", client("House painting"), ["work-clips", "before-after-pair"], "before-after", "local-service"),
            ("$64 kettle with photos", client("Pour-over kettle", "$64", photos=3), [], "product-in-hand", "ecommerce"),
            ("$480 chair with photos", client("Oak furniture chair", "$480", photos=3), [], "product-in-hand", "ecommerce"),
            ("dentist, owner will talk", client("Dental implant consult"), ["talking-clip"], "founder-team", "health"),
            ("dentist, nobody on camera", client("Dental implant consult", hook="Do you know the price?"), [], "how-it-works", "health"),
            ("scheduling app with a recording", client("Scheduling software app"), ["screen-recording"], "app-demo", "app"),
            ("coach with a customer", client("Coaching program"), ["customer-proof", "customer-permission", "talking-clip"], "founder-team", "course"),
            ("law firm", client("Injury lawyer consult"), [], "how-it-works", "legal"),
            ("charity with clips", client("Donate to the food charity"), ["work-clips"], "service-walkthrough", "nonprofit"),
            ("restaurant with clips", client("Pizza restaurant lunch menu"), ["work-clips"], "service-walkthrough", "restaurant"),
        ]
        for name, c, have, want, kind in rows:
            with self.subTest(name):
                r = pick(c, have)
                self.assertEqual(r["business"], kind)
                self.assertEqual(r["pick"]["type"], want, choose.show(r))
                self.assertTrue(r["runner_up"] and r["runner_up"]["type"] != want)

    def test_people_who_know_you_get_proof_and_offers(self):
        c = client("Coaching program", deadline="Friday")
        self.assertEqual(pick(c, ["customer-proof", "customer-permission"], audience="knows-us")["pick"]["type"], "real-customer")
        r = pick(client("Pour-over kettle", "$64", deadline="Friday"), no=["product-photos"], audience="knows-us")
        self.assertEqual((r["pick"]["type"], r["pick"]["format"], r["pick"]["dollars"]), ("motion-graphics", "offer", 0))

    def test_expensive_product_film_is_only_offered_above_the_price_floor(self):
        self.assertIn("costs $64", pick(client("Kettle", "$64", photos=3))["ruled_out"]["product-film"])
        self.assertIn("unknown amount", pick(client("Kettle", "", photos=3))["ruled_out"]["product-film"])
        r = pick(client("Furniture chair", "$1,480", photos=3), audience="knows-us")
        self.assertEqual(r["pick"]["type"], "product-film", choose.show(r))


class TestSafety(unittest.TestCase):
    def test_no_ai_person_or_before_after_for_careful_businesses(self):
        for kind in ("health", "legal", "money"):
            r = pick(client("A consult"), ["before-after-pair"], kind=kind)
            self.assertIn("AI person could be taken for a real", r["ruled_out"]["talking-presenter"])
            self.assertIn("before and after is not safe", r["ruled_out"]["before-after"])
            self.assertTrue(any("No promised result" in w for w in r["warnings"]))
        self.assertIn("someone you help", pick(client("x"), kind="nonprofit")["ruled_out"]["talking-presenter"])

    def test_the_advertisers_own_rules_win(self):
        r = pick(client("Leak repair by a plumber", rules=["No before and after photos", "No AI people in ads"]), ["before-after-pair"])
        self.assertIn("own rules", r["ruled_out"]["before-after"])
        self.assertIn("own rules", r["ruled_out"]["talking-presenter"])

    def test_ai_presenter_pick_warns_about_the_label(self):
        r = pick(client("Training course for new managers", hook="Plain"), no=list(DATA["needs"]), kind="app", audience="new")
        self.assertIn(r["pick"]["type"], ("talking-presenter", "problem-fix"))
        types = [r["pick"], r["runner_up"]]
        self.assertTrue(any(x["type"] == "talking-presenter" for x in types))
        if r["pick"]["type"] == "talking-presenter":
            self.assertTrue(any("cannot be turned off" in w for w in r["warnings"]))


class TestAsk(unittest.TestCase):
    def test_unknown_business_is_asked_never_guessed(self):
        r = pick(client("Our best package"))
        self.assertIsNone(r["pick"])
        self.assertIn("What kind of business", r["questions"][0])
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(va.main(["choose", "--idea", "i1", "--client", str(client("Our best package"))]), 2)

    def test_part_of_a_longer_word_is_not_a_match(self):
        self.assertFalse(choose.found("app", "book an appointment for your appliance"))
        self.assertFalse(choose.found("bar", "a bargain at the barber"))
        self.assertTrue(choose.found("app", "two apps for you") and choose.found("plumb*", "plumbing work"))
        self.assertIsNone(pick(client("Book an appointment today"))["pick"])

    def test_a_missing_thing_that_would_change_the_pick_is_asked(self):
        r = pick(client("Leak repair by a plumber"))
        self.assertTrue(any("--have" in q for q in r["questions"]), r["questions"])
        done = pick(client("Leak repair by a plumber"), no=["talking-clip", "work-clips", "before-after-pair", "customer-proof"])
        self.assertEqual(done["questions"], [])

    def test_bad_input_stops(self):
        c = client("Leak repair by a plumber")
        for kw in ({"have": ["a-drone"]}, {"have": ["work-clips"], "no": ["work-clips"]}, {"kind": "bank"}):
            with self.assertRaises(choose.Stop):
                pick(c, **kw)
        with self.assertRaises(choose.Stop):
            choose.choose(c, "no", [], [], None, None)

    def test_same_input_same_answer(self):
        c = client("Leak repair by a plumber")
        self.assertEqual(pick(c), pick(c))


class TestWinnersFirst(unittest.TestCase):
    """The ad type comes from the picked video winner first, the material on file second, the points last."""

    def test_empty_learns_from_stops_with_a_plain_message(self):
        for lf in ({}, {"pick": ""}, ""):
            with self.subTest(lf=lf):
                with self.assertRaisesRegex(choose.Stop, "Pick winners first with the research skill"):
                    pick(client("Leak repair by a plumber", learns_from=lf))

    def test_learns_from_that_matches_no_pick_stops(self):
        with self.assertRaisesRegex(choose.Stop, "no pick in picked.md matches"):
            pick(client("Leak repair by a plumber", learns_from={"pick": "nope"}))

    def test_a_static_pick_is_not_a_video_winner(self):
        c = client("Leak repair by a plumber")
        picked(c, fmt="image")
        with self.assertRaisesRegex(choose.Stop, "not a video"):
            pick(c)

    def test_the_picks_look_steers_the_type(self):
        plain = pick(client("Leak repair by a plumber"), ["work-clips", "talking-clip"])
        self.assertEqual(plain["pick"]["type"], "service-walkthrough")
        r = pick(client("Leak repair by a plumber", look="the founder talks to camera in the van"), ["work-clips", "talking-clip"])
        self.assertEqual(r["pick"]["type"], "founder-team", choose.show(r))
        self.assertEqual(r["learned_from"]["pick"], "w1")
        self.assertIn("w1", choose.show(r))
        self.assertIn("picked ad 'w1' looks like this", r["pick"]["reason"])

    def test_a_look_that_is_ruled_out_is_said_out_loud(self):
        r = pick(client("Dental implant consult", look="a ugc presenter holds the phone"))
        self.assertIn("talking-presenter", r["ruled_out"])
        self.assertTrue(any("ruled out" in w for w in r["warnings"]))

    def test_material_on_file_comes_before_points(self):
        c = client("Coaching program", photos=3)
        r = pick(c, kind="course")
        self.assertIn("photos", " ".join(r["have"].values()))

    def test_community_business_type_is_read_and_gets_founder_or_member_story(self):
        c = client("Monthly membership", business_type="creator, community or membership")
        r = pick(c, ["talking-clip"])
        self.assertEqual((r["business"], r["pick"]["type"]), ("community", "founder-team"))
        r = pick(client("Paid community for members", look="a member story in their own words"), ["customer-proof", "customer-permission"])
        self.assertEqual(r["pick"]["type"], "real-customer")

    def test_a_finished_video_is_its_own_route_with_no_spend(self):
        r = pick(client("Leak repair by a plumber"), ["finished-video", "work-clips"])
        self.assertEqual((r["pick"]["type"], r["pick"]["dollars"]), ("finished-video", 0.0))
        self.assertIn("finished start", choose.show(r))

    def test_staged_folder_reads_photos_and_picks(self):
        root = Path(tempfile.mkdtemp())
        ads = root / "marketing" / "ads"
        for d in ("1-research", "2-creative/_photos", "2-creative/2026-01-05-first"):
            (ads / d).mkdir(parents=True)
        (ads / "advertiser.json").write_text(json.dumps({"type": "own", "name": "Bright Smile (made up)", "business_type": "dental clinic",
                                                         "offer": {"what": "Pour-over kettle", "price": "$64"}}))
        for k in range(3):
            (ads / f"2-creative/_photos/p{k}.jpg").write_bytes(b"x")
        (ads / "2-creative/2026-01-05-first/brief.json").write_text(json.dumps({"ideas": [{"id": "i1", "status": "approved", "format": "video",
                                                                                         "hook": "h", "main_point": "m", "learns_from": {"pick": "w1"}}]}))
        picked(ads, rel="1-research/picked.md")
        r = choose.choose(root, "i1", [], [], "ecommerce", None)
        self.assertIn("2-creative/_photos", r["have"]["product-photos"])
        self.assertEqual(r["learned_from"]["pick"], "w1")


class TestData(unittest.TestCase):
    def test_every_type_has_a_recipe_a_real_format_a_route_and_a_backup(self):
        fm = json.loads((HERE / "references/formats.json").read_text())["formats"]
        st = routes.settings()
        self.assertEqual(len(DATA["types"]), 12)
        self.assertIn("community", DATA["business_kinds"])
        self.assertEqual(DATA["business_kinds"]["community"]["label"], "creator, community or membership")
        for tid, t in DATA["types"].items():
            self.assertIn(t["format"], fm, tid)
            self.assertTrue(t["route"] is None or t["route"] in st["routes"], tid)
            self.assertTrue(t["backup"] in DATA["types"] or t["backup"] == "static-ad", tid)
            self.assertEqual(set(t["fit"]), set(DATA["business_kinds"]), tid)
            self.assertTrue(set(t["needs"]) <= set(DATA["needs"]), tid)
            text = (HERE / f"references/recipes/{tid}.md").read_text()
            for part in ("## Use it when", "## You need", "## Steps", "## If it does not work"):
                self.assertIn(part, text, f"{tid} recipe")
            self.assertIn(f"--format {t['format']}", text, f"{tid} recipe names its format")

    def test_price_shown_is_the_settings_price(self):
        st = routes.settings()
        t = DATA["types"]["talking-presenter"]
        self.assertEqual(choose.cost_of(t, st, False)[0], round(12 * st["routes"]["presenter"]["price"], 2))
        self.assertEqual(choose.cost_of(DATA["types"]["service-walkthrough"], st, True)[0], 0)


if __name__ == "__main__":
    unittest.main()
