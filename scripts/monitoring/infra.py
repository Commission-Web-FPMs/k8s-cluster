"""Vues d'exploitation de k0s. Les filtres suivent les labels conservés par Prometheus."""

from boards import board, graph, row, stat, table, var


NODE = 'node=~"${node:regex}"'
NS = 'namespace=~"${namespace:regex}"'
POD = NS + ',pod=~"${pod:regex}"'
CONTAINER = POD + ',container=~"${container:regex}"'
PVC = NS + ',persistentvolumeclaim=~"${pvc:regex}"'
INTERVAL = '[$__rate_interval]'
PERCENT = {'minval': 0, 'maxval': 1}
FAULT = {'color': 'green', 'thresholds': [(1, 'red')]}
READY = {'color': 'red', 'thresholds': [(1, 'green')]}
KUBE = ['kubernetes', 'k0s']


def namespace_var():
    return var('namespace', 'Namespace', 'label_values(kube_namespace_status_phase, namespace)')


def node_var():
    return var('node', 'Nœud', 'label_values(kube_node_status_condition{condition="Ready"}, node)')


def active_requests(resource):
    # Les Jobs terminés restent longtemps dans l'API. Leurs demandes sont libérées.
    return (
        f'kube_pod_container_resource_requests{{resource="{resource}"}} '
        'and on(namespace,pod) (kube_pod_status_phase{phase=~"Running|Pending"} == 1)'
    )


def cluster():
    ready = 'kube_node_status_condition{condition="Ready",status="true"}'
    cpu = 'rate(node_cpu_usage_seconds_total' + INTERVAL + ')'
    ram = 'node_memory_working_set_bytes'
    return board('comweb-cluster', 'Kubernetes · Vue du cluster',
                 'Santé des nœuds, ressources allouables et consommation réelle, système compris.', [
        row('État du cluster'),
        stat('Nœuds prêts', f'avg({ready})', 'percentunit', **READY),
        stat('Pods en cours', 'sum(kube_pod_status_phase{phase="Running"})', color='blue'),
        stat('Déploiements incomplets',
             'sum(kube_deployment_spec_replicas > bool kube_deployment_status_replicas_available)', **FAULT),
        stat('Redémarrages en 1 h', 'round(sum(increase(kube_pod_container_status_restarts_total[1h])))',
             thresholds=[(1, 'orange'), (5, 'red')], desc='Estimation sur une heure glissante.'),
        row('Charge et capacité'),
        graph('CPU · cœurs', [
            (f'sum({cpu})', 'Consommés'),
            (f'sum({active_requests("cpu")})', 'Demandés par les conteneurs'),
            ('sum(kube_node_status_allocatable{resource="cpu"})', 'Allouables'),
        ], minval=0),
        graph('Mémoire', [
            (f'sum({ram})', 'Mémoire active'),
            (f'sum({active_requests("memory")})', 'Demandée par les conteneurs'),
            ('sum(kube_node_status_allocatable{resource="memory"})', 'Allouable'),
        ], 'bytes', minval=0),
        graph('CPU par nœud', cpu + ' / on(node) kube_node_status_capacity{resource="cpu"}',
              'percentunit', legend='{{node}}', **PERCENT),
        graph('Mémoire active par nœud', ram + ' / on(node) kube_node_status_capacity{resource="memory"}',
              'percentunit', legend='{{node}}', **PERCENT),
        row('Répartition et santé'),
        graph('Pods par phase', 'sum by (phase) (kube_pod_status_phase)', legend='{{phase}}', stack=True),
        graph('Nœuds sous pression',
              'sum by (condition) (kube_node_status_condition{condition=~".*Pressure",status="true"})',
              legend='{{condition}}', minval=0),
        table('Namespaces les plus consommateurs de CPU',
              f'topk(10, sum by (namespace) (rate(container_cpu_usage_seconds_total{{job="cadvisor"}}{INTERVAL})))',
              w=12, columns={'namespace': 'Namespace', 'Value': 'Cœurs'}),
        table('Namespaces les plus consommateurs de mémoire',
              'topk(10, sum by (namespace) (container_memory_working_set_bytes{job="cadvisor"}))',
              w=12, unit='bytes', columns={'namespace': 'Namespace', 'Value': 'Mémoire active'}),
    ], tags=KUBE)


def pressure(resource, title):
    return graph(title, [
        (f'rate(node_pressure_{resource}_waiting_seconds_total{{{NODE}}}{INTERVAL})', '{{node}} · au moins une tâche'),
        (f'rate(node_pressure_{resource}_stalled_seconds_total{{{NODE}}}{INTERVAL})', '{{node}} · toutes les tâches'),
    ], 'percentunit', minval=0, desc='Part du temps où la ressource bloque au moins une tâche, puis toutes les '
          'tâches actives du nœud. La première mesure inclut la seconde. Les pourcentages ne s’additionnent pas.')


