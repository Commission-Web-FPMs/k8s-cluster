#!/usr/bin/env python3
"""Vérifie les dashboards provisionnés et, en option, leurs requêtes via un port-forward.

Les contrôles en ligne utilisent la sélection par défaut sur les dix dernières
minutes. Les résultats vides ou non finis sont signalés séparément des erreurs.
"""

import argparse
from collections import Counter
from functools import cache
from http.client import HTTPConnection, HTTPException
import json
import math
from pathlib import Path
import re
import sys
import time
from urllib.parse import urlencode


DASHBOARDS = Path(__file__).resolve().parents[2] / "manifests/monitoring/dashboards"
VARIABLE = re.compile(r"\$(?:([a-zA-Z_]\w*)|\{([a-zA-Z_]\w*)(?::(\w+))?\})")
LABEL_VALUES = re.compile(r"label_values\(\s*(?:(.+),\s*)?([a-zA-Z_]\w*)\s*\)")
MACROS = {"__rate_interval": "5m", "__interval": "5m", "__interval_ms": "300000",
          "__range": "10m", "__range_s": "600", "__range_ms": "600000"}


class Invalid(Exception):
    """Message local uniquement. Ne jamais afficher de valeur ou de réponse de Prometheus."""


def interpolate(expr, variables):
    def replace(match):
        plain, braced, fmt = match.groups()
        name = plain or braced
        if name in MACROS:
            return MACROS[name]
        if name not in variables or fmt not in (None, "regex", "raw", "pipe", "csv"):
            raise Invalid("variable ou format inconnu")
        # La valeur All personnalisée est déjà une expression régulière Grafana.
        values, regex, all_value = variables[name]
        if all_value:
            return all_value
        if fmt in ("raw", "csv", "pipe"):
            return ("|" if fmt == "pipe" else ",").join(values)
        if regex or fmt == "regex":
            values = [re.sub(r"([.^$*+?{}()\[\]|\\])", r"\\\1", x) for x in values]
        text = values[0] if len(values) == 1 else "(" + "|".join(values) + ")"
        return json.dumps(text, ensure_ascii=False)[1:-1]

    return VARIABLE.sub(replace, expr)


def datasource(obj):
    source = obj.get("datasource")
    if source and source != {"type": "prometheus", "uid": "prometheus"}:
        raise Invalid("source de données inattendue")
    return source


def read_dashboards(folder):
    files = sorted(folder.glob("*.json"))
    if sum(f.stat().st_size for f in files) >= 1024**2:
        raise Invalid("taille de la ConfigMap supérieure ou égale à 1 Mio")
    boards = {}
    links, titles = set(), set()
    for path in files:
        raw = path.read_text(encoding="utf-8")
        board = json.loads(raw)
        uid = board["uid"]
        title = board["title"].strip().casefold()
        if not re.fullmatch(r"[a-zA-Z0-9_-]{1,40}", uid) or uid in boards or not title or title in titles:
            raise Invalid(f"{path.name} — titre ou UID invalide ou dupliqué")
        titles.add(title)
        if (path.name == "home.json") != (uid == "comweb-home"):
            raise Invalid("le fichier d’accueil doit être home.json")
        boards[uid] = board
        links.update(re.findall(r"/d/([a-zA-Z0-9_-]+)", raw))
    if "comweb-home" not in boards:
        raise Invalid("dashboard d’accueil manquant")
    if links.difference(boards):
        raise Invalid("lien sans destination " + ", ".join(sorted(links.difference(boards))))
    return boards


def targets(board):
    occupied, ids = [], set()
    if not board["panels"]:
        raise Invalid("dashboard vide")
    for panel in board["panels"]:
        pid = panel["id"]
        if not isinstance(pid, int) or pid <= 0 or pid in ids or not panel["title"].strip():
            raise Invalid("titre ou identifiant de panneau invalide ou dupliqué")
        ids.add(pid)
        x, y, w, h = (panel["gridPos"][k] for k in ("x", "y", "w", "h"))
        if not all(type(v) is int for v in (x, y, w, h)) or x < 0 or y < 0 or w <= 0 or h <= 0 or x + w > 24:
            raise Invalid(f"panneau {pid} hors grille")
        if any(x < right and x + w > left and y < bottom and y + h > top
               for left, top, right, bottom in occupied):
            raise Invalid(f"panneau {pid} en chevauchement")
        occupied.append((x, y, x + w, y + h))
        if panel.get("panels"):
            raise Invalid(f"panneaux imbriqués non pris en charge dans {pid}")
        if panel["type"] in ("text", "row", "dashlist") and not panel.get("targets"):
            continue
        refs = set()
        for target in panel["targets"]:
            ref = target["refId"]
            if not (datasource(target) or datasource(panel)) or not target["expr"].strip():
                raise Invalid(f"panneau {pid} sans source ou expression")
            if ref in refs or not re.fullmatch("[A-Z]+", ref):
                raise Invalid(f"panneau {pid} avec référence invalide ou dupliquée")
            refs.add(ref)
            yield f"{board['uid']}#{pid}/{ref}", target["expr"], target.get("instant", False)
        if not refs:
            raise Invalid(f"panneau {pid} sans requête")


