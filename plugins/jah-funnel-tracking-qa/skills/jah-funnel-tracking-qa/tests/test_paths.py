"""The checkout and community_join paths, the path picked from the facts, and both folder layouts."""
import contextlib
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import qa  # noqa: E402

STORE = {"type": "own", "name": "Rye Bakery Shop", "website": "https://bakery.example.com/kit",
         "goal": {"result": "online sales"}, "offer": {"price": "$34", "billing": "one_time"}}
CLUB = {"type": "own", "name": "Calm Coders Club", "website": "https://club.example.com",
        "goal": {"result": ""}, "offer": {"price": "$25 a month", "billing": "monthly"}}


def good_checkout():
    p = qa.blank_path("checkout", "https://bakery.example.com/kit", "kit-sales", "broad-us", "QA-TEST")
    e = p["expect"]
    p["form_url_seen"] = f"https://bakery.example.com/checkout?utm_campaign={e['campaign']}&utm_term={e['ad_set']}&utm_content={e['ad']}"
    p["thank_you"] = {"url": "https://bakery.example.com/order-received", "auto_redirect": False}
    p["crm"] = {"ref": "order-1001", "campaign": e["campaign"], "ad_set": e["ad_set"], "ad": e["ad"], "fbclid": "", "where": "store order export"}
    p["events"] = [{"name": "ViewContent", "via": "browser", "event_id": "v1"},
                   {"name": "AddToCart", "via": "browser", "event_id": "a1"},
                   {"name": "Purchase", "via": "browser", "event_id": "p1", "value": 34, "currency": "USD", "fbc": "fb.1.1.QATESTCHECKOUT"},
                   {"name": "Purchase", "via": "server", "event_id": "p1", "value": 34, "currency": "USD", "fbc": "fb.1.1.QATESTCHECKOUT"}]
    p["meta_checker"] = {"ok": True, "evidence": "Test events tab, one deduplicated Purchase, 34 USD"}
    return p


def good_join():
    p = qa.blank_path("community_join", "https://club.example.com", "club-joins", "broad-us", "QA-TEST")
    p["click_out"] = {"url_seen": "https://community.example.com/join", "event": "Lead", "event_seen": True}
    p["hand_count"] = {"who": "Owner", "how": "daily member count in a sheet, beside ad clicks by date", "first_week": "2026-12-22"}
    p["crm"] = {"ref": "member-88", "where": "member list, free test seat"}
    p["meta_checker"] = {"ok": True, "evidence": "Test events tab, Lead on the join button click"}
    return p


def doc(path):
    return {"advertiser": "x", "expected_paths": [path["path"]], "paths": [path],
            "cleanup": {"test_rows_deleted_by": "Owner", "test_code_removed": True}}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def check(self, d, folder=None):
        folder = folder or self.tmp
        f = qa.advertiser.locate(folder).file("tracking/evidence.json")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_text(json.dumps(d))
        with contextlib.redirect_stdout(io.StringIO()):
            code = qa.main(["check", "--folder", str(folder)])
        return code, json.loads((f.parent / "proof.json").read_text()), (f.parent / "proof.md").read_text()


class TestPick(unittest.TestCase):
    def test_sales_goal_picks_checkout(self):
        self.assertEqual(qa.paths_for(STORE)[0], ["checkout"])
        self.assertEqual(qa.paths_for({"goal": {"result": ""}, "offer": {"price": "$34", "billing": "one_time"}})[0], ["checkout"])

    def test_membership_join_picks_community_join(self):
        self.assertEqual(qa.paths_for(CLUB)[0], ["community_join"])
        self.assertEqual(qa.paths_for({"goal": {"result": "paid community joins"}})[0], ["community_join"])

    def test_lead_goals_keep_the_lead_path(self):
        self.assertEqual(qa.paths_for({"goal": {"result": "whitening bookings"}})[0], ["focused_page"])
        self.assertEqual(qa.paths_for({"goal": {"result": "free trial signups"}, "offer": {"billing": "monthly"}})[0], ["focused_page"])


class TestCheckout(Base):
    def test_complete_checkout_passes(self):
        code, pr, _ = self.check(doc(good_checkout()))
        self.assertEqual((code, pr["result"]), (0, "PASS"), pr["failures"])

    def test_each_missing_checkout_piece_fails(self):
        cases = {
            "no add to cart or checkout": lambda p: p.update(events=[e for e in p["events"] if e["name"] != "AddToCart"]),
            "no view content": lambda p: p.update(events=[e for e in p["events"] if e["name"] != "ViewContent"]),
            "no value": lambda p: p["events"][2].update(value=None),
            "no currency": lambda p: p["events"][3].update(currency=""),
            "counted twice": lambda p: p["events"][3].update(event_id="p2"),
            "no order": lambda p: p["crm"].update(ref=""),
            "no click id": lambda p: [e.update(fbc="") for e in p["events"]],
            "tags lost": lambda p: p.update(form_url_seen="https://bakery.example.com/checkout"),
        }
        for name, edit in cases.items():
            p = good_checkout()
            edit(p)
            code, pr, _ = self.check(doc(p))
            self.assertEqual(code, 1, name)

    def test_initiate_checkout_counts_for_the_middle_step(self):
        p = good_checkout()
        p["events"][1]["name"] = "InitiateCheckout"
        self.assertEqual(self.check(doc(p))[0], 0)


