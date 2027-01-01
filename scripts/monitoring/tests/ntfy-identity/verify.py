"""Tester le Job ntfy dans le serveur Compose, après création des groupes Grafana."""

import secrets
from pathlib import Path
from tempfile import TemporaryDirectory

from authentik.core.models import Application, Group, User
from authentik.providers.oauth2.models import OAuth2Provider, ScopeMapping
from django.conf import settings
from django.db import transaction
from guardian.models import RoleModelPermission


def inventory():
    grafana = Application.objects.get(slug="grafana")
    return (
        User.objects.count(), Group.objects.count(), RoleModelPermission.objects.count(),
        grafana.provider_id, set(grafana.bindings.values_list("order", "group_id")),
        set(grafana.provider.property_mappings.values_list("pk", flat=True)),
    )


def verify():
    db = settings.DATABASES["default"]
    if not __debug__ or db["HOST"] != "database" or db["NAME"] != "authentik":
        raise RuntimeError("Projet Compose de test obligatoire")

    with TemporaryDirectory() as folder, transaction.atomic():
        root = Path(folder)
        source = Path("/tests/ntfy")

        def adapt(name):
            return (source / name).read_text().replace("/ntfy-oidc/", folder + "/").replace(
                "/ntfy/client.yaml", str(root / "client.yaml")
            ).replace("https://ntfy.web.magellan.fpms.ac.be", "https://ntfy.test")

        job = compile(adapt("provision.py"), "ntfy/provision.py", "exec")
        blueprint = adapt("client.yaml")
        (root / "client-id").write_text("ntfy")
        (root / "client.yaml").write_text(blueprint)
        (root / "client-secret").write_text(secrets.token_hex(40))

        def apply(failure=None):
            try:
                exec(job, {})
            except SystemExit as exc:
                assert failure and str(exc).endswith(f"({failure})")
            else:
                assert not failure

        print("OIDC · Vérification de la création et de la rotation du client ntfy")
        before = inventory()
        apply()
        first = Application.objects.get(slug="ntfy")
        mappings = set(first.provider.property_mappings.values_list("pk", flat=True))
        rotated = secrets.token_hex(40)
        (root / "client-secret").write_text(rotated)
        apply()
        app = Application.objects.get(slug="ntfy")
        assert (first.pk, first.provider_id) == (app.pk, app.provider_id)
        assert mappings == set(app.provider.property_mappings.values_list("pk", flat=True))
        assert OAuth2Provider.objects.get(pk=app.provider_id).client_secret == rotated

        print("OIDC · Refus de la reprise d'un profil étranger et annulation sur erreur de claims")
        with transaction.atomic():
            ScopeMapping.objects.filter(name="ntfy-profile").update(managed="foreign/profile")
            apply("contrôle du client")
            assert ScopeMapping.objects.filter(name="ntfy-profile", managed="foreign/profile").exists()
            transaction.set_rollback(True)

        (root / "client-secret").write_text(secrets.token_hex(40))
        (root / "client.yaml").write_text(blueprint.replace("@ntfy.invalid", "@unexpected.invalid"))
        apply("contrôle des permissions")
        assert OAuth2Provider.objects.get(pk=app.provider_id).client_secret == rotated
        assert inventory() == before
        transaction.set_rollback(True)
