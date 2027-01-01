"""Vues Grafana des services partagés de la Commission Web."""

from boards import board, graph, row, stat, table, var


def p95(metric, by=""):
    labels = "le, " + by if by else "le"
    return f"histogram_quantile(0.95, sum by ({labels}) (rate({metric}[$__rate_interval])))"


def resources(selector, group="pod"):
    containers = '{container!="",container!="POD",' + selector + '}'
    legend = "{{" + group + "}}"
    return [
        graph("Processeur · cœurs utilisés",
              f"sum by ({group}) (rate(container_cpu_usage_seconds_total{containers}[$__rate_interval]))",
              "cores", legend=legend, minval=0),
        graph("Mémoire de travail",
              f"sum by ({group}) (container_memory_working_set_bytes{containers})",
              "bytes", legend=legend, minval=0),
    ]


def probe(namespace):
    target = f'{{job="blackbox",namespace="{namespace}"}}'
    checks = {
        "authentik": "Disponibilité du SSO et émetteur OIDC du client Grafana.",
        "monitoring": "Santé de Grafana et refus d’accès à la recherche sans session.",
        "argocd": "Disponibilité du serveur Argo CD.",
    }
    return stat("Sondes HTTPS",
                f"min by (endpoint) (probe_success{target} or (0 * up{target}))",
                legend="{{endpoint}}",
                color="red", thresholds=[(1, "green")], mapping={0: "Échec", 1: "OK"},
                desc=checks[namespace] + " Test depuis le cluster avec validation du certificat.")


def databases():
    db = '{datname=~"${base:regex}",datname!=""}'
    hits = f"sum by (datname) (rate(cnpg_pg_stat_database_blks_hit{db}[$__rate_interval]))"
    reads = f"sum by (datname) (rate(cnpg_pg_stat_database_blks_read{db}[$__rate_interval]))"
    mysql = 'namespace=~"site-actif-(dev|main)",pod=~"mysql-.+"'
    return board("comweb-db", "PostgreSQL et MySQL",
                 "Réplication et charge de CloudNativePG, puis santé des deux MySQL de Site Actif.", [
        row("CloudNativePG · disponibilité des trois instances"),
        stat("PostgreSQL disponibles", "sum(cnpg_collector_up)",
             color="red", thresholds=[(2, "orange"), (3, "green")]),
        stat("Primaires", "sum(cnpg_pg_replication_in_recovery == bool 0)",
             color="red", thresholds=[(1, "green"), (2, "red")]),
        stat("Réplicas connectés", "max(cnpg_pg_replication_streaming_replicas)",
             color="red", thresholds=[(1, "orange"), (2, "green")]),
        stat("Retard maximal", "max(cnpg_pg_replication_lag)", "s",
             color="green", thresholds=[(10, "orange"), (60, "red")]),
        graph("Rôle des instances", "1 - cnpg_pg_replication_in_recovery",
              legend="{{pod}}", minval=0, maxval=1, desc="1 désigne le primaire et 0 un réplica."),
        graph("Retard de réplication", "cnpg_pg_replication_lag", "s",
              legend="{{pod}}", minval=0),
        row("Journal de transactions et sauvegardes déclarées par CNPG"),
        stat("Sauvegarde référencée", "max(cnpg_collector_last_available_backup_timestamp) > bool 0",
             color="orange", thresholds=[(1, "green")], mapping={0: "Inconnue", 1: "Oui"},
             desc="Cet indicateur historique de CNPG ignore les copies externes. Il ne valide aucune restauration."),
        stat("Échec plus récent", "max(cnpg_collector_last_failed_backup_timestamp) > bool "
             "max(cnpg_collector_last_available_backup_timestamp)",
             mapping={0: "Aucun signalé", 1: "Oui"}, color="blue", thresholds=[(1, "red")],
             desc="Compare les horodatages connus de CNPG. Deux horodatages nuls ne prouvent aucun succès."),
        stat("Sessions en attente", "sum(cnpg_backends_waiting_total)",
             color="green", thresholds=[(1, "orange")]),
        stat("Taille WAL maximale", 'max(cnpg_collector_pg_wal{value="size"})', "bytes"),
        graph("Production de WAL", "rate(cnpg_collector_wal_bytes[$__rate_interval])",
              "Bps", legend="{{pod}}", desc="Compteur cumulatif depuis la remise à zéro des statistiques."),
        graph("Espace occupé par les segments WAL", 'cnpg_collector_pg_wal{value="size"}',
              "bytes", legend="{{pod}}"),
        row("Bases PostgreSQL · filtre par base"),
        graph("Espace occupé par base", f"max by (datname) (cnpg_pg_database_size_bytes{db})",
              "bytes", legend="{{datname}}", stack=True,
              desc="Maximum des copies d’une même base pour éviter de compter plusieurs fois les réplicas."),
        graph("Transactions validées",
              f"sum by (datname) (rate(cnpg_pg_stat_database_xact_commit{db}[$__rate_interval]))",
              "ops", legend="{{datname}}"),
        graph("Transactions annulées",
              f"sum by (datname) (rate(cnpg_pg_stat_database_xact_rollback{db}[$__rate_interval]))",
              "ops", legend="{{datname}}"),
        graph("Interblocages sur une heure",
              f"sum by (datname) (increase(cnpg_pg_stat_database_deadlocks{db}[1h]))",
              legend="{{datname}}", minval=0),
        graph("Blocs lus depuis le cache PostgreSQL", f"{hits} / ({hits} + {reads})",
              "percentunit", legend="{{datname}}", minval=0, maxval=1,
              desc="Part des lectures servies par les buffers PostgreSQL. Sans lecture, le ratio est indéfini."),
        graph("Écritures de fichiers temporaires",
              f"sum by (datname) (rate(cnpg_pg_stat_database_temp_bytes{db}[$__rate_interval]))",
              "Bps", legend="{{datname}}"),
        row("Ressources des instances PostgreSQL"),
        *resources('namespace="comweb-db",container="postgres"'),
        row("Site Actif · MySQL par environnement"),
        graph("Conteneurs MySQL prêts", f'sum by (namespace) (kube_pod_container_status_ready{{{mysql},container="mysql"}})',
              legend="{{namespace}}", minval=0,
              desc="La sonde Kubernetes vérifie le conteneur. Aucun identifiant SQL n’est fourni à Prometheus."),
        graph("Redémarrages de MySQL sur une heure",
              f'sum by (namespace) (increase(kube_pod_container_status_restarts_total{{{mysql},container="mysql"}}[1h]))',
              legend="{{namespace}}", minval=0),
        *resources(mysql, "namespace"),
    ], variables=[var("base", "Base PostgreSQL", "label_values(cnpg_pg_database_size_bytes, datname)")],
                 tags=["postgresql", "mysql", "cnpg"])


