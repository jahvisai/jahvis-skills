"""Tests for the shared advertiser loader. Run from the folder this file is in:
python3 -m unittest test_advertiser.py     (no network, no spend, temp folders only)"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parent))
import advertiser as A  # noqa: E402

DESIGN = """---
name: Test Brand
colors:
  canvas: "#080A12"
  text: "#F4EEE1"
  hero: "#2E9BFF"
  hero-tint: "#8FCBFF"
  accent: "#D99A30"
colors-light:
  canvas: "#FFFFFF"
fonts:
  headline: "Outfit"
  label: "IBM Plex Mono"
---
# Design

Social posts are always dark. Gold never highlights a headline word.

## Never

- Cream page backgrounds
"""
OFFER = """# The offer

## What they sell

A weekly class

## Price (and whether to say it)

$25 a month

## Proof we may use

- 212 members, counted 2026-01-05

## True reasons to act now

none
"""
CONFIG = """# Answers

## Ads

- A result is: a join
- The most we can pay for one result: $40
- Monthly budget: $900
- Who approves an ad: Sam

## Competitors

- Acme Academy
"""


def tmp() -> Path:
    return Path(tempfile.mkdtemp()).resolve()


class Locate(unittest.TestCase):
    def test_the_marketing_folder_itself_finds_the_ads_folder_inside_it(self):
        t = tmp()
        ads = t / "marketing" / "ads"
        (ads / "1-research").mkdir(parents=True)
        (t / "marketing" / "reference.md").write_text("POINTER: the facts live at `%s`.\n" % (t / "brandhome"))
        (t / "brandhome").mkdir()
        for start in (t, t / "marketing", ads, ads / "1-research"):
            ws = A.locate(start)
            self.assertEqual((ws.ads, ws.root, ws.layout), (ads, t, "staged"), start)
            self.assertEqual(ws.brand_folder, t / "brandhome", start)
        plain = tmp()                                  # a folder named marketing with no stage folders is not guessed at
        (plain / "marketing" / "ads").mkdir(parents=True)
        self.assertEqual(A.locate(plain / "marketing" / "other").ads, plain / "marketing" / "other")

    def test_old_client_json_with_type_as_the_kind_of_business_still_loads(self):
        t = tmp()
        (t / "client.json").write_text(json.dumps({"name": "Old Co", "type": "dental practice"}))
        adv = A.load(t)
        self.assertEqual((adv["type"], adv["business_type"]), ("client", "dental practice"))
        (t / "client.json").unlink()
        (t / "advertiser.json").write_text(json.dumps({"name": "New Co", "type": "dental practice"}))
        with self.assertRaises(A.AdvertiserError):      # the new file says own or client, nothing else
            A.load(t)

    def test_old_client_json_folder_still_works(self):
        t = tmp()
        (t / "client.json").write_text(json.dumps({"client_key": "old-co", "name": "Old Co", "rules": ["no x"]}))
        ws = A.locate(t)
        adv = A.load(t)
        self.assertEqual((ws.layout, ws.facts_kind), ("flat", "client.json"))
        self.assertEqual((adv["type"], adv["key"], adv["client_key"]), ("client", "old-co", "old-co"))
        self.assertEqual(ws.file("brief.json"), t / "brief.json")
        self.assertEqual(ws.picked_file, t / "research" / "picked.md")
        self.assertEqual(A.approver(adv), "the client")

    def test_advertiser_json_wins_over_client_json(self):
        t = tmp()
        (t / "client.json").write_text(json.dumps({"client_key": "old", "name": "Old"}))
        (t / "advertiser.json").write_text(json.dumps({"type": "own", "name": "New Name"}))
        adv = A.load(t)
        self.assertEqual((adv["name"], adv["type"], adv["_source"]), ("New Name", "own", "advertiser.json"))

    def test_empty_folder_says_how_to_start(self):
        with self.assertRaises(A.AdvertiserError) as e:
            A.load(tmp())
        self.assertIn("advertiser.py init", str(e.exception))
        self.assertEqual(A.load(tmp(), required=False)["_source"], "")

    def test_bad_type_is_refused(self):
        t = tmp()
        (t / "advertiser.json").write_text(json.dumps({"type": "agency", "name": "X"}))
        with self.assertRaises(A.AdvertiserError):
            A.load(t)

    def test_work_folder_root_and_a_folder_inside_it(self):
        t = tmp()
        (t / "marketing" / "ads" / "1-research").mkdir(parents=True)
        (t / "marketing" / "ads" / "advertiser.json").write_text(json.dumps({"type": "client", "name": "Co"}))
        (t / "reference").mkdir()
        (t / "reference" / "offer.md").write_text(OFFER)
        for start in (t, t / "marketing" / "ads", t / "marketing" / "ads" / "1-research"):
            ws = A.locate(start)
            self.assertEqual(ws.ads, t / "marketing" / "ads")
            self.assertEqual(ws.reference, t / "reference")
            self.assertEqual(ws.layout, "staged")

    def test_pointer_to_a_brand_folder(self):
        t = tmp()
        brand = tmp()
        (brand / "OFFER.md").write_text(OFFER)
        (t / "marketing" / "ads" / "2-creative").mkdir(parents=True)
        (t / "marketing" / "reference.md").write_text(f"# Facts\n\nPOINTER: the facts live at `{brand}`. Never copy them.\n")
        ws = A.locate(t)
        self.assertEqual(ws.brand_folder, brand)
        self.assertIn("212 members", A.reference_texts(ws)["offer"])


class Files(unittest.TestCase):
    def test_staged_homes(self):
        t = tmp()
        A.init(t, "own", "Test Biz")
        ws = A.locate(t, batch="2026-01-31-first")
        rel = lambda name: str(ws.file(name).relative_to(t))  # noqa: E731
        self.assertEqual(rel("brief.json"), "2-creative/2026-01-31-first/brief.json")
        self.assertEqual(rel("creative/idea-1/concept.json"), "2-creative/2026-01-31-first/drafts/idea-1/concept.json")
        self.assertEqual(rel("brand/references/pack.json"), "2-creative/_photos/pack.json")
        self.assertEqual(rel("research/ads-raw.json"), "1-research/ads-raw.json")
        self.assertEqual(rel("kpis.json"), "1-research/kpis.json")
        self.assertEqual(rel("launch-sheet.json"), "3-launches/launch-sheet.json")
        self.assertEqual(rel("reports/2026-01-05/numbers.json"), "4-reports/2026-01-05/numbers.json")
        self.assertEqual(rel("decisions/2026-01-05.md"), "4-reports/decisions/2026-01-05.md")
        self.assertEqual(rel("delivery.json"), "4-reports/delivery.json")
        self.assertEqual(rel("customer-records.csv"), "4-reports/customer-records.csv")
        self.assertEqual(rel(".env"), ".env")
        self.assertEqual(str(ws.picked_file.relative_to(t)), "1-research/picked.md")

    def test_newest_batch_is_used_and_bad_names_refused(self):
        t = tmp()
        A.init(t, "own", "Test Biz")
        (t / "2-creative" / "2026-01-05-a").mkdir()
        (t / "2-creative" / "2026-02-01-b").mkdir()
        self.assertEqual(A.locate(t).batch().name, "2026-02-01-b")
        with self.assertRaises(A.AdvertiserError):
            A.locate(t, batch="my batch").batch()

    def test_init_never_overwrites(self):
        t = tmp()
        A.init(t, "own", "Test Biz")
        (t / "rules.md").write_text("mine")
        self.assertEqual(A.init(t, "own", "Other"), [])
        self.assertEqual((t / "rules.md").read_text(), "mine")
        self.assertEqual(A.load(t)["name"], "Test Biz")


class Rules(unittest.TestCase):
    def test_defaults_when_no_rules_file(self):
        t = tmp()
        (t / "advertiser.json").write_text(json.dumps({"type": "own", "name": "X"}))
        ws = A.locate(t)
        r = A.rules(ws)
        self.assertEqual(r["source"], "none")
        self.assertEqual(r["ai"], {"ai_people": True, "ai_children": False, "consent_required": False, "product_real_photo_only": False})
        d = A.defaults(ws)
        self.assertEqual((d["headline_max_chars"], d["headline_warn_chars"]), (40, 27))
        self.assertIn("skill defaults", d["_used"])

    def test_rules_md_beats_the_defaults_and_says_so(self):
        t = tmp()
        A.init(t, "client", "Kids Co")
        text = (t / "rules.md").read_text().replace("- Children: no", "- Children: yes").replace(
            "- Written OK on file before any real person is shown: no", "- Written OK on file before any real person is shown: yes")
        (t / "rules.md").write_text(text + "\n- Headline max characters: 60\n- Hype words allowed: yes\n- Never say cheap\n")
        ws = A.locate(t)
        r = A.rules(ws)
        self.assertTrue(r["ai"]["ai_children"])
        self.assertTrue(r["ai"]["consent_required"])
        self.assertIn("Never say cheap", r["lines"])
        d = A.defaults(ws)
        self.assertEqual(d["headline_max_chars"], 60)
        self.assertTrue(d["hype_words_allowed"])
        self.assertIn("rules.md changed", d["_used"])
        self.assertIn("headline_max_chars", d["_changed"])

    def test_one_line_rules_in_the_facts_file_count(self):
        t = tmp()
        (t / "client.json").write_text(json.dumps({"client_key": "c", "name": "C", "rules": ["No before and after photos"]}))
        r = A.rules(A.locate(t))
        self.assertEqual((r["source"], r["lines"]), ("advertiser.json", ["No before and after photos"]))


class People(unittest.TestCase):
    def test_only_listed_people_may_appear(self):
        adv = A.normalize({"type": "own", "name": "X", "people": [{"name": "Sam Owner", "is_owner": True}, {"name": "Pat", "may_appear": False}, "Lee"]})
        self.assertTrue(A.may_appear(adv, "sam owner")["is_owner"])
        self.assertIsNone(A.may_appear(adv, "Pat"))
        self.assertIsNotNone(A.may_appear(adv, "Lee"))
        self.assertIsNone(A.may_appear(adv, "A Famous Person"))
        self.assertEqual(A.approver(adv), "you")


class Picks(unittest.TestCase):
    def test_picked_md_round_trip_and_lookup(self):
        t = tmp()
        A.init(t, "own", "Test Biz")
        ws = A.locate(t)
        self.assertEqual(A.picks(ws), [])
        self.assertIsNone(A.find_pick(ws, {"pick": "pick-1"}))
        one = {"id": "pick-1", "ad_id": "111", "advertiser": "Acme", "format": "image", "days_running": 212,
               "picture": "board/acme-1.jpg", "why": "founder face and one proof number", "look": "founder photo with a headline"}
        ws.picked_file.write_text(A.PICKED_HEAD + "\n" + A.format_pick(one) + "\n## pick-2\n- why: long checklist\n\n## empty\n")
        got = A.picks(ws)
        self.assertEqual([p["id"] for p in got], ["pick-1", "pick-2"])
        self.assertEqual(got[0]["days_running"], "212")
        self.assertEqual(A.find_pick(ws, {"pick": "Pick 1"})["advertiser"], "Acme")
        self.assertEqual(A.find_pick(ws, {"ad_archive_id": "111"})["id"], "pick-1")
        self.assertIsNone(A.find_pick(ws, {}))
        self.assertIsNone(A.find_pick(ws, {"pick": "pick-9"}))

    def test_every_written_pick_says_what_not_to_copy(self):
        block = A.format_pick({"id": "pick-1", "ad_id": "111", "copies": 4, "why": "long runner"})
        self.assertIn("- do_not_copy: " + A.DO_NOT_COPY, block)
        self.assertIn("- copies: 4", block)
        own = A.format_pick({"id": "pick-2", "why": "x", "do_not_copy": "their mascot"})
        self.assertIn("- do_not_copy: their mascot", own)
        self.assertNotIn(A.DO_NOT_COPY, own)


class Build(unittest.TestCase):
    def test_build_from_reference_sheets(self):
        t = tmp()
        (t / "marketing" / "ads").mkdir(parents=True)
        (t / "reference").mkdir()
        (t / "reference" / "offer.md").write_text(OFFER)
        (t / "reference" / "config.md").write_text(CONFIG)
        path, adv, blank = A.build(t, kind="client", name="Class Co")
        self.assertEqual(path, t / "marketing" / "ads" / "advertiser.json")
        self.assertEqual((adv["offer"]["what"], adv["offer"]["price"], adv["offer"]["billing"]), ("A weekly class", "$25 a month", "monthly"))
        self.assertEqual(adv["economics"]["price_per_month"], 25.0)
        self.assertEqual(adv["economics"]["max_cost_per_result"], 40.0)
        self.assertEqual((adv["goal"]["result"], adv["budget"]["approver"], adv["competitors"]), ("a join", "Sam", ["Acme Academy"]))
        self.assertEqual(adv["offer"]["reason_to_act"], "")
        self.assertIn("people", blank)
        self.assertIn("212 members", A.claim_pool(A.locate(t), A.load(t)))

    def test_build_from_a_brand_folder_reads_the_full_design_rules(self):
        t, brand = tmp(), tmp()
        (brand / "DESIGN.md").write_text(DESIGN)
        (brand / "OFFER.md").write_text(OFFER)
        A.init(t, "own", "Test Brand")
        _, adv, _ = A.build(t, brand=brand, force=True)
        d = adv["brand"]["design"]
        self.assertEqual(d["mode"], "dark")
        self.assertEqual(d["palette"]["background"], "#080A12")
        self.assertEqual(d["fonts"], {"headline": "Outfit", "label": "IBM Plex Mono"})
        self.assertEqual(d["headline"]["never_colors"], ["#D99A30"])
        self.assertEqual(d["banned_backgrounds"], ["#FFFFFF"])
        self.assertEqual(adv["brand"]["colors"], ["#2E9BFF", "#D99A30"])
        self.assertEqual(adv["type"], "own")
        self.assertEqual(adv["offer"]["price"], "$25 a month")

    def test_build_refuses_to_overwrite_and_to_guess(self):
        t = tmp()
        A.init(t, "own", "X")
        with self.assertRaises(A.AdvertiserError):
            A.build(t)
        with self.assertRaises(A.AdvertiserError) as e:
            A.build(t, force=True)
        self.assertIn("Nothing to build from", str(e.exception))

    def test_the_brand_folder_is_saved_from_the_home_folder_not_as_a_full_path(self):
        home = tmp()
        brand = home / "studio" / "brand"
        brand.mkdir(parents=True)
        (brand / "OFFER.md").write_text("# Offer\n\n## What we sell\nBread classes\n")
        t = tmp()
        with mock.patch.object(Path, "home", return_value=home):
            _, adv, _ = A.build(t, brand=brand, kind="own", name="Home Biz")
            saved = json.loads((t / "advertiser.json").read_text())["sources"]["brand_folder"]
            self.assertEqual(saved, "~/studio/brand")
            self.assertEqual(A.portable(home / "a b" / "c"), "~/a b/c")
        self.assertNotIn(str(home), (t / "advertiser.json").read_text())
        with mock.patch.dict(os.environ, {"HOME": str(home)}):          # and it reads back to the same folder
            self.assertEqual(A.locate(t).brand_folder, brand.resolve())
        outside = tmp() / "elsewhere"
        with mock.patch.object(Path, "home", return_value=home):
            self.assertEqual(A.portable(outside), str(outside))          # not under home: left as it is

    def test_colors_and_fonts_from_a_design_top_block_and_tokens(self):
        t = tmp()
        brand = t / "reference" / "brand"
        brand.mkdir(parents=True)
        (t / "reference" / "offer.md").write_text("# Offer\n\n## What they sell\nDance shoes\n")
        (brand / "DESIGN.md").write_text(
            '---\nname: "Shoe Co"\ncolors:\n  logo-pink: "#EB008B"\n  action: "#DB0D83"\n  text: "#000000"\n  ground: "#FFFFFF"\n'
            "  panel: \"#EDEDED\"\ntypography:\n  page-title:\n    fontFamily: \"'Source Sans 3','Source Sans Pro',Arial,sans-serif\"\n"
            "    fontSize: 36px\n  body:\n    fontFamily: \"'Work Sans',Arial,sans-serif\"\n---\n\n# Design\n")
        (brand / "tokens.json").write_text(json.dumps({
            "color": {"action": {"light": "#111111", "dark": "#222222"}, "accent": {"light": "#F8CCE0", "dark": "#F8CCE0"}},
            "font": {"site": {"value": "'Source Sans 3',Arial,sans-serif", "name": "Source Sans Pro"}}}))
        _, adv, blank = A.build(t, kind="client", name="Shoe Co")
        d = adv["brand"]["design"]
        self.assertEqual(d["palette"]["primary"], "#DB0D83")             # DESIGN.md wins over tokens.json
        self.assertEqual(d["palette"]["background"], "#FFFFFF")
        self.assertEqual(d["palette"]["text"], "#000000")
        self.assertEqual(d["palette"]["accent"], "#F8CCE0")              # only tokens.json had it
        self.assertNotIn("#EB008B", json.dumps(d["palette"]))            # a name that says no job is not placed
        self.assertEqual(d["mode"], "light")
        self.assertEqual(d["fonts"], {"page-title": "Source Sans 3", "body": "Work Sans"})
        self.assertEqual(adv["brand"]["colors"], ["#DB0D83", "#F8CCE0"])
        self.assertEqual(adv["brand"]["fonts"], ["Source Sans 3", "Work Sans"])
        self.assertNotIn("brand.colors", blank)
        self.assertEqual(d["source"], "DESIGN.md + tokens.json")

    def test_tokens_alone_and_never_guessing(self):
        t = tmp()
        brand = t / "reference" / "brand"
        brand.mkdir(parents=True)
        (t / "reference" / "offer.md").write_text("# Offer\n\n## What they sell\nDance shoes\n")
        (brand / "tokens.json").write_text(json.dumps({"colors": {"primary": "#0A7", "mood": "#123456"},
                                                       "fonts": {"headline": {"$value": "Inter, sans-serif"}}}))
        _, adv, blank = A.build(t, kind="client", name="Tok Co")
        self.assertEqual(adv["brand"]["colors"], ["#0A7"])
        self.assertEqual(adv["brand"]["fonts"], ["Inter"])
        self.assertEqual(adv["brand"]["design"]["source"], "tokens.json")
        bare = tmp()                                                      # neither file gives a usable color: stays blank
        b2 = bare / "reference" / "brand"
        b2.mkdir(parents=True)
        (bare / "reference" / "offer.md").write_text("# Offer\n\n## What they sell\nDance shoes\n")
        (b2 / "DESIGN.md").write_text('---\ncolors:\n  mood: "#123456"\n  sparkle: "#abcdef"\n---\n')
        (b2 / "tokens.json").write_text("{not json")
        _, adv2, blank2 = A.build(bare, kind="client", name="Bare Co")
        self.assertEqual(adv2["brand"]["colors"], [])
        self.assertEqual(adv2["brand"]["fonts"], [])
        self.assertIn("brand.colors", blank2)

    def test_force_keeps_what_a_person_filled_in_and_fresh_starts_over(self):
        t = tmp()
        (t / "reference").mkdir()
        offer = t / "reference" / "offer.md"
        offer.write_text("# Offer\n\n## What they sell\nBread classes\n\n## Price\n$40 a class\n\n## Proof we may use\n- 212 members\n")
        path, adv, _ = A.build(t, kind="client", name="Bake Co")
        adv["offer"]["what"] = "Sourdough classes for busy parents"
        adv["offer"]["proof"].append("Rated 4.9 by 80 students")
        adv["competitors"] = ["Loaf Lab"]
        adv["people"] = [{"name": "Sam", "role": "owner", "ai_ok": True}]
        adv["open_items"] = ["Ask for the new class photo"]
        path.write_text(json.dumps(adv, indent=2))
        offer.write_text(offer.read_text().replace("$40", "$55") + "- 300 loaves baked\n")
        with self.assertRaises(A.AdvertiserError) as e:
            A.build(t)
        self.assertIn("are kept", str(e.exception))
        _, again, _ = A.build(t, force=True)
        self.assertEqual(again["offer"]["what"], "Sourdough classes for busy parents")
        self.assertEqual(again["offer"]["price"], "$40 a class")                      # a filled field is not overwritten
        self.assertEqual(again["offer"]["proof"], ["212 members", "Rated 4.9 by 80 students", "300 loaves baked"])
        self.assertEqual(again["competitors"], ["Loaf Lab"])
        self.assertEqual(again["people"], [{"name": "Sam", "role": "owner", "ai_ok": True}])
        self.assertEqual(again["open_items"], ["Ask for the new class photo"])
        self.assertEqual(again["name"], "Bake Co")
        with self.assertRaises(A.AdvertiserError):
            A.build(t, fresh=True)                                                    # fresh needs force too
        _, wiped, _ = A.build(t, kind="client", name="Bake Co", force=True, fresh=True)
        self.assertEqual(wiped["offer"]["what"], "Bread classes")
        self.assertEqual(wiped["offer"]["price"], "$55 a class")
        self.assertEqual(wiped["competitors"], [])
        self.assertNotIn("open_items", {k: v for k, v in wiped.items() if v})

    def test_command_line(self):
        t = tmp()
        self.assertEqual(A.main(["init", "--folder", str(t), "--type", "own", "--name", "Cmd Biz"]), 0)
        self.assertEqual(A.main(["show", "--folder", str(t)]), 0)
        self.assertEqual(A.main(["show", "--folder", str(tmp())]), 1)
        self.assertEqual(A.main(["build", "--folder", str(t)]), 1)


if __name__ == "__main__":
    unittest.main()
