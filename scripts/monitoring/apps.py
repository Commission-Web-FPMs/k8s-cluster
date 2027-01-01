"""Vues par service et suivi HTTPS depuis le cluster de la Commission."""

from boards import board, choice, graph, row, stat, table, var


OK = dict(color="red", thresholds=[(1, "green")])
STATUS = dict(**OK, mapping={0: "Échec", 1: "OK"})
CERT = dict(color="red", thresholds=[(7, "orange"), (21, "green")])
NS = "{{namespace}}"
COMPONENT = "{{namespace}} · {{container}}"
DOMAIN = "{{instance}} · {{endpoint}}"
ROUTE = "{{app_namespace}}"
RATE = "[$__rate_interval]"


def _probe_state(selector):
    # Une sonde injoignable laisse parfois uniquement la série up.
    return f'probe_success{{{selector}}} or on(namespace, instance, endpoint) (0 * up{{{selector}}})'


def _https():
    p = 'job="blackbox",instance=~"$domain",endpoint=~"$endpoint"'
    expiry = f'(min by (instance) (probe_ssl_earliest_cert_expiry{{{p}}}) - time()) / 86400'
    observed = f'sum_over_time(probe_success{{{p}}}[24h])'
    attempts = f'count_over_time(up{{{p}}}[24h])'
    return board(
        "comweb-https", "Domaines et certificats",
        "Sondes HTTPS sans identifiants depuis le cluster. Une réponse 401 est attendue "
        "pour les entrées de recette protégées. Les mesures ne couvrent pas les sessions privées.",
        [
            row("Couverture des domaines"),
            stat("Domaines suivis", f'count(count by (instance) (up{{{p}}}))', color="blue"),
            stat("Sondes en échec", f'sum(1 - ({_probe_state(p)}))', thresholds=[(1, "red")],
                 desc="Inclut les sondes sans résultat lorsque le collecteur ne répond pas."),
            stat("Réussite sur 24 h", f'sum({observed} or (0 * {attempts})) / sum({attempts})',
                 "percentunit", color="red", thresholds=[(0.99, "orange"), (0.999, "green")],
                 desc="Part des contrôles réussis parmi les tentatives enregistrées. "
                      "Les arrêts de Prometheus ne produisent aucune tentative."),
            stat("Prochaine expiration", f'min({expiry})', "d", **CERT,
                 desc="Certificat de la chaîne le plus proche de son échéance parmi les mesures disponibles."),
            row("Statut public et validité TLS"),
            table("Code reçu et contrôle attendu",
                  f'max by (instance, endpoint, module) (probe_http_status_code{{{p}}})', w=14, h=12,
                  columns={"instance": "Domaine", "endpoint": "Sonde", "module": "Contrôle", "Value": "HTTP"},
                  desc="Le module indique le code attendu et, pour les réponses JSON, le contrôle du contenu. "
                       "Zéro indique une absence de réponse HTTP. "
                       "Une ligne absente peut signaler une perte de collecte."),
            table("Jours avant expiration", f'sort({expiry})', unit="d", w=10, h=12,
                  columns={"instance": "Domaine", "Value": "Reste"},
                  desc="Les connexions qui échouent avant TLS peuvent ne pas exposer d’échéance."),
            graph("Résultat de chaque contrôle", _probe_state(p), legend=DOMAIN, minval=0, maxval=1,
                  desc="Un indique que la connexion HTTPS, le code et les contrôles du contenu sont conformes."),
            graph("Réussite par domaine sur une heure",
                  f'sum by (instance) (sum_over_time(probe_success{{{p}}}[1h]) or '
                  f'(0 * count_over_time(up{{{p}}}[1h]))) / sum by (instance) (count_over_time(up{{{p}}}[1h]))',
                  "percentunit", legend="{{instance}}", minval=0, maxval=1),
            row("Temps de réponse et poids des pages"),
            graph("Durée de bout en bout", f'probe_duration_seconds{{{p}}}', "s", legend=DOMAIN, minval=0),
            graph("Décomposition du délai moyen",
                  f'avg by (phase) (probe_http_duration_seconds{{{p}}})', "s",
                  legend="{{phase}}", stack=True, minval=0,
                  desc="Filtrer par domaine et sonde pour isoler DNS, connexion, TLS, traitement et transfert."),
            graph("Délai au 95ᵉ percentile sur 30 min",
                  f'quantile_over_time(0.95, probe_duration_seconds{{{p}}}[30m])', "s",
                  legend=DOMAIN, minval=0),
            graph("Poids de la réponse décompressée", f'probe_http_uncompressed_body_length{{{p}}}',
                  "bytes", legend=DOMAIN, minval=0,
                  desc="Corps lu par la sonde, hors ressources liées. Un refus 401 peut aussi contenir une page."),
        ],
        variables=[var("domain", "Domaine", 'label_values(up{job="blackbox"}, instance)'),
                   var("endpoint", "Sonde", 'label_values(up{job="blackbox",instance=~"$domain"}, endpoint)')],
        tags=["https", "applications"],
    )


