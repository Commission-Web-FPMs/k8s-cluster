#!/usr/bin/env python3
"""Rendre les tableaux de bord versionnés et la liste des fichiers de Kustomize."""

import argparse
import json
from pathlib import Path

import apps
import infra
import services
from boards import board, graph, row, stat, table, var

OUTPUT = Path(__file__).resolve().parents[2] / "manifests/monitoring/dashboards"
FAULT = {"thresholds": [(1, "red")]}
READY = {"color": "red", "thresholds": [(1, "green")]}
PROBES = 'probe_success or on(namespace,instance,endpoint) (0 * up{job="blackbox"})'
ALERTS = 'sum(ALERTS{alertstate="firing"}) or (0 * min(up{job="prometheus"} == 1))'


def directory(title, entries):
    return {"type": "text", "title": title, "gridPos": {"w": 8, "h": 6},
            "options": {"mode": "markdown", "content": "\n".join(
                f"- [{label}](/d/comweb-{uid}/{uid})" for uid, label in entries)}}


def overview():
    return board("comweb-home", "Commission Web · Vue d’ensemble",
                 "État des services du cluster k0s. Les mesures proviennent du cluster, y compris les sondes HTTPS.", [
        stat("Alertes actives", ALERTS, **FAULT),
        stat("Sondes HTTPS", f"avg({PROBES})", "percentunit", **READY,
             desc="Les points d’entrée de recette protégés doivent refuser les accès anonymes."),
        stat("GitOps sain",
             '(sum(argocd_app_info{health_status="Healthy",sync_status="Synced"}) or (0 * sum(argocd_app_info))) '
             '/ sum(argocd_app_info)', "percentunit", **READY,
             desc="Part des applications Argo CD synchronisées et saines."),
        stat("Nœuds prêts", 'avg(kube_node_status_condition{condition="Ready",status="true"})',
             "percentunit", **READY),
        directory("Applications", [("carte", "Carte Fédé"), ("fede", "Site Fédé"), ("cap", "Site CAP"),
                                  ("actif", "Site Actif"), ("https", "Domaines et certificats"),
                                  ("auth", "Authentik"), ("db", "PostgreSQL et MySQL")]),
        directory("Infrastructure", [("cluster", "Cluster k0s"), ("nodes", "Nœuds et kubelet"),
                                    ("workloads", "Namespaces et contrôleurs"), ("pods", "Pods et conteneurs"),
                                    ("storage", "Volumes et disques"), ("api", "API et Metrics Server"),
                                    ("network", "Réseau et DNS")]),
        directory("Exploitation", [("alerts", "Alertes"), ("argo", "Argo CD"), ("edge", "Traefik et MetalLB"),
                                  ("ops", "Opérateurs et stockage"), ("monitoring", "Prometheus et Grafana"),
                                  ("explore", "Explorer toutes les métriques")]),
        row("Accès public depuis le cluster"),
        table("Réponses HTTPS · accueil et services",
              'max by (instance, module) (probe_http_status_code{endpoint="web"})', w=12, h=10,
              columns={"instance": "Domaine", "module": "Attendu", "Value": "HTTP"}),
        graph("Délai de réponse", 'probe_duration_seconds{endpoint="web"}', "s",
              legend="{{instance}}", minval=0, h=10),
        row("Capacité et disponibilité"),
        graph("CPU par nœud", 'rate(node_cpu_usage_seconds_total[$__rate_interval]) '
              '/ on(node) kube_node_status_capacity{resource="cpu"}', "percentunit", legend="{{node}}", minval=0),
        graph("Mémoire active", 'node_memory_working_set_bytes / on(node) kube_node_status_capacity{resource="memory"}',
              "percentunit", legend="{{node}}", minval=0),
        graph("Espace disque disponible", 'node_filesystem_avail_bytes{mountpoint="/nodefs"}', "bytes",
              legend="{{node}}", minval=0),
        graph("Cibles de collecte indisponibles", "sum by (job) (1 - up)", legend="{{job}}", minval=0),
    ], tags=["accueil"])