def nodes():
    starts = 'kubelet_pod_start_sli_duration_seconds_bucket'
    total = f'sum by (node) (increase({starts}{{{NODE},le="+Inf"}}[1h]))'
    swap = f'node_memory_SwapTotal_bytes{{{NODE}}}'
    swap_used = f'({swap} - node_memory_SwapFree_bytes{{{NODE}}})'
    return board('comweb-nodes', 'Kubernetes · Nœuds et kubelet',
                 'Pression Linux (PSI), charge, activité du swap, mémoire et état du kubelet.', [
        row('Disponibilité'),
        stat('Nœuds indisponibles',
             f'sum(1 - kube_node_status_condition{{{NODE},condition="Ready",status="true"}})', **FAULT),
        stat('Nœuds fermés au placement', f'sum(kube_node_spec_unschedulable{{{NODE}}})',
             thresholds=[(1, 'orange')], desc='Ces nœuds ont été fermés aux nouvelles affectations.'),
        stat('Depuis le dernier démarrage', f'min(time() - node_boot_time_seconds{{{NODE}}})', 's',
             color='blue', desc='Durée minimale parmi les nœuds sélectionnés.'),
        stat('Certificat kubelet le plus proche',
             f'min({{__name__=~"kubelet_certificate_manager_(client|server)_ttl_seconds",{NODE}}})',
             's', color='red', thresholds=[(604800, 'orange'), (2592000, 'green')],
             desc='Temps restant avant expiration, tous certificats clients et serveurs confondus.'),
        row('Pression Linux et charge par nœud'),
        pressure('io', 'PSI · attente d’entrées et sorties'),
        pressure('memory', 'PSI · attente de mémoire'),
        graph('PSI · attente du processeur', f'rate(node_pressure_cpu_waiting_seconds_total{{{NODE}}}{INTERVAL})',
              'percentunit', legend='{{node}}', minval=0,
              desc='Part du temps où au moins une tâche prête attend de pouvoir utiliser un cœur.'),
        graph('Charge moyenne par cœur', [
            (f'node_load{m}{{{NODE}}} / on(node) kube_node_status_capacity{{resource="cpu"}}',
             '{{node}} · ' + str(m) + ' min') for m in (1, 5, 15)
        ], minval=0, desc='Une valeur de 1 correspond à une tâche par cœur. La charge inclut aussi les tâches '
           'en attente non interruptible. Comparer les courbes PSI pour localiser la ressource sous pression.'),
        graph('Temps CPU par mode', f'avg by (node,mode) (rate(node_cpu_seconds_total{{{NODE},mode!="idle"}}{INTERVAL}))',
              'percentunit', legend='{{node}} · {{mode}}', minval=0,
              desc='Moyenne des cœurs du nœud. Sélectionner un seul nœud pour isoler ses modes CPU.'),
        graph('Mémoire disponible',
              f'node_memory_MemAvailable_bytes{{{NODE}}} / node_memory_MemTotal_bytes{{{NODE}}}',
              'percentunit', legend='{{node}}', minval=0,
              desc='Part de la RAM estimée disponible sans recours au swap. L’alerte mémoire surveille le seuil de 10 %.'),
        row('Mémoire et swap · occupation et échanges'),
        graph('Espace de swap utilisé', swap_used, 'bytes', legend='{{node}}', minval=0,
              desc='Des pages peuvent rester en swap après le retour au calme. Vérifier les échanges par seconde.'),
        graph('Taux d’occupation du swap', f'{swap_used} / ({swap} > 0)', 'percentunit',
              legend='{{node}}', **PERCENT, desc='Seuls les nœuds disposant de swap ont un taux de remplissage.'),
        graph('Pages échangées par seconde', [
            (f'rate(node_vmstat_pswpin{{{NODE}}}{INTERVAL})', '{{node}} · vers la RAM'),
            (f'rate(node_vmstat_pswpout{{{NODE}}}{INTERVAL})', '{{node}} · vers le swap'),
        ], 'suffix: pages/s', minval=0,
              desc='Des lectures et écritures simultanées et soutenues peuvent accompagner de fortes attentes mémoire et disque.'),
        graph('Défauts de page majeurs par seconde', f'rate(node_vmstat_pgmajfault{{{NODE}}}{INTERVAL})',
              'ops', legend='{{node}}', minval=0,
              desc='Défauts nécessitant une lecture depuis le stockage. Ils peuvent aussi concerner des fichiers.'),
        graph('Mémoire utilisable, caches et tampons', [
            (f'node_memory_MemTotal_bytes{{{NODE}}}', '{{node}} · total utilisable'),
            (f'node_memory_Cached_bytes{{{NODE}}} + node_memory_Buffers_bytes{{{NODE}}}', '{{node}} · cache et tampons'),
        ], 'bytes', minval=0),
        table('Pods les plus consommateurs de mémoire',
              f'topk(10, sum by (node,namespace,pod) (container_memory_working_set_bytes{{job="cadvisor",{NODE}}}))',
              w=12, unit='bytes', columns={'node': 'Nœud', 'namespace': 'Namespace', 'pod': 'Pod', 'Value': 'Mémoire active'},
              desc='Classement actuel des pods des nœuds sélectionnés. Les processus hôtes ne figurent pas dans cette liste.'),
        row('Kubelet et exécution des pods'),
        graph('Pods et capacité', [
            (f'kubelet_running_pods{{{NODE}}}', '{{node}} · en cours'),
            (f'kube_node_status_allocatable{{{NODE},resource="pods"}}', '{{node}} · allouables'),
        ], minval=0),
        graph('Conteneurs par état', f'kubelet_running_containers{{{NODE}}}',
              legend='{{node}} · {{container_state}}', minval=0),
        graph('Opérations du runtime par seconde', [
            (f'sum by (node) (rate(kubelet_runtime_operations_total{{{NODE}}}{INTERVAL}))', '{{node}} · total'),
            (f'sum by (node) (rate(kubelet_runtime_operations_errors_total{{{NODE}}}{INTERVAL}))', '{{node}} · erreurs'),
        ], 'ops', minval=0),
        graph('Dernier contrôle des pods par le kubelet', f'time() - kubelet_pleg_last_seen_seconds{{{NODE}}}',
              's', legend='{{node}}', minval=0, desc='Âge de la dernière observation PLEG au moment de la requête. '
              'Une période de collecte s’ajoute à l’âge mesuré.'),
        graph('Démarrages de pods en 1 h', [
            (total, '{{node}} · tous'),
            (f'{total} - sum by (node) (increase({starts}{{{NODE},le=~"5([.]0)?"}}[1h]))', '{{node}} · plus de 5 s'),
        ], minval=0, desc='Durée SLI du kubelet, hors téléchargement des images et exécution des conteneurs init.'),
        graph('Collecteurs système en échec', f'sum by (node) (1 - node_scrape_collector_success{{{NODE}}})',
              legend='{{node}}', minval=0, desc='Un collecteur du node-exporter peut échouer alors que la cible répond.'),
    ], variables=[node_var()], tags=KUBE)


