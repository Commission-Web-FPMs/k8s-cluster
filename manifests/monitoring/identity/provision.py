"""Provisionner uniquement Grafana. Toute erreur annule la transaction."""
from pathlib import Path
from secrets import compare_digest

from authentik.blueprints.v1.importer import Importer
from authentik.core.models import Application, Group, PropertyMapping, Provider, User
from authentik.policies.engine import PolicyEngine
from authentik.providers.oauth2.models import OAuth2Provider, ScopeMapping
from django.db import transaction
from structlog.testing import capture_logs


VIEWERS = "grafana-viewers"
EDITORS = "grafana-editors"
ADMINS = "authentik Admins"
CALLBACK = "https://grafana.web.magellan.fpms.ac.be/login/generic_oauth"


def check_ownership():
    app = Application.objects.filter(slug="grafana").first()
    if app is None:
        if (
            Provider.objects.filter(name="grafana-oidc").exists()
            or OAuth2Provider.objects.filter(client_id="grafana").exists()
            or PropertyMapping.objects.filter(name="grafana-profile").exists()
            or Group.objects.filter(name__in=[VIEWERS, EDITORS]).exists()
        ):
            raise RuntimeError("Collision avec des objets Authentik existants")
    elif not OAuth2Provider.objects.filter(
        pk=app.provider_id, client_id="grafana", name="grafana-oidc",
        property_mappings__name="grafana-profile",
    ).exists():
        raise RuntimeError("Application Grafana non gérée par ce blueprint")
    if Provider.objects.filter(property_mappings__name="grafana-profile").exclude(
        name="grafana-oidc"
    ).exists():
        raise RuntimeError("Profil Grafana partagé avec un autre fournisseur")


def check_access(app, profile):
    bindings = list(app.bindings.select_related("group").order_by("order"))
    if (
        app.policy_engine_mode != "any"
        or [b.group.name if b.group else None for b in bindings] != [VIEWERS, EDITORS, ADMINS]
        or any(
            not b.enabled or b.negate or b.expiring or b.failure_result or b.user_id or b.policy_id
            for b in bindings
        )
    ):
        raise RuntimeError("Liaisons de groupes Grafana non conformes")
    for binding in bindings:
        group = binding.group
        if group.name == ADMINS:
            if not group.is_superuser:
                raise RuntimeError("Le groupe technique Authentik a changé")
        elif group.is_superuser or group.roles.exists() or group.parents.exists() or group.children.exists():
            raise RuntimeError("Droits ou hiérarchie inattendus sur un groupe Grafana")

    # Objets Django en mémoire, sans sauvegarde, session, mot de passe ni jeton.
    # Le moteur Authentik et le mapping évaluent les groupes réellement liés.
    for names, expected in (
        ([], []),
        (["admin", "comite", "membres", "default", "carte-fede-dev-testers"], []),
        ([VIEWERS, "admin"], [VIEWERS]),
        ([EDITORS], [EDITORS]),
        ([ADMINS], [EDITORS]),
        ([VIEWERS, EDITORS, ADMINS], [EDITORS, VIEWERS]),
    ):
        user = User(pk=-1, username="grafana-policy-probe")
        user._prefetched_objects_cache = {"groups": Group.objects.filter(name__in=names)}
        allowed = PolicyEngine(app, user).build().passing
        claims = profile.evaluate(user=user, request=None, dry_run=True)
        if allowed != bool(expected) or claims["groups"] != expected:
            raise RuntimeError("Test des permissions Grafana en échec")


# Un rendu de balise !File peut résoudre le secret. Intercepter les événements
# avant leur formatage dans le seul processus du Job et ne restituer que
# l’étape en cas d’erreur. La transaction doit sortir en échec avant le Job.
stage = "contrôle du client"
try:
    with capture_logs(), transaction.atomic():
        if Path("/oidc/client-id").read_text() != "grafana":
            raise RuntimeError("Identifiant de client OIDC incorrect")
        check_ownership()
        stage = "validation du blueprint"
        blueprint = Importer.from_string(Path("/grafana/client.yaml").read_text())
        valid, _ = blueprint.validate()
        if not valid:
            raise RuntimeError("Blueprint invalide")
        stage = "application du blueprint"
        if not blueprint.apply():
            raise RuntimeError("Échec du blueprint Grafana")

        stage = "contrôle du fournisseur"
        app = Application.objects.get(slug="grafana")
        provider = OAuth2Provider.objects.get(pk=app.provider_id, client_id="grafana")
        if (
            provider.client_type != "confidential"
            or provider.grant_types != ["authorization_code"]
            or provider.issuer_mode != "per_provider"
            or not provider.include_claims_in_id_token
            or not provider.signing_key_id
            or not compare_digest(provider.client_secret, Path("/oidc/client-secret").read_text())
            or [(uri.matching_mode, uri.url) for uri in provider.redirect_uris] != [("strict", CALLBACK)]
        ):
            raise RuntimeError("Configuration OIDC Grafana non conforme")
        scopes = ScopeMapping.objects.filter(provider=provider)
        if sorted(scopes.values_list("scope_name", flat=True)) != ["email", "openid", "profile"]:
            raise RuntimeError("Scopes Grafana non conformes")
        stage = "contrôle des permissions"
        check_access(app, scopes.get(name="grafana-profile", scope_name="profile"))
except Exception:
    raise SystemExit(f"Échec du provisionnement OIDC Grafana ({stage})") from None

print("Grafana OIDC validé, six profils synthétiques contrôlés")
