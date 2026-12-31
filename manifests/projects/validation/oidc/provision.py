"""Apply only the four preview clients. Human identities are never imported here."""
from pathlib import Path

from authentik.blueprints.v1.importer import Importer
from authentik.core.models import Application, Group
from authentik.providers.oauth2.models import OAuth2Provider
from django.db import transaction


template = Path("/preview/client.yaml").read_text()
with transaction.atomic():
    fixtures = Group.objects.get(name="carte-fede-dev-testers")
    if fixtures.is_superuser or fixtures.roles.exists() or fixtures.parents.exists():
        raise RuntimeError("Unexpected permissions on test group")

    for site, label in (("cap", "CAP"), ("actif", "Actif")):
        for environment in ("dev", "main"):
            client = f"site-{site}-{environment}"
            host = f"{site}-{environment}.web.magellan.fpms.ac.be"
            title = f"{label} {environment.upper()} (recette)"
            if OAuth2Provider.objects.filter(client_id=client).exclude(name=client + "-oidc").exists():
                raise RuntimeError(f"Client ID collision for {client}")
            if Application.objects.filter(slug=client).exclude(provider__name=client + "-oidc").exists():
                raise RuntimeError(f"Application collision for {client}")
            blueprint = template.replace("__CLIENT__", client).replace("__HOST__", host).replace("__TITLE__", title)
            importer = Importer.from_string(blueprint)
            valid, _ = importer.validate()
            if not valid or not importer.apply():
                raise RuntimeError(f"Failed to apply {client} without modifying existing identities")
            app = Application.objects.get(slug=client)
            provider = OAuth2Provider.objects.get(client_id=client)
            if app.provider_id != provider.pk or set(provider.grant_types) != {"authorization_code"}:
                raise RuntimeError(f"Unexpected provider for {client}")
            print(f"{client} validated")