def _traffic(route):
    def per_second(metric, labels="app_namespace"):
        return f'sum by ({labels}) (rate(traefik_service_{metric}{{{route}}}{RATE}))'

    routed = ("Seules les requêtes transmises à un service par Traefik apparaissent ici. "
              "Un refus avant le service, dont la protection de recette, peut ne laisser aucune série.")
    requests = per_second("requests_total")
    duration = per_second("request_duration_seconds_sum")
    count = per_second("request_duration_seconds_count")
    buckets = per_second("request_duration_seconds_bucket", "app_namespace, le")
    errors = f'sum by (app_namespace) (rate(traefik_service_requests_total{{{route},code=~"5.."}}{RATE}))'
    sent = per_second("responses_bytes_total")
    return [
        row("Trafic transmis par Traefik"),
        graph("Requêtes par code HTTP", per_second("requests_total", "app_namespace, code"), "reqps",
              legend=ROUTE + " · {{code}}", minval=0, desc=routed),
        graph("Délai moyen côté service", f'{duration} / ({count} > 0)', "s",
              legend=ROUTE, minval=0, desc=routed),
        graph("Part des erreurs HTTP 5xx", f'({errors} or (0 * {requests})) / ({requests} > 0)',
              "percentunit", legend=ROUTE, minval=0, maxval=1, desc=routed),
        graph("Délai côté service · 95ᵉ percentile",
              f'histogram_quantile(0.95, {buckets}) and on(app_namespace) ({count} > 0)',
              "s", legend=ROUTE, minval=0, desc=routed),
        graph("Débit HTTP", [(per_second("requests_bytes_total"), ROUTE + " · requêtes"),
                             (sent, ROUTE + " · réponses")], "Bps", minval=0, desc=routed),
        graph("Poids moyen par réponse", f'{sent} / ({requests} > 0)', "bytes",
              legend=ROUTE, minval=0, desc=routed),
    ]


def _workloads(ns, destination, components):
    c = f'{ns},container=~"{components}"'
    active = f'kube_pod_status_phase{{{ns},phase=~"Running|Pending"}} == 1'
    # Sur un nœud injoignable un conteneur peut encore signaler Ready
    # alors que son pod est déjà retiré du trafic par Kubernetes.
    pod_ready = f'kube_pod_status_ready{{{ns},condition="true"}}'
    return [
        row("Disponibilité et consommation des composants"),
        table("État déclaré par Argo CD",
              f'max by (name, sync_status, health_status, autosync_enabled) '
              f'(argocd_app_info{{{destination}}})',
              w=12, h=7, columns={"name": "Application", "sync_status": "Synchro",
                                  "health_status": "Santé", "autosync_enabled": "Auto."},
              desc="Comparer l’état de synchronisation GitOps aux sondes et aux réplicas observés."),
        table("Composants dans des pods prêts par nœud",
              f'sum by (namespace, container, node) ((kube_pod_container_status_ready{{{c}}} '
              f'and on (namespace, pod) ({active})) * on(namespace, pod) group_left() {pod_ready} '
              f'* on (namespace, pod) group_left(node) kube_pod_info{{{ns}}})',
              w=12, h=7, columns={"namespace": "Espace", "container": "Composant",
                                  "node": "Nœud", "Value": "Prêts"},
              desc="Le conteneur et le pod doivent être prêts. Un déploiement sans pod ne produit aucune ligne."),
        graph("Réplicas disponibles", f'kube_deployment_status_replicas_available{{{ns}}}',
              legend=NS + " · {{deployment}}", minval=0),
        graph("Redémarrages par composant sur une heure",
              f'sum by (namespace, container) (increase(kube_pod_container_status_restarts_total{{{c}}}[1h]))',
              legend=COMPONENT, minval=0,
              desc="Prometheus extrapole le compteur aux bornes de la fenêtre. La valeur peut être fractionnaire."),
        graph("CPU par composant · cœurs utilisés",
              f'sum by (namespace, container) (rate(container_cpu_usage_seconds_total{{{c}}}{RATE}))',
              legend=COMPONENT, minval=0),
        graph("Mémoire active par composant",
              f'sum by (namespace, container) (container_memory_working_set_bytes{{{c}}})',
              "bytes", legend=COMPONENT, minval=0),
        graph("Trafic entrant des pods",
              f'sum by (namespace, pod) (rate(container_network_receive_bytes_total{{{ns}}}{RATE}))',
              "Bps", legend=NS + " · {{pod}}", minval=0),
        graph("Trafic sortant des pods",
              f'sum by (namespace, pod) (rate(container_network_transmit_bytes_total{{{ns}}}{RATE}))',
              "Bps", legend=NS + " · {{pod}}", minval=0),
    ]