def gitops():
    selected = 'name=~"${application:regex}"'
    total = f"sum(argocd_app_info{{{selected}}})"
    return board("comweb-argo", "Argo CD · déploiements",
                 "État souhaité, santé des applications et délais de réconciliation du cluster.", [
        row("Applications sélectionnées"),
        stat("Applications", total),
        stat("Hors synchronisation",
             f'sum(argocd_app_info{{{selected},sync_status!="Synced"}}) or (0 * {total})',
             color="green", thresholds=[(1, "orange")], desc="Inclut les états inconnus."),
        stat("Santé à vérifier",
             f'sum(argocd_app_info{{{selected},health_status!="Healthy"}}) or (0 * {total})',
             color="green", thresholds=[(1, "orange")], desc="Inclut les déploiements en cours."),
        stat("Objets orphelins", f"sum(argocd_app_orphaned_resources_count{{{selected}}})",
             color="green", thresholds=[(1, "orange")]),
        table("État courant par application",
              f"max by (name, project, dest_namespace, sync_status, health_status, autosync_enabled) "
              f"(argocd_app_info{{{selected}}})",
              columns={"name": "Application", "project": "Projet", "dest_namespace": "Destination",
                       "sync_status": "Synchronisation", "health_status": "Santé", "autosync_enabled": "Automatique"},
              h=11),
        graph("Synchronisations sur une heure",
              f"sum by (phase) (increase(argocd_app_sync_total{{{selected}}}[1h]))",
              legend="{{phase}}", minval=0,
              desc="Les compteurs concernent les applications ayant déjà lancé une synchronisation."),
        graph("Santé au fil du temps", f"sum by (health_status) (argocd_app_info{{{selected}}})",
              legend="{{health_status}}", stack=True),
        row("Contrôleur, dépôts et cache · toutes les applications"),
        probe("argocd"),
        stat("Connexion au cluster", "min(argocd_cluster_connection_status)",
             color="red", thresholds=[(1, "green")], mapping={0: "Échec", 1: "OK"}),
        stat("Âge du cache", "max(argocd_cluster_cache_age_seconds)", "s",
             desc="Temps écoulé depuis la reconstruction du cache des objets du cluster."),
        stat("En attente du dépôt", "sum(argocd_repo_pending_request_total)",
             desc="Nombre de requêtes qui attendent actuellement le verrou d’un dépôt."),
        graph("Réconciliation · p95", p95("argocd_app_reconcile_bucket"), "s", legend="Application"),
        graph("Opérations Git · p95", p95("argocd_git_request_duration_seconds_bucket", "request_type"),
              "s", legend="{{request_type}}"),
        graph("Appels Git", "sum by (request_type) (rate(argocd_git_request_total[$__rate_interval]))",
              "reqps", legend="{{request_type}}"),
        graph("Appels Redis", [
            ('sum(rate(argocd_redis_request_total{failed="false"}[$__rate_interval]))', "Réussis"),
            ('sum(rate(argocd_redis_request_total{failed="true"}[$__rate_interval]))', "Échecs"),
        ], "reqps"),
        *resources('namespace="argocd"'),
    ], variables=[var("application", "Application", "label_values(argocd_app_info, name)")], tags=["gitops", "argocd"])


