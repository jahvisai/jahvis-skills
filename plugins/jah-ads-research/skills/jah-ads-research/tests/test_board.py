"""Tests for the picture board, the picks and the picks gate. No network: every download goes through a fake."""
import contextlib
import io
import json
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
sys.path.insert(0, str(Path(__file__).resolve().parent))
import adlib  # noqa: E402
import advertiser  # noqa: E402
import board as B  # noqa: E402
import check_research as CR  # noqa: E402
from test_adlib import GOOD, TODAY  # noqa: E402

T = date.fromisoformat(TODAY)


def row(i, comp, start, fmt="static", text=None, copies=1, media=None, headline=""):
    return {"ad_archive_id": str(i), "competitor": comp, "tier": "direct", "page_id": "1", "format": fmt,
            "start_date": start, "primary_text": text if text is not None else f"Post text number {i} for {comp} with its own words",
            "headline": headline or f"Headline {i}", "copies": copies, "ad_library_url": f"https://www.facebook.com/ads/library/?id={i}",
            "media": media if media is not None else ([{"type": "image", "url": f"https://cdn.example/{i}.jpg"}] if fmt == "static" else
                                                       [{"type": "video", "url": f"https://cdn.example/{i}.mp4", "thumb": f"https://cdn.example/{i}-t.jpg"}])}


class FakeFetch:
    def __init__(self, fail=()):
        self.fail, self.urls = set(fail), []

    def __call__(self, url):
        self.urls.append(url)
        if url in self.fail:
            raise OSError("test download failure")
        return b"\xff\xd8fake-jpeg-" + url.encode()


def no_network(*a, **k):
    raise AssertionError("a test tried to use the network")


class Base(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.d = Path(self.t.name)
        (self.d / "research").mkdir()
        self.net = mock.patch("urllib.request.urlopen", no_network)
        self.net.start()

    def tearDown(self):
        self.net.stop()
        self.t.cleanup()

    def ws(self):
        return advertiser.locate(self.d)

    def write_ads(self, ads):
        self.ws().file("research/ads-raw.json", create_parent=True).write_text(json.dumps({"ads": ads}))

    def run_cli(self, argv, fetch=None):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), mock.patch.object(B, "default_fetch", fetch or FakeFetch()):
            code = adlib.main(argv)
        return code, out.getvalue()