def alerts():
    return board("comweb-alerts", "Alertes et contrôles",
                 "Règles locales évaluées par Prometheus. Aucune notification n’est envoyée.", [
        stat("Alertes actives", ALERTS, **FAULT),
        stat("En attente de confirmation", 'sum(ALERTS{alertstate="pending"}) or '
             '(0 * min(up{job="prometheus"} == 1))', thresholds=[(1, "orange")]),
        stat("Cibles injoignables", "sum(1 - up)", **FAULT),
        stat("Sondes en échec", f"sum(1 - ({PROBES}))", **FAULT),
        table("Incidents en cours et en attente",
              'ALERTS or on() label_replace((0 * min(up{job="prometheus"} == 1)), '
              '"alertname", "Aucune alerte", "job", ".*")', h=7,
              columns={"alertname": "Règle", "severity": "Niveau", "alertstate": "État", "job": "Collecteur",
                       "instance": "Cible", "namespace": "Espace", "pod": "Pod", "node": "Nœud", "name": "Application",
                       "deployment": "Déploiement", "persistentvolumeclaim": "Volume"}),
        row("Évolution et diagnostic"),
        graph("Alertes déclenchées", 'sum by (alertname) (ALERTS{alertstate="firing"}) '
              'or (0 * min(up{job="prometheus"} == 1))', legend="{{alertname}}", minval=0),
        graph("Redémarrages en une heure", 'sum by (namespace) (increase(kube_pod_container_status_restarts_total[1h]))',
              legend="{{namespace}}", minval=0),
        table("État des collecteurs", "avg by (job) (up)", unit="percentunit", w=12, h=12,
              columns={"job": "Collecteur", "Value": "Part joignable"}),
        table("Disponibilité des services", f"avg by (instance) ({PROBES})", unit="percentunit", w=12, h=12,
              columns={"instance": "Domaine", "Value": "Part des contrôles réussis"}),
    ], tags=["alertes"])


def explorer():
    # Nom exact et collecte unique. Pas de lecture globale des valeurs de toutes les métriques.
    selector = '{job="$source",__name__="$metric"}'
    return board("comweb-explore", "Explorer les métriques",
                 "Choisir un collecteur puis une famille de mesures. Les compteurs sont présentés en valeurs brutes.", [
        stat("Familles conservées", 'count(count by (__name__) ({job="$source"}))', color="blue"),
        stat("Séries de cette famille", f'count({selector})', color="blue"),
        stat("Dernière mesure", f'time() - max(timestamp({selector}))', "s",
             thresholds=[(150, "orange"), (300, "red")]),
        stat("Cibles du collecteur", 'count(up{job="$source"})', color="blue"),
        graph("Somme, moyenne et maximum des valeurs brutes",
              [(f'{op}({selector})', name) for op, name in (("sum", "Somme"), ("avg", "Moyenne"), ("max", "Maximum"))],
              "none", w=24, desc="L’agrégat pertinent dépend de la métrique sélectionnée. L’unité reste celle de l’exporteur."),
        table("Séries courantes · 100 plus grandes valeurs avec leurs labels",
              f'topk(100, {selector})', unit="none", h=12),
        table("Familles les plus volumineuses du collecteur",
              'topk(20, count by (__name__) ({job="$source"}))', h=12,
              columns={"__name__": "Métrique", "Value": "Séries"}),
    ], variables=[var("source", "Collecteur", "label_values(up, job)", multi=False),
                  var("metric", "Métrique", 'label_values({job="$source"}, __name__)', multi=False)],
        tags=["prometheus"])


def encode(obj):
    return json.dumps(obj, ensure_ascii=False, separators=(",", ":"), allow_nan=False)


def render():
    files = {}
    dashboards = [overview(), alerts(), explorer(), *apps.dashboards(), *infra.dashboards(), *services.dashboards()]
    for dashboard in dashboards:
        name = dashboard["uid"].removeprefix("comweb-") + ".json"
        if name in files:
            raise ValueError(f"Nom de tableau dupliqué {name}")
        # Une ligne par panneau garde les diffs lisibles et la ConfigMap compacte.
        panels = dashboard.pop("panels")
        files[name] = (encode(dashboard)[:-1] + ',\n"panels":[\n' +
                       ",\n".join(encode(panel) for panel in panels) + "\n]}\n")
    files["kustomization.yaml"] = """# Généré par scripts/monitoring/render.py
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: monitoring
configMapGenerator:
  - name: monitoring-dashboards
    options:
      disableNameSuffixHash: true
      annotations:
        argocd.argoproj.io/sync-options: ServerSideApply=true
    files:
""" + "".join(f"      - {name}\n" for name in sorted(files))
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="détecter les écarts sans écrire")
    check = parser.parse_args().check
    if not check:
        OUTPUT.mkdir(exist_ok=True, parents=True)
    files = render()
    extra = {path.name for path in OUTPUT.glob("*.json")} - files.keys()
    if extra:
        raise SystemExit(f"Fichiers sans définition à examiner {sorted(extra)}")
    for name, body in files.items():
        path = OUTPUT / name
        if check:
            if not path.exists() or path.read_text(encoding="utf-8") != body:
                raise SystemExit(f"Rendu obsolète {name}")
        else:
            path.write_text(body, encoding="utf-8")
    print(f"{len(files) - 1} tableaux de bord")
