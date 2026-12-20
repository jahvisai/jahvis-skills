import copy
import csv
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import qa  # noqa: E402


def good_path(name="focused_page"):
    p = qa.blank_path(name, "https://brightsmile.example.com/whitening", "whitening-leads", "broad-us", "QA-TEST")
    e = p["expect"]
    p["form_url_seen"] = f"https://forms.example.com/embed?utm_campaign={e['campaign']}&utm_term={e['ad_set']}&utm_content={e['ad']}"
    p["thank_you"] = {"url": "https://brightsmile.example.com/thanks", "auto_redirect": False}
    p["crm"] = {"ref": "row-17", "campaign": e["campaign"], "ad_set": e["ad_set"], "ad": e["ad"], "fbclid": e["fbclid"], "where": "front desk sheet, row 17"}
    p["events"] = [{"name": "Lead", "via": "browser", "event_id": "ev-1"}, {"name": "Lead", "via": "server", "event_id": "ev-1"}]
    p["meta_checker"] = {"ok": True, "evidence": "Test events tab, 10:42, one deduplicated Lead"}
    return p


def good_doc():
    return {"client": "Bright Smile Dental", "expected_paths": ["focused_page"], "paths": [good_path()],
            "cleanup": {"test_rows_deleted_by": "Front desk (Sam)", "test_code_removed": True}}


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        (self.tmp / "tracking").mkdir()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def run_check(self, doc):
        (self.tmp / "tracking" / "evidence.json").write_text(json.dumps(doc))
        return qa.main(["check", "--client", str(self.tmp)])

    def proof(self):
        return json.loads((self.tmp / "tracking" / "proof.json").read_text())


class TestGrade(Base):
    def test_complete_evidence_passes_and_writes_proof(self):
        self.assertEqual(self.run_check(good_doc()), 0)
        pr = self.proof()
        self.assertEqual(pr["result"], "PASS")
        self.assertEqual(pr["paths_tested"], 1)
        self.assertIn("Tracking passed", (self.tmp / "tracking" / "proof.md").read_text())

    def test_zero_paths_fails(self):
        doc = good_doc()
        doc["paths"] = []
        self.assertEqual(self.run_check(doc), 1)
        self.assertIn("0 paths", self.proof()["failures"][0])

    def test_empty_blank_evidence_fails_everything(self):
        doc = {"client": "x", "expected_paths": ["focused_page"], "paths": [qa.blank_path("focused_page")], "cleanup": {}}
        self.assertEqual(self.run_check(doc), 1)
        self.assertGreater(len(self.proof()["failures"]), 6)

    def test_each_single_missing_piece_fails(self):
        cases = {
            "tags lost": lambda d: d["paths"][0].update(form_url_seen="https://forms.example.com/embed"),
            "no form address": lambda d: d["paths"][0].update(form_url_seen=""),
            "not in crm": lambda d: d["paths"][0]["crm"].update(ref=""),
            "wrong ad name": lambda d: d["paths"][0]["crm"].update(ad="other"),
            "no click id": lambda d: d["paths"][0]["crm"].update(fbclid=""),
            "same thank-you page": lambda d: d["paths"][0]["thank_you"].update(url="https://brightsmile.example.com/whitening"),
            "no thank-you": lambda d: d["paths"][0]["thank_you"].update(url=""),
            "auto redirect": lambda d: d["paths"][0]["thank_you"].update(auto_redirect=True),
            "redirect not recorded": lambda d: d["paths"][0]["thank_you"].update(auto_redirect=None),
            "counted twice": lambda d: d["paths"][0]["events"].append({"name": "Lead", "via": "browser", "event_id": "ev-1"}),
            "ids differ": lambda d: d["paths"][0]["events"][1].update(event_id="ev-2"),
            "no event": lambda d: d["paths"][0].update(events=[]),
            "checker not ok": lambda d: d["paths"][0]["meta_checker"].update(ok=False),
            "checker no evidence": lambda d: d["paths"][0]["meta_checker"].update(evidence=""),
            "nobody named to delete": lambda d: d["cleanup"].update(test_rows_deleted_by=""),
            "test code not removed": lambda d: d["cleanup"].update(test_code_removed=None),
            "planned path not tested": lambda d: d.update(expected_paths=["focused_page", "website_page"]),
            "unknown path": lambda d: d["paths"][0].update(path="carrier_pigeon"),
        }
        for name, edit in cases.items():
            doc = good_doc()
            edit(doc)
            self.assertEqual(self.run_check(doc), 1, name)
            self.assertEqual(self.proof()["result"], "FAIL", name)
            self.assertIn("Ads stay paused", (self.tmp / "tracking" / "proof.md").read_text(), name)

    def test_server_only_event_is_allowed_when_it_has_an_id(self):
        doc = good_doc()
        doc["paths"][0]["events"] = [{"name": "Lead", "via": "server", "event_id": "ev-9"}]
        self.assertEqual(self.run_check(doc), 0)
        doc["paths"][0]["events"] = [{"name": "Lead", "via": "server", "event_id": ""}]
        self.assertEqual(self.run_check(doc), 1)

    def test_instant_form_skips_only_what_meta_records_itself(self):
        doc = good_doc()
        p = good_path("instant_form")
        p["form_url_seen"], p["thank_you"], p["crm"]["fbclid"] = "", {"url": "", "auto_redirect": None}, ""
        doc["expected_paths"], doc["paths"] = ["instant_form"], [p]
        self.assertEqual(self.run_check(doc), 0)
        p["crm"]["ref"] = ""
        self.assertEqual(self.run_check(doc), 1)

    def test_two_paths_one_bad_fails_the_whole_check(self):
        doc = good_doc()
        bad = good_path("website_page")
        bad["crm"]["ad"] = "wrong"
        doc["expected_paths"], doc["paths"] = ["focused_page", "website_page"], [doc["paths"][0], bad]
        self.assertEqual(self.run_check(doc), 1)
        self.assertEqual(self.proof()["paths_tested"], 2)