class TestBoard(Base):
    def test_image_only_top3_per_competitor_by_days_and_fake_downloads(self):
        ads = [row(i, "Alpha Plumbing", f"2026-0{i}-01") for i in range(1, 6)]           # 5 image ads, oldest = id 1
        ads += [row(10, "Alpha Plumbing", "2026-01-01", fmt="video")]                      # longest running but a video
        ads += [row(20, "Beta Plumbing", "2026-06-01"), row(21, "Beta Plumbing", "2026-06-01", copies=4)]
        self.write_ads(ads)
        fetch = FakeFetch()
        out = B.build_board(self.ws(), T, "image", fetch=fetch)
        ids = [r["ad_id"] for r in out["rows"]]
        self.assertEqual(ids, ["1", "2", "3", "21", "20"])                                 # tie on days: more copies first
        self.assertNotIn("10", ids)
        self.assertEqual(len(fetch.urls), 5)
        pics = sorted(p.name for p in (self.d / "research" / "board").iterdir())
        self.assertEqual(len(pics), 5)
        html = out["html"].read_text()
        self.assertIn("data:image/jpeg;base64,", html)
        self.assertIn("Alpha Plumbing", html)
        self.assertIn("https://www.facebook.com/ads/library/?id=1", html)
        self.assertIn("ID 21", out["md"].read_text())
        self.assertNotIn(chr(0x2014), html + out["md"].read_text())

    def test_failed_download_does_not_stop_the_board(self):
        self.write_ads([row(1, "Alpha", "2026-01-01"), row(2, "Alpha", "2026-02-01")])
        out = B.build_board(self.ws(), T, "image", fetch=FakeFetch(fail={"https://cdn.example/1.jpg"}))
        first, second = out["rows"]
        self.assertEqual(first["picture"], "")
        self.assertIn("could not save", first["picture_problem"])
        self.assertTrue(second["picture"])
        self.assertIn("https://cdn.example/1.jpg", out["html"].read_text())

    def test_carousel_counts_by_first_card(self):
        car_img = row(1, "Alpha", "2026-01-01", fmt="carousel", media=[{"type": "image", "url": "https://cdn.example/c1.jpg", "card": 1},
                                                                       {"type": "video", "url": "https://cdn.example/c2.mp4", "card": 2}])
        car_vid = row(2, "Alpha", "2026-01-01", fmt="carousel", media=[{"type": "video", "url": "https://cdn.example/v.mp4", "card": 1, "thumb": ""}])
        self.write_ads([car_img, car_vid])
        out = B.build_board(self.ws(), T, "image", fetch=FakeFetch())
        self.assertEqual([r["ad_id"] for r in out["rows"]], ["1"])
        self.assertEqual(B.kind_of(car_vid), "video")

    def test_near_identical_copies_grouped_with_copy_count(self):
        base = "Leaky tap at night? We fix it the same day and clean up after, call now for a visit this week"
        self.write_ads([row(1, "Alpha", "2026-01-01", text=base, headline="Same day fix"),
                        row(2, "Alpha", "2026-02-01", text=base + " today", headline="Same day fix"),
                        row(3, "Alpha", "2026-03-01", text=base, headline="Same day fix", copies=2),
                        row(4, "Alpha", "2026-03-01", text="Something else entirely about drains and pipes")])
        out = B.build_board(self.ws(), T, "image", fetch=FakeFetch())
        self.assertEqual(len(out["rows"]), 2)
        top = out["rows"][0]
        self.assertEqual(top["ad_id"], "1")
        self.assertEqual(top["grouped"], 3)
        self.assertEqual(top["copies"], 3)
        self.assertIn("3 near-identical ads grouped", out["html"].read_text())

    def test_too_new_listed_apart(self):
        self.write_ads([row(1, "Alpha", "2026-01-01"), row(2, "Alpha", "2026-12-15")])   # 4 days old
        out = B.build_board(self.ws(), T, "image", fetch=FakeFetch())
        self.assertEqual([r["ad_id"] for r in out["rows"]], ["1"])
        self.assertEqual([r["ad_id"] for r in out["too_new"]], ["2"])
        self.assertIn(f"under {B.MIN_DAYS} days", out["html"].read_text())
        self.assertIn("Too new", out["md"].read_text())

    def test_video_board_uses_thumbnails(self):
        self.write_ads([row(1, "Alpha", "2026-01-01"), row(2, "Alpha", "2026-02-01", fmt="video")])
        fetch = FakeFetch()
        out = B.build_board(self.ws(), T, "video", fetch=fetch)
        self.assertEqual([r["ad_id"] for r in out["rows"]], ["2"])
        self.assertEqual(fetch.urls, ["https://cdn.example/2-t.jpg"])
        self.assertTrue((self.d / "research" / "board-video.html").is_file())

    def test_no_image_ads_fails_plainly(self):
        self.write_ads([row(1, "Alpha", "2026-01-01", fmt="video")])
        with self.assertRaises(B.BoardError) as e:
            B.build_board(self.ws(), T, "image", fetch=FakeFetch())
        self.assertIn("--video", str(e.exception))

    def test_html_escapes_ad_text(self):
        self.write_ads([row(1, "Alpha", "2026-01-01", text="<script>alert(1)</script> fix")])
        html = B.build_board(self.ws(), T, "image", fetch=FakeFetch())["html"].read_text()
        self.assertNotIn("<script>alert", html)

    def test_cli_states_type_and_cap(self):
        self.write_ads([row(1, "Alpha", "2026-01-01")])
        code, out = self.run_cli(["board", "--folder", str(self.d), "--today", TODAY])
        self.assertEqual(code, 0, out)
        self.assertIn("Creative type: image ads only", out)
        self.assertIn("Read cap:", out)