def edge():
    route = 'app_namespace=~"${route:regex}",app_namespace!=""'
    services = f"traefik_service_requests_total{{{route}}}"
    daemons = 'daemonset=~"traefik|metallb-(speaker|frr-k8s)|kube-router|kube-proxy|konnectivity-agent"'
    return board("comweb-edge", "Passerelle et routage",
                 "Des connexions Traefik aux démons réseau de chaque nœud, en passant par les routes des services.", [
        row("Traefik · toutes les entrées"),
        stat("Instances collectées", 'sum(up{job="traefik"})',
             color="red", thresholds=[(2, "orange"), (3, "green")]),
        stat("Connexions ouvertes", "sum(traefik_open_connections)"),
        stat("Requêtes reçues", "sum(rate(traefik_entrypoint_requests_total[$__rate_interval]))", "reqps"),
        stat("Adresses attribuées", 'count(kube_service_status_load_balancer_ingress{namespace="traefik",service="traefik"}) '
             'or (0 * sum(kube_service_info{namespace="traefik",service="traefik"}))',
             color="red", thresholds=[(1, "green")],
             desc="Nombre d’entrées annoncées par Kubernetes pour le service de la passerelle. "
                  "La connectivité réelle est vérifiée par les sondes HTTPS."),
        graph("Réponses de la passerelle par code",
              "sum by (code) (rate(traefik_entrypoint_requests_total[$__rate_interval]))",
              "reqps", legend="HTTP {{code}}", stack=True,
              desc="Inclut les refus avant transmission aux services. Les recettes protégées attendent des 401."),
        graph("Connexions par point d’entrée", "sum by (entrypoint) (traefik_open_connections)",
              legend="{{entrypoint}}", minval=0),
        row("Services derrière la passerelle · filtre par destination"),
        graph("Débit de requêtes", f"sum by (app_namespace) (rate({services}[$__rate_interval]))",
              "reqps", legend="{{app_namespace}}", minval=0),
        graph("Temps de réponse · p95",
              p95(f"traefik_service_request_duration_seconds_bucket{{{route}}}", "app_namespace"),
              "s", legend="{{app_namespace}}", minval=0,
              desc="Le percentile reste indéfini lorsqu’un service n’a reçu aucune requête dans la fenêtre."),
        graph("Réponses par code HTTP", f"sum by (code) (rate({services}[$__rate_interval]))",
              "reqps", legend="HTTP {{code}}", stack=True),
        graph("Volume des réponses",
              f"sum by (app_namespace) (rate(traefik_service_responses_bytes_total{{{route}}}[$__rate_interval]))",
              "Bps", legend="{{app_namespace}}", minval=0),
        table("Répartition des réponses sur une heure",
              f"sort_desc(sum by (app_namespace, code) (increase({services}[1h])))",
              columns={"app_namespace": "Destination", "code": "HTTP", "Value": "Requêtes estimées"},
              desc="Les compteurs sont extrapolés aux limites de l’heure par Prometheus."),
        row("MetalLB, FRR et réseau Kubernetes"),
        graph("Démons prêts par rapport aux nœuds attendus",
              f"kube_daemonset_status_number_ready{{{daemons}}} / (kube_daemonset_status_desired_number_scheduled{{{daemons}}} > 0)",
              "percentunit", legend="{{daemonset}}", minval=0, maxval=1,
              desc="État des DaemonSets Kubernetes, sans présumer de la santé des sessions BGP."),
        graph("Contrôleurs MetalLB disponibles",
              'kube_deployment_status_replicas_available{namespace="metallb-system"}',
              legend="{{deployment}}", minval=0),
        graph("Dernier chargement de configuration Traefik",
              "time() - traefik_config_last_reload_success", "s", legend="{{pod}}",
              desc="Temps écoulé depuis le dernier succès. Une configuration stable peut rester longtemps inchangée."),
        graph("Redémarrages des composants réseau sur une heure",
              'sum by (container) (increase(kube_pod_container_status_restarts_total{'
              'namespace=~"metallb-system|traefik|kube-system",pod=~"metallb-.+|traefik-.+|kube-(router|proxy)-.+|konnectivity-agent-.+"}[1h]))',
              legend="{{container}}", minval=0),
        *resources('namespace=~"metallb-system|traefik|kube-system",pod=~"metallb-.+|traefik-.+|kube-(router|proxy)-.+|konnectivity-agent-.+"',
                   "container"),
    ], variables=[var("route", "Destination", "label_values(traefik_service_requests_total, app_namespace)")],
                 tags=["traefik", "metallb", "réseau"])


