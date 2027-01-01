"""Appliquer le client ntfy sans modifier les groupes, les utilisateurs ni Grafana."""

from pathlib import Path
from secrets import compare_digest

from authentik.blueprints.v1.importer import Importer
from authentik.core.models import Application, Group, PropertyMapping, Provider, User
from authentik.policies.engine import PolicyEngine
from authentik.providers.oauth2.models import OAuth2Provider, ScopeMapping
from django.db import transaction
from django.db.models import Q
from structlog.testing import capture_logs


ORIGIN = "https://ntfy.web.magellan.fpms.ac.be"
VIEWERS, EDITORS, ADMINS = GROUPS = ("grafana-viewers", "grafana-editors", "authentik Admins")
MAPPINGS = {f"ntfy-{scope}": f"web.magellan.fpms.ac.be/ntfy/{scope}" for scope in ("profile", "email")}


def check_bindings(app):
    bindings = list(app.bindings.select_related("group").order_by("order"))
    if (
        app.policy_engine_mode != "any"
        or [(b.order, b.group.name if b.group else None) for b in bindings] != list(enumerate(GROUPS))
        or any(
            not b.enabled or b.negate or b.expiring or b.failure_result or b.user_id or b.policy_id
            for b in bindings
        )
    ):
        raise RuntimeError("Liaisons ntfy inattendues")


def check_ownership():
    # Les deux identifiants managed sont propres à ce client. Un ensemble
    # partiel ou partagé ne doit jamais être repris automatiquement.
    app = Application.objects.select_for_update().filter(slug="ntfy").first()
    providers = Provider.objects.filter(name="ntfy-oidc")
    clients = OAuth2Provider.objects.filter(client_id="ntfy")
    mappings = PropertyMapping.objects.filter(Q(name__in=MAPPINGS) | Q(managed__in=MAPPINGS.values()))
    if app is None:
        if providers.exists() or clients.exists() or mappings.exists():
            raise RuntimeError("Collision avec un objet Authentik existant")
        return
    if (
        not providers.filter(pk=app.provider_id).exists()
        or list(clients.values_list("pk", flat=True)) != [app.provider_id]
        or dict(mappings.values_list("name", "managed")) != MAPPINGS
        or ScopeMapping.objects.filter(provider=app.provider_id, managed__in=MAPPINGS.values()).count() != 2
        or Provider.objects.filter(property_mappings__in=mappings).exclude(pk=app.provider_id).exists()
    ):
        raise RuntimeError("Propriétaire ntfy inconnu")
    check_bindings(app)


def check_profiles(app, scopes):
    # Les objets de test restent en mémoire, sans session, enregistrement ni émission de jeton.
    for memberships, expected in (
        ([], False),
        (["admin", "comite", "membres", "default", "ntfy-readers"], False),
        ([VIEWERS], True),
        ([EDITORS], True),
        ([ADMINS], True),
        (GROUPS, True),
    ):
        user = User(pk=-1, username="ntfy-policy-probe")
        user._prefetched_objects_cache = {"groups": Group.objects.filter(name__in=memberships)}
        if PolicyEngine(app, user).build().passing != expected:
            raise RuntimeError("Décision de politique ntfy incorrecte")
        for address in ("", "probe@example.invalid"):
            user.email = address
            claims = {key: scope.evaluate(user=user, request=None, dry_run=True) for key, scope in scopes.items()}
            if claims != {
                "openid": {},
                "profile": {"groups": ["ntfy-readers"] if expected else []},
                "email": {"email": f"{user.uuid}@ntfy.invalid"},
            }:
                raise RuntimeError("Attributs ntfy inattendus")


# L'importeur peut inclure une valeur !File dans ses diagnostics. Ne laisser
# sortir que le nom de l'étape, après annulation complète de la transaction.
stage = "contrôle du client"
try:
    with capture_logs(), transaction.atomic():
        secret = Path("/ntfy-oidc/client-secret").read_text()
        if Path("/ntfy-oidc/client-id").read_text() != "ntfy" or not secret.strip():
            raise RuntimeError("Identifiants ntfy invalides")
        check_ownership()
        stage = "contrôle des groupes existants"
        for name in GROUPS:
            group = Group.objects.get(name=name)
            if group.is_superuser != (name == ADMINS) or (
                name != ADMINS and (group.roles.exists() or group.parents.exists() or group.children.exists())
            ):
                raise RuntimeError("Droits de groupe inattendus")

        stage = "validation du blueprint"
        blueprint = Importer.from_string(Path("/ntfy/client.yaml").read_text())
        valid, _ = blueprint.validate()
        if not valid:
            raise RuntimeError("Blueprint invalide")
        stage = "application du blueprint"
        if not blueprint.apply():
            raise RuntimeError("Échec du blueprint")

        stage = "contrôle du fournisseur"
        check_ownership()
        app = Application.objects.get(slug="ntfy")
        provider = OAuth2Provider.objects.get(pk=app.provider_id, client_id="ntfy")
        scopes = {scope.scope_name: scope for scope in ScopeMapping.objects.filter(provider=provider)}
        if (
            app.meta_launch_url != ORIGIN + "/comweb-alertes"
            or provider.client_type != "confidential"
            or provider.grant_types != ["authorization_code"]
            or provider.issuer_mode != "per_provider"
            or provider.sub_mode != "user_uuid"
            or not provider.include_claims_in_id_token
            or not provider.signing_key_id
            or not compare_digest(provider.client_secret, secret)
            or [(uri.matching_mode, uri.url) for uri in provider.redirect_uris] != [("strict", ORIGIN + "/oauth2/callback")]
            or provider.property_mappings.count() != 3
            or set(scopes) != {"openid", "profile", "email"}
            or scopes["openid"].managed != "goauthentik.io/providers/oauth2/scope-openid"
        ):
            raise RuntimeError("Configuration OIDC ntfy non conforme")
        stage = "contrôle des permissions"
        check_profiles(app, scopes)
except Exception:
    raise SystemExit(f"Échec du provisionnement OIDC ntfy ({stage})") from None

print("ntfy OIDC validé, six profils synthétiques contrôlés avec et sans courriel")