class TestPick(Base):
    def setUp(self):
        super().setUp()
        self.write_ads([row(1, "Alpha", "2026-01-01"), row(2, "Alpha", "2026-02-01")])

    def test_pick_writes_a_block_picks_can_read_and_refuses_duplicate(self):
        B.build_board(self.ws(), T, "image", fetch=FakeFetch())
        code, out = self.run_cli(["pick", "--dir", str(self.d), "--ad", "1", "--why", "Plain photo of the van, price up top",
                                  "--look", "A van in a driveway", "--today", TODAY])
        self.assertEqual(code, 0, out)
        got = advertiser.picks(self.ws())
        self.assertEqual(len(got), 1)
        p = got[0]
        self.assertEqual((p["id"], p["ad_id"], p["advertiser"]), ("pick-1", "1", "Alpha"))
        self.assertEqual(p["why"], "Plain photo of the van, price up top")
        self.assertTrue((self.d / p["picture"]).is_file())
        text = self.ws().picked_file.read_text()
        self.assertTrue(text.startswith("# Picked ads"))
        self.assertIn("- do_not_copy: their logo", text)
        self.assertEqual(advertiser.find_pick(self.ws(), {"pick": "pick-1"})["ad_id"], "1")
        code, out = self.run_cli(["pick", "--dir", str(self.d), "--ad", "1", "--why", "again"])
        self.assertEqual(code, 1)
        self.assertIn("already picked", out)
        self.assertEqual(self.run_cli(["pick", "--dir", str(self.d), "--ad", "2", "--why", "second", "--today", TODAY])[0], 0)
        self.assertEqual([x["id"] for x in advertiser.picks(self.ws())], ["pick-1", "pick-2"])

    def test_picked_md_never_holds_a_path_from_the_top_of_the_disk(self):
        inside = self.d / "research" / "shot.png"
        inside.write_bytes(b"png")
        p, warns = B.add_pick(self.ws(), "why", ad_id="1", today=T, picture=str(inside), fetch=FakeFetch())
        self.assertEqual((p["picture"], warns), ("research/shot.png", []))
        with tempfile.TemporaryDirectory() as other:
            outside = Path(other) / "from-desktop.png"
            outside.write_bytes(b"png")
            p, warns = B.add_pick(self.ws(), "why", ad_id="2", today=T, picture=str(outside), fetch=FakeFetch())
        self.assertEqual(warns, [])
        self.assertFalse(Path(p["picture"]).is_absolute())
        self.assertTrue((self.d / p["picture"]).is_file())           # copied in, so the pick keeps its picture
        self.assertNotIn(str(self.d), self.ws().picked_file.read_text())

    def test_picture_saved_at_pick_time_from_a_link(self):
        fetch = FakeFetch()
        p, warns = B.add_pick(self.ws(), "why", ad_id="2", today=T, fetch=fetch)        # no board: picture comes from ads-raw
        self.assertEqual(fetch.urls, ["https://cdn.example/2.jpg"])
        self.assertEqual(warns, [])
        self.assertTrue((self.d / p["picture"]).is_file())
        self.assertIn("picked", p["picture"])

    def test_pick_with_no_picture_warns(self):
        p, warns = B.add_pick(self.ws(), "our best month", own="A photo of me at my desk with the offer written on a card",
                              fetch=FakeFetch())
        self.assertEqual(p["advertiser"], "ours")
        self.assertTrue(warns and "no picture" in warns[0])
        self.assertEqual(advertiser.picks(self.ws())[0]["id"], "pick-1")
        self.assertIn("my desk", advertiser.picks(self.ws())[0]["look"])

    def test_custom_do_not_copy_and_failed_picture_warns(self):
        p, warns = B.add_pick(self.ws(), "why", ad_id="1", today=T, do_not_copy="their mascot", fetch=FakeFetch(fail={"https://cdn.example/1.jpg"}))
        self.assertEqual(p["do_not_copy"], "their mascot")
        self.assertTrue(warns and "screenshot" in warns[0])

    def test_pick_needs_why_and_one_source(self):
        with self.assertRaises(B.BoardError):
            B.add_pick(self.ws(), "", ad_id="1")
        with self.assertRaises(B.BoardError):
            B.add_pick(self.ws(), "why")
        with self.assertRaises(B.BoardError):
            B.add_pick(self.ws(), "why", ad_id="999")

    def test_list(self):
        self.assertEqual(self.run_cli(["pick", "--dir", str(self.d), "--list"])[0], 1)
        B.add_pick(self.ws(), "why", ad_id="1", today=T, fetch=FakeFetch())
        code, out = self.run_cli(["pick", "--dir", str(self.d), "--list"])
        self.assertEqual(code, 0)
        self.assertIn("pick-1", out)


class TestPicksGate(Base):
    def write_research(self):
        (self.d / "research.md").write_text(GOOD)

    def run_check(self):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            code = CR.main([str(self.d / "research.md"), "--today", TODAY])
        return code, out.getvalue()

    def test_fails_with_no_pick_then_passes(self):
        self.write_research()
        code, out = self.run_check()
        self.assertEqual(code, 1)
        self.assertIn("no picks", out)
        self.write_ads([row(3, "Alpha", "2026-01-01")])
        B.add_pick(self.ws(), "clear price", ad_id="3", today=T, fetch=FakeFetch())
        code, out = self.run_check()
        self.assertEqual(code, 0, out)


