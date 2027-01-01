"""Use local fixtures only. Do not fetch any live brand or sign any URL."""
import json
from pathlib import Path
import unittest

from verify import ThemeMismatch, TITLE, verify


FILES = Path(__file__).resolve().parents[2] / "manifests/authentik/theme/files"


class PublicThemeTests(unittest.TestCase):
    def setUp(self):
        self.urls = {
            key: f"/files/media/public/fpms/logo-{key}.svg?fixture" for key in ("light", "dark")
        }
        self.brand = {
            "matched_domain": "authentik-default",
            "branding_title": TITLE,
            "branding_custom_css": (FILES / "theme.css").read_text(),
            "branding_logo_themed_urls": self.urls,
            "branding_favicon": "/files/media/public/fpms/favicon.svg?fixture",
        }
        self.requested = []

    def get(self, url):
        self.requested.append(url)
        if url == "/api/v3/core/brands/current/":
            return json.dumps(self.brand).encode()
        return (FILES / Path(url.split("?")[0]).name).read_bytes()

    def test_brand(self):
        verify(FILES, self.get)
        self.assertEqual(len(self.requested), 4)

    def test_unknown_url_is_not_requested_or_printed(self):
        for value in ("https://example.invalid/?fixture", "//unknown/path?fixture", "/wrong?fixture",
                      "/files/media/public/fpms/logo-light.svg", "/other.svg#fixture"):
            self.requested.clear()
            self.urls["light"] = value
            with self.assertRaises(ThemeMismatch) as exc:
                verify(FILES, self.get)
            self.assertNotIn("fixture", str(exc.exception))
            self.assertEqual(self.requested, ["/api/v3/core/brands/current/"])

    def test_wrong_css_or_graphic(self):
        with self.assertRaises(ThemeMismatch):
            verify(FILES, lambda url: b"bad" if url.endswith("?fixture") else self.get(url))
        self.brand["branding_custom_css"] = ""
        with self.assertRaises(ThemeMismatch):
            verify(FILES, self.get)