def workloads():
    deploy = f'kube_deployment_spec_replicas{{{NS}}}'
    gap = f'clamp_min({deploy} - kube_deployment_status_replicas_available, 0)'
    quotas = (f'kube_resourcequota{{{NS},type="used"}} / ignoring(type) '
              f'(kube_resourcequota{{{NS},type="hard"}} > 0)')
    return board('comweb-workloads', 'Kubernetes · Namespaces et contrôleurs',
                 'Suivi des déploiements, DaemonSets, StatefulSets, Jobs et quotas par namespace.', [
        row('Périmètre sélectionné'),
        stat('Namespaces actifs', f'sum(kube_namespace_status_phase{{{NS},phase="Active"}})', color='blue'),
        stat('Services', f'count(kube_service_info{{{NS}}})', color='blue'),
        stat('Déploiements', f'count({deploy})', color='blue'),
        stat('Réplicas manquants', f'sum({gap})', **FAULT,
             desc='Somme des écarts positifs entre réplicas demandés et disponibles des Deployments.'),
        row('Convergence'),
        graph('Deployments · réplicas', [
            (f'sum by (namespace) ({metric}{{{NS}}})', '{{namespace}} · ' + label)
            for metric, label in [('kube_deployment_spec_replicas', 'demandés'),
                                  ('kube_deployment_status_replicas_available', 'disponibles'),
                                  ('kube_deployment_status_replicas_updated', 'à jour')]
        ], minval=0),
        graph('DaemonSets et StatefulSets · réplicas manquants', [
            (f'clamp_min(kube_daemonset_status_desired_number_scheduled{{{NS}}} - kube_daemonset_status_number_ready, 0)',
             '{{namespace}} / {{daemonset}}'),
            (f'clamp_min(kube_statefulset_replicas{{{NS}}} - kube_statefulset_status_replicas_ready, 0)',
             '{{namespace}} / {{statefulset}}'),
        ], minval=0),
        table('Déploiements · disponibilité',
              f'sort(kube_deployment_status_replicas_available{{{NS}}} / ({deploy} > 0))',
              w=12, unit='percentunit', columns={'namespace': 'Namespace', 'deployment': 'Déploiement', 'Value': 'Disponible'},
              desc='Un déploiement en mise à jour progressive peut dépasser 100 %. Ceux à zéro réplica sont exclus.'),
        graph('Jobs · pods suivis par les contrôleurs', [
            (f'sum by (namespace) (kube_job_status_{state}{{{NS}}})', '{{namespace}} · ' + label)
            for state, label in [('active', 'actifs'), ('failed', 'échoués'), ('succeeded', 'terminés')]
        ], minval=0, desc='Inclut les Jobs terminés conservés dans le cluster. Une nouvelle tentative peut réussir.'),
        row('Consommation et quotas'),
        graph('CPU par namespace · cœurs',
              f'sum by (namespace) (rate(container_cpu_usage_seconds_total{{job="cadvisor",{NS}}}{INTERVAL}))',
              legend='{{namespace}}', stack=True),
        graph('Mémoire active par namespace',
              f'sum by (namespace) (container_memory_working_set_bytes{{job="cadvisor",{NS}}})',
              'bytes', legend='{{namespace}}', stack=True),
        table('Quotas les plus sollicités', f'topk(15, {quotas})', unit='percentunit',
              columns={'namespace': 'Namespace', 'resourcequota': 'Quota', 'resource': 'Ressource', 'Value': 'Utilisé'},
              desc='Rapport entre utilisation et plafond Kubernetes. Seuls les quotas positifs sont affichés.'),
    ], variables=[namespace_var()], tags=KUBE)


