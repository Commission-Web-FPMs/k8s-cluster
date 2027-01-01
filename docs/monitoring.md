# Supervision de la Commission Web

La supervision couvre le cluster k0s de la Commission, ses applications et
leurs points d’entrée HTTPS. Aucune VM historique ne reçoit d’agent.

## Socle

L’application Argo CD `root` lit [le socle](../manifests/monitoring/bootstrap/)
depuis `main`. Le namespace `monitoring` exige des pods non privilégiés
(profil Kubernetes Restricted v1.36). Les communications sont interdites
par défaut. Les seules exceptions communes concernent la résolution DNS de
Prometheus, des sondes HTTPS, de Grafana, d’Alertmanager et de ntfy. Le quota borne le nombre de pods,
les réservations et les limites cumulées.

Le provisionneur local est déjà installé. La classe `monitoring-local`
conserve le volume en cas de perte du PVC et attend un premier consommateur.
Elle utilise la racine générale, sans écrire sur le chemin réservé à
PostgreSQL. La demande de 6 Gio ne crée pas de quota disque physique.
Le 1er janvier 2027, après le passage des trois VM à 16 Gio de RAM chacune,
Metrics Server mesurait entre 23 et 28 % d’utilisation par nœud à 00 h 23 UTC.
Surveiller le disque de l’hôte et le processus qui stocke les séries, en
particulier pendant le compactage.

Au premier placement du volume, le planificateur préfère un nœud différent
du primaire PostgreSQL, du worker Authentik et du serveur de dépôts Argo CD
pour le journal de Prometheus. Grafana préfère un
autre nœud que Prometheus et le worker Authentik. Les sondes HTTPS et
kube-state-metrics évitent le worker. Le Job OIDC évite si possible les
nœuds qui hébergent Authentik. Ces préférences ne déplacent
aucun volume existant et laissent le planificateur choisir un autre nœud
éligible en cas de panne. Pour diagnostiquer un ralentissement, comparer
les temps bloqués en E/S et en mémoire (PSI) avec les échanges de pages
de swap et la charge du disque. Le seul volume de swap occupé ne donne
pas son débit.

## Metrics Server

k0s gère déjà `kube-system/metrics-server` via la pile `metricserver`.
La version observée est `v0.9.0-k0s.1`, avec une résolution de 15 secondes.
Le [fichier k0sctl](../k0sctl.yaml) fixe la version de k0s. Un deuxième
contrôleur Argo CD sur ces objets entrerait en conflit avec la distribution.

```sh
export KUBECONFIG="$HOME/.kube/config.old"
kubectl config current-context
kubectl --context=comweb-k8s-dev get --raw=/version
kubectl --context=comweb-k8s-dev get nodes
kubectl --context=comweb-k8s-dev -n argocd get application root
kubectl --context=comweb-k8s-dev get apiservice v1beta1.metrics.k8s.io
kubectl --context=comweb-k8s-dev top nodes
kubectl --context=comweb-k8s-dev top pods -n monitoring
```

Attendre les trois nœuds Ready, l’API disponible et des mesures récentes.
Ces mesures instantanées servent à Kubernetes. L’historique relève de Prometheus.

## Accès et tableaux

