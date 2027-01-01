#!/usr/bin/env python3
"""Vérifier les accès HTTPS à Grafana et ntfy, puis la collecte et Alertmanager par tunnel local.

Aucun identifiant. Les cookies, URL de connexion et réponses ne sont ni
affichés ni conservés. Les contrôles OIDC s'arrêtent au formulaire Authentik.
"""

import argparse
from collections import Counter
from http.client import HTTPException, HTTPSConnection
from http.cookies import CookieError, SimpleCookie
import json
import re
import sys
from urllib.parse import parse_qs, urlsplit

from check import DASHBOARDS, Invalid, Prometheus, read_dashboards


GRAFANA = "grafana.web.magellan.fpms.ac.be"
NTFY = "ntfy.web.magellan.fpms.ac.be"
TOPIC = "/comweb-alertes"
AUTHENTIK = "auth.fede.fpms.ac.be"
ISSUER = f"https://{AUTHENTIK}/application/o/grafana/"
ALERT_RULES = DASHBOARDS.parent / "prometheus/config/alerts.yml"
STATIC_TARGETS = {"alertmanager": "alertmanager:9093", "ntfy": "ntfy:9090"}


def expected_probes():
    """Contrats publics à comparer aux cibles effectives de Prometheus."""
    domain = "web.magellan.fpms.ac.be"
    probes = {
        ("authentik", "web"): (f"https://{AUTHENTIK}/-/health/ready/", "https_200"),
        ("authentik", "oidc"): (ISSUER + ".well-known/openid-configuration", "https_grafana_oidc"),
        ("argocd", "web"): (f"https://argocd.{domain}/healthz", "https_200"),
        ("monitoring", "web"): (f"https://{GRAFANA}/api/health", "https_grafana_health"),
        ("monitoring", "access"): (f"https://{GRAFANA}/api/search?limit=1", "https_401"),
        ("monitoring", "ntfy"): (f"https://{NTFY}{TOPIC}", "https_ntfy_auth"),
    }
    for env in ("develop", "main"):
        probes[f"site-fede-{env}", "web"] = (f"https://fede-{env}.{domain}/", "https_200")
    for env, host in (("dev", "carte-dev"), ("main", "carte")):
        base = f"https://{host}.fede.fpms.ac.be"
        probes[f"carte-fede-{env}", "web"] = (base + "/", "https_200")
        probes[f"carte-fede-{env}", "api"] = (base + "/api/health", "https_json_ok")
        for app, module in (("cap", "https_json_ok"), ("actif", "https_actif_ready")):
            namespace = f"site-{app}-{env}"
            base = f"https://{app}-{env}.{domain}"
            probes[namespace, "web"] = (base + "/", "https_200" if env == "dev" else "https_401")
            probes[namespace, "api"] = (base + "/api/ready", module if env == "dev" else "https_401")
    return probes


PROBES = len(expected_probes())
COMPONENTS = {
    "argocd": {"application-controller", "applicationset-controller", "dex-server",
               "notifications-controller", "repo-server", "server"},
    "authentik": {"server", "worker"},
}
NODE_JOBS = {"apiserver", "kubelet", "kubelet-resource", "kubelet-probes",
             "cadvisor", "node-exporter", "traefik"}
MINIMUM = {**{job: 3 for job in NODE_JOBS}, "blackbox": PROBES,
           **{job: len(parts) for job, parts in COMPONENTS.items()}, "cnpg": 3, "coredns": 2,
           "kube-state-metrics": 1, "cnpg-operator": 1, "sealed-secrets": 1,
           "grafana": 1, "prometheus": 1, **{job: 1 for job in STATIC_TARGETS}}


def require(condition, reason):
    if not condition:
        raise Invalid(reason)


def request(host, path, expected=(200,)):
    conn = HTTPSConnection(host, timeout=12)
    try:
        conn.request("GET", path, headers={"User-Agent": "ComWeb-monitoring/1.0"})
        response = conn.getresponse()
        require(response.status in expected,
                f"{host}{path.partition('?')[0]} a répondu HTTP {response.status}")
        return response.headers, response.read(500_000) if response.status == 200 else b""
    finally:
        conn.close()