def pods():
    selector = 'job="cadvisor",' + CONTAINER
    probes = 'job="kubelet-probes",' + CONTAINER
    labels = 'namespace,pod,container'
    legend = '{{namespace}} / {{pod}} · {{container}}'
    cpu = f'sum by ({labels}) (rate(container_cpu_usage_seconds_total{{{selector}}}{INTERVAL}))'
    ram = f'sum by ({labels}) (container_memory_working_set_bytes{{{selector}}})'
    restarts = f'increase(kube_pod_container_status_restarts_total{{{CONTAINER}}}[1h])'
    ready = f'kube_pod_container_status_ready{{{CONTAINER}}}'
    running = f'kube_pod_status_phase{{{POD},phase="Running"}} == 1'
    active = f'{ready} and on(namespace,pod) ({running})'
    selected = f'{ready} and on(namespace,pod) (kube_pod_status_phase{{{POD},phase=~"Running|Pending"}} == 1)'
    waiting = f'kube_pod_container_status_waiting_reason{{{CONTAINER}}} == 1'
    columns = {'namespace': 'Namespace', 'pod': 'Pod', 'container': 'Conteneur'}
    return board('comweb-pods', 'Kubernetes · Pods et conteneurs',
                 'Diagnostic des conteneurs. Les mesures CPU et mémoire excluent les conteneurs d’infrastructure.', [
        row('État des conteneurs'),
        stat('Conteneurs prêts', f'avg({active})', 'percentunit', **READY, desc='Parmi les pods en phase Running.'),
        stat('CPU · cœurs', f'sum({cpu})', color='blue'),
        stat('Mémoire active', f'sum({ram})', 'bytes', color='blue'),
        stat('Événements OOM en 1 h',
             f'round(sum(increase(container_oom_events_total{{{selector}}}[1h])))', **FAULT,
             desc='Événements OOM du cgroup, estimés sur une fenêtre glissante.'),
        row('Consommation et contraintes'),
        graph('CPU · huit conteneurs les plus actifs', f'topk(8, {cpu})', legend=legend, minval=0),
        graph('Mémoire active · huit premiers conteneurs', f'topk(8, {ram})', 'bytes', legend=legend, minval=0),
        graph('CPU · part des périodes bridées',
              f'topk(8, rate(container_cpu_cfs_throttled_periods_total{{{selector}}}{INTERVAL}) / '
              f'(rate(container_cpu_cfs_periods_total{{{selector}}}{INTERVAL}) > 0))',
              'percentunit', legend=legend, **PERCENT,
              desc='Pour les conteneurs soumis à un quota CPU CFS et ayant eu des périodes mesurées.'),
        graph('Redémarrages sur 1 h', f'topk(8, {restarts})', legend=legend, minval=0),
        table('CPU rapporté aux demandes',
              f'topk(10, {cpu} / on({labels}) (kube_pod_container_resource_requests{{{CONTAINER},resource="cpu"}} > 0))',
              w=12, unit='percentunit', columns={**columns, 'Value': 'Utilisé / demandé'},
              desc='Les demandes servent au placement. Une consommation supérieure est possible.'),
        table('Mémoire active rapportée aux limites',
              f'topk(10, {ram} / on({labels}) (kube_pod_container_resource_limits{{{CONTAINER},resource="memory"}} > 0))',
              w=12, unit='percentunit', columns={**columns, 'Value': 'Utilisé / limite'},
              desc='Uniquement les conteneurs avec une limite mémoire positive.'),
        row('Sondes du kubelet · fenêtre glissante de 10 min'),
        graph('Contrôles par type et résultat',
              f'sum by (probe_type,result) (increase(prober_probe_total{{{probes}}}[10m]))',
              legend='{{probe_type}} · {{result}}', minval=0,
              desc='Startup vérifie le démarrage, Readiness la capacité à servir et Liveness la santé du conteneur.'),
        graph('Échecs par conteneur · huit premières séries',
              f'topk(8, sum by ({labels},probe_type) (increase(prober_probe_total{{{probes},result="failed"}}[10m])))',
              legend=legend + ' · {{probe_type}}', minval=0,
              desc='Les échecs au démarrage peuvent être transitoires. Un compteur apparaît au premier échec.'),
        row('Localisation et disponibilité'),
        table('Pods actifs et en attente · conteneurs indisponibles en premier',
              f'sort((({selected}) * on({labels}) group_left(reason) ({waiting}) or on({labels}) ({selected})) '
              '* on(namespace,pod) group_left(node) kube_pod_info)',
              columns={**columns, 'node': 'Nœud', 'reason': 'Motif d’attente', 'Value': 'Prêt (1 = oui)'}),
    ], variables=[
        namespace_var(),
        var('pod', 'Pod', f'label_values(kube_pod_info{{{NS}}}, pod)'),
        var('container', 'Conteneur', f'label_values(kube_pod_container_status_ready{{{POD}}}, container)'),
    ], tags=KUBE)