class TestHelpers(Base):
    def test_init_prefills_from_client_files_and_never_overwrites(self):
        (self.tmp / "tracking").rmdir()
        (self.tmp / "client.json").write_text(json.dumps({"name": "Bright Smile Dental", "website": "https://brightsmile.example.com"}))
        (self.tmp / "launch-sheet.json").write_text(json.dumps([{"utm": {"campaign": "whitening-leads", "term": "broad-us"}}]))
        self.assertEqual(qa.main(["init", "--client", str(self.tmp), "--paths", "focused_page,website_page"]), 0)
        d = json.loads((self.tmp / "tracking" / "evidence.json").read_text())
        self.assertEqual([p["path"] for p in d["paths"]], ["focused_page", "website_page"])
        self.assertEqual(d["paths"][0]["expect"]["campaign"], "whitening-leads")
        self.assertEqual(qa.main(["init", "--client", str(self.tmp)]), 2)
        self.assertEqual(qa.main(["init", "--client", str(self.tmp / "x"), "--paths", "pigeon"]), 2)

    def test_links_carry_the_three_tags_and_a_test_click_id(self):
        (self.tmp / "tracking" / "evidence.json").write_text(json.dumps(good_doc()))
        import io, contextlib
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf):
            qa.main(["links", "--client", str(self.tmp)])
        out = buf.getvalue()
        for needle in ("utm_campaign=whitening-leads", "utm_term=broad-us", "utm_content=QA-TEST", "fbclid=QATESTFOCUSEDPAGE"):
            self.assertIn(needle, out)

    def test_crm_reads_the_test_row_from_a_csv_export(self):
        doc = good_doc()
        doc["paths"][0]["crm"] = {}
        (self.tmp / "tracking" / "evidence.json").write_text(json.dumps(doc))
        csv_path = self.tmp / "export.csv"
        with open(csv_path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["ID", "Name", "UTM_Campaign", "UTM_Term", "UTM_Content", "fbclid"])
            w.writerow(["16", "Real Person", "x", "y", "z", ""])
            w.writerow(["17", "TEST DELETE ME", "whitening-leads", "broad-us", "QA-TEST", "QATESTFOCUSEDPAGE"])
        self.assertEqual(qa.main(["crm", "--client", str(self.tmp), "--path", "focused_page", "--csv", str(csv_path), "--find", "TEST DELETE ME"]), 0)
        saved = json.loads((self.tmp / "tracking" / "evidence.json").read_text())["paths"][0]["crm"]
        self.assertEqual((saved["ref"], saved["ad"], saved["fbclid"]), ("17", "QA-TEST", "QATESTFOCUSEDPAGE"))

    def test_crm_row_not_found_is_a_failure(self):
        (self.tmp / "tracking" / "evidence.json").write_text(json.dumps(good_doc()))
        csv_path = self.tmp / "export.csv"
        csv_path.write_text("ID,Name\n1,Someone\n")
        self.assertEqual(qa.main(["crm", "--client", str(self.tmp), "--path", "focused_page", "--csv", str(csv_path), "--find", "TEST DELETE ME"]), 1)

    def test_crm_accepts_a_pasted_row(self):
        (self.tmp / "tracking" / "evidence.json").write_text(json.dumps(good_doc()))
        row = "ID: 21; Name: TEST DELETE ME; utm_campaign: whitening-leads; utm_term: broad-us; utm_content: QA-TEST; fbclid=QATESTFOCUSEDPAGE"
        self.assertEqual(qa.main(["crm", "--client", str(self.tmp), "--path", "focused_page", "--row", row, "--find", "TEST DELETE ME"]), 0)
        saved = json.loads((self.tmp / "tracking" / "evidence.json").read_text())["paths"][0]["crm"]
        self.assertEqual((saved["ref"], saved["campaign"], saved["fbclid"]), ("21", "whitening-leads", "QATESTFOCUSEDPAGE"))

    def test_missing_evidence_file_exits_nonzero(self):
        with self.assertRaises(SystemExit):
            qa.main(["check", "--client", str(self.tmp)])


if __name__ == "__main__":
    unittest.main()
