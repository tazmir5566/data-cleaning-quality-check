"""Branding and sample-output checks: assets exist, are accessible, and the demo image is reproducible from the code."""
import importlib
import re
import unittest
import xml.dom.minidom
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
README = (ROOT / "README.md").read_text(encoding="utf-8")


def svg(name):
    return (ROOT / "docs" / name).read_text(encoding="utf-8")


class Branding(unittest.TestCase):
    def test_cover_is_valid_accessible_and_original(self):
        s = svg("cover.svg")
        xml.dom.minidom.parseString(s)
        self.assertRegex(s, r"<title[^>]*>[^<]{10,}</title>")
        self.assertRegex(s, r"<desc[^>]*>[^<]{20,}</desc>")
        self.assertIn("#0A1728", s)
        self.assertIn("#45D4C3", s)
        self.assertIn("B2B LEAD WARRIORS", s)
        for bad in ("<image", "<script", "href=", "url("):
            self.assertNotIn(bad, s)

    def test_sample_output_is_labelled_demo_and_self_contained(self):
        s = svg("sample-output.svg")
        xml.dom.minidom.parseString(s)
        self.assertIn("DEMO OUTPUT", s)
        self.assertIn("SYNTHETIC", s)
        self.assertIn("Not client results", s)
        for bad in ("<image", "<script", "href="):
            self.assertNotIn(bad, s)

    def test_sample_output_matches_what_the_code_produces_now(self):
        mod = importlib.import_module("tools.make_sample_output")
        self.assertEqual(mod.build(), svg("sample-output.svg"), "run: python -m tools.make_sample_output")

    def test_readme_has_client_sections_and_images_with_alt_text(self):
        for h in ("## Business problem", "## Approach", "## Sample output (demo)", "## Features", "## Test evidence", "## Client benefits", "## Work with me"):
            self.assertIn(h, README)
        for img in ("docs/cover.svg", "docs/sample-output.svg"):
            m = re.search(r"!\[([^\]]{25,})\]\(" + re.escape(img) + r"\)", README)
            self.assertIsNotNone(m, f"{img} needs descriptive alt text in README")

    def test_cta_links_are_the_known_business_links(self):
        for u in ("https://www.b2bleadwarriors.com/", "https://www.b2bleadwarriors.com/contact/",
                  "https://www.upwork.com/freelancers/tazmirleadgenerationdatamining"):
            self.assertIn(u, README)

    def test_no_client_claims_or_guarantees(self):
        low = README.lower()
        for bad in ("we guarantee", "guaranteed", "100% accurate", "deliverability rate", "our clients", "trusted by"):
            self.assertNotIn(bad, low)


if __name__ == "__main__":
    unittest.main()
