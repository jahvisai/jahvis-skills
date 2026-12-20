"""Every CSS variable a sample page uses must be defined on that page.

A misspelled name makes text fall back to the wrong color, so it can vanish.
"""
import re
import unittest
from pathlib import Path

SAMPLES = Path(__file__).resolve().parents[1] / "library" / "samples"


class CssColors(unittest.TestCase):
    def test_no_undefined_variables(self):
        pages = sorted(SAMPLES.glob("*/*.html"))
        self.assertTrue(pages, "no sample pages found")
        for page in pages:
            text = page.read_text(encoding="utf-8")
            defined = set(re.findall(r"(--[\w-]+)\s*:", text))
            used = set(re.findall(r"var\(\s*(--[\w-]+)\s*\)", text))
            self.assertEqual(sorted(used - defined), [], page.parent.name)


if __name__ == "__main__":
    unittest.main()