def authentik():
    http = "django_http_responses_total_by_status_total"
    responses = f"sum(rate({http}[$__rate_interval]))"
    tasks = "sum(rate(authentik_tasks_total[$__rate_interval]))"
    return board("comweb-auth", "Authentik · connexion et tâches",
                 "Disponibilité du SSO, requêtes Django, exécution des tâches et dépendance à PostgreSQL.", [
        row("Disponibilité du service d’identité"),
        probe("authentik"),
        stat("Serveurs prêts", 'sum(kube_deployment_status_replicas_available{namespace="authentik",deployment="authentik-server"})',
             color="red", thresholds=[(1, "green")]),
        stat("Workers prêts", 'sum(kube_deployment_status_replicas_available{namespace="authentik",deployment="authentik-worker"})',
             color="red", thresholds=[(1, "green")]),
        stat("Part des erreurs 5xx",
             f'(sum(rate({http}{{status=~"5.."}}[$__rate_interval])) or (0 * {responses})) / ({responses} > 0)',
             "percentunit", color="green", thresholds=[(0.01, "orange"), (0.05, "red")],
             desc="Réponses HTTP Django sur la fenêtre courante. Sans trafic le ratio est indéfini."),
        graph("Réponses Django", f"sum by (status) (rate({http}[$__rate_interval]))",
              "reqps", legend="HTTP {{status}}", stack=True,
              desc="Toutes les requêtes Django sont comptées, y compris les sondes et les appels internes. "
                   "Un code 401 ou 403 ne mesure pas à lui seul un échec de connexion."),
        graph("Durée HTTP avec middlewares · p95",
              p95("django_http_requests_latency_including_middlewares_seconds_bucket"),
              "s", legend="Django", minval=0),
        row("Traitements en arrière-plan"),
        graph("Tâches terminées", "sum by (queue_name) (rate(authentik_tasks_total[$__rate_interval]))",
              "ops", legend="{{queue_name}}", minval=0),
        graph("Exécutions simultanées", "sum by (queue_name) (authentik_tasks_in_progress)",
              legend="{{queue_name}}", minval=0),
        graph("Erreurs et nouvelles tentatives", [
            (f"sum(rate(authentik_tasks_errors_total[$__rate_interval])) or (0 * {tasks})", "Erreurs"),
            (f"sum(rate(authentik_tasks_retries_total[$__rate_interval])) or (0 * {tasks})", "Nouvelles tentatives"),
        ], "ops", minval=0, desc="Ces compteurs peuvent concerner une même tâche."),
        graph("Tâches les plus actives",
              "topk(6, sum by (actor_name) (rate(authentik_tasks_total[$__rate_interval])))",
              "ops", legend="{{actor_name}}", minval=0),
        row("Accès à PostgreSQL et ressources par pod"),
        graph("Exécutions SQL", "sum by (pod) (rate(django_db_execute_total[$__rate_interval]))",
              "ops", legend="{{pod}}", minval=0),
        graph("Durée des requêtes SQL · p95", p95("django_db_query_duration_seconds_bucket", "pod"),
              "s", legend="{{pod}}", minval=0),
        *resources('namespace="authentik",pod=~"authentik-(server|worker)-.+"'),
    ], tags=["authentik", "oidc"])