def verify_redirect(headers, client, callback):
    locations = headers.get_all("Location", [])
    require(len(locations) == 1, f"Redirection OIDC absente ou ambiguë pour {client}")
    target = urlsplit(locations[0])
    require(target.scheme == "https" and target.netloc == AUTHENTIK
            and target.path == "/application/o/authorize/" and not target.fragment,
            f"Destination OIDC inattendue pour {client}")
    params = parse_qs(target.query, keep_blank_values=True)
    for key, value in (("response_type", "code"), ("client_id", client),
                       ("redirect_uri", callback), ("code_challenge_method", "S256")):
        require(params.get(key) == [value], f"Paramètre {key} incorrect pour {client}")
    state, challenge = params.get("state", []), params.get("code_challenge", [])
    require(len(state) == len(challenge) == 1 and state[0]
            and re.fullmatch(r"[A-Za-z0-9_-]{43}", challenge[0]), f"État ou PKCE incorrect pour {client}")
    scope = params.get("scope", [])
    require(len(scope) == 1 and "openid" in scope[0].split(), f"Scope OIDC absent pour {client}")
    require(set(scope[0].split()) == {"openid", "profile", "email"}, f"Scopes OIDC incorrects pour {client}")
    if client == "ntfy":
        require(len(params.get("nonce", [])) == 1 and params["nonce"][0], "Nonce OIDC ntfy absent")
    return target


def verify_discovery(client):
    base = f"/application/o/{client}/"
    issuer = f"https://{AUTHENTIK}{base}"
    discovery = json.loads(request(AUTHENTIK, base + ".well-known/openid-configuration")[1])
    require(discovery["issuer"] == issuer and discovery["jwks_uri"] == issuer + "jwks/",
            f"Émetteur OIDC ou URL des clés incorrecte pour {client}")
    require(discovery["end_session_endpoint"] == issuer + "end-session/"
            and "S256" in discovery["code_challenge_methods_supported"],
            f"Déconnexion OIDC ou prise en charge de PKCE incorrecte pour {client}")
    for key, path in (("authorization_endpoint", "authorize"), ("token_endpoint", "token"),
                      ("userinfo_endpoint", "userinfo")):
        require(discovery[key] == f"https://{AUTHENTIK}/application/o/{path}/", f"URL incorrecte pour {key}")
    keys = json.loads(request(AUTHENTIK, base + "jwks/")[1])["keys"]
    require(all("d" not in key for key in keys)
            and any(key.get("use", "sig") == "sig" and key.get("kid") and key.get("kty") == "RSA"
                    and key.get("n") and key.get("e") for key in keys),
            f"Jeu de clés publiques incorrect pour {client}")


def verify_ntfy_redirect(path):
    headers, _ = request(NTFY, path, (302,))
    verify_redirect(headers, "ntfy", f"https://{NTFY}/oauth2/callback")


def verify_ntfy():
    headers, _ = request(NTFY, "/", (302,))
    require(headers.get("Location") in (f"https://{NTFY}{TOPIC}", f"https://{NTFY}:443{TOPIC}"),
            "La racine ne pointe pas vers le sujet")
    for path in (TOPIC, TOPIC + "/json?poll=1"):
        verify_ntfy_redirect(path)
    for path in ("/v1/account", "/v1/account/token", "/metrics", "/v1/health", "/api/v2/status"):
        request(NTFY, path, (404,))
    verify_discovery("ntfy")
    print("Accès anonymes au sujet ntfy et à son flux JSON redirigés vers Authentik avec PKCE S256")