def storage():
    phase = f'kube_persistentvolumeclaim_status_phase{{{PVC},phase="Bound"}}'
    requested = f'kube_persistentvolumeclaim_resource_requests_storage_bytes{{{PVC}}}'
    filesystem = f'{{mountpoint="/nodefs",{NODE}}}'
    size = 'node_filesystem_size_bytes' + filesystem
    avail = 'node_filesystem_avail_bytes' + filesystem
    free = 'node_filesystem_free_bytes' + filesystem
    pvc_labels = {'namespace': 'Namespace', 'persistentvolumeclaim': 'PVC'}
    return board('comweb-storage', 'Kubernetes · Volumes et disques',
                 'Les demandes sont logiques. Avec local-path, plusieurs PVC utilisent le même disque.', [
        row('Demandes de stockage · filtres namespace et PVC'),
        stat('PVC liés', f'avg({phase})', 'percentunit', **READY),
        stat('PVC non liés', f'sum(1 - {phase})', **FAULT),
        stat('Volume demandé', f'sum({requested})', 'bytes', color='blue',
             desc='Somme des demandes Kubernetes, sans présumer du remplissage des répertoires.'),
        stat('Espace libre minimal',
             f'min(kubelet_volume_stats_available_bytes{{{PVC}}})', 'bytes', color='blue',
             desc='Minimum sur les systèmes de fichiers renseignés par le kubelet. Certains pilotes ne fournissent aucune mesure.'),
        table('Demandes par volume',
              f'sort_desc({requested} * on(namespace,persistentvolumeclaim) group_left(storageclass) kube_persistentvolumeclaim_info)',
              w=12, unit='bytes', columns={**pvc_labels, 'storageclass': 'Classe', 'Value': 'Demandé'}),
        table('Systèmes de fichiers remontés par le kubelet',
              f'sort(kubelet_volume_stats_available_bytes{{{PVC}}})',
              w=12, unit='bytes', columns={**pvc_labels, 'node': 'Nœud', 'Value': 'Disponible'},
              desc='Un même disque peut figurer sur plusieurs lignes. Ne pas additionner ces valeurs.'),
        row('Volumes persistants · tout le cluster'),
        graph('Volumes par phase', 'sum by (phase) (kube_persistentvolume_status_phase)', legend='{{phase}}', stack=True),
        graph('Capacités déclarées par phase',
              'sum by (phase) (kube_persistentvolume_status_phase * on(persistentvolume) group_left kube_persistentvolume_capacity_bytes)',
              'bytes', legend='{{phase}}', stack=True,
              desc='Capacité logique des PV, y compris ceux conservés après libération.'),
        row('Pression sur les disques · filtre nœud'),
        pressure('io', 'PSI · attente d’entrées et sorties'),
        graph('CPU en attente d’E/S',
              f'avg by (node) (rate(node_cpu_seconds_total{{{NODE},mode="iowait"}}{INTERVAL}))',
              'percentunit', legend='{{node}}', minval=0,
              desc='Temps CPU inactif attribué aux entrées et sorties, moyenné sur les cœurs. À comparer au PSI des tâches.'),
        graph('Opérations simultanées par disque',
              f'rate(node_disk_io_time_weighted_seconds_total{{{NODE}}}{INTERVAL})',
              legend='{{node}} · {{device}}', minval=0,
              desc='Nombre moyen d’opérations en attente ou en traitement. Une hausse accompagnée de latence indique que les E/S s’accumulent.'),
        graph('Temps d’activité des disques', f'rate(node_disk_io_time_seconds_total{{{NODE}}}{INTERVAL})',
              'percentunit', legend='{{node}} · {{device}}', **PERCENT,
              desc='Fraction du temps où le disque a traité des E/S. Les disques capables de parallélisme peuvent rester actifs sans saturation.'),
        graph('Opérations disque par seconde', [
            (f'rate(node_disk_reads_completed_total{{{NODE}}}{INTERVAL})', '{{node}} · {{device}} · lecture'),
            (f'rate(node_disk_writes_completed_total{{{NODE}}}{INTERVAL})', '{{node}} · {{device}} · écriture'),
        ], 'iops', minval=0),
        graph('Durée moyenne par opération disque', [
            (f'rate(node_disk_{op}_time_seconds_total{{{NODE}}}{INTERVAL}) / '
             f'(rate(node_disk_{op}s_completed_total{{{NODE}}}{INTERVAL}) > 0)',
             '{{node}} · {{device}} · ' + label) for op, label in [('read', 'lecture'), ('write', 'écriture')]
        ], 's', minval=0, desc='Une période sans opération ne produit aucune moyenne.'),
        graph('Débit des disques', [
            (f'rate(node_disk_read_bytes_total{{{NODE}}}{INTERVAL})', '{{node}} · {{device}} · lecture'),
            (f'rate(node_disk_written_bytes_total{{{NODE}}}{INTERVAL})', '{{node}} · {{device}} · écriture'),
        ], 'Bps', minval=0),
        graph('Espace disponible sur le disque local', avail, 'bytes', legend='{{node}}', minval=0,
              desc='Blocs disponibles hors réserve du système, sur le disque utilisé pour les volumes locaux du kubelet.'),
        graph('Occupation du disque local', [
            (f'1 - {free} / ({size} > 0)', '{{node}} · utilisé'),
            (f'1 - {avail} / ({size} > 0)', '{{node}} · utilisé et réservé'),
        ], 'percentunit', **PERCENT, desc='Système de fichiers des volumes locaux du kubelet, observé via un emptyDir.'),
        graph('Inodes occupés',
              f'1 - node_filesystem_files_free{filesystem} / (node_filesystem_files{filesystem} > 0)',
              'percentunit', legend='{{node}}', **PERCENT),
    ], variables=[
        var('namespace', 'Namespace', 'label_values(kube_persistentvolumeclaim_info, namespace)'),
        var('pvc', 'PVC', f'label_values(kube_persistentvolumeclaim_info{{{NS}}}, persistentvolumeclaim)'),
        node_var(),
    ], tags=[*KUBE, 'stockage'])


