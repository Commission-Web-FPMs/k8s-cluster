"""Reconcile only presentation fields of the installation's existing default brand."""
from hashlib import sha256
from http.client import HTTPConnection, HTTPException
from pathlib import Path

from authentik.admin.files.manager import get_file_manager
from authentik.admin.files.usage import FileUsage
from authentik.brands.models import Brand
from authentik.flows.models import Flow
from django.db import transaction
from django.template.loader import get_template

BASE = Path("/fpms")
RESTORE_DEFAULTS = False
ORIGINAL_TITLE = "Welcome to authentik!"
LOGIN_TITLE = "Se connecter"
CSS_SHA256 = "635de7be30e6094f09f7d43d0dccbe21e6acd341fbbd43439cfb828e32150fd9"
DEFAULT = {
    "branding_title": "authentik",
    "branding_logo": "/static/dist/assets/icons/icon_left_brand.svg",
    "branding_favicon": "/static/dist/assets/icons/icon.png",
    "branding_custom_css": "",
}
FPM = {
    "branding_title": "Fédération des étudiants FPMs",
    "branding_logo": "fpms/logo-%(theme)s.svg",
    "branding_favicon": "fpms/favicon.svg",
    "branding_custom_css": (BASE / "theme.css").read_text(),
}


def check_resources():
    for message in ("account_confirmation", "password_reset"):
        template = get_template(f"email/fpms/fpms_{message}.html")
        html = template.render({"url": "https://example.invalid/check"})
        if 'href="https://example.invalid/check"' not in html:
            raise RuntimeError("Unexpected email link")
    css = FPM["branding_custom_css"]
    if sha256(css.encode()).hexdigest() != CSS_SHA256:
        raise RuntimeError("FPMs theme is incomplete")
    manager = get_file_manager(FileUsage.MEDIA)
    for filename in ("logo-light.svg", "logo-dark.svg", "favicon.svg"):
        expected = (BASE / filename).read_bytes()
        # Use the same signed file URLs as the login form. Never log the query
        # or follow redirects. Do all network I/O before taking database locks.
        path = manager.file_url("fpms/" + filename, use_cache=False)
        if not path.startswith("/files/media/public/fpms/" + filename + "?"):
            raise RuntimeError("Unexpected brand asset path")
        connection = HTTPConnection("authentik-server.authentik.svc.cluster.local", timeout=10)
        try:
            connection.request("GET", path)
            response = connection.getresponse()
            if response.status != 200 or response.read(len(expected) + 1) != expected:
                raise RuntimeError(f"Incorrect or missing graphic: {filename}")
        except (OSError, HTTPException):
            raise RuntimeError("Unable to verify brand files") from None
        finally:
            connection.close()


def reconcile(*, restore=False):
    if not restore:
        check_resources()

    with transaction.atomic():
        brand = Brand.objects.select_for_update().get(default=True, domain="authentik-default")
        # A separately managed brand must never be replaced implicitly.
        current = {key: getattr(brand, key) or "" for key in DEFAULT}
        if current not in (DEFAULT, FPM):
            raise RuntimeError("Unknown brand settings. Review ownership before applying.")
        attrs = dict(brand.attributes or {})
        settings = dict(attrs.get("settings", {}))
        if current == DEFAULT and "locale" in settings:
            raise RuntimeError("Review the existing brand language before applying.")
        if current == FPM and settings.get("locale") != "fr":
            raise RuntimeError("The managed brand language was modified.")
        flow = Flow.objects.select_for_update().get(slug="default-authentication-flow")
        if flow.title not in (ORIGINAL_TITLE, LOGIN_TITLE):
            raise RuntimeError("Unexpected login title, review before applying.")
        title = ORIGINAL_TITLE if restore else LOGIN_TITLE
        fields = DEFAULT if restore else FPM
        changed = []
        for field, value in fields.items():
            if current[field] != value:
                setattr(brand, field, value)
                changed.append(field)
        if not restore and current == DEFAULT:
            settings["locale"] = "fr"
            attrs["settings"] = settings
        if restore and current == FPM:
            settings.pop("locale")
            if settings:
                attrs["settings"] = settings
            else:
                attrs.pop("settings", None)
        if attrs != (brand.attributes or {}):
            brand.attributes = attrs
            changed.append("attributes")
        if changed:
            brand.save(update_fields=changed)
        if flow.title != title:
            flow.title = title
            flow.save(update_fields=["title"])
            changed.append("title")
        print("FPMs presentation verified, fields updated:", len(changed))


reconcile(restore=RESTORE_DEFAULTS)