def verify_https():
    headers, body = request(GRAFANA, "/api/health")
    require(json.loads(body)["database"] == "ok", "Base Grafana indisponible")
    hsts = headers.get("Strict-Transport-Security", "")
    require(re.search(r"(?:^|;)\s*max-age\s*=\s*[1-9][0-9]*\s*(?:;|$)", hsts, re.I),
            "HSTS absent ou désactivé")
    for path in ("/api/user", "/api/search", "/api/dashboards/uid/comweb-home",
                 "/api/datasources", "/api/datasources/uid/prometheus",
                 "/api/datasources/proxy/uid/prometheus/api/v1/targets", "/api/org/users", "/metrics"):
        request(GRAFANA, path, (401, 403))
    for path, dest in (("/", "/login"), ("/d/comweb-home/", "/login"),
                       ("/login", "/login/generic_oauth")):
        headers, _ = request(GRAFANA, path, (301, 302, 303, 307, 308))
        target = urlsplit(headers["Location"])
        require((target.scheme, target.netloc) in (("", ""), ("https", GRAFANA))
                and target.path == dest,
                "Redirection Grafana inattendue")
    print("Grafana accessible en HTTPS, accès anonymes aux données refusés")

    headers, _ = request(GRAFANA, "/login/generic_oauth", (302, 303, 307))
    target = verify_redirect(headers, "grafana", f"https://{GRAFANA}/login/generic_oauth")
    cookies = SimpleCookie()
    for value in headers.get_all("Set-Cookie", []):
        cookies.load(value)
    for name in ("oauth_state", "oauth_code_verifier"):
        cookie = cookies.get(name)
        require(cookie and cookie.value and cookie["secure"] and cookie["httponly"]
                and cookie["path"] == "/" and not cookie["domain"]
                and cookie["samesite"].lower() == "lax", "Cookie de connexion absent ou mal protégé")
    headers, _ = request(AUTHENTIK, target.path + "?" + target.query, (302, 303, 307))
    flow = urlsplit(headers["Location"])
    require((flow.scheme, flow.netloc) in (("", ""), ("https", AUTHENTIK))
            and flow.path.startswith("/if/flow/"), "Parcours Authentik inattendu")
    verify_discovery("grafana")
    print("Authentik accessible, découverte OIDC et redirection PKCE S256 de Grafana vérifiées sans session")
    verify_ntfy()


def verify_inventory(targets):
    jobs = Counter(t["scrapePool"] for t in targets)
    missing = Counter(t["scrapePool"] for t in targets if t["health"] != "up")
    print(f"{len(jobs)} collecteurs, {len(targets)} cibles, {sum(missing.values())} indisponibles")
    require(not missing, "Cibles indisponibles dans " + ", ".join(sorted(missing)))
    require(jobs.keys() <= MINIMUM.keys(), "Collecteur absent de l’inventaire attendu")
    for job, minimum in MINIMUM.items():
        require(jobs[job] >= minimum, f"Inventaire incomplet pour {job} ({jobs[job]}/{minimum})")
    for job, address in STATIC_TARGETS.items():
        sources = [(t["labels"].get("instance"), t.get("scrapeUrl")) for t in targets if t["scrapePool"] == job]
        require(sources == [(address, f"http://{address}/metrics")], f"Cible statique incorrecte pour {job}")
    # Un doublon pendant un déploiement ne doit pas masquer un nœud absent.
    by_node = {job: {t["labels"]["node"] for t in targets if t["scrapePool"] == job}
               for job in NODE_JOBS}
    for job, nodes in by_node.items():
        require(nodes == by_node["kubelet"] and len(nodes) == 3, f"Couverture des nœuds incomplète pour {job}")
    for job, expected in COMPONENTS.items():
        present = {t["labels"].get("component") for t in targets if t["scrapePool"] == job}
        require(expected <= present, f"Composants absents de {job} — {', '.join(sorted(expected - present))}")

    # Le label instance ne contient pas le chemin. Vérifier aussi les paramètres
    # transmis à l'exporteur, y compris la requête intégrée à l'URL de Grafana.
    probes = expected_probes()
    for target in targets:
        if target["scrapePool"] != "blackbox":
            continue
        labels = target["labels"]
        key = (labels.get("namespace"), labels.get("endpoint"))
        require(key in probes, "Sonde HTTPS inconnue ou en double")
        url, module = probes.pop(key)
        params = parse_qs(urlsplit(target.get("scrapeUrl", "")).query, keep_blank_values=True)
        require(labels.get("instance") == urlsplit(url).hostname and labels.get("module") == module
                and params.get("target") == [url] and params.get("module") == [module],
                f"URL ou module incorrect pour la sonde {key[0]}/{key[1]}")
    require(not probes, "Sondes HTTPS manquantes")