def api():
    # L'API est collectée toutes les deux minutes. Dix minutes couvrent cinq mesures.
    selector = 'job="apiserver",' + NODE
    processes = 'job=~"apiserver|kubelet",' + NODE
    process_legend = '{{node}} · {{job}}'
    requests = f'rate(apiserver_request_total{{{selector}}}[10m])'
    etcd_ops = f'sum by (operation) (rate(etcd_request_duration_seconds_count{{{selector}}}[10m]))'
    metrics = selector + ',name="v1beta1.metrics.k8s.io"'
    server = 'job="cadvisor",namespace="kube-system",pod=~"metrics-server-.+"'
    return board('comweb-api', 'Kubernetes · API et Metrics Server',
                 'Processus hôtes de k0s, trafic des serveurs API, stockage etcd et disponibilité de metrics.k8s.io.', [
        row('Serveurs API sélectionnés · compteurs sur 10 min'),
        stat('Cibles API joignables',
             f'sum(up{{{selector}}}) / count(kube_node_status_condition{{{NODE},condition="Ready",status="true"}})',
             'percentunit', **READY, desc='Ce cluster k0s attend un serveur API sur chacun de ses nœuds.'),
        stat('Requêtes par seconde', f'sum({requests})', 'reqps', color='blue'),
        stat('Réponses HTTP 5xx',
             f'(sum(rate(apiserver_request_total{{{selector},code=~"5.."}}[10m])) or vector(0)) / (sum({requests}) > 0)',
             'percentunit', thresholds=[(0.001, 'orange'), (0.01, 'red')],
             desc='Zéro si le trafic mesuré ne contient aucun 5xx. Aucun taux sans requête observée.'),
        stat('Fichier de stockage etcd', f'max(apiserver_storage_size_bytes{{{selector}}})', 'bytes',
             color='blue', desc='Taille physique maximale rapportée par les serveurs API. Les copies ne sont pas cumulées.'),
        # Plus de 4 000 compteurs avant agrégation sur trois API. Un pas
        # inférieur à la cadence de collecte dépasse le budget sur 6 h.
        graph('Trafic par verbe', f'sum by (verb) ({requests})', 'reqps', legend='{{verb}}', stack=True,
              max_points=180, min_step='2m'),
        graph('Réponses par code HTTP', f'sum by (code) ({requests})', 'reqps', legend='{{code}}', minval=0,
              max_points=180, min_step='2m'),
        graph('Latence moyenne par ressource',
              f'sum by (resource) (rate(apiserver_request_duration_seconds_sum{{{selector}}}[10m])) / '
              f'(sum by (resource) (rate(apiserver_request_duration_seconds_count{{{selector}}}[10m])) > 0)',
              's', legend='{{resource}}', minval=0,
              desc='Pods, nœuds, déploiements et services, hors WATCH. Moyenne pondérée par le trafic.'),
        graph('Requêtes en cours et en attente', [
            (f'sum by (node) (apiserver_current_inflight_requests{{{selector}}})', '{{node}} · en cours'),
            (f'sum by (node) (apiserver_current_inqueue_requests{{{selector}}})', '{{node}} · en attente'),
        ], minval=0),
        table('Objets les plus nombreux dans le stockage de l’API',
              f'topk(10, max by (group,resource) (apiserver_resource_objects{{{selector}}} >= 0))',
              columns={'group': 'Groupe API', 'resource': 'Ressource', 'Value': 'Objets'},
              desc='Maximum des comptages observés par les serveurs, sans additionner les réplicas.'),
        row('Processus hôtes par nœud · kube-apiserver et kubelet'),
        graph('Mémoire résidente des processus', f'process_resident_memory_bytes{{{processes}}}',
              'bytes', legend=process_legend, minval=0,
              desc='Mémoire physique occupée par chaque processus k0s exécuté sur l’hôte, hors des pods.'),
        graph('CPU · cœurs consommés sur 10 min', f'rate(process_cpu_seconds_total{{{processes}}}[10m])',
              legend=process_legend, minval=0,
              desc='Temps CPU par seconde sur la même fenêtre pour les deux processus. Une valeur de 1 représente un cœur.'),
        graph('Mémoire allouée sur le tas Go', f'go_memstats_heap_alloc_bytes{{{processes}}}',
              'bytes', legend=process_legend, minval=0,
              desc='Mémoire allouée aux objets Go. Comparer son évolution à celle de la mémoire résidente sans les additionner.'),
        graph('Goroutines par processus', f'go_goroutines{{{processes}}}',
              legend=process_legend, minval=0,
              desc='Nombre de goroutines existantes, y compris celles en attente. Comparer les hausses au trafic et à la mémoire.'),
        row('etcd · mesures des serveurs API sélectionnés'),
        graph('Débit vers etcd par opération', etcd_ops, 'ops', legend='{{operation}}', minval=0,
              desc='Opérations sur les pods, nœuds, déploiements et services, moyennées sur 10 min.'),
        graph('Latence moyenne par opération',
              f'sum by (operation) (rate(etcd_request_duration_seconds_sum{{{selector}}}[10m])) / ({etcd_ops} > 0)',
              's', legend='{{operation}}', minval=0,
              desc='Moyenne pondérée sur 10 min pour les pods, nœuds, déploiements et services.'),
        graph('Échecs en 1 h · toutes ressources',
              f'sum by (operation) (increase(etcd_request_errors_total{{{selector}}}[1h]))',
              legend='{{operation}}', minval=0, desc='Erreurs observées par les clients etcd de l’API.'),
        graph('Taille du fichier etcd vue par chaque API',
              f'apiserver_storage_size_bytes{{{selector}}}', 'bytes', legend='{{node}}', minval=0,
              desc='Mesure du client API. Elle ne permet pas de déduire le quorum ni la santé de chaque membre etcd.'),
        row('Metrics Server · API agrégée et déploiement k0s'),
        stat('API metrics.k8s.io', f'max(aggregator_unavailable_apiservice{{{metrics}}})',
             mapping={0: 'Disponible', 1: 'Indisponible'}, **FAULT,
             desc='État au dernier contrôle des agrégateurs sélectionnés. Une seule indisponibilité suffit.'),
        stat('Réplicas disponibles',
             'kube_deployment_status_replicas_available{namespace="kube-system",deployment="metrics-server"}', **READY),
        stat('CPU · cœurs', f'sum(rate(container_cpu_usage_seconds_total{{{server}}}{INTERVAL}))', color='blue'),
        stat('Mémoire active', f'sum(container_memory_working_set_bytes{{{server}}})', 'bytes', color='blue'),
        graph('Indisponibilité vue par chaque API',
              f'aggregator_unavailable_apiservice{{{metrics}}}', legend='{{node}}', minval=0, maxval=1,
              desc='0 lorsque la découverte du service fonctionne, 1 en cas d’échec.'),
        graph('Incidents de découverte en 1 h',
              f'sum by (node,reason) (increase(aggregator_unavailable_apiservice_total{{{metrics}}}[1h]))',
              legend='{{node}} · {{reason}}', minval=0, desc='Comptages par serveur API. Un incident peut toucher plusieurs serveurs.'),
    ], variables=[node_var()], tags=[*KUBE, 'metrics-server'])


