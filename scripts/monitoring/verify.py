#!/usr/bin/env python3
"""Vérifier l'accès public à Grafana et, par tunnel local, la collecte réelle.

Aucun identifiant. Les cookies, URL de connexion et réponses ne sont ni
affichés ni conservés. Les contrôles OIDC s'arrêtent au formulaire Authentik.
"""

import argparse
from collections import Counter
from http.client import HTTPException, HTTPSConnection
import json
import sys
from urllib.parse import parse_qs, urlsplit

from check import DASHBOARDS, Invalid, Prometheus, read_dashboards


GRAFANA = "grafana.web.magellan.fpms.ac.be"
AUTHENTIK = "auth.fede.fpms.ac.be"
ISSUER = f"https://{AUTHENTIK}/application/o/grafana/"
PROBES = 19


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
        return response.headers, response.read(500_000)
    finally:
        conn.close()


def verify_https():
    headers, body = request(GRAFANA, "/api/health")
    require(json.loads(body)["database"] == "ok", "Base Grafana indisponible")
    require(headers.get("Strict-Transport-Security"), "HSTS absent")
    for path in ("/api/user", "/api/search", "/api/dashboards/uid/comweb-home",
                 "/api/datasources", "/api/datasources/uid/prometheus",
                 "/api/datasources/proxy/uid/prometheus/api/v1/targets", "/api/org/users", "/metrics"):
        request(GRAFANA, path, (401, 403))
    for path in ("/", "/d/comweb-home/", "/login"):
        headers, _ = request(GRAFANA, path, (301, 302, 303, 307, 308))
        target = urlsplit(headers["Location"])
        require(target.hostname in (None, GRAFANA, AUTHENTIK) and target.scheme in ("", "https"),
                "Redirection Grafana inattendue")
    print("Grafana accessible en HTTPS, accès anonymes aux données refusés")

    headers, _ = request(GRAFANA, "/login/generic_oauth", (302, 303, 307))
    target = urlsplit(headers["Location"])
    require(target.scheme == "https" and target.netloc == AUTHENTIK
            and target.path == "/application/o/authorize/", "Destination OIDC inattendue")
    params = parse_qs(target.query)
    for key, value in (("response_type", "code"), ("client_id", "grafana"),
                       ("redirect_uri", f"https://{GRAFANA}/login/generic_oauth"),
                       ("code_challenge_method", "S256")):
        require(params[key] == [value], f"Paramètre OIDC incorrect pour {key}")
    require(params["state"] and len(params["code_challenge"][0]) == 43, "État ou PKCE absent")
    require(set(params["scope"][0].split()) == {"openid", "profile", "email"}, "Scopes incorrects")
    cookies = headers.get_all("Set-Cookie", [])
    require(len(cookies) >= 2 and all("secure" in c.lower() and "httponly" in c.lower() for c in cookies),
            "Cookies de connexion insuffisamment protégés")
    headers, _ = request(AUTHENTIK, target.path + "?" + target.query, (302, 303, 307))
    flow = urlsplit(headers["Location"])
    require(flow.hostname in (None, AUTHENTIK) and flow.scheme in ("", "https")
            and flow.path.startswith("/if/flow/"), "Parcours Authentik inattendu")
    discovery = json.loads(request(AUTHENTIK, "/application/o/grafana/.well-known/openid-configuration")[1])
    require(discovery["issuer"] == ISSUER and discovery["jwks_uri"] == ISSUER + "jwks/",
            "Émetteur OIDC ou URL des clés incorrecte")
    for key, path in (("authorization_endpoint", "authorize"), ("token_endpoint", "token"),
                      ("userinfo_endpoint", "userinfo")):
        require(discovery[key] == f"https://{AUTHENTIK}/application/o/{path}/", f"URL incorrecte pour {key}")
    keys = json.loads(request(AUTHENTIK, "/application/o/grafana/jwks/")[1])["keys"]
    require(keys and all("d" not in key for key in keys), "Jeu de clés publiques incorrect")
    print("Authentik accessible, découverte OIDC et redirection PKCE S256 vérifiées sans session")


def verify_collection(api):
    targets = api.get("targets", {"state": "active"})["activeTargets"]
    jobs = Counter(t["scrapePool"] for t in targets)
    missing = Counter(t["scrapePool"] for t in targets if t["health"] != "up")
    print(f"{len(jobs)} collecteurs, {len(targets)} cibles, {sum(missing.values())} indisponibles")
    require(not missing, "Cibles indisponibles dans " + ", ".join(sorted(missing)))
    require(len(jobs) == 17 and jobs["blackbox"] == PROBES, "Inventaire des collecteurs incomplet")
    rules = [r for g in api.get("rules", {"type": "alert"})["groups"] for r in g["rules"]]
    require(len(rules) == 18 and all(r["health"] == "ok" for r in rules), "Vérifier les règles chargées")
    count = len(read_dashboards(DASHBOARDS))
    for expr, expected in (
        ("sum(probe_success)", PROBES),
        ('sum(kube_node_status_condition{condition="Ready",status="true"})', 3),
        ('max(aggregator_unavailable_apiservice{name="v1beta1.metrics.k8s.io"})', 0),
        ("prometheus_config_last_reload_successful", 1),
        ("sum(grafana_stat_totals_dashboard)", count),
        ('count(node_filesystem_avail_bytes{mountpoint="/nodefs"} > 0)', 3),
        ("count(node_pressure_io_stalled_seconds_total)", 3),
        ("sum(1 - node_scrape_collector_success)", 0),
    ):
        series = api.get("query", {"query": expr})["result"]
        require(len(series) == 1 and float(series[0]["value"][1]) == expected,
                f"Vérifier {expr} (valeur attendue {expected})")
    print(f"{PROBES} sondes, 3 nœuds, API Metrics Server, {len(rules)} règles et {count} tableaux vérifiés")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, help="port local du tunnel Prometheus sur 127.0.0.1")
    args = parser.parse_args()
    if args.port is not None and not 0 < args.port < 65536:
        parser.error("port local invalide")
    verify_https()
    if args.port:
        verify_collection(Prometheus(args.port))


if __name__ == "__main__":
    try:
        main()
    except Invalid as error:
        sys.exit(f"Échec — {error}")
    except (OSError, HTTPException, AttributeError, IndexError, KeyError, TypeError, ValueError) as error:
        sys.exit(f"Vérifier les routes et le tunnel local ({type(error).__name__})")