[Grafana](https://grafana.web.magellan.fpms.ac.be/) et
[le sujet ntfy de la Commission](https://ntfy.web.magellan.fpms.ac.be/comweb-alertes)
utilisent deux clients confidentiels Authentik. Les trois groupes autorisés dans
Grafana peuvent lire les notifications. Seul Alertmanager peut les publier.
Les services de collecte et Alertmanager restent internes.

| Groupe Authentik | Accès |
| --- | --- |
| `grafana-viewers` | Viewer, consultation de l’ensemble des données supervisées |
| `grafana-editors` | Editor, exploration et édition dans Grafana |
| `authentik Admins` | Editor, sans rôle Admin Grafana |
| Autres comptes, groupes métier et accès anonyme | Refus |

Le groupe d’édition prime sur la lecture. Les deux groupes dédiés sont
initialement vides. Aucun utilisateur n’est réaffecté. Les droits restent
globaux à l’ensemble de la supervision. Un filtre de dashboard ne cloisonne
pas les données d’un projet. Réserver ces groupes aux personnes habilitées
à consulter tout le cluster.

Grafana associe le compte au sujet OIDC stable (`sub`). Si le courriel est
vide ou absent, Grafana utilise localement `<sub>@grafana.invalid`, une
adresse non distribuable. Une nouvelle connexion avec un courriel renseigné
dans le jeton d’identité actualise l’adresse du même compte. Ce mécanisme
ne modifie ni Authentik ni les droits par groupe. La recherche d’un compte
par courriel est désactivée.

Le retrait du dernier groupe ferme l’accès à la prochaine connexion.
Une session Grafana déjà ouverte reste valide jusqu’à la déconnexion,
15 minutes d’inactivité ou 30 minutes au total. Pour un retrait urgent,
faire révoquer les sessions actives par un opérateur habilité. Une
modification du groupe dans Authentik ne les révoque pas immédiatement.
La resynchronisation du rôle intervient à chaque nouvelle connexion.
[Renouveler les identifiants](../manifests/monitoring/credentials/README.md).

L’accueil donne accès aux 21 tableaux personnalisés. Les vues **Carte Fédé**,
**Site Fédé**, **CAP** et **Actif** distinguent DEV et MAIN. **Domaines et
certificats** suit 20 points de contrôle sans envoyer d’identifiants. La sonde
ntfy exige une redirection vers le client Authentik prévu. Aucune redirection
n’est suivie. Les contrôles des API publiques de santé, de
la base interne de Grafana et de l’émetteur OIDC vérifient aussi le contenu
JSON. Un 401 attendu vérifie la barrière de recette ou le refus d’accès à
la recherche Grafana, sans lire les données derrière celle-ci.
La vue **Explorer les métriques** permet d’inspecter chaque famille conservée
par collecteur. Les vues des nœuds, pods, volumes, contrôleurs, API, DNS,
passerelle, PostgreSQL, OIDC et GitOps servent au diagnostic détaillé.

Dans **Alertes et contrôles**, les quatre chronologies mettent en regard la
condition Ready, les blocages mémoire et disque, la disponibilité des services
et les réponses HTTPS. Une période grise indique une absence de mesure.
Le détail de chaque intervalle est disponible dans l’infobulle. Pour CAP et
Actif, comparer les pods prêts, les déploiements complets et la sonde de
l’API. Un conteneur peut encore signaler Ready sur un nœud coupé du cluster.
Les panneaux de volume des applications affichent les PVC déclarés par les
pods en cours d’exécution ou en attente. Un ancien volume encore lié
reste visible dans **Volumes et disques**.

Les [22 règles Prometheus](../manifests/monitoring/prometheus/config/alerts.yml)
signalent entre autres les sondes en échec, les certificats arrivant à échéance,
les écarts de déploiement, la pression mémoire et les incidents de réplication.
Une disparition partielle de cibles reste visible même quand le collecteur
retire ses séries. Sur les nœuds, les alertes PSI surveillent le temps où
toutes les tâches non oisives sont bloquées. Un blocage de plus de 20 % du
temps en E/S ou de plus de 5 % en mémoire, en moyenne sur trois minutes,
doit persister deux minutes pour déclencher l’alerte.
La règle `RefusOIDCGrafana` signale trois refus de connexion OIDC en dix
minutes au retour dans Grafana. Elle ne voit pas un refus en amont par
Authentik. Après une coupure de collecte sans redémarrage de Grafana, le
premier compteur sert de nouvelle référence. Les refus pendant la coupure
peuvent donc manquer.

## Recevoir les alertes

Ouvrir [comweb-alertes](https://ntfy.web.magellan.fpms.ac.be/comweb-alertes)
avec Authentik. L’application web abonne automatiquement le navigateur à
ce sujet. Autoriser les notifications dans ce navigateur pour faire apparaître
**Notifications en arrière-plan** dans les [réglages](https://ntfy.web.magellan.fpms.ac.be/settings),
puis activer cette option. En mode application installée, ntfy l’active
automatiquement. Dans **Priorité minimum**, choisir **Priorité basse et au-dessus**
ou afficher toutes les notifications pour recevoir aussi les avertissements
et les retours à la normale.
L’accès repose sur la session du navigateur. Les applications natives qui
attendent un jeton ntfy ne peuvent pas utiliser ce parcours OIDC.
Le [tableau Alertes et contrôles](https://grafana.web.magellan.fpms.ac.be/d/comweb-alerts)
donne accès aux incidents en cours et aux compteurs de diffusion.

| Événement | ntfy | Boîte technique | Attente de regroupement | Rappel |
| --- | --- | --- | --- | --- |
| Critique | Priorité 5 | Oui | 5 s | 4 h |
| Avertissement | Priorité 2 | Non | 30 s | 12 h |
| Rétablissement | Priorité 2 | Pour les critiques | Mise à jour du groupe | Aucun |

Une règle doit d’abord franchir la durée prévue par Prometheus. Alertmanager
regroupe ensuite par nom et gravité. Il révise le groupe toutes les minutes.
La notification ntfy ne contient que la règle, le nombre de signalements,
l’état et un lien vers Grafana. Le message envoyé à l’alias de supervision
inclut les résumés. L’envoi utilise le relais de la Commission avec STARTTLS
obligatoire. Les destinataires ne sont pas dérivés des comptes Authentik.
Si les tentatives d’un canal sont épuisées, `EchecNotification` avertit par
l’autre canal. La règle ignore les deux récepteurs de secours.

Les messages restent 24 heures sur le serveur. Le navigateur conserve sa
propre copie. Rouvrir ntfy chaque jour pour renouveler l’inscription Web Push.
Après 20 heures sans renouvellement, le serveur prévoit un rappel, quatre
heures avant l’expiration. Le cookie du proxy expire après cinq minutes.
La prochaine connexion passe à nouveau par Authentik. Un retrait de groupe
ne coupe pas un flux déjà ouvert et ne supprime pas une inscription Web Push
existante. Celle-ci expire après 24 heures sans renouvellement au prochain
nettoyage. Avant de quitter un appareil partagé, désactiver les notifications
en arrière-plan, fermer le flux, se déconnecter et effacer les données du site.

La Gateway ne publie que le proxy sur le port 4180. Seuls le manifeste de
l’application et ses deux icônes fixes sont accessibles sans session en
dehors des étapes de connexion et redirections. Le proxy et la Gateway
limitent les chemins autorisés. L’API du compte et les routes de publication
restent inaccessibles. Le serveur ne relaie rien vers ntfy.sh. Web Push
utilise les services de livraison des navigateurs. La [rotation des secrets](../manifests/monitoring/credentials/README.md)
conserve la paire de clés Web Push.

`AlertmanagerIndisponible` et `TransmissionAlertesPerdue` restent visibles
uniquement dans Grafana car leur propre chemin de diffusion est en cause.
Si Prometheus s’arrête, ses règles cessent d’être évaluées. La
[sonde GitHub Actions](../.github/workflows/monitoring-external.yaml) effectue
quatre contrôles HTTPS depuis l’extérieur du cluster. Sur `main`, la CI
Monitoring appelle cette sonde après validation du lot. Elle peut aussi
être lancée à la demande. Le dépôt demande un passage toutes les quinze
minutes en complément.
GitHub peut [retarder ou omettre des passages](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#schedule).
Dans ce dépôt public, 60 jours sans activité peuvent désactiver la planification.
Vérifier les [exécutions planifiées](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/workflows/monitoring-external.yaml?query=event%3Aschedule)
séparément des contrôles de la CI et des exécutions à la demande. La sonde dispose
uniquement de l’accès en lecture au dépôt.
En cas d’échec, la [notification GitHub](https://docs.github.com/en/actions/concepts/workflows-and-actions/notifications-for-workflow-runs)
dépend des préférences du compte chargé de la planification. Elle ne teste
ni le SMTP ni la réception dans une boîte. Une panne totale du cluster
interrompt les envois locaux par les deux canaux.

## Déploiement et exploitation

Deux projets Argo CD séparés lisent `main`. Aucun ne peut créer de rôle
Kubernetes ou modifier des objets de portée cluster.

- [monitoring-identity](../manifests/monitoring/bootstrap/identity.yaml)
  se limite au namespace `authentik` et aux types SealedSecret, ConfigMap,
  Job et NetworkPolicy. Le [client Grafana](../manifests/monitoring/identity/)
  est provisionné en vague 3, puis le [client ntfy](../manifests/monitoring/identity/ntfy/)
  en vague 4. Chaque Job vérifie six profils synthétiques dans sa propre
  transaction. Un échec annule l’écriture de ce client. Une seule tentative
  par Job limite les démarrages à froid. Argo CD espace les réessais.
- [monitoring](../manifests/monitoring/bootstrap/application.yaml)
  gère exclusivement le namespace `monitoring`. Modifier les tableaux ou la
  collecte ne relance pas le Job Authentik. Au démarrage, Grafana vérifie
  en HTTPS l’émetteur OIDC attendu avant d’ouvrir le service. Un arrêt
  ultérieur d’Authentik n’interrompt pas Grafana.

Pour une première installation, vérifier le Job OIDC avant d’activer l’ensemble
des charges. Les vagues de la racine ordonnent la création des Applications,
sans garantir la fin du travail de chaque enfant. Les vagues internes de
`monitoring` échelonnent ensuite les démarrages.

| Vague | Ressources |
| --- | --- |
| 0 | Politiques, comptes, configuration, services et node-exporter |
| 1 | kube-state-metrics et sondes HTTPS |
| 2 | Prometheus, Alertmanager et ntfy avec leurs trois PVC pour permettre le premier montage |
| 3 | Grafana, après vérification de la découverte du client OIDC |
| 4 | Routes HTTPS de Grafana et du proxy ntfy |

Les droits de découverte sont définis séparément dans le socle. Le compte Prometheus peut découvrir
les nœuds et les pods des seuls namespaces d’infrastructure listés. Il peut
lire les métriques des nœuds et de l’API sans utiliser le proxy des nœuds.
kube-state-metrics lit les objets d’état du cluster, sans accès aux Secrets,
ConfigMaps ou journaux. Les autres pods de supervision n’ont pas de jeton API.

Grafana charge les définitions de Git dans un volume projeté. Le stockage
temporaire contient ses sessions et ses préférences locales. Ces dernières
et les essais faits dans l’interface disparaissent avec le pod. Les dashboards
provisionnés ne sont pas modifiables dans l’interface. Modifier les sources
Python puis générer et publier le JSON dans le même commit. Le montage est
relu toutes les 30 secondes après propagation de la ConfigMap. Son annotation
ServerSideApply évite de dupliquer les définitions dans une annotation
Kubernetes de plus de 256 Kio.

### Tests sans identifiants du cluster

Le [workflow Monitoring](../.github/workflows/monitoring.yaml) vérifie le
rendu Kustomize, la séparation des applications, les droits des pods, les
sondes et les expressions PromQL. Un réseau Docker interne permet de tester
Alertmanager et ntfy avec un serveur SMTP jetable. Vérifier le refus en
l’absence de STARTTLS, la reprise, le routage de secours, les priorités,
le rétablissement et la persistance des messages après redémarrage.
Le dernier test démarre PostgreSQL,
Authentik et Grafana dans un réseau Docker interne sans port publié. Deux
comptes temporaires sans courriel se connectent en lecture et en édition.
Le test contrôle aussi l’ajout ultérieur d’un courriel, le refus hors groupe,
les 21 tableaux et la source Prometheus. Les identifiants sont créés pour
cet essai, puis supprimés avec l’environnement.

Après ces tests isolés, le job `external / https` contrôle les URL réelles
depuis un autre exécuteur. Cette vérification observe le service en ligne
au moment du test. Comparer séparément les révisions d’Argo CD.

Utiliser PyYAML, kubectl, promtool et Docker Compose. La première commande
régénère les JSON après une modification des sources. En CI, seul le mode
`--check` est nécessaire.

```sh
python3 -B scripts/monitoring/render.py
python3 -B scripts/monitoring/render.py --check
python3 -B scripts/monitoring/check.py
python3 -B scripts/monitoring/tests/gitops.py
promtool check config --syntax-only manifests/monitoring/prometheus/config/prometheus.yml
promtool check rules manifests/monitoring/prometheus/config/alerts.yml
python3 -B scripts/monitoring/check.py --promtool-input | promtool check rules
promtool test rules scripts/monitoring/tests/alerts.yml
bash scripts/monitoring/tests/delivery/integration.sh
bash scripts/monitoring/tests/oidc/integration.sh
```

### Contrôles sur le cluster

La CI vérifie la structure et la portée des six SealedSecrets. Après les
contrôles de contexte, valider leur déchiffrement auprès du contrôleur avant
de publier une modification. Aucune valeur déchiffrée ne doit sortir du cluster.

```sh
for f in manifests/monitoring/identity/*.sealed.yaml manifests/monitoring/credentials/*.sealed.yaml
do
  kubeseal --kubeconfig "$KUBECONFIG" --context comweb-k8s-dev \
    --controller-namespace sealed-secrets --controller-name sealed-secrets-controller \
    --validate < "$f" || exit 1
done
kubectl --context=comweb-k8s-dev kustomize manifests
kubectl --context=comweb-k8s-dev apply --dry-run=server -k manifests/monitoring/bootstrap
kubectl --context=comweb-k8s-dev apply --server-side --dry-run=server -k manifests/monitoring/identity
kubectl --context=comweb-k8s-dev apply --server-side --dry-run=server -k manifests/monitoring
```

Effectuer les contrôles de contexte ci-dessus dans chaque terminal. Après
réconciliation, vérifier les trois applications, le hook dans l’historique
de l’opération et les 19 collecteurs. N’ouvrir le tunnel que sur localhost.

```sh
kubectl --context=comweb-k8s-dev -n argocd get application root monitoring-identity monitoring
kubectl --context=comweb-k8s-dev -n monitoring get pods,pvc,httproutes
kubectl --context=comweb-k8s-dev -n monitoring port-forward svc/prometheus 19090:9090
# Dans un autre terminal
python3 -B scripts/monitoring/verify.py --port 19090
# Après une connexion autorisée et le passage du collecteur
python3 -B scripts/monitoring/verify.py --port 19090 --require-login
python3 -B scripts/monitoring/check.py --prometheus http://127.0.0.1:19090
```

Le [contrôle de disponibilité](../scripts/monitoring/verify.py) peut aussi
s’exécuter sans `--port` pour tester seulement HTTPS, le refus des accès
anonymes, le départ PKCE et la découverte du fournisseur. Il ne valide pas
la connexion d’une personne. Avec le tunnel, attendre la première collecte
de chaque cible et la mise à jour des compteurs Grafana. Sur ce cluster,
le script exige les huit collecteurs de chaque nœud, les six composants
Argo CD, les deux composants Authentik et les 20 URL et modules attendus.
Le premier appel à kube-state-metrics peut encore omettre les pods et les
déploiements. Le contrôle vérifie leur présence avant de conclure. Le
compteur de tableaux peut rester nul pendant le démarrage. Après son premier
calcul, Grafana le met à jour toutes les minutes. Un total
de tableaux supérieur à 21 est possible si des éditeurs en ajoutent. Les
erreurs de compactage et d’écriture du WAL portent sur toute la durée de
vie du processus Prometheus. En cas d’erreur, vérifier les compteurs sur
la dernière heure dans la vue Supervision.

Les résultats vides et non finis sont distingués des erreurs. Pour les
compteurs, attendre au moins deux collectes, davantage pour les requêtes à
fenêtre longue. Contrôler les cibles dans `http://127.0.0.1:19090/targets`.
Vérifier séparément `up` et `probe_success`. En cas de panne, confronter
l’URL publique, la NetworkPolicy, les endpoints et les labels de découverte
au rendu de la révision active.

### Diagnostic d’une connexion

Une page de connexion accessible et un émetteur valide ne garantissent pas
la fin du parcours. Le contrôle `--require-login` recherche un retour OIDC
réussi et une requête authentifiée par session dans les compteurs du processus
Grafana courant. Ces deux observations sont globales. Elles ne désignent
aucune personne et ne prouvent pas qu’il s’agit de la même session.
Une nouvelle instance remet les compteurs à zéro.

En cas d’erreur après le retour d’Authentik, ouvrir **Supervision · collecte
et stockage**, rubrique **Accès à Grafana**. En l’absence d’accès à
l’interface, vérifier les compteurs via le tunnel local. Une erreur 404
pendant la recherche du courriel impose de contrôler le paramètre
`email_attribute_path` dans le fichier de configuration réellement monté.
Un refus antérieur au retour OIDC relève des groupes et des politiques
Authentik. Ne pas publier de journal brut, de jeton ou d’URL de retour.

## Rétention et limites

Les neuf pods de supervision demandent 704 Mio au total. Prometheus réserve
320 Mio sur les 512 Mio de sa limite. Mesurer son usage pendant la collecte,
une consultation et une compaction avant de réduire ces valeurs.

L’intervalle habituel est de 60 secondes et celui des trois API de
120 secondes. Les [filtres](../manifests/monitoring/prometheus/config/prometheus.yml)
limitent les familles, les dimensions et la taille des collectes. Deux requêtes
peuvent s’exécuter simultanément, avec une limite de 1,5 million d’échantillons
par requête. Les graphiques demandent 480 points par série au maximum.
Pour l’explorateur de métriques et les deux graphiques de trafic de l’API,
la cible est de 180 points. Les graphiques par verbe et par code HTTP
utilisent un pas minimal de deux minutes, adapté à la cadence de collecte.

Dans [Supervision](https://grafana.web.magellan.fpms.ac.be/d/comweb-monitoring),
les volumes avant et après filtrage cumulent les passages des dix dernières
minutes. Les trois API comptent donc normalement cinq passages chacune et
les autres cibles dix. Le pourcentage écarté porte sur les échantillons
présentés aux filtres. Pour évaluer l’espace disque, consulter la taille
des blocs compactés, du journal et des fragments actifs.

Prometheus compresse son journal et supprime les blocs complets les plus anciens au
premier seuil atteint entre 15 jours et 4 Gio. Les blocs ouverts, le WAL et
le compactage requièrent une marge supplémentaire. Surveiller la croissance
dans **Supervision** et l’espace physique dans **Volumes et disques**.
Le volume local de 6 Gio n’est pas répliqué. La perte du nœud peut rendre
l’historique indisponible. Le dépôt permet de recréer collecte et tableaux,
sans restaurer les échantillons perdus.

Les volumes locaux d’Alertmanager (256 Mio) et de ntfy (512 Mio) portent
la demande totale à 6,75 Gio. Alertmanager conserve l’état de déduplication
et des silences pendant 72 heures. ntfy garde ses messages 24 heures,
ses autorisations et ses inscriptions Web Push sur son propre volume.
Les trois PVC exigent confirmation avant élagage ou suppression par Argo CD.

Les compteurs etcd proviennent de l’API et ne prouvent pas le quorum.
MySQL est suivi par ses sondes et ressources Kubernetes, MetalLB par ses
démons et les services annoncés. Les certificats éphémères de ses métriques
ne fournissent pas de chaîne de confiance exploitable ici. Aucun contournement
TLS, accès SQL ou enregistrement d’identité n’est nécessaire à la collecte.

En cas de régression, revenir par commit aux versions cohérentes du code de
génération, des JSON et des manifests, puis vérifier les deux applications.
Si la route doit être suspendue, la retirer de Git en conservant la supervision
interne. Ne pas supprimer le namespace, les volumes, les clés ou des comptes
comme procédure de retour arrière.