def network():
    host = 'job="cadvisor",id="/",interface=~"en.*|eth.*"'
    pods_net = 'job="cadvisor",pod!="",interface=~"eth.*",' + NS
    dns_bucket = f'sum by (le) (rate(coredns_dns_request_duration_seconds_bucket{INTERVAL}))'
    hits = f'sum(rate(coredns_cache_hits_total{INTERVAL}))'
    lookups = f'sum(rate(coredns_cache_requests_total{INTERVAL}))'
    return board('comweb-network', 'Kubernetes · Réseau et CoreDNS',
                 'Résolution DNS, interfaces des nœuds et trafic des pods à réseau dédié.', [
        row('CoreDNS · tout le cluster'),
        stat('Réplicas DNS joignables',
             'sum(up{job="coredns"}) / scalar(kube_deployment_spec_replicas{namespace="kube-system",deployment="coredns"})',
             'percentunit', **READY, desc='Comparaison du nombre de cibles collectées et du nombre de réplicas demandés.'),
        stat('Requêtes DNS par seconde', f'sum(rate(coredns_dns_requests_total{INTERVAL}))', 'reqps', color='blue'),
        stat('Latence DNS · p95', f'histogram_quantile(0.95, {dns_bucket})', 's',
             thresholds=[(0.05, 'orange'), (0.2, 'red')]),
        stat('Réponses du cache', f'{hits} / ({lookups} > 0)', 'percentunit', color='blue'),
        graph('Requêtes par type', f'sum by (type) (rate(coredns_dns_requests_total{INTERVAL}))',
              'reqps', legend='{{type}}', stack=True),
        graph('Réponses par code', f'sum by (rcode) (rate(coredns_dns_responses_total{INTERVAL}))',
              'reqps', legend='{{rcode}}', minval=0,
              desc='NXDOMAIN indique un nom absent. SERVFAIL signale un échec du résolveur.'),
        graph('Temps de réponse DNS', [
            (f'histogram_quantile({q}, {dns_bucket})', title)
            for q, title in [(0.5, 'Médiane'), (0.95, 'p95'), (0.99, 'p99')]
        ], 's', minval=0),
        graph('Difficultés du relais DNS en 1 h', [
            ('sum(increase(coredns_forward_healthcheck_broken_total[1h]))', 'Aucun résolveur sain'),
            ('sum(increase(coredns_forward_max_concurrent_rejects_total[1h]))', 'Limite de concurrence atteinte'),
        ], minval=0),
        row('Interfaces principales des nœuds · tout le cluster'),
        graph('Débits par interface', [
            (f'rate(container_network_receive_bytes_total{{{host}}}{INTERVAL})', '{{node}} · {{interface}} · entrant'),
            (f'rate(container_network_transmit_bytes_total{{{host}}}{INTERVAL})', '{{node}} · {{interface}} · sortant'),
        ], 'Bps', minval=0),
        graph('Erreurs et pertes par seconde', [
            (f'sum by (node) (rate(container_network_{direction}_{metric}_total{{{host}}}{INTERVAL}))',
             '{{node}} · ' + label + ' ' + sense)
            for direction, sense in [('receive', 'RX'), ('transmit', 'TX')]
            for metric, label in [('errors', 'erreurs'), ('packets_dropped', 'pertes')]
        ], 'pps', minval=0),
        row('Pods · filtre namespace, hors réseau de l’hôte'),
        graph('Débit entrant par namespace',
              f'sum by (namespace) (rate(container_network_receive_bytes_total{{{pods_net}}}{INTERVAL}))',
              'Bps', legend='{{namespace}}', stack=True),
        graph('Débit sortant par namespace',
              f'sum by (namespace) (rate(container_network_transmit_bytes_total{{{pods_net}}}{INTERVAL}))',
              'Bps', legend='{{namespace}}', stack=True),
        graph('Pertes par namespace en 1 h', [
            (f'sum by (namespace) (increase(container_network_{direction}_packets_dropped_total{{{pods_net}}}[1h]))',
             '{{namespace}} · ' + label) for direction, label in [('receive', 'RX'), ('transmit', 'TX')]
        ], minval=0),
        graph('Erreurs par namespace en 1 h', [
            (f'sum by (namespace) (increase(container_network_{direction}_errors_total{{{pods_net}}}[1h]))',
             '{{namespace}} · ' + label) for direction, label in [('receive', 'RX'), ('transmit', 'TX')]
        ], minval=0),
        table('Pods les plus actifs · émission et réception cumulées',
              f'topk(12, sum by (namespace,pod) (rate(container_network_receive_bytes_total{{{pods_net}}}{INTERVAL}) '
              f'+ rate(container_network_transmit_bytes_total{{{pods_net}}}{INTERVAL})))',
              unit='Bps', columns={'namespace': 'Namespace', 'pod': 'Pod', 'Value': 'Débit cumulé'},
              desc='Les échanges entre deux pods figurent aux deux extrémités. Ce total ne représente pas le trafic Internet.'),
    ], variables=[namespace_var()], tags=[*KUBE, 'dns', 'réseau'])


def dashboards():
    yield cluster()
    yield nodes()
    yield workloads()
    yield pods()
    yield storage()
    yield api()
    yield network()
