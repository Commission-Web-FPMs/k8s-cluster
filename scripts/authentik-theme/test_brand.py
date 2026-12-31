"""Offline behavior checks for the presentation-only Authentik reconciliation."""

from contextlib import nullcontext
from copy import deepcopy
from io import BytesIO
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch


THEME = Path(__file__).resolve().parents[2] / "manifests/authentik/theme"
ASSETS = THEME / "files"


def fake_model():
    get = Mock()
    return SimpleNamespace(objects=SimpleNamespace(select_for_update=lambda: SimpleNamespace(get=get))), get


def template(path):
    body = (ASSETS / "email" / Path(path).name).read_text()
    return SimpleNamespace(render=lambda data: body.replace("{{ url }}", data["url"]))


class BrandTests(unittest.TestCase):
    def setUp(self):
        brand, self.get_brand = fake_model()
        flow, self.get_flow = fake_model()
        manager = Mock()
        manager.file_url = lambda name, use_cache: "/files/media/public/" + name + "?fixture"
        source = (THEME / "brand.py").read_text().split("reconcile(restore=RESTORE_DEFAULTS)")[0]
        self.module = {}
        with patch.dict(sys.modules, {
            "authentik.brands.models": SimpleNamespace(Brand=brand),
            "authentik.flows.models": SimpleNamespace(Flow=flow),
            "authentik.admin.files.manager": SimpleNamespace(get_file_manager=lambda usage: manager),
            "authentik.admin.files.usage": SimpleNamespace(FileUsage=SimpleNamespace(MEDIA="media")),
            "django.db": SimpleNamespace(transaction=SimpleNamespace(atomic=nullcontext)),
            "django.template.loader": SimpleNamespace(get_template=template),
        }):
            exec(source.replace('Path("/fpms")', f"Path({str(ASSETS)!r})"), self.module)
        self.server = Mock()
        self.module["HTTPConnection"] = self.server
        connection = self.server.return_value

        def serve():
            method, url = connection.request.call_args.args
            self.assertEqual(method, "GET")
            name = Path(url.split("?")[0]).name
            return SimpleNamespace(status=200, read=BytesIO((ASSETS / name).read_bytes()).read)

        connection.getresponse.side_effect = serve
        self.reconcile = self.module["reconcile"]
        self.initial = {"other": 1, "settings": {"theme": "automatic"}}
        self.brand = SimpleNamespace(**self.module["DEFAULT"], attributes=deepcopy(self.initial), save=Mock())
        self.flow = SimpleNamespace(title=self.module["ORIGINAL_TITLE"], save=Mock())
        self.get_brand.return_value = self.brand
        self.get_flow.return_value = self.flow

    def test_apply_and_rollback_are_idempotent(self):
        for _ in range(2):
            self.reconcile()
        self.get_brand.assert_called_with(default=True, domain="authentik-default")
        self.get_flow.assert_called_with(slug="default-authentication-flow")
        self.assertEqual(self.brand.attributes["settings"]["locale"], "fr")
        self.assertEqual(self.flow.title, "Se connecter")
        self.flow.save.assert_called_once_with(update_fields=["title"])
        self.assertEqual(self.brand.save.call_count, 1)
        self.assertEqual(self.brand.branding_custom_css, (ASSETS / "theme.css").read_text())
        self.server.side_effect = AssertionError("Rollback must work even when assets cannot be read")
        for _ in range(2):
            self.reconcile(restore=True)
        self.assertEqual(self.brand.save.call_count, 2)
        self.assertEqual(self.flow.save.call_count, 2)
        self.assertEqual(self.brand.attributes, self.initial)
        self.assertEqual(self.flow.title, self.module["ORIGINAL_TITLE"])
        for name, value in self.module["DEFAULT"].items():
            self.assertEqual(getattr(self.brand, name), value)

    def test_unknown_appearance_and_locale_are_preserved(self):
        self.brand.branding_title = "Separately managed"
        with self.assertRaises(RuntimeError):
            self.reconcile()
        self.brand.branding_title = "authentik"
        self.brand.attributes["settings"]["locale"] = "nl"
        with self.assertRaises(RuntimeError):
            self.reconcile()
        self.brand.save.assert_not_called()
        self.flow.save.assert_not_called()

    def test_unknown_title_is_preserved(self):
        self.flow.title = "Separately managed"
        with self.assertRaises(RuntimeError):
            self.reconcile()
        self.brand.save.assert_not_called()
        self.flow.save.assert_not_called()

    def test_invalid_images_stop_before_database_access(self):
        for status in (200, 302, 404):
            with self.subTest(status=status):
                self.server.return_value.getresponse.side_effect = lambda: SimpleNamespace(
                    status=status, read=BytesIO(b"corrupted").read)
                with self.assertRaises(RuntimeError):
                    self.reconcile()
                self.get_brand.assert_not_called()
        self.assertEqual(self.server.return_value.close.call_count, 3)


if __name__ == "__main__":
    unittest.main()
