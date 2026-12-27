"""Own business and old client folders, "not returned", and spend by country and placement. No network."""
import json
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_audit import analyze, make_raw  # noqa: E402
import audit  # noqa: E402
import pull_account as pa  # noqa: E402

COUNTRY = {"data": [{"country": "US", "spend": "400"}, {"country": "IN", "spend": "90"}]}
PLACEMENT = {"data": [{"publisher_platform": "instagram", "platform_position": "reels", "spend": "300"},
                      {"publisher_platform": "facebook", "platform_position": "feed", "spend": "190"}]}


def staged(root, facts, kpis=None):
    ads = Path(root) / "marketing" / "ads"
    for st in ("1-research", "2-creative", "3-launches", "4-reports"):
        (ads / st).mkdir(parents=True)
    (ads / "advertiser.json").write_text(json.dumps(facts))
    if kpis:
        (ads / "1-research" / "kpis.json").write_text(json.dumps(kpis))
    return ads


class TestFolders(unittest.TestCase):
    def test_own_business_staged_folder_writes_in_1_research_and_owner_is_you(self):
        with tempfile.TemporaryDirectory() as t:
            ads = staged(t, {"type": "own", "name": "Rye Bakery Shop", "goal": {"result": "lead"}, "countries": ["US"]})
            raw = make_raw(account=dict(make_raw()["account"], funding_source=""), ins_country=COUNTRY, ins_placement=PLACEMENT)
            code, n = audit.run(raw, Path(t))
            self.assertEqual(code, 0)
            md = (ads / "1-research" / "account" / "audit-2026-12-19.md").read_text()
            self.assertTrue((ads / "1-research" / "account" / "numbers.json").exists())
            self.assertTrue((ads / "1-research" / "ad-strategy-reference.md").exists())
            self.assertEqual({f["owner"] for f in n["fix_list"]}, {"You"})
            self.assertNotIn("Owner: Client", md)
            self.assertIn("went to countries you did not name (IN)", md)

    def test_goal_comes_from_the_flag_then_kpis_then_the_facts(self):
        with tempfile.TemporaryDirectory() as t:
            staged(t, {"type": "own", "name": "x", "goal": {"result": "purchase"}})
            self.assertEqual(audit.load_cfg(Path(t), None)["goal_text"], "purchase")
            self.assertEqual(audit.load_cfg(Path(t), "lead")["goal_text"], "lead")
        with tempfile.TemporaryDirectory() as t:
            staged(t, {"type": "own", "name": "x", "goal": {"result": "purchase"}}, kpis={"goal_event": "lead"})
            self.assertEqual(audit.load_cfg(Path(t), None)["goal_text"], "lead")

    def test_old_flat_client_json_folder_still_works(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "client.json").write_text(json.dumps({"name": "Bright Smile Dental", "goal": {"result": "lead"}}))
            cfg = audit.load_cfg(Path(d), None)
            self.assertEqual((cfg["goal_text"], cfg["own"]), ("lead", False))
            code, n = audit.run(make_raw(account=dict(make_raw()["account"], funding_source="")), Path(d))
            self.assertEqual(code, 0)
            self.assertTrue((Path(d) / "reference" / "audit-2026-12-19.md").exists())
            self.assertIn("Client", {f["owner"] for f in n["fix_list"]})

    def test_env_folder_finds_the_env_above_the_ads_folder(self):
        with tempfile.TemporaryDirectory() as t:
            ads = staged(t, {"type": "own", "name": "x"})
            (Path(t) / ".env").write_text("META_AD_ACCOUNT_ID=1\n")
            self.assertEqual(pa.env_folder(ads).resolve(), Path(t).resolve())


class TestNotReturned(unittest.TestCase):
    def test_a_missing_metric_prints_not_returned(self):
        raw = make_raw(pages={"error": {"message": "denied"}}, activities={"error": {"message": "denied"}})
        md = audit.to_markdown(analyze(raw))
        self.assertIn("Pages available to advertise from: not returned", md)
        self.assertIn("Changes in the account history, last 30 days: not returned", md)
        self.assertIn("Spend by country: not returned", md)
        self.assertNotIn("from: 0", md)


class TestSpendSplit(unittest.TestCase):
    def test_split_shown_and_outside_spend_flagged(self):
        n = analyze(make_raw(ins_country=COUNTRY, ins_placement=PLACEMENT), countries=["US"])
        self.assertEqual(n["spend_split"]["outside_spend"], 90)
        self.assertIn("D9", {f["id"] for f in n["fix_list"]})
        md = audit.to_markdown(n)
        self.assertIn("Spend by country: US 400.00 USD, IN 90.00 USD.", md)
        self.assertIn("instagram reels 300.00 USD", md)

    def test_no_named_countries_flags_nothing(self):
        n = analyze(make_raw(ins_country=COUNTRY))
        self.assertNotIn("D9", {f["id"] for f in n["fix_list"]})
        self.assertIn("no spend is flagged", audit.to_markdown(n))

    def test_failed_breakdown_is_not_returned(self):
        n = analyze(make_raw(ins_country={"error": {"message": "x"}}), countries=["US"])
        self.assertIsNone(n["spend_split"]["by_country"])


if __name__ == "__main__":
    unittest.main()
