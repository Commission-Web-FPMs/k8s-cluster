#!/usr/bin/env python3
"""Verify the public Authentik theme without following redirects or showing signed URLs."""
import argparse
from http.client import HTTPConnection, HTTPException, HTTPSConnection
import json
from pathlib import Path
from urllib.parse import urlsplit


ORIGIN = "auth.fede.fpms.ac.be"
TITLE = "Fédération des étudiants FPMs"


class ThemeMismatch(Exception):
    """Public diagnostic that never includes an upstream URL."""


def fetch(path, *, isolated=False):
    server = (HTTPConnection("authentik-server.authentik.svc.cluster.local", timeout=12)
              if isolated else HTTPSConnection(ORIGIN, timeout=12))
    try:
        server.request("GET", path)
        response = server.getresponse()
        if response.status != 200:
            raise ThemeMismatch(f"HTTP {response.status}")
        data = response.read(1024 * 1024 + 1)
        if len(data) > 1024 * 1024:
            raise ThemeMismatch("Unexpected response size")
        return data
    finally:
        server.close()


def verify(assets, get, *, defaults=False):
    brand = json.loads(get("/api/v3/core/brands/current/"))
    if brand.get("matched_domain") != "authentik-default":
        raise ThemeMismatch("Different brand")
    expected_title = "authentik" if defaults else TITLE
    expected_css = "" if defaults else (assets / "theme.css").read_text()
    if brand.get("branding_title") != expected_title or brand.get("branding_custom_css") != expected_css:
        raise ThemeMismatch("Title or stylesheet mismatch")
    if defaults:
        if (brand.get("branding_logo") != "/static/dist/assets/icons/icon_left_brand.svg"
                or brand.get("branding_favicon") != "/static/dist/assets/icons/icon.png"):
            raise ThemeMismatch("Default icons were not restored")
        return
    logos = brand.get("branding_logo_themed_urls") or {}
    for filename, url in (("logo-light.svg", logos.get("light")),
                          ("logo-dark.svg", logos.get("dark")),
                          ("favicon.svg", brand.get("branding_favicon"))):
        parsed = urlsplit(url or "")
        if (parsed.scheme or parsed.netloc or parsed.fragment or not parsed.query
                or parsed.path != f"/files/media/public/fpms/{filename}"):
            raise ThemeMismatch(f"Unexpected URL for {filename}")
        if get(url) != (assets / filename).read_bytes():
            raise ThemeMismatch(f"Incorrect asset {filename}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--isolated", action="store_true", help="Run inside the disposable Compose network")
    parser.add_argument("--defaults", action="store_true", help="Check initial or restored defaults")
    args = parser.parse_args()
    assets = (Path("/fpms") if args.isolated else
              Path(__file__).resolve().parents[2] / "manifests/authentik/theme/files")
    try:
        verify(assets, lambda path: fetch(path, isolated=args.isolated), defaults=args.defaults)
    except (OSError, HTTPException, ValueError, AttributeError, TypeError):
        raise SystemExit("Unable to read or decode the theme. URLs suppressed.") from None
    except ThemeMismatch as exc:
        raise SystemExit(str(exc)) from None
    print("Default brand verified" if args.defaults else "FPMs title, CSS, two logos and favicon verified")


if __name__ == "__main__":
    main()