def _postgres(databases):
    db = f'datname=~"{databases}",datname=~"$database"'
    return [
        row("PostgreSQL · filtre Base indépendant de l’environnement"),
        graph("Taille de chaque base",
              f'max by (datname) (cnpg_pg_database_size_bytes{{{db}}})', "bytes",
              legend="{{datname}}", minval=0, desc="Maximum observé sur les instances, sans additionner les copies."),
        graph("Transactions par seconde", [
            (f'sum by (datname) (rate(cnpg_pg_stat_database_xact_{kind}{{{db}}}{RATE}))', "{{datname}} · " + label)
            for kind, label in (("commit", "validées"), ("rollback", "annulées"))
        ], "ops", minval=0,
            desc="Activité de toutes les instances, lectures et tâches techniques incluses. "
                 "Une transaction PostgreSQL ne représente pas nécessairement une opération métier."),
    ]


def _storage(ns, workload, title):
    # Un ancien PVC peut rester lié après une migration. Les jobs de contrôle
    # et les pods terminés ne désignent pas le volume de l’application.
    key = "namespace, persistentvolumeclaim"
    claims = (
        f'max by ({key}) (kube_pod_spec_volumes_persistentvolumeclaims_info'
        f'{{{ns},pod=~"{workload}-.+",volume="data"}} and on (namespace, pod) '
        f'(kube_pod_status_phase{{{ns},phase=~"Running|Pending"}} == 1))'
    )
    bound = f'max by ({key}) (kube_persistentvolumeclaim_status_phase{{{ns},phase="Bound"}})'
    requested = f'max by ({key}) (kube_persistentvolumeclaim_resource_requests_storage_bytes{{{ns}}})'
    quota = f'{ns},resource=~"limits[.](cpu|memory)|pods|requests[.]storage"'

    def pvc_stat(*args, **kwargs):
        panel = stat(*args, legend=NS + " · {{persistentvolumeclaim}}", w=6, h=5, **kwargs)
        # Conserver le nom du PVC même quand un seul environnement est sélectionné.
        panel["options"]["textMode"] = "value_and_name"
        return panel

    return [
        row(title),
        pvc_stat("Volume lié", f'({bound} and on ({key}) {claims}) or on ({key}) (0 * {claims} - 1)',
                 **OK, mapping={-1: "État inconnu", 0: "Non lié", 1: "Lié"},
                 desc="PVC déclaré par un pod en cours d’exécution ou en attente. Aucun volume ne s’affiche "
                      "sans pod correspondant. Un état inconnu indique un PVC absent ou une mesure indisponible."),
        pvc_stat("Capacité demandée", f'{requested} and on ({key}) {claims}', "bytes", color="blue",
                 desc="Capacité demandée pour chaque PVC identifié. Une mesure absente ne vaut pas zéro. "
                      "Le taux de remplissage réel n’est pas publié par ce pilote."),
        graph("Utilisation des quotas", f'kube_resourcequota{{{quota},type="used"}} / ignoring(type) '
              f'(kube_resourcequota{{{quota},type="hard"}} > 0)', "percentunit",
              legend=NS + " · {{resource}}", minval=0, w=12, h=5,
              desc="Rapport entre ressources déclarées et quota autorisé. Les limites diffèrent de la consommation."),
    ]


def _mysql(ns):
    mysql = f'{ns},container="mysql"'
    return [
        row("MySQL · état du conteneur"),
        graph("Disponibilité de MySQL",
              f'max by (namespace) (kube_pod_container_status_ready{{{mysql}}} * on(namespace, pod) group_left() '
              f'kube_pod_status_ready{{{ns},condition="true"}}) or '
              f'(0 * max by (namespace) (kube_deployment_spec_replicas{{{ns},deployment="mysql"}}))',
              legend=NS, minval=0, maxval=1,
              desc="Disponibilité Kubernetes du pod MySQL. Zéro si le service est suspendu ou sans pod prêt."),
        graph("Part de la limite mémoire utilisée",
              f'max by (namespace, pod) (container_memory_working_set_bytes{{{mysql}}}) / '
              f'max by (namespace, pod) (kube_pod_container_resource_limits{{{mysql},resource="memory"}} > 0)',
              "percentunit", legend=NS + " · {{pod}}", minval=0),
    ]