def verify_collection(api):
    verify_inventory(api.get("targets", {"state": "active"})["activeTargets"])
    managers = api.get("alertmanagers", {})["activeAlertmanagers"]
    require([manager.get("url") for manager in managers] == ["http://alertmanager:9093/api/v2/alerts"],
            "Destinataire Alertmanager absent, incorrect ou en double")
    expected_names = Counter(re.findall(r"""^[ \t]*-[ \t]+alert:[ \t]+['"]?([\w:-]+)['"]?[ \t]*(?:#.*)?$""",
                                        ALERT_RULES.read_text(encoding="utf-8"), re.MULTILINE))
    rules = [r for g in api.get("rules", {"type": "alert"})["groups"] for r in g["rules"]]
    require(expected_names and Counter(r["name"] for r in rules) == expected_names,
            "La liste des alertes chargées diffère de celle du dépôt")
    require(all(r["health"] == "ok" for r in rules), "Évaluation des règles en échec")
    count = len(read_dashboards(DASHBOARDS))
    # Le compteur global inclut les éventuels essais des éditeurs.
    # kube-state-metrics peut répondre avant d'avoir chargé tous ses inventaires.
    for expr, expected in (
        ("sum(probe_success)", PROBES),
        ('sum(kube_node_status_condition{condition="Ready",status="true"})', 3),
        ('count(kube_pod_info{namespace="monitoring"}) >= bool 9', 1),
        ('count(kube_deployment_spec_replicas{namespace="monitoring"})', 6),
        ('kube_daemonset_status_number_ready{namespace="monitoring",daemonset="node-exporter"}', 3),
        ('count(aggregator_unavailable_apiservice{name="v1beta1.metrics.k8s.io"})', 3),
        ('max(aggregator_unavailable_apiservice{name="v1beta1.metrics.k8s.io"})', 0),
        ("prometheus_config_last_reload_successful", 1),
        ("prometheus_notifications_alertmanagers_discovered", 1),
        ("alertmanager_config_last_reload_successful", 1),
        ('count(alertmanager_notifications_total{job="alertmanager",receiver_name=~"ntfy|ntfy-et-mail",'
         'integration=~"email|webhook"})', 3),
        ('count(alertmanager_notifications_total{job="alertmanager",receiver_name=~"ntfy-secours|mail-secours",'
         'integration=~"email|webhook"})', 2),
        ('count(ntfy_messages_published_success{job="ntfy"})', 1),
        ("prometheus_tsdb_retention_limit_bytes", 4 * 1024**3),
        ("prometheus_tsdb_retention_limit_seconds", 15 * 86400),
        ("prometheus_tsdb_compactions_failed_total", 0),
        ("prometheus_tsdb_wal_writes_failed_total", 0),
        (f"sum(grafana_stat_totals_dashboard) >= bool {count}", 1),
        ('count(node_filesystem_avail_bytes{mountpoint="/nodefs"} > 0)', 3),
        ("count(node_pressure_io_stalled_seconds_total)", 3),
        ("count(node_pressure_memory_stalled_seconds_total)", 3),
        ("count(node_scrape_collector_success)", 24),
        ("sum(1 - node_scrape_collector_success)", 0),
    ):
        series = api.get("query", {"query": expr})["result"]
        require(len(series) == 1 and float(series[0]["value"][1]) == expected,
                f"Vérifier {expr} (valeur attendue {expected})")
    print(f"{PROBES} sondes, 3 nœuds, API Metrics Server, Alertmanager, {len(rules)} règles et {count} tableaux vérifiés")


def verify_login(api):
    """Un départ PKCE réussi ne prouve pas que le retour OIDC a ouvert une session."""
    for metric, client, message in (
        ("successful_login", "generic_oauth", "Aucune connexion OIDC réussie mesurée"),
        ("successful_authentication", "session", "Aucune requête par session mesurée"),
    ):
        query = (f'sum(grafana_authn_authn_{metric}_total'
                 f'{{job="grafana",client="auth.client.{client}"}}) > 0')
        require(api.get("query", {"query": query})["result"], message)
    print("Connexion OIDC et utilisation de session observées depuis le démarrage de Grafana")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, help="port local du tunnel Prometheus sur 127.0.0.1")
    parser.add_argument("--require-login", action="store_true",
                        help="exiger aussi une connexion OIDC aboutie et une session observées depuis le démarrage")
    args = parser.parse_args()
    if args.port is not None and not 0 < args.port < 65536:
        parser.error("port local invalide")
    if args.require_login and not args.port:
        parser.error("--require-login nécessite --port")
    verify_https()
    if args.port:
        api = Prometheus(args.port)
        verify_collection(api)
        if args.require_login:
            verify_login(api)


if __name__ == "__main__":
    try:
        main()
    except Invalid as error:
        sys.exit(f"Échec — {error}")
    except (OSError, HTTPException, CookieError, AttributeError, IndexError, KeyError, TypeError, ValueError) as error:
        sys.exit(f"Vérifier les routes et le tunnel local ({type(error).__name__})")
