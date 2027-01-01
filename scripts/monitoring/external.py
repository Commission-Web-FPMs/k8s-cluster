#!/usr/bin/env python3
"""Sonder depuis l'extérieur les routes publiques nécessaires aux alertes.

Exécutable seul, sans identifiant. Aucune redirection suivie, aucun cookie
renvoyé. Seuls le bilan et les noms fixes des contrôles en échec sont émis.
"""

from contextlib import closing
from http.client import HTTPSConnection
import json
from queue import Empty, Queue
import ssl
import sys
from threading import Thread
import time
from urllib.parse import parse_qs, urlsplit


GRAFANA = "grafana.web.magellan.fpms.ac.be"
AUTHENTIK = "auth.fede.fpms.ac.be"
NTFY = "ntfy.web.magellan.fpms.ac.be"
PROBES = {
    "grafana": (GRAFANA, "/api/health"),
    "authentik": (AUTHENTIK, "/-/health/ready/"),
    "oidc": (AUTHENTIK, "/application/o/ntfy/.well-known/openid-configuration"),
    "ntfy": (NTFY, "/comweb-alertes/json?poll=1"),
}
TIMEOUT = 5
MAX_JSON = 64 * 1024


def valid_ntfy_redirect(headers):
    locations = headers.get_all("Location", [])
    if len(locations) != 1:
        return False
    target = urlsplit(locations[0])
    if (target.scheme, target.netloc, target.path, target.fragment) != (
            "https", AUTHENTIK, "/application/o/authorize/", ""):
        return False
    params = parse_qs(target.query, keep_blank_values=True, max_num_fields=40)
    return (params.get("client_id") == ["ntfy"]
            and params.get("redirect_uri") == [f"https://{NTFY}/oauth2/callback"])


def valid_discovery(discovery, client):
    base = f"https://{AUTHENTIK}/application/o/"
    return (isinstance(discovery, dict) and discovery.get("issuer") == base + client + "/"
            and discovery.get("authorization_endpoint") == base + "authorize/")


def probe(name):
    host, path = PROBES[name]
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_default_certs()
    with closing(HTTPSConnection(host, timeout=TIMEOUT, context=context)) as conn:
        conn.request("GET", path, headers={"User-Agent": "ComWeb-monitoring/1.0"})
        with conn.getresponse() as response:
            if name == "ntfy":
                # Même si le sujet devenait public, ne jamais lire les messages.
                return response.status == 302 and valid_ntfy_redirect(response.headers)
            if response.status != 200:
                return False
            if name == "authentik":
                return True
            body = response.read(MAX_JSON + 1)
            if len(body) > MAX_JSON:
                return False
            data = json.loads(body)
            if name == "grafana":
                return isinstance(data, dict) and data.get("database") == "ok"
            return valid_discovery(data, "ntfy")


def measure(name, results):
    try:
        ok = probe(name)
    except Exception:
        # Une exception HTTP peut contenir un en-tête ou un extrait de réponse.
        ok = False
    results.put((name, ok))


def check():
    """Relancer uniquement les contrôles en échec, en 18 secondes au maximum."""
    status = dict.fromkeys(PROBES, False)
    for delay in (0, 1, 2):
        pending = [name for name, ok in status.items() if not ok]
        if not pending:
            break
        time.sleep(delay)
        # Le timeout des sockets ne borne ni la résolution DNS ni le temps total
        # de lecture. Isoler les résultats tardifs dans la file de chaque passe.
        results = Queue()
        deadline = time.monotonic() + TIMEOUT
        for name in pending:
            Thread(target=measure, args=(name, results), daemon=True).start()
        for _ in pending:
            try:
                name, ok = results.get(timeout=max(0, deadline - time.monotonic()))
            except Empty:
                break
            status[name] = ok
    return status


def main():
    status = check()
    failed = [name for name, ok in status.items() if not ok]
    print(f"Sondes HTTPS externes réussies {sum(status.values())}/{len(status)}")
    if failed:
        print("Échec des contrôles " + ", ".join(failed))
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