class TestLayouts(Base):
    def test_staged_own_business_folder(self):
        root = self.d / "biz"
        advertiser.init(root / "marketing" / "ads", "own", "Demo Membership")
        ads = root / "marketing" / "ads"
        facts = json.loads((ads / "advertiser.json").read_text())
        facts["competitors"] = ["https://www.facebook.com/ads/library/?view_all_page_id=555", "Gamma Club"]
        (ads / "advertiser.json").write_text(json.dumps(facts))
        (ads / "1-research" / "competitors.json").write_text(json.dumps([{"name": "Gamma Club", "page_id": "777", "tier": "adjacent"}]))
        comps = adlib.load_competitors(root)
        self.assertEqual([c["page_id"] for c in comps], ["555", "777"])
        self.assertEqual(comps[1]["tier"], "adjacent")
        (ads / "1-research" / "ads-raw.json").write_text(json.dumps({"ads": [row(1, "Gamma Club", "2026-01-01")]}))
        code, out = self.run_cli(["board", "--folder", str(root), "--today", TODAY])
        self.assertEqual(code, 0, out)
        self.assertTrue((ads / "1-research" / "board.html").is_file())
        self.assertEqual(self.run_cli(["pick", "--folder", str(root), "--ad", "1", "--why", "simple", "--today", TODAY])[0], 0)
        self.assertTrue((ads / "1-research" / "picked.md").is_file())
        self.assertEqual(advertiser.picks(advertiser.locate(root))[0]["ad_id"], "1")

    def test_old_flat_client_folder(self):
        (self.d / "client.json").write_text(json.dumps({"name": "Old Client", "offer": {"what": "x"}}))
        (self.d / "research" / "competitors.json").write_text(json.dumps([{"name": "Alpha", "page_id": "111", "tier": "direct"}]))
        self.assertEqual(adlib.load_competitors(self.d)[0]["page_id"], "111")
        self.write_ads([row(1, "Alpha", "2026-01-01")])
        self.assertEqual(self.run_cli(["board", "--client", str(self.d), "--today", TODAY])[0], 0)
        self.assertTrue((self.d / "research" / "board.html").is_file())
        B.add_pick(self.ws(), "why", ad_id="1", today=T, fetch=FakeFetch())
        self.assertTrue((self.d / "research" / "picked.md").is_file())


class TestDatedPullFolders(Base):
    def setUp(self):
        super().setUp()
        (self.d / "research").rmdir()
        self.research = self.d / "1-research"
        self.research.mkdir()

    def pull(self, folder, i, comp):
        home = self.research / folder
        home.mkdir(exist_ok=True)
        (home / "ads-raw.json").write_text(json.dumps({"ads": [row(i, comp, "2026-01-01")]}))

    def pick(self, i):
        return self.run_cli(["pick", "--dir", str(self.d), "--ad", str(i), "--why", "clear offer", "--today", TODAY])

    def test_pick_uses_the_newest_dated_pull_folder(self):
        self.pull("2026-01-05-competitor-pulls", 1, "Old Plumbing")
        self.pull("2026-03-09-competitor-pulls", 1, "New Plumbing")
        self.pull("zz-notes", 1, "Wrong Plumbing")                        # no date in the name: never read
        (self.research / "2026-04-01-empty").mkdir()                       # newer, but it does not hold the file
        code, out = self.pick(1)
        self.assertEqual(code, 0, out)
        self.assertIn("Using 1-research/2026-03-09-competitor-pulls/ads-raw.json\n", out)
        self.assertEqual(advertiser.picks(self.ws())[0]["advertiser"], "New Plumbing")
        self.assertTrue((self.research / "picked.md").is_file())           # picks still go to the usual place

    def test_pick_usual_place_wins_over_a_dated_folder(self):
        self.pull("2026-03-09-competitor-pulls", 1, "Dated Plumbing")
        self.pull(".", 1, "Usual Plumbing")
        code, out = self.pick(1)
        self.assertEqual(code, 0, out)
        self.assertNotIn("Using ", out)
        self.assertEqual(advertiser.picks(self.ws())[0]["advertiser"], "Usual Plumbing")

    def test_missing_file_error_lists_every_path_looked_in(self):
        (self.research / "2026-01-05-a").mkdir()
        (self.research / "2026-03-09-b").mkdir()
        for code, out in (self.pick(1), self.run_cli(["rank", "--dir", str(self.d)]), self.run_cli(["board", "--dir", str(self.d)])):
            self.assertEqual(code, 1)
            for place in ("1-research/ads-raw.json", "1-research/2026-01-05-a/ads-raw.json", "1-research/2026-03-09-b/ads-raw.json"):
                self.assertIn(place, out)
            self.assertIn("To fix it, move your ads-raw.json to 1-research/ads-raw.json", out)
            self.assertNotIn(str(self.d), out)

    def test_rank_and_board_use_the_dated_pull_folder(self):
        self.pull("2026-03-09", 1, "New Plumbing")
        for cmd in ("rank", "board"):
            code, out = self.run_cli([cmd, "--dir", str(self.d), "--today", TODAY])
            self.assertEqual(code, 0, out)
            self.assertIn("Using 1-research/2026-03-09/ads-raw.json", out)
        self.assertTrue((self.research / "ranked.json").is_file())
        self.assertTrue((self.research / "board.html").is_file())


if __name__ == "__main__":
    unittest.main()
