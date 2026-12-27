"""Price in ideas, return on ad spend, "not returned", and both folder layouts. All inputs are made-up files; no network."""
import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_optimize import KPIS, TODAY, ad, make, report, sets  # noqa: E402
import optimize as o  # noqa: E402

SALE_KPIS = {**KPIS, "goal_event": "sale", "break_even_roas": 1.7}


def sale_report(start, ads, value=None):
    r = report(start, ads, [sets()], goal="purchase")
    if value is not None:
        r["meta"]["purchase_value"] = value
        for a in ads:
            a["purchase_value"] = value * a["spend"] / r["meta"]["spend"]
    return r


def markdown(d):
    code, why, r = o.build(Path(d), TODAY)
    assert code == 0, why
    return o.to_markdown(r), r


class TestPriceInIdeas(unittest.TestCase):
    def test_price_allowed_by_default_and_the_set_used_is_named(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("a", 300, 20)], [sets()])])
            md, r = markdown(d)
            self.assertTrue(r["price_ok"])
            self.assertIn("the price may be shown", md)
            self.assertIn("Price in ideas: allowed. Rules used: the skill defaults", md)
            self.assertNotIn("no price", md)

    def test_rules_md_can_refuse_the_price(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("a", 300, 20)], [sets()])])
            (Path(d) / "rules.md").write_text("## Defaults changed\n\n- Price in ideas: no\n")
            md, r = markdown(d)
            self.assertFalse(r["price_ok"])
            self.assertIn("no price (rules.md says no price in ideas)", md)
            self.assertIn("rules.md changed: price_in_ideas", md)


class TestRoas(unittest.TestCase):
    def test_roas_shown_beside_cost_per_result_when_purchase_value_exists(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [sale_report("2026-12-14", [ad("a", 300, 20), ad("b", 300, 2)], value=900)], kpis=SALE_KPIS)
            md, r = markdown(d)
            self.assertEqual(r["roas"]["total"], 1.5)
            self.assertIn("Return on ad spend (ROAS: sales value divided by ad spend) over 1 report(s): 1.5.", md)
            self.assertIn("under it, the sales do not yet pay for the ads", md)
            self.assertIn("ROAS 1.5, under the break-even of 1.7", md)
            self.assertIn("$15.00 per result", md)  # cost per result still there

    def test_missing_purchase_value_is_said_plainly(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [sale_report("2026-12-14", [ad("a", 300, 20)])], kpis=SALE_KPIS)
            md, r = markdown(d)
            self.assertIsNone(r["roas"]["total"])
            self.assertIn("Purchase value is missing from the reports, so return on ad spend cannot be read", md)

    def test_lead_goal_shows_no_roas(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("a", 300, 20)], [sets()])])
            md, r = markdown(d)
            self.assertIsNone(r["roas"])
            self.assertNotIn("ROAS", md.split("## Which rules")[0])


class TestNotReturned(unittest.TestCase):
    def test_a_missing_metric_prints_not_returned_never_0(self):
        with tempfile.TemporaryDirectory() as d:
            r = report("2026-12-14", [ad("a", 300, 20)], [sets(results=None)])
            r["meta"]["results"] = None
            r["meta"]["cost_per_result"] = None
            make(d, [r])
            md, _ = markdown(d)
            self.assertIn("results not returned", md)
            self.assertIn("cost per result not returned", md)


class TestFolders(unittest.TestCase):
    def test_own_business_staged_folder(self):
        with tempfile.TemporaryDirectory() as t:
            ads = Path(t) / "marketing" / "ads"
            for st in ("1-research", "2-creative", "3-launches", "4-reports"):
                (ads / st).mkdir(parents=True)
            (ads / "advertiser.json").write_text(json.dumps({"type": "own", "name": "Rye Bakery Shop", "budget": {"monthly": 900}}))
            (ads / "1-research" / "kpis.json").write_text(json.dumps(KPIS))
            rep = report("2026-12-14", [ad("a", 300, 20)], [sets()])
            (ads / "4-reports" / "2026-12-14").mkdir()
            (ads / "4-reports" / "2026-12-14" / "numbers.json").write_text(json.dumps(rep))
            (ads / "4-reports" / "change-log.md").write_text("2026-11-10 launched Ad a\n")
            with redirect_stdout(io.StringIO()) as out, redirect_stderr(io.StringIO()):
                self.assertEqual(o.main(["--folder", t, "--today", "2026-12-21"]), 0)
            self.assertIn("Price in ideas: allowed", out.getvalue())
            md = (ads / "4-reports" / "decisions" / "2026-12-21.md").read_text()   # nothing but the 3 root files sits in the ads folder
            self.assertFalse((ads / "decisions").exists())
            self.assertIn("Who approves: you.", md)
            self.assertIn("1 change-log line(s)", md)
            self.assertNotIn("the client", md.lower())

    def test_old_flat_client_json_folder(self):
        with tempfile.TemporaryDirectory() as d:
            make(d, [report("2026-12-14", [ad("a", 300, 20)], [sets()])], info={"name": "Bright Smile Dental", "budget": {"monthly": 1500}})
            with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                self.assertEqual(o.main(["--client", d, "--today", "2026-12-21"]), 0)
            md = (Path(d) / "decisions" / "2026-12-21.md").read_text()
            self.assertIn("Who approves: the client.", md)


if __name__ == "__main__":
    unittest.main()
