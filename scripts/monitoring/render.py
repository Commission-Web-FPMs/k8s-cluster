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
        stat("Alertes actives", ALERTS, thresholds=[(1, "orange")],
             desc="Le tableau Alertes distingue les incidents critiques des avertissements."),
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
        directory("Exploitation", [("alerts", "Alertes et notifications"), ("argo", "Argo CD"), ("edge", "Traefik et MetalLB"),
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


def timeline(title, series, labels, height, desc):
    # Conserver les requêtes temporelles de graph, avec le rendu natif des états discrets.
    panel = graph(title, series, w=24, h=height, desc=desc)
    panel["type"] = "state-timeline"
    values = {
        "1": {"index": 0, "text": labels[0], "color": "green"},
        "0": {"index": 1, "text": labels[1], "color": "red"},
        "-1": {"index": 2, "text": "Sans mesure", "color": "#8995A5"},
    }
    panel["fieldConfig"]["defaults"].update(
        mappings=[{"type": "value", "options": values}],
        # À 320 px la largeur automatique tronque les noms de nœuds avec
        # leur ressource. Aligner les quatre axes conserve 124 px de texte.
        custom={"lineWidth": 0, "fillOpacity": 90, "spanNulls": False, "axisWidth": 140},
    )
    # Les textes des plages courtes sont coupés sur mobile. Garder la légende
    # des trois états sous le graphe et les détails dans l’infobulle.
    panel["options"].update(mergeValues=True, showValue="never", rowHeight=0.82,
                            tooltip={"mode": "single"})
    return panel


def fresh(metric, seconds=90):
    # Écarter une valeur trop ancienne, même si Prometheus la retient encore après un arrêt.
    return f"({metric} and (timestamp({metric}) > time() - {seconds}))"


def incident_history():
    # L'inventaire de la plage sélectionnée maintient la ligne d'une cible disparue.
    # Le gris (-1) est distinct d'une sonde en échec ou d'un pod non prêt (0).
    nodes = '-group by (node) (present_over_time(up{job=~"kubelet|node-exporter"}[$__range] @ end()))'
    probes = '-group by (instance, endpoint) (present_over_time(up{job="blackbox"}[$__range] @ end()))'
    ready = fresh('kube_node_status_condition{condition="Ready",status="true"}')
    https = fresh('probe_success{job="blackbox"}')
    # Garder le domaine complet dans instance et raccourcir la légende sur mobile.
    web = (f'label_replace(min by (instance, endpoint) ({https}) or {probes}, '
           '"host", "$1", "instance", "([^.]+)[.].*")')

    def pod_ready(namespace, pattern):
        return fresh(f'kube_pod_status_ready{{namespace="{namespace}",pod=~"{pattern}",condition="true"}}')

    # Trois instances CNPG et trois serveurs API attendus. Avec une observation
    # incomplète, ne pas annoncer un primaire unique ou une API disponible partout.
    roles = fresh('cnpg_pg_replication_in_recovery{job="cnpg",namespace="comweb-db"}')
    unique = f"(sum({roles} == bool 0) == bool 1) and (count({roles}) == 3)"
    db = pod_ready("comweb-db", "comweb-db-[0-9]+")
    primary = f"max({db} and on (namespace, pod) ({roles} == 0)) and (({unique}) == 1)"
    api = fresh('aggregator_unavailable_apiservice{job="apiserver",name="v1beta1.metrics.k8s.io"}', 150)
    checks = [
        (f'max({pod_ready("traefik", "traefik-.+")})', "Traefik"),
        (f'max({pod_ready("kube-system", "coredns-.+")})', "CoreDNS"),
        (f'max({pod_ready("authentik", "authentik-server-.+")})', "SSO"),
        (unique, "PG · primaire unique"),
        (primary, "PG · pod du primaire"),
        (f'max({pod_ready("kube-system", "metrics-server-.+")})', "Metrics · pod"),
        (f"(max({api}) == bool 0) and ((count({api}) == 3) or (max({api}) > 0))", "Metrics · API"),
    ]

    def pressure(resource, limit):
        counter = f'node_pressure_{resource}_stalled_seconds_total{{job="node-exporter"}}'
        return (f"min by (node) ((rate({counter}[3m]) <= bool {limit}) "
                f"and (count_over_time({counter}[3m]) >= 3) and (timestamp({counter}) > time() - 90)) or {nodes}")

    return [
        row("Chronologie des incidents"),
        timeline("Nœuds prêts", [(f"min by (node) ({ready}) or {nodes}", "{{node}}")],
                 ("Prêt", "Non prêt"), 5,
                 "État Ready de chaque nœud selon Kubernetes. Une condition False ou Unknown retire le nœud des prêts."),
        timeline("Blocages E/S et RAM",
                 [(pressure("io", 0.20), "{{node}} · E/S"), (pressure("memory", 0.05), "{{node}} · RAM")],
                 ("Sous le seuil", "Blocage"), 7,
                 "PSI mesure sur trois minutes le temps pendant lequel toutes les tâches sont bloquées. "
                 "Rouge au-delà de 20 % du temps pour les entrées-sorties ou 5 % pour la mémoire. "
                 "Trois mesures sont nécessaires. Le franchissement précède la confirmation de l’alerte."),
        timeline("Services critiques",
                 [(f"({query}) or vector(-1)", name) for query, name in checks],
                 ("OK", "Échec"), 8,
                 "Au moins un pod Ready par service. Comparer le rôle PostgreSQL au Ready du pod correspondant, "
                 "et le pod Metrics Server à la disponibilité de son API vue par les trois contrôleurs. "
                 "Ces contrôles sont indépendants de la santé affichée par Argo CD."),
        timeline("HTTPS par domaine", [(web, "{{host}} · {{endpoint}}")],
                 ("Conforme", "Échec"), 16,
                 "Premier nom du domaine et contrôle web, API, émetteur OIDC ou accès anonyme. "
                 "Un 401 attendu en recette ou sur l’API privée de Grafana est conforme. "
                 "Une réponse 503 est un échec. Le gris indique une absence de résultat de la sonde."),
    ]


def notifications():
    # Une notification peut déclencher plusieurs essais. Les compteurs de
    # requêtes ne sont incrémentés qu'à la fin de chaque tentative.
    def accepted(integration):
        labels = f'{{job="alertmanager",integration="{integration}"}}'
        return (f"sum(alertmanager_notification_requests_total{labels}) - "
                f"sum(alertmanager_notification_requests_failed_total{labels})")

    def hourly(metric, labels):
        return f"sum(increase({metric}{{{labels}}}[1h]))"

    def channels(metric):
        return [(hourly(metric, f'job="alertmanager",integration="{channel}"'), name)
                for channel, name in (("webhook", "ntfy"), ("email", "E-mail"))]

    delivery = [
        ('prometheus_notifications_alertmanagers_discovered{job="prometheus"}', "Découverte"),
        ('up{job="alertmanager"}', "Alertmanager"),
        ('alertmanager_config_last_reload_successful{job="alertmanager"}', "Configuration"),
        ('up{job="ntfy"}', "ntfy"),
        ('probe_success{job="blackbox",namespace="monitoring",endpoint="ntfy"}', "Accès protégé"),
    ]
    return [
        row("Notifications · ntfy et e-mail"),
        {"type": "text", "title": "Recevoir les alertes", "gridPos": {"w": 24, "h": 5},
         "options": {"mode": "markdown", "content": (
             "[Ouvrir comweb-alertes sur ntfy](https://ntfy.web.magellan.fpms.ac.be/comweb-alertes) "
             "avec Authentik (SSO), puis activer Web Push dans ce navigateur.\n\n"
             "[Accès HTTPS](/d/comweb-https/https) · [Authentik](/d/comweb-auth/auth) · "
             "[Supervision](/d/comweb-monitoring/monitoring)")}},
        stat("Acceptées par ntfy", accepted("webhook"), color="blue", mapping={0: "Aucune"},
             desc="Publications acceptées par le serveur ntfy depuis le démarrage d’Alertmanager. "
                  "La réception sur les appareils reste à vérifier."),
        stat("Acceptées par SMTP", accepted("email"), color="blue", mapping={0: "Aucune"},
             desc="Messages acceptés par le relais depuis le démarrage d’Alertmanager. "
                  "Le relais ne confirme pas ici la livraison en boîte de réception."),
        stat("En cache ntfy", 'sum(ntfy_messages_cached_total{job="ntfy"})', color="blue",
             desc="Messages en cache sur l’ensemble du serveur, tous sujets confondus."),
        stat("En file", 'sum(prometheus_notifications_queue_length{job="prometheus"})',
             thresholds=[(1, "orange")], desc="Alertes en attente de transmission à Alertmanager."),
        timeline("Disponibilité de la chaîne d’envoi",
                 [(f"(min({fresh(metric)}) > bool 0) or vector(-1)", name) for metric, name in delivery],
                 ("OK", "Échec"), 7,
                 "Découverte par Prometheus, collecte des deux services, dernier chargement de configuration "
                 "d’Alertmanager et contrôle de la protection du domaine ntfy depuis le cluster."),
        graph("Demandes terminées · 1 h", channels("alertmanager_notification_requests_total"),
              minval=0, desc="Tentatives terminées, y compris les reprises et les échecs. "
                             "Les variations horaires sont estimées entre deux collectes."),
        graph("Demandes en échec · 1 h", channels("alertmanager_notification_requests_failed_total"),
              minval=0, desc="Un nouvel essai peut aboutir après une erreur de transport."),
        graph("Notifications groupées · 1 h", channels("alertmanager_notifications_total"),
              minval=0, desc="Chaque notification peut regrouper plusieurs alertes. "
                             "Le compteur évolue dès le début de l’envoi."),
        graph("Envois abandonnés · 1 h", channels("alertmanager_notifications_failed_total"),
              minval=0, desc="Échecs d’envoi après les tentatives d’Alertmanager, tous motifs confondus. "
                             "Un prochain cycle peut notifier à nouveau ce groupe."),
        graph("Publications ntfy · 1 h", [
            (hourly("ntfy_messages_published_success", 'job="ntfy"'), "Acceptées"),
            (hourly("ntfy_messages_published_failure", 'job="ntfy"'), "Refusées"),
        ], minval=0, desc="Activité globale du serveur ntfy, y compris les publications hors Alertmanager."),
        graph("État dans Alertmanager", [
            (f'sum(alertmanager_alerts{{job="alertmanager",state="{state}"}})', label)
            for state, label in (("active", "Actives"), ("suppressed", "Masquées"), ("unprocessed", "À traiter"))
        ], minval=0, stack=True),
        graph("Prometheus vers Alertmanager · 1 h", [
            (hourly(f"prometheus_notifications_{metric}_total", 'job="prometheus"'), label)
            for metric, label in (("sent", "Envoyées"), ("errors", "En erreur"), ("dropped", "Perdues"))
        ], minval=0, desc="Les compteurs peuvent concerner les mêmes alertes. Ne pas les additionner."),
        graph("Occupation de la file",
              'max(prometheus_notifications_queue_length{job="prometheus"}) / '
              '(max(prometheus_notifications_queue_capacity{job="prometheus"}) > 0)',
              "percentunit", legend="Prometheus", minval=0),
    ]


def alerts():
    def count(state, severity=".*"):
        return (f'sum(ALERTS{{alertstate="{state}",severity=~"{severity}"}}) '
                'or (0 * min(up{job="prometheus"} == 1))')

    return board("comweb-alerts", "Alertes et contrôles",
                 "Incidents confirmés par Prometheus et suivi des notifications par ntfy et e-mail.", [
        stat("Critiques", count("firing", "critique"), w=5, **FAULT),
        stat("Avertissements", count("firing", "avertissement"), w=5, thresholds=[(1, "orange")]),
        stat("En attente", count("pending"), w=4, color="blue", desc="Alertes en attente de confirmation."),
        stat("Cibles injoignables", "sum(1 - up)", w=5, **FAULT),
        stat("Sondes en échec", f"sum(1 - ({PROBES}))", w=5, **FAULT),
        table("Incidents en cours et en attente",
              'ALERTS or on() label_replace((0 * min(up{job="prometheus"} == 1)), '
              '"alertname", "Aucune alerte", "job", ".*")', h=7,
              columns={"alertname": "Règle", "severity": "Niveau", "alertstate": "État", "job": "Collecteur",
                       "instance": "Cible", "namespace": "Espace", "pod": "Pod", "node": "Nœud", "name": "Application",
                       "deployment": "Déploiement", "persistentvolumeclaim": "Volume"}),
        *notifications(),
        *incident_history(),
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
              "none", w=24, max_points=180,
              desc="L’agrégat pertinent dépend de la métrique sélectionnée. L’unité reste celle de l’exporteur."),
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