def _app(uid, title, prefix, description):
    dev = "develop" if uid == "fede" else "dev"
    preview = uid in ("cap", "actif")
    # Restreindre également le choix « Tous » aux deux environnements suivis.
    def environment(label):
        return f'{label}=~"{prefix}-({dev}|main)",{label}=~"{prefix}-$env"'

    ns = environment("namespace")
    p = f'job="blackbox",{ns}'
    web = p + ',endpoint="web"'
    api = p + ',endpoint="api"'
    components = {"fede": "site-fede-deployment", "actif": "frontend|backend|mysql"}.get(uid, "frontend|backend")
    variables = [choice("env", "Environnement", [dev, "main"])]
    expected = ("DEV doit répondre 200. MAIN doit refuser l’accès anonyme avec 401. "
                "Un 401 confirme la protection, sans tester l’application derrière elle."
                if preview else "Réponse HTTPS 200 attendue sans authentification.")
    panels = [
        row("Contrôles HTTPS et déploiement"),
        stat("Accueil", _probe_state(web), legend=NS, **STATUS, desc=expected),
        stat("API", _probe_state(api), legend=NS, **STATUS, desc=expected)
        if uid != "fede" else
        stat("Poids de la page HTML", f'probe_http_uncompressed_body_length{{{web}}}', "bytes",
             legend=NS, color="blue", desc="Poids décompressé de l’accueil, hors médias et scripts liés."),
        stat("Déploiements",
             f'avg by (namespace) ((kube_deployment_status_replicas_available{{{ns}}} >= bool '
             f'kube_deployment_spec_replicas{{{ns}}}) * (kube_deployment_spec_replicas{{{ns}}} > bool 0))',
             "percentunit", legend=NS, **OK,
             desc="Part des déploiements actifs avec tous les réplicas demandés. Un service arrêté vaut zéro."),
        stat("Validité TLS", f'(min by (namespace) (probe_ssl_earliest_cert_expiry{{{p}}}) - time()) / 86400',
             "d", legend=NS, **CERT),
        graph("Durée depuis le cluster", f'probe_duration_seconds{{{p}}}', "s", legend=DOMAIN, minval=0),
        graph("Codes HTTP observés", f'probe_http_status_code{{{p}}}', legend=DOMAIN, desc=expected),
        *_traffic(environment("app_namespace")),
        *_workloads(ns, environment("dest_namespace"), components),
    ]
    if uid in ("carte", "cap"):
        databases = "carte_fede_(dev|main)" if uid == "carte" else "site_cap_(dev|main|review_[0-9]+)"
        variables.append(var("database", "Base", f'label_values(cnpg_pg_database_size_bytes{{datname=~"{databases}"}}, datname)'))
        panels.extend(_postgres(databases))
    if uid == "actif":
        panels.extend(_mysql(ns))
        panels.extend(_storage(ns, "mysql", "Volume MySQL et quotas"))
    if uid == "cap":
        panels.extend(_storage(ns, "backend", "Images du catalogue et quotas"))
    return board("comweb-" + uid, title, description, panels, variables=variables, tags=["applications", prefix])


def dashboards():
    yield _app("carte", "Carte Fédé", "carte-fede",
               "Accueil et /api/health, frontend, API Flask et bases des cartes. Les sondes n’effectuent "
               "aucun paiement et ne manipulent aucune carte.")
    yield _app("fede", "Site Fédé", "site-fede",
               "Vitrines statiques DEV et MAIN du cluster, sans le domaine historique externe. "
               "Comparer le poids des pages, la latence et le débit des ressources servies.")
    yield _app("cap", "Site CAP", "site-cap",
               "Accueil et /api/ready, catalogue, commandes, images et PostgreSQL. "
               "Les bases de recette sont présentées séparément des bases DEV et MAIN.")
    yield _app("actif", "Site Actif", "site-actif",
               "Accueil et /api/ready, interface, API et MySQL. Ces contrôles suivent le service "
               "Kubernetes sans collecter de noms ni d’activité individuelle.")
    yield _https()