class Prometheus:
    """Lecture locale, sans proxy ni redirection, en série à cinq appels par seconde maximum."""

    def __init__(self, port):
        self.port = port
        self.last = 0
        self.counts = Counter()

    def get(self, endpoint, params):
        delay = self.last + 0.2 - time.monotonic()
        if delay > 0:
            time.sleep(delay)
        self.last = time.monotonic()
        conn = HTTPConnection("127.0.0.1", self.port, timeout=7)
        try:
            conn.request("GET", "/api/v1/" + endpoint + "?" + urlencode(params))
            response = conn.getresponse()
            if response.status != 200:
                raise Invalid(f"HTTP {response.status}")
            data = json.loads(response.read(2 * 1024**2))
            if data["status"] != "success":
                raise Invalid("réponse Prometheus en erreur")
            return data["data"]
        finally:
            conn.close()

    def check(self, where, call):
        try:
            result = call()
            status = "non_fini" if result is None else "ok" if result else "vide"
        except Invalid as error:
            status = "erreur"
            where += f" ({error})"
            result = None
        self.counts[status] += 1
        if status != "ok":
            print(status.upper(), where, flush=True)
        return result

    @cache
    def labels(self, selector, label):
        now = int(time.time())
        params = {"start": now - 600, "end": now, "limit": 256}
        if selector:
            params["match[]"] = selector.strip()
        return self.get(f"label/{label}/values", params)

    @cache
    def query(self, expr, instant):
        params = {"query": expr, "timeout": "5s", "limit": 256}
        endpoint = "query"
        if not instant:
            now = int(time.time())
            params.update(start=now - 600, end=now, step=300)
            endpoint = "query_range"
        data = self.get(endpoint, params)
        result = data["result"]
        if not result:
            return False
        if data["resultType"] == "scalar":
            result = [{"value": result}]
        for row in result:
            if row.get("histograms") or row.get("histogram"):
                return True
            if any(math.isfinite(float(v)) for _, v in row.get("values", [row.get("value")])):
                return True
        return None  # Des séries existent, mais uniquement avec des NaN ou des infinis.


def variables_for(board, api, expressions=None):
    variables = {}
    for var in board.get("templating", {}).get("list", []):
        name = var["name"]
        if not re.fullmatch(r"[a-zA-Z_]\w*", name) or name in variables or name in MACROS:
            raise Invalid("nom de variable invalide ou dupliqué")
        query = var["query"]
        if isinstance(query, dict):
            query = query["query"]
        if var["type"] == "query":
            match = LABEL_VALUES.fullmatch(interpolate(query, variables))
            if not match or not datasource(var):
                raise Invalid(f"variable {name} sans source ou requête label_values")
            where = f"{board['uid']}/${name}"
            if expressions is not None and match[1]:
                expressions[where] = match[1]
            options = api.check(where, lambda: api.labels(*match.groups())) if api else []
        elif var["type"] in ("constant", "custom"):
            options = [v.split(" : ")[-1].strip() for v in query.split(",")]
        else:
            raise Invalid(f"type de variable inconnu pour {name}")
        current = var.get("current", {}).get("value")
        selected = current if isinstance(current, list) else [current] if current else []
        use_all = var.get("includeAll") and (not selected or "$__all" in selected)
        values = options if use_all else selected or (options or [])[:1]
        variables[name] = (values or ["__absent__"], var.get("multi") or var.get("includeAll"),
                           var.get("allValue") if use_all else None)
    return variables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--prometheus", help="http://127.0.0.1:PORT du port-forward Prometheus")
    mode.add_argument("--promtool-input", action="store_true",
                      help="émettre les expressions pour promtool check rules sur l’entrée standard")
    parser.add_argument("--directory", type=Path, default=DASHBOARDS)
    args = parser.parse_args()
    api = None
    if args.prometheus:
        match = re.fullmatch(r"http://127\.0\.0\.1:(\d{1,5})/?", args.prometheus)
        if not match or not 1 <= int(match[1]) <= 65535:
            parser.error("utiliser un port-forward http://127.0.0.1:PORT")
        api = Prometheus(int(match[1]))
    boards = read_dashboards(args.directory)
    expressions = {} if args.promtool_input else None
    total = 0
    for uid, board in boards.items():
        try:
            variables = variables_for(board, api, expressions)
            for where, template, instant in targets(board):
                expr = interpolate(template, variables)
                total += 1
                if expressions is not None:
                    expressions[where] = expr
                if api:
                    api.check(where, lambda: api.query(expr, instant))
        except Invalid as error:
            raise Invalid(f"{uid} — {error}") from None
    if not total:
        raise Invalid("aucune requête")
    if expressions is not None:
        # Règles temporaires pour le parseur de Prometheus, jamais déployées.
        rules = [{"record": re.sub(r"[^a-zA-Z0-9_]", "_", "test_" + where), "expr": expr}
                 for where, expr in expressions.items()]
        print(json.dumps({"groups": [{"name": "dashboards", "rules": rules}]}))
        return 0
    panels = sum(len(b["panels"]) for b in boards.values())
    print(f"{len(boards)} dashboards, {panels} panneaux et sections, {total} requêtes de panneaux")
    if api:
        counts = api.counts
        print(f"Avec variables, {counts['ok']} résultats, {counts['vide']} vides, "
              f"{counts['non_fini']} non finis, {counts['erreur']} erreurs")
        return int(counts["erreur"] > 0)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Invalid as error:
        sys.exit(f"Échec — {error}")
    except (OSError, HTTPException, AttributeError, KeyError, TypeError, ValueError) as error:
        sys.exit(f"Vérifier le rendu JSON et le port-forward ({type(error).__name__})")