def monitoring():
    # Compter les passages réellement observés. L'API est collectée deux fois
    # moins souvent que les autres cibles et fournit davantage de séries.
    scraped = "sum_over_time(scrape_samples_scraped[10m])"
    kept = "sum_over_time(scrape_samples_post_metric_relabeling[10m])"
    # Les compteurs de connexion apparaissent au premier événement. Garder
    # l'absence de mesure quand la collecte elle-même ne fonctionne plus.
    grafana_zero = '0 * min(up{job="grafana"} == 1)'
    oidc = '{job="grafana",client="auth.client.generic_oauth"}'
    session = '{job="grafana",client="auth.client.session"}'
    blocks = "prometheus_tsdb_storage_blocks_bytes"
    wal = "prometheus_tsdb_wal_storage_size_bytes"
    head = "prometheus_tsdb_head_chunks_storage_size_bytes"
    size = f"({blocks} + {wal} + {head})"
    return board("comweb-monitoring", "Supervision · collecte et stockage",
                 "Contrôle des cibles, poids de la collecte, rétention effective et ressources des outils de supervision.", [
        row("Chaîne de collecte et de consultation"),
        stat("Cibles suivies", "count(up)"),
        stat("Collectes en échec", "sum(1 - up)", color="green", thresholds=[(1, "red")],
             desc="Une cible disparue de la découverte ne figure plus dans ce total. "
                  "Pour les sondes HTTPS, vérifier aussi le résultat du contrôle de la page."),
        stat("Configuration Prometheus", "min(prometheus_config_last_reload_successful)",
             color="red", thresholds=[(1, "green")], mapping={0: "Rejetée", 1: "Chargée"}),
        probe("monitoring"),
        table("Cibles joignables par collecte",
              "sort(sum by (job) (up) / count by (job) (up))", unit="percentunit", w=10, h=10,
              columns={"job": "Collecte", "Value": "Joignables"}),
        graph("Durée maximale par collecte", "max by (job) (scrape_duration_seconds)",
              "s", legend="{{job}}", minval=0, w=14, h=10),
        row("Cardinalité et volume de collecte"),
        stat("Séries en mémoire", "prometheus_tsdb_head_series"),
        stat("Échantillons ingérés", "sum(rate(prometheus_tsdb_head_samples_appended_total[$__rate_interval]))", "ops"),
        stat("Part filtrée sur 10 min", f"1 - sum({kept}) / (sum({scraped}) > 0)",
             "percentunit", color="blue",
             desc="Part des échantillons écartés avant stockage, sur les passages observés en dix minutes. "
                  "Cette proportion ne mesure pas le gain en octets après compression."),
        stat("Limite dépassée sur 1 h", "increase(prometheus_target_scrapes_exceeded_sample_limit_total[1h])",
             color="green", thresholds=[(1, "red")],
             desc="Les collectes qui dépassent leur limite d’échantillons échouent entièrement."),
        graph("Échantillons sur 10 min", [
            (f"sum({scraped})", "Proposés"),
            (f"sum({kept})", "Conservés"),
        ], minval=0, desc="Fenêtre glissante. Les dix premières minutes après le démarrage peuvent être incomplètes."),
        graph("Échantillons conservés par collecteur sur 10 min", f"sum by (job) ({kept})",
              legend="{{job}}", stack=True, minval=0),
        graph("Nouvelles séries au dernier passage", "sum by (job) (scrape_series_added)",
              legend="{{job}}", minval=0,
              desc="Estimation par cible. Les recréations de pods peuvent augmenter le nombre de séries."),
        graph("Séries et fragments en mémoire", [
            ("prometheus_tsdb_head_series", "Séries"),
            ("prometheus_tsdb_head_chunks", "Fragments"),
        ], minval=0),
        row("Stockage local de Prometheus"),
        stat("Données mesurées", size, "bytes",
             desc="Somme des blocs, du journal WAL et des fragments actifs sur disque. "
                  "Le volume peut aussi contenir des fichiers de travail et des données en cours de compactage."),
        stat("Limite de rétention", "prometheus_tsdb_retention_limit_bytes", "bytes"),
        stat("Historique disponible", "time() - (prometheus_tsdb_lowest_timestamp_seconds <= time())", "s",
             desc="Temps écoulé depuis le point le plus ancien. Des intervalles peuvent manquer."),
        stat("Échecs de compactage sur 1 h", "increase(prometheus_tsdb_compactions_failed_total[1h])",
             color="green", thresholds=[(1, "red")]),
        graph("Répartition de l’espace", [(blocks, "Blocs"), (head, "Fragments actifs"), (wal, "WAL")],
              "bytes", stack=True, minval=0),
        graph("Occupation de la limite de rétention", f"{size} / (prometheus_tsdb_retention_limit_bytes > 0)",
              "percentunit", legend="Données mesurées", minval=0,
              desc="La limite règle la suppression des blocs anciens. Le WAL et les fragments actifs "
                   "peuvent encore croître même après le retrait des blocs."),
        stat("Rétention configurée", "prometheus_tsdb_retention_limit_seconds", "s",
             desc="Le premier seuil atteint, durée ou taille, déclenche le retrait des anciens blocs."),
        stat("Retraits par ancienneté sur 24 h", "increase(prometheus_tsdb_time_retentions_total[24h])",
             color="blue", desc="Nombre estimé de déclenchements du seuil de durée."),
        stat("Retraits par taille sur 24 h", "increase(prometheus_tsdb_size_retentions_total[24h])",
             color="blue", thresholds=[(1, "orange")], desc="Le budget disque peut réduire l’historique disponible."),
        stat("Échecs d’écriture WAL sur 1 h", "increase(prometheus_tsdb_wal_writes_failed_total[1h])",
             color="green", thresholds=[(1, "red")]),
        row("Grafana, Prometheus et exporteurs"),
        stat("Collecte Grafana", 'min(up{job="grafana"})',
             color="red", thresholds=[(1, "green")], mapping={0: "Échec", 1: "OK"}),
        stat("Tableaux de bord Grafana", "sum(grafana_stat_totals_dashboard)", color="blue"),
        stat("Comptes actifs · 30 j", "sum(grafana_stat_active_users)", color="blue",
             desc="Comptes actifs sur 30 jours, limités à la durée de vie de la base temporaire du pod."),
        stat("Trafic vers Grafana",
             'sum(rate(traefik_service_requests_total{app_namespace="monitoring"}[$__rate_interval]))', "reqps"),
        row("Accès à Grafana"),
        stat("Lecteurs actifs", "sum(grafana_stat_totals_active_viewers)", color="blue"),
        stat("Éditeurs actifs", "sum(grafana_stat_totals_active_editors)", color="blue"),
        stat("Administrateurs actifs", "sum(grafana_stat_totals_active_admins)", thresholds=[(1, "red")],
             desc="Aucun groupe Authentik ne reçoit le rôle Admin."),
        stat("Tableaux publics", "sum(grafana_stat_totals_public_dashboard)", thresholds=[(1, "red")]),
        graph("Connexions OIDC depuis le démarrage de Grafana", [
            (f"sum(grafana_authn_authn_successful_login_total{oidc}) or ({grafana_zero})", "Réussies"),
            (f"sum(grafana_authn_authn_failed_login_total{oidc}) or ({grafana_zero})", "Refusées par Grafana"),
        ], minval=0, desc="Compteurs réinitialisés au redémarrage. Les refus par Authentik avant le retour "
                        "dans Grafana ne figurent pas dans les refus de Grafana."),
        graph("Requêtes authentifiées par session Grafana",
              f"sum(rate(grafana_authn_authn_successful_authentication_total{session}[$__rate_interval])) "
              f"or ({grafana_zero})", "reqps", legend="Requêtes", minval=0,
              desc="Plusieurs requêtes peuvent provenir d’une même session. Aucun identifiant n’est collecté."),
        graph("Requêtes Prometheus simultanées", "prometheus_engine_queries",
              legend="Requêtes en cours ou en attente", minval=0),
        graph("Durée depuis le démarrage", 'time() - process_start_time_seconds{job=~"grafana|prometheus"}',
              "s", legend="{{job}}", minval=0),
        graph("Mémoire des processus", 'process_resident_memory_bytes{job=~"grafana|prometheus"}',
              "bytes", legend="{{job}}", minval=0),
        graph("Allocations du tas Go", 'go_memstats_heap_alloc_bytes{job=~"grafana|prometheus"}',
              "bytes", legend="{{job}}", minval=0),
        *resources('namespace="monitoring"', "container"),
    ], tags=["prometheus", "grafana", "supervision"])


