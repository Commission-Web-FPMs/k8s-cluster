"""Exécuté par ak shell dans le projet Compose éphémère, sans jeton d’administration."""

import json
import secrets
import time
from pathlib import Path
from runpy import run_path
from urllib.parse import parse_qs, urlencode, urljoin, urlsplit

import requests
from authentik.brands.models import Brand
from authentik.core.models import Group, User
from authentik.crypto.models import CertificateKeyPair
from authentik.flows.models import Flow, FlowStageBinding
from authentik.providers.oauth2.models import ScopeMapping
from authentik.tenants.models import Tenant
from django.conf import settings

AUTH = "https://auth.test:9443"
GRAFANA = "https://grafana.test:3000"
CALLBACK = GRAFANA + "/login/generic_oauth"
DATABASE = settings.DATABASES["default"]
if not __debug__ or DATABASE["HOST"] != "database" or DATABASE["NAME"] != "authentik":
    raise RuntimeError("Projet Compose de test obligatoire")


def prepare():
    print("OIDC · Initialisation des modèles et des flux Authentik")
    flows = ["default-provider-authorization-implicit-consent", "default-provider-invalidation-flow"]
    scopes = ["goauthentik.io/providers/oauth2/scope-" + key for key in ("openid", "email")]
    for _ in range(60):
        if (
            Brand.objects.filter(default=True, flow_authentication__slug="default-authentication-flow").exists()
            and FlowStageBinding.objects.filter(target__slug="default-authentication-flow").count() == 4
            and Flow.objects.filter(slug__in=flows).count() == 2
            and ScopeMapping.objects.filter(managed__in=scopes).count() == 2
            and CertificateKeyPair.objects.filter(name="authentik Self-signed Certificate").exists()
            and Group.objects.filter(name="authentik Admins", is_superuser=True).exists()
        ):
            break
        time.sleep(3)
    else:
        raise RuntimeError("Initialisation incomplète")

    # Aucun appel à Gravatar. L'autorité de test reste sur le runner.
    Tenant.objects.filter(schema_name="public").update(avatars="initials", base_url=AUTH)
    brand = Brand.objects.get(default=True)
    brand.web_certificate = CertificateKeyPair.objects.create(
        name="TLS Compose",
        certificate_data=Path("/tls/server.crt").read_text(),
        key_data=Path("/tls/server.key").read_text(),
    )
    brand.save(update_fields=["web_certificate"])
    run_path("/grafana/provision.py")
    print("OIDC · Client et permissions provisionnés")


def request(session, url, body=None):
    target = urlsplit(url)
    assert f"{target.scheme}://{target.netloc}" in (AUTH, GRAFANA)
    options = dict(allow_redirects=False, timeout=12)
    if body is None:
        return session.get(url, **options)
    assert url.startswith(AUTH + "/api/v3/flows/executor/")
    headers = {"Origin": AUTH, "Referer": AUTH + "/"}
    if csrf := session.cookies.get("authentik_csrf"):
        headers["X-authentik-CSRF"] = csrf
    return session.post(url, json=body, headers=headers, **options)


def login(user, password, role):
    """Suivre le vrai parcours PKCE avec l'API native des étapes Authentik."""
    session = requests.Session()
    session.trust_env = False
    session.verify = "/tls/ca.crt"
    session.headers["Accept-Language"] = "en"
    url, body, state = CALLBACK, None, None
    stages = []
    for _ in range(20):
        parsed = urlsplit(url)
        params = parse_qs(parsed.query)
        if url.startswith(AUTH + "/application/o/authorize/"):
            assert params["client_id"] == ["grafana"] and params["redirect_uri"] == [CALLBACK]
            assert params["response_type"] == ["code"] and params["code_challenge_method"] == ["S256"]
            assert len(params["code_challenge"][0]) == 43
            state = params["state"]
        if url.startswith(AUTH + "/if/flow/"):
            slug = parsed.path.split("/")[3]
            assert slug in ("default-authentication-flow", "default-provider-authorization-implicit-consent")
            url = AUTH + "/api/v3/flows/executor/" + slug + "/?" + urlencode({"query": parsed.query})
        response = request(session, url, body)
        body = None
        if url.startswith(CALLBACK + "?"):
            assert role and state and params["state"] == state and params["code"]
            assert response.is_redirect
            break
        if response.is_redirect:
            url = urljoin(url, response.headers["Location"])
            continue
        assert response.status_code == 200
        if url.startswith(AUTH + "/application/o/authorize/"):
            assert role is None and "Request has been denied." in response.text
            break
        challenge = response.json()
        component = challenge["component"]
        if component == "xak-flow-redirect":
            url = urljoin(AUTH + "/", challenge["to"])
            continue
        assert component in ("ak-stage-identification", "ak-stage-password") and component not in stages
        stages.append(component)
        body = {"component": component}
        if component == "ak-stage-identification":
            body["uid_field"] = user.username
        else:
            body["password"] = password
    else:
        raise RuntimeError("Parcours OIDC incomplet")

    assert stages == ["ak-stage-identification", "ak-stage-password"]
    current = request(session, GRAFANA + "/api/user")
    orgs = request(session, GRAFANA + "/api/user/orgs")
    if role is None:
        assert current.status_code == orgs.status_code == 401
        return None, None
    assert current.status_code == orgs.status_code == 200
    identity = current.json()
    assert [org["role"] for org in orgs.json()] == [role]
    assert identity["isGrafanaAdmin"] is False
    assert identity["login"] == str(user.uuid)
    assert identity["email"] == (user.email or f"{user.uuid}@grafana.invalid")
    return identity["id"], session


def account(group=None):
    password = secrets.token_urlsafe(32)
    user = User.objects.create_user(username=secrets.token_hex(12), password=password, email="", name="Test")
    if group:
        user.groups.add(Group.objects.get(name=group))
    return user, password


def verify():
    print("OIDC · Deux comptes sans courriel, rôles distincts et aucun droit administrateur")
    viewer, password = account("grafana-viewers")
    first, _ = login(viewer, password, "Viewer")
    second, session = login(*account("grafana-editors"), "Editor")
    assert first and second and first != second

    print("OIDC · Identité conservée après ajout du courriel et refus hors groupe")
    viewer.email = viewer.username + "@example.invalid"
    viewer.save(update_fields=["email"])
    assert login(viewer, password, "Viewer")[0] == first
    login(*account(), None)

    print("OIDC · Inventaire de Grafana et source Prometheus")
    expected = {json.loads(path.read_text())["uid"] for path in Path("/tests/dashboards").glob("*.json")}
    dashboards = request(session, GRAFANA + "/api/search?type=dash-db&limit=100").json()
    assert len(dashboards) == len(expected) == 21 and {item["uid"] for item in dashboards} == expected
    source = request(session, GRAFANA + "/api/datasources/uid/prometheus").json()
    assert source["type"] == "prometheus" and source["isDefault"] is True and source["readOnly"] is True
    print("OIDC · Rôles, identités, refus, 21 tableaux et source en lecture seule vérifiés")
