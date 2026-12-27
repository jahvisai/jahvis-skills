"""Per-advertiser choices: who may appear, children, the picked winner, competitor pictures, finished videos, old and new folders.
No network and no money: every test uses local files (and ffmpeg for a two second test clip)."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_video_ads import HAVE_FFMPEG, HERE, ff, good_video, make_client, run  # noqa: E402

import choose  # noqa: E402
import finished  # noqa: E402
import policy  # noqa: E402
import routes  # noqa: E402
import video_ads as va  # noqa: E402

OWNER = {"name": "Sam Owner", "role": "founder", "is_owner": True, "may_appear": True, "references": ["brand/photos/ref.png"]}


@unittest.skipUnless(HAVE_FFMPEG, "ffmpeg and ffprobe are needed")
class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        self.c = make_client(self.tmp)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def own(self, people=(), rules=""):
        """Turn the folder into an own-business folder: advertiser.json beats the old client.json."""
        cj = json.loads((self.c / "client.json").read_text())
        (self.c / "advertiser.json").write_text(json.dumps({**cj, "type": "own", "people": list(people)}))
        if rules:
            (self.c / "rules.md").write_text("# Rules\n\n## AI pictures\n\n" + rules + "\n")

    def presenter_video(self, **pres):
        v = good_video(self.c)
        v.update(format="ugc-presenter", presenter={"role": "business-presenter", "label": "AI presenter", "talking": False, **pres})
        return v


class TestPeople(Base):
    def test_owner_listed_in_people_needs_no_permission_file(self):
        self.own([OWNER])
        errs = " ".join(va.validate(self.presenter_video(likeness="owner"), self.c))
        self.assertNotIn("permission", errs)
        self.assertNotIn("not listed", errs)

    def test_consent_required_brings_the_permission_file_back(self):
        self.own([OWNER], "- Written OK on file before any real person is shown: yes")
        v = self.presenter_video(likeness="owner")
        self.assertIn("asks for a written OK first", " ".join(va.validate(v, self.c)))
        (self.c / "ok.txt").write_text("I agree. Sam")
        v["presenter"]["permission"] = "ok.txt"
        self.assertNotIn("written OK", " ".join(va.validate(v, self.c)))

    def test_own_run_with_nobody_listed_says_how_to_list_yourself(self):
        self.own([])
        errs = " ".join(va.validate(self.presenter_video(likeness="owner"), self.c))
        self.assertIn(policy.LIST_YOURSELF, errs)
        self.assertEqual(errs.count("To be in your own ads"), 1)

    def test_old_client_folder_keeps_the_permission_file_path(self):
        v = self.presenter_video(likeness="owner")
        self.assertIn("written permission", " ".join(va.validate(v, self.c)))
        self.assertNotIn("To be in your own ads", " ".join(va.validate(v, self.c)))
        (self.c / "perm.txt").write_text("yes")
        v["presenter"]["permission"] = "perm.txt"
        self.assertEqual(va.validate(v, self.c), [])

    def test_an_invented_founder_is_refused(self):
        self.own([OWNER])
        v = self.presenter_video(likeness="synthetic", presented_as="founder")
        self.assertIn("invented person cannot be presented as the real founder", " ".join(va.validate(v, self.c)))
        v = self.presenter_video(likeness="synthetic", presented_as="customer")
        self.assertIn("real customer", " ".join(va.validate(v, self.c)))
        v = good_video(self.c)
        v["format"] = "founder-talk"
        v["scenes"][1].update(ai=True, shows="person", ai_label="AI-generated")
        self.assertIn("invented person cannot stand in for the founder", " ".join(va.validate(v, self.c)))

    def test_ai_photoshoot_of_the_listed_founder_is_allowed(self):
        self.own([OWNER])
        v = good_video(self.c)
        v["format"] = "founder-talk"
        v["scenes"][1].update(ai=True, shows="person", ai_label="AI-generated", person="Sam Owner")
        errs = " ".join(va.validate(v, self.c))
        self.assertNotIn("founder", errs)
        v["scenes"][1]["person"] = "A Famous Actor"
        self.assertIn("never shown as real people", " ".join(va.validate(v, self.c)))

    def test_listed_person_reference_needs_no_file_two_tries_and_only_they_approve(self):
        self.own([OWNER])
        ff("-f", "lavfi", "-i", "color=c=0x445566:s=270x480", "-frames:v", "1", str(self.c / "s1.png"))
        for _ in range(2):
            routes.register_still(self.c, "s1", "s1.png", ["brand/photos/ref.png"], "Sam at the bench", "still_free", person_ref=True, person="Sam Owner")
        with self.assertRaisesRegex(routes.Stop, "2 attempts"):
            routes.register_still(self.c, "s1", "s1.png", ["brand/photos/ref.png"], "Sam at the bench", "still_free", person_ref=True, person="Sam Owner")
        routes.likeness_sheet(self.c, "s1")
        with self.assertRaisesRegex(routes.Stop, "only Sam Owner judges"):
            routes.approve_still(self.c, "s1", "Pat", routes.LIKENESS_ITEMS)
        self.assertEqual(routes.approve_still(self.c, "s1", "Sam Owner", routes.LIKENESS_ITEMS)["status"], "approved")

    def test_a_real_persons_photo_is_not_sent_without_their_yes(self):
        self.own([OWNER])
        code, out, err = run("still", "make", "--client", self.c, "--id", "p1", "--ref", "brand/photos/ref.png", "--prompt", "Sam smiling",
                             "--person-ref", "--person", "Sam Owner", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("--send-photo-ok", err)


class TestChildren(Base):
    def test_a_child_prompt_is_refused_by_default(self):
        v = good_video(self.c)
        v["scenes"][1]["still_prompt"] = "a kid holding the widget"
        errs = " ".join(va.validate(v, self.c))
        self.assertIn("child or minor", errs)
        self.assertIn(policy.CHILDREN_LINE, errs)
        with self.assertRaisesRegex(routes.Stop, "Children: yes"):
            routes.check_prompt("a girl with the widget", self.c)

    def test_children_yes_in_rules_md_allows_it(self):
        self.own([], "- Children: yes")
        v = good_video(self.c)
        v["scenes"][1]["still_prompt"] = "a kid holding the widget"
        self.assertNotIn("child", " ".join(va.validate(v, self.c)))
        routes.check_prompt("a girl with the widget", self.c)


class TestWinnerInPlan(Base):
    def plan(self):
        return run("plan", self.c / "brief.json", "--idea", "i1", "--format", "product-in-hand", "--client", self.c, "--out", self.c / "v.json", "--force")

    def test_empty_learns_from_fails_the_plan(self):
        b = json.loads((self.c / "brief.json").read_text())
        b["ideas"][0]["learns_from"] = {"competitor": "", "ad_archive_id": ""}
        (self.c / "brief.json").write_text(json.dumps(b))
        code, out, err = self.plan()
        self.assertEqual(code, 1)
        self.assertIn("Pick winners first with the research skill", err)

    def test_a_matching_video_pick_passes_and_is_written_into_the_plan(self):
        code, out, err = self.plan()
        self.assertEqual(code, 0, err)
        self.assertIn("Learns from the picked ad 'w1'", out)
        self.assertIn("Defaults used:", out)
        self.assertEqual(json.loads((self.c / "v.json").read_text())["learns_from"]["pick"], "w1")


class TestCompetitorPictures(Base):
    def test_a_reference_from_the_research_folder_is_refused(self):
        shutil.copy(self.c / "brand/photos/ref.png", self.c / "research/their-ad.png")
        ff("-f", "lavfi", "-i", "color=c=0x445566:s=270x480", "-frames:v", "1", str(self.c / "s1.png"))
        with self.assertRaisesRegex(routes.Stop, "competitor's ad"):
            routes.register_still(self.c, "s1", "s1.png", ["research/their-ad.png"], "a scene", "still_free")
        code, out, err = run("still", "make", "--client", self.c, "--id", "s2", "--ref", "research/their-ad.png", "--prompt", "x", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("never sent to a model", err)


class TestFolders(Base):
    def test_old_flat_client_json_with_brand_photos_still_works(self):
        ff("-f", "lavfi", "-i", "color=c=white:s=64x64", "-frames:v", "1", str(self.c / "brand/photos/ref2.png"))
        self.assertIn("brand/photos", choose.found_files(self.c)["product-photos"])
        (self.c / "brand/references").mkdir()
        self.assertEqual(len(policy.photos(policy.context(self.c)[0])), 2)
        self.assertEqual(va.validate(good_video(self.c), self.c), [])

    def test_staged_folder_reads_its_photos_folder_and_plans_into_the_batch(self):
        root = self.tmp / "staged"
        ads = root / "marketing" / "ads"
        for d in ("1-research", "2-creative/_photos", "2-creative/2026-01-05-first"):
            (ads / d).mkdir(parents=True)
        (ads / "advertiser.json").write_text((self.c / "client.json").read_text())
        shutil.copy(self.c / "brand/photos/ref.png", ads / "2-creative/_photos/ref.png")
        shutil.copy(self.c / "brief.json", ads / "2-creative/2026-01-05-first/brief.json")
        shutil.copy(self.c / "research/picked.md", ads / "1-research/picked.md")
        ws = policy.context(root)[0]
        self.assertEqual(ws.layout, "staged")
        self.assertEqual([p.name for p in policy.photos(ws)], ["ref.png"])
        code, out, err = run("plan", ads / "2-creative/2026-01-05-first/brief.json", "--idea", "i1", "--format", "product-in-hand", "--folder", root)
        self.assertEqual(code, 0, err)
        self.assertTrue((ads / "2-creative/2026-01-05-first/video/video.json").exists())
        self.assertIn("2-creative/_photos", out)


class TestDefaults(Base):
    def test_rules_md_changes_the_headline_limit_and_says_so(self):
        v = good_video(self.c)
        v["ad"]["headlines"] = ["A headline that runs well past forty characters long"]
        (self.c / "video.json").write_text(json.dumps(v))
        code, out, err = run("validate", self.c / "video.json")
        self.assertEqual(code, 0, err)
        self.assertIn("Most placements cut it after 40", out)
        self.assertIn("the skill defaults", out)
        (self.c / "rules.md").write_text("## Defaults changed\n\n- Headline max characters: 60\n")
        code, out, err = run("validate", self.c / "video.json")
        self.assertNotIn("cut it after", out)
        self.assertIn("rules.md changed: headline_max_chars", out)


class TestFinishedVideo(Base):
    def setUp(self):
        super().setUp()
        ff("-f", "lavfi", "-i", "color=c=0x335577:s=160x284:d=2", "-pix_fmt", "yuv420p", str(self.c / "mine.mp4"))
        (self.c / "words.txt").write_text("We fix leaks the same day.")

    def test_start_approve_verify_and_a_changed_file_stops(self):
        with self.assertRaisesRegex(finished.Stop, "no music"):
            finished.start(self.c, "mine.mp4", False, "words.txt")
        with self.assertRaisesRegex(finished.Stop, "transcript"):
            finished.start(self.c, "mine.mp4", True, "")
        it = finished.start(self.c, "mine.mp4", True, "words.txt")
        self.assertGreaterEqual(it["covered_seconds"] + finished.STEP, it["seconds"])
        self.assertEqual(it["transcript_words"], 6)
        with self.assertRaisesRegex(finished.Stop, "watches the whole video"):
            finished.approve(self.c, "mine.mp4", "Sam", False)
        finished.approve(self.c, "mine.mp4", "Sam", True)
        finished.verify(self.c, "mine.mp4")
        with open(self.c / "mine.mp4", "ab") as f:
            f.write(b"x")
        with self.assertRaisesRegex(finished.Stop, "checksum changed"):
            finished.verify(self.c, "mine.mp4")

    def test_frames_that_miss_part_of_the_video_stop(self):
        with self.assertRaisesRegex(finished.Stop, "whole video"):
            finished.start(self.c, "mine.mp4", True, "words.txt", frames=lambda f, d: 1)

    def test_a_testimonial_needs_its_own_yes_for_an_ad_by_name(self):
        with self.assertRaisesRegex(finished.Stop, "Ask Jo Customer for a yes to use this clip in a paid ad"):
            finished.start(self.c, "mine.mp4", True, "words.txt", testimonial="Jo Customer")
        (self.c / "jo-yes.txt").write_text("Yes, you may run my video as a paid ad. Jo")
        self.assertEqual(finished.start(self.c, "mine.mp4", True, "words.txt", "Jo Customer", "jo-yes.txt")["testimonial"], "Jo Customer")

    def test_cli_runs_the_route(self):
        code, out, err = run("finished", "start", "--folder", self.c, "--file", "mine.mp4", "--music-free", "--transcript", "words.txt")
        self.assertEqual(code, 0, err)
        self.assertIn("frames", out)


if __name__ == "__main__":
    unittest.main()