def operators():
    condition = 'sealed_secrets_controller_condition_info{condition="Synced"}'
    storage = 'namespace=~"local-path-storage|csi-s3"'
    selected = 'namespace=~"local-path-storage|csi-s3|cnpg-system|sealed-secrets"'
    return board("comweb-ops", "Opérateurs et provisionnement",
                 "Synchronisation des SealedSecrets, réconciliation CNPG et disponibilité des pilotes de stockage.", [
        row("Sealed Secrets · état remonté par le contrôleur"),
        stat("Contrôleur collecté", 'min(up{job="sealed-secrets"})',
             color="red", thresholds=[(1, "green")], mapping={0: "Échec", 1: "OK"}),
        stat("Objets synchronisés", f"sum({condition} == bool 1)"),
        stat("À vérifier", f"sum({condition} < bool 1)", color="green", thresholds=[(1, "orange")],
             desc="Inclut les conditions fausses et celles dont l’état est inconnu."),
        stat("Déchiffrements sur 1 h", "sum(increase(sealed_secrets_controller_unseal_requests_total[1h]))",
             desc="Nombre estimé de tentatives de déchiffrement du contrôleur."),
        table("Objets suivis par namespace", f"sort_desc(count by (exported_namespace) ({condition}))",
              w=10, columns={"exported_namespace": "Namespace", "Value": "Objets"}),
        graph("Objets non synchronisés", f"sum by (exported_namespace) ({condition} < bool 1)",
              legend="{{exported_namespace}}", minval=0, w=14),
        graph("Appels HTTP sur une heure",
              "sum by (code) (increase(sealed_secrets_controller_http_requests_total[1h]))",
              legend="HTTP {{code}}", minval=0),
        graph("Évolution du nombre de SealedSecrets", f"count({condition})", legend="Objets", minval=0),
        row("CloudNativePG · opérateur du cluster PostgreSQL"),
        graph("Résultats de réconciliation",
              'sum by (result) (rate(controller_runtime_reconcile_total{job="cnpg-operator"}[$__rate_interval]))',
              "ops", legend="{{result}}", minval=0),
        graph("Erreurs par contrôleur sur une heure",
              'sum by (controller) (increase(controller_runtime_reconcile_errors_total{job="cnpg-operator"}[1h]))',
              legend="{{controller}}", minval=0),
        row("Stockage local et CSI S3"),
        stat("Provisionneur local",
             'sum(kube_deployment_status_replicas_available{namespace="local-path-storage",deployment="local-path-provisioner"})',
             color="red", thresholds=[(1, "green")]),
        stat("Provisionneur S3",
             'sum(kube_statefulset_status_replicas_ready{namespace="csi-s3",statefulset="csi-s3-provisioner"})',
             color="red", thresholds=[(1, "green")]),
        stat("Pilotes CSI prêts", 'sum(kube_daemonset_status_number_ready{namespace="csi-s3",daemonset="csi-s3"})'),
        stat("Pilotes CSI manquants",
             'sum(kube_daemonset_status_desired_number_scheduled{namespace="csi-s3",daemonset="csi-s3"} '
             '- kube_daemonset_status_number_ready{namespace="csi-s3",daemonset="csi-s3"})',
             color="green", thresholds=[(1, "red")]),
        graph("Pods prêts", f'sum by (namespace) (kube_pod_status_ready{{{storage},condition="true"}})',
              legend="{{namespace}}", minval=0,
              desc="Une sonde de pod ne démontre ni l’accès au contenu d’un volume ni sa capacité de restauration."),
        graph("Redémarrages des pilotes sur une heure",
              f"sum by (container) (increase(kube_pod_container_status_restarts_total{{{storage}}}[1h]))",
              legend="{{container}}", minval=0),
        row("Ressources de tous les opérateurs"),
        *resources(selected, "namespace"),
    ], tags=["sealed-secrets", "cnpg", "stockage"])


def dashboards():
    yield databases()
    yield gitops()
    yield edge()
    yield authentik()
    yield monitoring()
    yield operators()