class TestJoin(Base):
    def test_click_out_and_hand_count_pass_and_say_what_cannot_be_tracked(self):
        code, pr, md = self.check(doc(good_join()))
        self.assertEqual(code, 0, pr["failures"])
        self.assertIn("What cannot be tracked", md)
        self.assertIn("count joins by hand", md)

    def test_no_way_to_count_joins_fails(self):
        p = good_join()
        p["hand_count"] = {"who": "", "how": ""}
        self.assertEqual(self.check(doc(p))[0], 1)
        p["platform_hook"] = {"has_one": True, "evidence": "platform conversion setting sends CompleteRegistration"}
        self.assertEqual(self.check(doc(p))[0], 0)

    def test_no_click_out_event_fails(self):
        p = good_join()
        p["click_out"]["event_seen"] = None
        self.assertEqual(self.check(doc(p))[0], 1)


class TestFolders(Base):
    def test_own_business_staged_folder_picks_the_path_and_writes_in_3_launches(self):
        ads = self.tmp / "marketing" / "ads"
        for st in ("1-research", "2-creative", "3-launches", "4-reports"):
            (ads / st).mkdir(parents=True)
        (ads / "advertiser.json").write_text(json.dumps(CLUB))
        with contextlib.redirect_stdout(io.StringIO()) as out:
            self.assertEqual(qa.main(["init", "--folder", str(self.tmp)]), 0)
        self.assertIn("community_join", out.getvalue())
        d = json.loads((ads / "3-launches" / "tracking" / "evidence.json").read_text())
        self.assertEqual((d["expected_paths"], d["advertiser"], d["approver"]), (["community_join"], "Calm Coders Club", "you"))
        d["paths"] = [good_join()]
        d["cleanup"] = {"test_rows_deleted_by": "Owner", "test_code_removed": True}
        code, pr, md = self.check(d, self.tmp)
        self.assertEqual(code, 0, pr["failures"])
        self.assertIn("Your own yes", md)
        self.assertNotIn("client", md.lower())

    def test_old_flat_client_json_folder_still_works(self):
        shutil.copy(HERE / "fixtures" / "client.json", self.tmp / "client.json")
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(qa.main(["init", "--client", str(self.tmp)]), 0)
        d = json.loads((self.tmp / "tracking" / "evidence.json").read_text())
        self.assertEqual(d["expected_paths"], ["focused_page"])
        self.assertEqual(d["client"], json.loads((self.tmp / "client.json").read_text())["name"])


class TestNothingTestedNeverPasses(unittest.TestCase):
    """A new test file lists the event names. A name in the file is not an event that was seen."""

    def checks(self, p):
        return {name: ok for name, ok, _ in qa.grade(p)}

    def test_a_blank_checkout_fails_all_three_event_checks(self):
        p = qa.blank_path("checkout", "https://bakery.example.com/kit", "kit-sales", "broad-us", "QA-TEST")
        got = self.checks(p)
        for name in ("ViewContent event fires", "AddToCart or InitiateCheckout event fires", "Purchase event fires"):
            self.assertIs(got[name], False, name)
        self.assertFalse(any(got.values()), got)                                     # nothing at all passes on an untouched file
        said = {name: seen for name, _, seen in qa.grade(p)}
        self.assertIn("not marked as seen", said["Purchase event fires"])

    def test_a_checkout_event_counts_once_it_is_marked_seen_or_has_its_event_id(self):
        p = qa.blank_path("checkout", "https://bakery.example.com/kit", "kit-sales", "broad-us", "QA-TEST")
        p["events"][0]["seen"] = True                                                # ViewContent watched in Test events, no event id shown
        p["events"][1]["event_id"] = "ic-1"                                          # InitiateCheckout with its id written down
        got = self.checks(p)
        self.assertIs(got["ViewContent event fires"], True)
        self.assertIs(got["AddToCart or InitiateCheckout event fires"], True)
        self.assertIs(got["Purchase event fires"], False)                            # still only a name in the file

    def test_a_blank_lead_path_fails_and_one_placeholder_left_in_the_file_does_not_pass(self):
        for path in ("focused_page", "website_page", "text_signup"):
            p = qa.blank_path(path, "https://clinic.example.com/offer", "leads", "broad-us", "QA-TEST")
            with self.subTest(path=path):
                self.assertFalse(any(self.checks(p).values()))
                p["events"] = p["events"][:1]                                        # the old hole: 1 browser placeholder used to read "1 event, browser"
                self.assertIs(self.checks(p)["Meta counts the event once"], False)
                p["events"][0]["seen"] = True
                self.assertIs(self.checks(p)["Meta counts the event once"], True)

    def test_a_blank_join_and_a_blank_instant_form_do_not_pass_their_proof_checks(self):
        j = self.checks(qa.blank_path("community_join", "https://club.example.com", "club-joins", "broad-us", "QA-TEST"))
        self.assertFalse(any(j.values()), j)
        i = self.checks(qa.blank_path("instant_form", "https://clinic.example.com", "leads", "broad-us", "QA-TEST"))
        for name in ("test lead is in the CRM", "Meta counts the event once", "Meta's Test events tab sees it"):
            self.assertIs(i[name], False, name)

    def test_every_blank_event_starts_unseen(self):
        for path in qa.PATHS:
            for e in qa.blank_path(path).get("events") or []:
                with self.subTest(path=path, event=e["name"]):
                    self.assertIsNone(e["seen"])
                    self.assertFalse(qa.captured(e))


if __name__ == "__main__":
    unittest.main()
