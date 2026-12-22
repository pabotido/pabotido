"""Offline regression tests for the SVG profile validator."""

import tempfile
import unittest
from pathlib import Path

from check_profile import validate

BANNER = """<picture>
  <source media="(prefers-color-scheme: dark)" srcset="./dark.svg?v=2">
  <source media="(prefers-color-scheme: light)" srcset="./light.svg?v=2">
  <img src="./dark.svg?v=2" alt="Profile banner">
</picture>
"""
SVG = """<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 960 907" aria-labelledby="title">
  <title id="title">Profile</title>
  <rect id="led" width="10" height="10">
    <animate attributeName="opacity" values="1;0.5;1" dur="2s"/>
  </rect>
  <use href="#led"/>
</svg>
"""


class ProfileValidatorTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.write("README.md", BANNER)
        self.write("dark.svg", SVG)
        self.write("light.svg", SVG)

    def write(self, path, content):
        (self.root / path).write_text(content, encoding="utf-8")

    def assert_error(self, substring):
        errors = validate(self.root)
        self.assertTrue(any(substring in err for err in errors), errors)

    def test_valid_banner(self):
        self.assertEqual(validate(self.root), [])

    def test_missing_asset(self):
        (self.root / "dark.svg").unlink()
        self.assert_error("missing local asset")

    def test_malformed_svg(self):
        self.write("light.svg", "<svg>")
        self.assert_error("invalid or missing XML")

    def test_inconsistent_viewbox(self):
        self.write("light.svg", SVG.replace("960 907", "960 900"))
        self.assert_error("same viewBox")

    def test_missing_theme(self):
        self.write("README.md", BANNER.replace("color-scheme: light", "color-scheme: print"))
        self.assert_error("both light and dark")

    def test_missing_animation(self):
        self.write("light.svg", SVG.replace('<animate attributeName="opacity" values="1;0.5;1" dur="2s"/>', ""))
        self.assert_error("no SVG animation")

    def test_missing_reference(self):
        self.write("dark.svg", SVG.replace('href="#led"', 'href="#missing"'))
        self.assert_error("missing referenced element #missing")

    def test_missing_fallback(self):
        self.write("README.md", BANNER.replace('<img src="./dark.svg?v=2" alt="Profile banner">', ""))
        self.assert_error("exactly one fallback")

    def test_unrelated_fallback(self):
        self.write("other.svg", "not valid SVG")
        self.write("README.md", BANNER.replace('src="./dark.svg?v=2"', 'src="./other.svg"'))
        self.assert_error("fallback image must match")

    def test_duplicate_theme_source(self):
        self.write("README.md", BANNER.replace('<img src=', '<source media="(prefers-color-scheme: dark)" srcset="./dark.svg">\n  <img src='))
        self.assert_error("duplicate dark theme")

    def test_duplicate_fallback(self):
        self.write("README.md", BANNER.replace("</picture>", '<img src="./light.svg" alt="Duplicate">\n</picture>'))
        self.assert_error("exactly one fallback")

    def test_valueless_alt(self):
        self.write("README.md", BANNER.replace('alt="Profile banner"', "alt"))
        self.assert_error("missing alternative text")

    def test_absolute_url(self):
        self.write("README.md", BANNER.replace('src="./dark.svg?v=2"', 'src="/dark.svg"'))
        self.assert_error("repository-relative")


if __name__ == "__main__":
    unittest.main()
