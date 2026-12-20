"""Starts the check from a client.json the intake skill really wrote (copied into tests/fixtures)."""
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "scripts"))
import qa  # noqa: E402


class RealFiles(unittest.TestCase):
    def setUp(self):
        self.tmp = Path(tempfile.mkdtemp())
        shutil.copy(HERE / "fixtures" / "client.json", self.tmp / "client.json")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_init_reads_name_and_website_from_the_real_client_file(self):
        self.assertEqual(qa.main(["init", "--client", str(self.tmp), "--paths", "focused_page,instant_form"]), 0)
        d = json.loads((self.tmp / "tracking" / "evidence.json").read_text())
        real = json.loads((self.tmp / "client.json").read_text())
        self.assertEqual(d["client"], real["name"])
        self.assertEqual(d["paths"][0]["landing_url"], real["website"])

    def test_a_fresh_init_fails_the_check_until_evidence_is_filled(self):
        qa.main(["init", "--client", str(self.tmp)])
        self.assertEqual(qa.main(["check", "--client", str(self.tmp)]), 1)
        self.assertEqual(json.loads((self.tmp / "tracking" / "proof.json").read_text())["result"], "FAIL")


if __name__ == "__main__":
    unittest.main()
