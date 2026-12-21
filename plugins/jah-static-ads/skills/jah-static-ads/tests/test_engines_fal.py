"""fal.ai price and payload: the price shown follows the resolution actually asked for. No network, no key, no paid call."""
import json
import sys
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE / "scripts"))
import engines  # noqa: E402

CFG = engines.DEFAULT_CFG
REAL_JPG = (HERE / "example" / "bright-smile" / "brand" / "photos" / "front-desk.jpg").read_bytes()
JOB = {"prompt": "a bottle", "aspect": "4:5", "refs": ["x"]}


class FakeIO:
    def __init__(self):
        self.posts = []

    def post(self, url, headers, body, timeout=180):
        self.posts.append((url, body))
        return {"status_url": "https://q/s", "response_url": "https://q/r"}

    def get(self, url, headers=None, timeout=180):
        if url.endswith("/s"):
            return json.dumps({"status": "COMPLETED"}).encode()
        if url.endswith("/r"):
            return json.dumps({"images": [{"url": "https://cdn/1.png"}]}).encode()
        return REAL_JPG

    def sleep(self, s):
        pass


class TestFalPrice(unittest.TestCase):
    def test_default_is_nano_banana_2_at_eight_cents_for_1k(self):
        q = engines.quote("fal", CFG, JOB, None)
        self.assertEqual(q["usd"], 0.08)
        self.assertIn("nano-banana-2/edit at 1K", q["text"])

    def test_price_follows_the_resolution_asked_for(self):
        for res, usd in (("0.5K", 0.06), ("1K", 0.08), ("2K", 0.12), ("4K", 0.16)):
            cfg = {**CFG, "fal_resolution": res}
            self.assertEqual(engines.quote("fal", cfg, JOB, None)["usd"], usd, res)
            io = FakeIO()
            import tempfile
            with tempfile.TemporaryDirectory() as d:
                ref = Path(d) / "r.jpg"
                ref.write_bytes(REAL_JPG)
                engines.run_fal({"FAL_KEY": "k"}, cfg, {**JOB, "refs": [ref]}, Path(d) / "o.png", io)
            self.assertEqual(io.posts[0][1]["resolution"], res)   # the request and the price use the same value

    def test_multipliers_match_fal_page(self):
        t = engines.SETTINGS["fal"]["usd_per_image"]["fal-ai/nano-banana-2/edit"]
        self.assertAlmostEqual(t["2K"], t["1K"] * 1.5)
        self.assertAlmostEqual(t["4K"], t["1K"] * 2)
        self.assertAlmostEqual(t["0.5K"], t["1K"] * 0.75)

    def test_bad_resolution_is_refused_in_plain_words(self):
        with self.assertRaises(ValueError):
            engines.quote("fal", {**CFG, "fal_resolution": "8K"}, JOB, None)

    def test_pro_backup_keeps_its_old_price_and_text_model(self):
        cfg = {**CFG, "fal_model": "fal-ai/nano-banana-pro/edit"}
        self.assertEqual(engines.quote("fal", cfg, JOB, None)["usd"], 0.15)
        self.assertEqual(engines.quote("fal", cfg, {**JOB, "refs": []}, None)["text"].split()[1], "fal-ai/nano-banana-pro")

    def test_payload_fields_are_the_ones_on_the_model_page(self):
        io = FakeIO()
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            ref = Path(d) / "r.jpg"
            ref.write_bytes(REAL_JPG)
            engines.run_fal({"FAL_KEY": "k"}, CFG, {**JOB, "refs": [ref]}, Path(d) / "o.png", io)
        url, body = io.posts[0]
        self.assertEqual(url, "https://queue.fal.run/fal-ai/nano-banana-2/edit")
        allowed = {"prompt", "image_urls", "num_images", "aspect_ratio", "output_format", "resolution", "safety_tolerance"}
        self.assertTrue(set(body) <= allowed, set(body) - allowed)
        self.assertEqual((body["num_images"], body["aspect_ratio"], body["output_format"]), (1, "4:5", "png"))


if __name__ == "__main__":
    unittest.main()
