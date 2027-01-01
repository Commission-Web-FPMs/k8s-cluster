# Journal opérationnel (UTC)

## 2026-12-31 21:10 — Inventaire et préservation

- Base k8s-cluster 6ee602e. Relecture du mandat, création de AGENTS.md, de
  l'index et du suivi. Le dépôt public reçoit une copie expurgée du mandat.
- Vérification GitHub, nœuds, applications Argo CD, routes, images et VM.
  L'accès direct aux VM a expiré. Connexion établie par le bastion avec
  l'inventaire privé, sans changer les accès. Les trois VM sont identifiées.
- Création des quatre dépôts privés CAP et Actif, sans modification des originaux.
  CAP contient des changements locaux applicatifs en plus des données.
  Actif est issu de dashboard-mag et a aussi des changements locaux.
- Première livraison du chart Site Fédé develop c7c75c3. HTTPS valide sur la
  vitrine, une page interne et les ressources statiques. CI source en cours.
- Sauvegardes logiques de CAP et Actif et archives des fichiers des deux VM,
  chiffrées hors Git. Contrôle du déchiffrement en flux. Poursuivre les
  restaurations isolées et le rapprochement des sources.

## 2026-12-31 21:13 — Livraison de Site Fédé DEV

- Le lot documentaire c25c51e est publié sur main. Le dépôt de déploiement
  de la vitrine a exactement deux branches, main et develop. Limitation du
  générateur à ces deux branches afin de ne pas publier de branches de travail.
- Code 312d44e, workflow 53038692215, chart d4b7508. Les deux applications
  sont synchronisées et saines. [Résultats et écarts de contenu](../applications/site-fede.md).
- Les 47 URL contrôlées sur DEV répondent. La branche main et le domaine
  historique restent inchangés. Vérifier la réconciliation du filtre Argo CD.

## 2026-12-31 21:23 — Versions publiques et préparation des namespaces

- c38748a vérifié sur root et ses hooks, Synced, Healthy, Succeeded. Le
  filtre Site Fédé conserve main et develop.
- [Sources, droits et décision de livraison](../repositories.md). Échec
  HTTP 422 de création de clé de déploiement. Aucun changement de la règle.
  Les versions des images sont publiées sur des branches dédiées. Le premier
  push n'a pas démarré les builds, déclenchés via workflow_dispatch.
- CAP 5e46e22, chart f78f30f puis 385a281. Actif b057949, chart e486ce3
  puis 3d5caa6. Quatre CI réussies (53040191697, 53040196893, 53040230072,
  53040235021), huit empreintes GHCR vérifiées anonymement. Helm lint et
  template puis validation client des deux environnements pour chaque chart.
- Les quatre nouveaux domaines ont un certificat valide, réponse 404 avant
  publication des routes. Ajout des namespaces, quotas, politiques réseau,
  stockage Retain, rôles et bases dédiés. Contrôle du rendu Kustomize,
  56 ajouts et aucun objet existant modifié. SealedSecrets vérifiés par
  le contrôleur du cluster. Le nom de service initial était incorrect,
  le contrôleur se trouve dans le namespace sealed-secrets.
- Prochain contrôle sur le cluster avant activation OIDC et exposition des routes.
- La publication des objets chiffrés a été suspendue pour confirmer le
  périmètre de diffusion. Les douze alertes de l'analyse de secrets dans
  les deux dossiers applicatifs correspondent aux champs encryptedData des
  SealedSecrets, contrôlés par kubeseal. Pas d'alerte dans le code des apps.
- Autorisation explicite reçue pour publier les SealedSecrets de recette CAP et Actif.

## 2026-12-31 21:27 — Restauration et stockage des validations

- [Rapport complet](../backup-restore.md) et [constats Carte Fédé](../applications/carte-fede.md).
  Tests isolés des six bases terminés. Le rapport chiffré a fait l'objet
  d'une relecture. Aucune fusion. Les sources continuent de recevoir du trafic.
- 3bb12d0 publié. Une demande de rafraîchissement Argo CD a lancé la
  comparaison. Les PVC WaitForFirstConsumer attendaient les pods d'une vague
  ultérieure. Quatre Jobs temporaires initial-storage-check sans réseau ont
  monté les quatre volumes en lecture seule. Les quatre sont passés et les
  volumes sont liés. Ajout du contrôle Sync de vague 0 pour les reconstructions.
  Aucun accès aux volumes des VM. Les quatre PV sont sur le même nœud.
  Ils ne constituent pas une architecture de production redondante.
- Première réconciliation du rôle CAP MAIN en erreur en attendant le droit
  CNPG de lire son Secret. La règle est apparue automatiquement. Vérifier
  l'application du rôle et de la base avant toute connexion applicative.
- À 21 h 27, les deux bases CAP et leurs rôles sont Applied=true, sans modification de privilège manuelle.

## 2026-12-31 21:29 — Identité et accès aux bases de validation

- 5367ce1, quatre volumes liés. Les deux serveurs MySQL sont prêts, les
  deux bases CNPG ont le bon propriétaire. Le réglage de connexion PGDATABASE
  ne traite pas une URI complète, test local au conteneur en lecture seule.
  Le Job dédié sélectionne désormais le rôle et la base par namespace et
  retire les droits PUBLIC uniquement aux deux nouvelles bases de validation.
- Provisionnement transactionnel de quatre clients indépendants, callbacks
  HTTPS stricts, accès réservé aux comptes de test et groupes de recette.
  Aucune identité humaine importée ou modifiée, aucun jeton d’administration
  transmis aux applications. Validation du rendu des quatre clients et
  admission des Jobs par le serveur en simulation. Vérifier la réconciliation
  et la découverte OIDC avant les essais de connexion.

## 2026-12-31 21:30 — Première livraison des quatre recettes

- 3c24091. Les quatre clients confidentiels sont provisionnés, uniquement
  authorization_code. Les quatre documents de découverte HTTPS donnent les
  issuers attendus et les callbacks sont stricts. Les liaisons de groupes
  sont en place. Aucun rôle métier accordé automatiquement.
- Les droits CONNECT des rôles CAP sont désormais mutuellement exclusifs
  entre DEV et MAIN. Les deux bases MySQL ont un seul pod prêt chacune.
- Validation serveur des quatre AppProjects et de l'ApplicationSet. Les
  quatre rendus Helm, avec les fichiers image.yaml issus de la CI, ont passé
  la simulation serveur dans leur namespace. Déployer puis contrôler les
  images effectives, les restrictions de recette, les sondes et la connexion.
- Nouveau lot graphique Actif e036c78 sur develop. Le premier push n'a
  pas produit de lancement visible, démarrage du workflow par dispatch.

## 2026-12-31 21:35 — Routes CAP et Actif

- GitOps 0ed9fe5. Quatre applications synchronisées et saines, dix pods
  prêts. Les routes indiquent Accepted et ResolvedRefs. Les quatre entrées
  HTTPS renvoient néanmoins 500, y compris les sondes applicatives publiques.
- Les journaux Traefik indiquent le refus de charger les filtres ExtensionRef
  dans les quatre nouveaux namespaces. Seuls ceux de Carte Fédé figurent
  dans la liste du fournisseur kubernetesCRD. Accord explicite reçu pour
  ajouter uniquement les quatre namespaces de validation. Les contrôles
  d'origine et d'accès MAIN restent en place, le proxy TLS est inchangé.
- Kustomize et simulation serveur de l'Application Traefik réussis. Diff
  de configuration limité aux quatre noms. Le DaemonSet part de trois
  instances prêtes, remplacement progressif avec maxUnavailable à zéro.
  Vérifier la réconciliation, l'accès anonyme, l'accès de recette et les
  services historiques après déploiement.
- CAP b4a070c sur develop. Les vues de commande et d'administration, le
  catalogue et la navigation ont été revus sur quatre largeurs. Le patch
  brut ne s'appliquait pas à la version nettoyée. Les deux exports ont été
  normalisés, puis comparés avant publication. Contrôle Gitleaks vierge.

## 2026-12-31 21:38 — Validation des accès et import des données

- f8294d1 et Traefik synchronisés, trois instances mises à jour et prêtes.
  Les quatre sites et les sondes répondent 200 avec les accès prévus.
  La protection MAIN refuse l'accueil et l'API en anonyme (401). Les
  endpoints de connexion redirigent vers les quatre clients attendus,
  par HTTPS avec PKCE S256. Un démarrage de flux ne valide pas sa conclusion.
- [Répétition des imports](rehearsal.md) réussie. CAP et Actif reçoivent
  les données historiques sur copies distinctes. Les premiers déploiements
  synthétiques n'étaient destinés qu'aux vérifications techniques.
- À la demande de la Commission, préparer les deux MAIN avec les archives
  réelles sous accès restreint et sans écritures métier. Les DEV publics
  doivent uniquement recevoir le catalogue public et les disponibilités des
  postes, sans identités ni historique. Les sources continuent de fonctionner.
- Préparation d'une base CAP supplémentaire, propriétaire sans connexion,
  conservation sur suppression de la ressource. Kustomize et simulation
  serveur des deux objets CNPG réussis. L'import et la vérification des
  droits sont des étapes distinctes. Aucun écrasement de la base initiale.
- CAP b4a070c, workflow 53042232966 déclenché manuellement et réussi.

## 2026-12-31 21:48 — Socle de supervision

- Extension demandée hors du mandat applicatif initial. Cluster et branche
  vérifiés sur 6e2e5ce, root Synced et Healthy, trois nœuds Ready. Le premier
  contrôle a observé une synchronisation CAP en cours, terminée sans intervention.
- Metrics Server déjà géré par k0s. API disponible, mesures des trois nœuds
  et de 62 pods. Ajout du [socle isolé](../monitoring.md) sans changement du
  proxy, de la distribution ou des applications. Valider sa réconciliation
  avant de démarrer la collecte et la configuration OIDC.
- Rendu Kustomize comparé à la base, 135 objets conservés et 5 créations.
  La simulation de création du namespace ne le matérialise pas pour le
  quota. Les trois objets locaux ont passé l’admission serveur dans un
  namespace de substitution en simulation, à revérifier dans monitoring.

## 2026-12-31 21:52 — Vitrine et première étape du thème

- [Site Fédé](../applications/site-fede.md) réconcilié. DEV 5302444/b356853
  et MAIN 93d267d/d68e365, workflows 53042448431 et 53042870598. Les
  53 contrôles HTTPS sur chaque hôte et les tests Chrome sont réussis.
  Des 502 ont accompagné le changement de port du serveur MAIN temporaire.
  Deux passages complets ont réussi après stabilisation. La Commission
  a décidé de garder le PV supplémentaire, neuf médias et la liste du
  comité hors de GitHub. Le domaine Vercel est inchangé.
- Demande complémentaire de déployer le thème FPMs existant. Une seule
  marque Authentik, paramètres graphiques d'origine. Le thème 0.2.0 de
  Commission-Web-FPMs/authentik-theme, révision 1feb7cf, passe les tests
  de construction et contraste. Contrôle SHA-256 de l'archive, sept
  ressources répertoriées et Gitleaks vierge. Le script de vérification
  est dans scripts/authentik-theme. Simulation serveur des ConfigMaps et
  de l'Application réussie. Première étape limitée au montage en lecture
  seule côté serveur et worker. Tester la livraison des fichiers avant
  d'activer la marque. Conserver les flux et les méthodes de connexion.
- Les interventions de supervision effectuées en parallèle ne font pas
  partie de cette livraison. Les modifications restent séparées.

## 2026-12-31 21:56 — Collecte, tableaux et accès Grafana

- Socle 4a5a8a3 observé sur le cluster après demande de rafraîchissement
  Argo CD. Les cinq ressources sont présentes. Une expiration TLS vers
  l’API interne a déclenché une reprise automatique des hooks de root.
  Les trois nœuds restaient Ready et l’API externe répondait à readyz.
- [Supervision](../monitoring.md) séparée de root, 17 collecteurs, 17 sondes
  HTTPS, 14 règles, 21 dashboards. Simulation serveur stricte et promtool
  3.17.0. Une collecte API mesurée passe de 73 961 à 1 923 échantillons.
  Les 16 URL préexistantes répondent comme prévu, Grafana répond 404 avant
  publication. Les deux enveloppes strictes sont validées par kubeseal.
  Les cinq alertes Gitleaks concernent uniquement des champs chiffrés.
- Grafana 13.4.1 local, relecture des 21 tableaux et 11 parcours OIDC
  synthétiques. Le premier essai sans administrateur interne bloquait le
  changement de rôle Editor vers Viewer. Une identité interne sans login
  local, avec mot de passe scellé, permet la rétrogradation. Tous les accès
  humains passent par les groupes Authentik. Vérifier la réconciliation,
  les collectes, les mesures et la route en ligne avant conclusion.

## 2026-12-31 22:00 — Recettes sur données réelles et SSO

- Base de revue CAP 6e2e5ce, propriétaire sans connexion. Une exécution à
  blanc a validé les totaux et la sélection de fichiers. Restauration dans
  la base vide, contrôle des cinq tables d'origine, ajout des deux tables
  applicatives et import des documents. 272 comptes, 421 commandes,
  2 206 lignes, 279 fichiers, zéro relation orpheline, zéro lien humain.
  Le processus de l'image finale lit les bons totaux, le montage est en
  lecture seule et l'application refuse la commande de contrôle avec 403.
- [CAP](../applications/site-cap.md) f19c0ba, chart DEV 385a281 et MAIN 8bbd200,
  Actions 53043760461 et 53044400730. Les 14 tests SQLite et la CI
  PostgreSQL ont réussi. Les 25 pages Astro ont été construites. Les cinq
  documents initiaux du DEV sont séparés de la copie MAIN. Le DEV a reçu
  anonymement 203 articles et 14 catégories publics, sans les profils. Les
  images diffusées en DEV ont été reconstruites sans métadonnées privées.
  Le second passage de l'import public n'a changé aucun article. L'article
  dont le tarif est vide porte « Prix à confirmer » dans le navigateur.
- [Actif](../applications/site-actif.md) 0e2d41b, chart DEV 670ba45 et MAIN
  03a203e, Actions 53042949487 et 53043492129. Les 12 tests sont passés.
  L'import séparé a conservé les 8 934 lignes de six tables, y compris les
  21 comptes. Les 7 tables ont passé CHECK TABLE. Le compte du chargeur
  de la copie est verrouillé et sans droit. Le processus du déploiement
  confirme la base de revue, le mode de lecture et les 9 postes.
- [Contrôles communs](../environments.md) en HTTPS réussis sur les quatre
  hôtes, en anonyme et avec accès de recette MAIN. Le contrôle intégral
  inclut les 203 URLs d'images par environnement CAP. La collecte VM
  reste la source des états publics. Le relais d'Actif filtre les champs
  et masque les utilisateurs. Les neuf postes sont visibles dans Codex.
- Le passage initial au clavier sur l'identification Authentik puis un délai
  de navigation trop court n'ont pas établi une session vérifiable. Nouveau
  test avec le bouton natif, compte synthétique autorisé en DEV et contrôle
  du retour à la première réponse. Connexion unique Actif puis CAP,
  profils 200, administration 403, fermeture 200 et profil 401 sur les deux.
  Aucun accès humain ni écriture métier de production. Les cookies de
  session applicatifs respectent les attributs attendus.
- Les huit applications sont synchronisées et saines. L'opération root
  démarrée sur 4a5a8a3 a rencontré des délais de négociation TLS avec l'API
  Kubernetes interne. Nouvelle tentative automatique, les contrôles de
  stockage réussissent. Pas de suppression manuelle de hook ou de finalizer.
  La configuration dbbaa8d reste à vérifier après cette opération.

## 2026-12-31 22:14 — Disponibilité et placement des collecteurs

- À 22 h 07 puis 22 h 09 UTC, deux nœuds ont perdu le statut Ready.
  Les deux VM répondaient en SSH, avec une pression complète d’E/S de
  69 à 75 % sur une minute. Plusieurs routes ont renvoyé 502 ou 503.
  Aucun pod du namespace monitoring. La cause n’est pas établie.
- Les trois nœuds sont revenus Ready à 22 h 11. Les trois instances
  PostgreSQL sont de nouveau disponibles. Réponses HTTP 200 sur les
  disponibilités CAP et Actif DEV et sur Site Fédé MAIN, 503 sur la sonde
  Authentik. Pas de redémarrage forcé, de suppression ni de bascule.
- Préférences de placement pour répartir les écritures et démarrages de
  la supervision. Ajout des échanges de pages et de la file d’E/S à la
  collecte filtrée. Rendu Kustomize et admission stricte simulée sur les
  trois nœuds prêts, configuration vérifiée avec promtool 3.17.0.
- À 22 h 15, nouvelle perte du statut Ready sur le nœud du primaire.
  Les quatre URL renvoient 503, l’API de Metrics Server est indisponible.
  Les statuts Argo CD des sites indiquent encore Healthy. Les contrôles
  directs restent nécessaires. Promotions des sites suspendues.
- Validation locale de 21 tableaux (403 requêtes, 19 sélecteurs) et de
  18 règles, dont simulations de perte de cibles et de pression soutenue.

## 2026-12-31 22:27 — Isolation de la supervision et disponibilité de la vitrine

- Nouvelle interruption du nœud de stockage à 22 h 22, sans Job OIDC actif.
  Les trois nœuds et le primaire ont repris, la pression complète d’E/S sur
  une minute reste supérieure à 70 % sur ce nœud. Aucune hypothèse sur le
  matériel n’a été validée.
- Vitrine DEV `1947af0`, 32 pages, deux alias et 404 conformes en HTTPS
  avant la nouvelle interruption. La navigation a été interrompue sur un
  503. Chart DEV `c82a55c`, deux réplicas sur des hôtes différents, sans
  changement d’image ou d’URL. Les deux nouveaux pods sont prêts.
- Isolation de la configuration OIDC pour ne pas relancer Authentik lors
  d’un changement de tableau. L’admission côté serveur a accepté les
  22 objets du socle, les 23 de supervision et les quatre du client OIDC.
  Le projet existant utilise l’application côté client. La première
  simulation côté serveur sur ce projet a rencontré un conflit de gestion
  de champs. La simulation avec le mode du contrôleur a réussi sans forcer
  l’écriture. Les deux enveloppes ont été validées sans changer de contenu.
- Huit tests de démarrage sur réponses simulées de l’émetteur. Contrôle
  local des agrégats Grafana après quatre connexions et sept refus, sans
  données personnelles. Validation promtool de 414 requêtes et 19 sélecteurs
  des tableaux, et de 18 règles. Mesures réelles encore à vérifier.

## 2026-12-31 22:36 — Placement de la configuration OIDC de recette

- À 22 h 30, nouvelle interruption du nœud de stockage. Site Fédé DEV
  continue à répondre 200, MAIN renvoie 503. Le chart MAIN `adfba99`
  reprend les deux réplicas sur des hôtes distincts.
- Le serveur et le worker Authentik ont repris. À 22 h 35, échec de
  l’opération root `90b9c07` après cinq réessais. Le Job
  `commission-preview-oidc` pour CAP et Actif a dépassé son délai sur le
  nœud du primaire. Le renouvellement des pods de recette est en cours.
- Le Job préfère désormais les nœuds sans serveur ou worker Authentik et
  sans primaire CNPG. Réservation de 256 Mio, limite inchangée de 384 Mio.
  Comparaison des 159 objets du rendu avec `dc4ffdb`, seuls ces deux champs
  diffèrent. Aucune modification du fournisseur, des clients, des groupes,
  des permissions ou des données. Simulation de création du Job avec nom
  temporaire acceptée par le serveur. Aucune suppression manuelle.

## 2026-12-31 22:53 — Limitation du premier démarrage de la supervision

- À 22 h 51 UTC, les trois VM présentent entre 59 et 72 % de blocage
  complet d’E/S sur une minute. Les délais de l’API du premier contrôleur
  sont dépassés. Deux conditions Ready sont Unknown à 22 h 53. L’API du
  troisième contrôleur répond. L’opération racine réessaie la génération
  des manifests. Les deux Applications de supervision sont encore absentes.
- Amorçage en Git limité aux deux enveloppes chiffrées, aux deux ConfigMaps
  et à la politique réseau du Job. Aucune création de pod ou de volume
  de supervision à ce stade. Réactiver les charges par paliers une fois
  les nœuds stabilisés. Les ressources déjà en service restent inchangées.

## 2026-12-31 22:54 — Présentations d’origine sur les trois sites

- [Site Fédé](../applications/site-fede.md) DEV `1947af0` et MAIN `92a6670`,
  charts `c82a55c` et `e452a64`. Les 32 pages par site, deux alias, le 404,
  les sitemaps et les neuf PDF par empreinte ont été contrôlés. Le bandeau
  retrouve ses proportions d’origine sur ordinateur. Le titre reste réduit
  sur mobile pour éviter une coupure. Vérification du clavier, du carrousel,
  de la navigation et du déclenchement de la vidéo avec un lecteur simulé.
- [CAP](../applications/site-cap.md) `9ba8ab0` et [Actif](../applications/site-actif.md)
  `536785f4` sur les branches develop et main. Les empreintes des huit images
  servies correspondent aux branches de publication. Les pages protégées
  ont été vérifiées par tunnel temporaire vers chaque service statique,
  avec refus anonyme en HTTPS. Les contrôles ne modifient aucune identité.
- À 22 h 50, les deux CAP sont Synced et Healthy. Site Fédé MAIN est Synced
  et Progressing, l’opération a réussi après deux reprises. Les deux
  réplicas distincts maintiennent la vitrine durant une perte de nœud isolée.
  La perte simultanée des deux nœuds à 22 h 53 donne des 503 sur la vitrine
  et sur CAP DEV. Les trois sites historiques répondent 200 à 22 h 54.
  Aucun changement des DNS, des sources de données ou du proxy.

## 2026-12-31 22:57 — Chronologies, sondes et démarrages échelonnés

- 21 tableaux, 451 panneaux et sections, 433 expressions et 19 sélecteurs
  vérifiés avec promtool. Chronologies natives testées dans Grafana avec
  des périodes de succès, d’échec et d’absence de mesure. Vérification du
  rendu sur mobile et bureau, puis retrait des textes tronqués dans les cases.
- 19 sondes HTTPS, dont la découverte OIDC et le refus de la recherche
  anonyme. Blackbox Exporter 0.30.0 a passé 391 contrôles locaux sur HTTPS
  simulé, y compris les codes inattendus, redirections et JSON incorrects.
  Les 18 règles passent sept scénarios et 62 assertions promtool.
- Simulation de la configuration complète avec les 23 objets de collecte
  et de consultation et les quatre objets de l’identité, acceptés en
  admission stricte sans écriture sur le cluster. Le PVC et son premier
  consommateur partagent la vague 2. Essai local du moteur Prometheus
  3.17.0, plafonds de 15 jours et 4 Gio, relecture à chaud validée.
  Le démarrage réel reste séparé de ces tests.

## 2026-12-31 23:06 — Configuration GitOps et préparation du client Grafana

- Applications `monitoring-identity` et `monitoring` Synced, Healthy et
  opération Succeeded sur `37156f2`. Les deux SealedSecrets sont Synced.
  Les 21 fichiers de la ConfigMap correspondent octet par octet aux fichiers
  Git, soit 384 377 octets. La racine traite encore ses hooks PostSync.
- Le Job de recette CAP et Actif a terminé en 26 secondes hors du nœud du
  primaire. Le Job Grafana privilégie à son tour un hôte distinct du serveur
  de dépôts, du fournisseur d’identité et du primaire. Le contrôleur a
  accepté les quatre objets de la configuration OIDC en simulation.
- Essai local du moteur de politiques et du profil du tag Authentik
  2026.8.2 avec Django et SQLite en mémoire. Sur 256 combinaisons de groupes,
  32 refus, 32 lectures et 192 éditions. Aucun utilisateur enregistré.
  Les événements d’import restent en mémoire avant formatage pour éviter
  l’affichage accidentel de la valeur d’une balise `!File`. Cinq échecs et
  une réussite simulés sans restitution de la valeur témoin.

## 2026-12-31 23:23 — Client Grafana et premières mesures du cluster

- Sur `b9767bb`, le Job OIDC a terminé à 23 h 14 min 22 s en 52 secondes.
  Il a validé le profil de groupe, les droits de six utilisateurs en mémoire
  et le client confidentiel dans Authentik. La découverte publique a renvoyé
  le bon émetteur et la méthode S256. Un retard de cache sur l’ancienne
  ConfigMap a entraîné un réessai. Application Synced, Healthy et opération
  Succeeded sur `2705c80`. Aucune session humaine utilisée.
- À 23 h 19, le primaire CNPG a changé au cours de l’incident. Le point
  d’écriture répond sur le nouveau primaire. Le serveur Authentik est resté
  indisponible après le retour des trois instances à 23 h 22. Le nœud de
  l’ancien primaire a ensuite perdu son bail et CNPG a déclaré deux instances
  prêtes. Aucun déplacement de données effectué par la supervision.
- Les trois node-exporter répondent avec leurs huit collecteurs actifs.
  Capacité mesurée de 103 441 707 008 octets par nœud, PSI et compteurs de
  pagination présents. Metrics Server indique 3 à 4 Mio par pod. Les deux
  autres collecteurs sont affectés au nœud en difficulté et restent Pending.
  Préférer un autre hôte que le worker Authentik y compris après bascule.
- Les 539 cas locaux d’inventaire et les 16 cas HTTPS simulés passent.
  Contrôle dans le navigateur à 320 et 390 px avec données simulées, axes
  de chronologie élargis et deux titres raccourcis après inspection.

## 2026-12-31 23:35 — Vérification des sondes et des rôles

- `f1c137e` contient les préférences de placement et les titres raccourcis.
  Les quatre titres restent entiers dans le navigateur à 320 px. Après un
  délai d’API sur la ConfigMap et un réessai, les 21 définitions installées
  sont identiques à Git, soit 384 428 octets. Les sondes distinguent le 200
  de Site Fédé du 503 de l’émetteur Grafana. Après un inventaire initial
  incomplet, kube-state-metrics expose 79 pods et 34 déploiements.
  Contrôle de 18 expressions de vérification avec 37 cas locaux.
- Dans un laboratoire local isolé, le Job a été appliqué deux fois à
  Authentik 2026.8.2 avec PostgreSQL 17.12. Grafana 13.4.1 a vérifié la
  signature du jeton après échange du code PKCE S256. Hôtes, ports,
  chemins et secrets du laboratoire remplacent ceux du déploiement.
  Les seuls comptes utilisés sont fictifs. Viewer, Editor, cumul des
  deux groupes et groupe technique ont donné les rôles prévus. Hors
  groupe, aucun code n’a été émis et les API Grafana ont refusé l’accès.
  Un passage Editor vers Viewer a conservé le même compte. Le retrait
  des groupes bloque la reconnexion, une session existante reste active
  jusqu’à déconnexion ou expiration. Déconnexion OIDC vérifiée.
- Sur le cluster, les cinq pods de collecte sont démarrés. Les pertes de
  bail continuent sur le nœud qui héberge le nouveau primaire, le SSO et
  le serveur de dépôts. À 23 h 35, le point d’écriture est indisponible,
  l’émetteur public renvoie 503 et Argo CD ne peut plus comparer certains
  manifests. Distinguer ces constats du test d’authentification isolé.
- Essai Prometheus 3.17.0 sous macOS arm64 en boucle locale. À vingt fois
  la cadence prévue, sur 58 cibles fictives, 21 511 séries actives, environ
  1,09 million d’échantillons, 882 évaluations sans erreur, 325 Mio de RSS
  maximale et 4,8 Mio de WAL. Cet essai ne mesure ni les cgroups Linux,
  ni le compactage, ni la rétention réelle. Réservation portée à 320 Mio,
  plafond maintenu à 512 Mio.
- Les deux graphes du trafic de l’API ont dépassé le plafond de requête
  sur six heures synthétiques avec 4 500 compteurs au pas de 60 secondes.
  Au pas de 120 secondes, les requêtes ont abouti avec un pic de 814 505
  échantillons par requête. Limiter le nombre de points dans ces graphes
  et l’explorateur sans augmenter le plafond de Prometheus.

## 2027-01-01 00:24 UTC — Reprise de la supervision

- Après redémarrage et passage des trois VM à 16 Gio de RAM chacune,
  les trois nœuds sont Ready avec 23 à 28 % de mémoire utilisée. L’API
  est prête, PostgreSQL annonce trois instances disponibles et la cible
  d’écriture est prête. L’émetteur OIDC Grafana, les deux API DEV et Site
  Fédé MAIN renvoient 200. Les cinq collecteurs sont prêts sur `f1c137e`.
- En laboratoire, la cadence multipliée par 60 avec compactage accéléré
  a atteint 408 Mio de RSS sur 58 cibles simulées. Les 18 règles passent.
  Grafana a transmis un pas de 120 s sur les cinq requêtes des panneaux
  ajustés, pour six heures affichées. Vérifier la charge et la rétention
  dans le cluster après la création du volume local par GitOps.

## 2027-01-01 00:29 UTC — Collecte active et publication de Grafana

- Sur `383ce45`, la racine et les deux applications de supervision sont
  synchronisées et saines. Prometheus est prêt depuis 00 h 28. Son volume
  local de 6 Gio est lié sur un autre nœud que le primaire PostgreSQL.
  Les deux fichiers de configuration et les 21 tableaux correspondent à Git.
  Les 17 sondes des services déjà publiés passent.
- Actif DEV utilise `mysql-b` et garde le premier volume `mysql` lié.
  Les huit références de PVC vues par kube-state-metrics confirment les
  quatre montages des applications CAP et Actif. Déterminer le PVC
  depuis les pods actifs ou en attente pour écarter les anciennes copies.
- Les cinq objets Grafana et la configuration de collecte ont passé
  la validation serveur avant activation. Contrôler la route, les
  permissions et les 58 cibles après la réconciliation.

## 2027-01-01 00:35 UTC — Connexions à Grafana sans courriel

- À 00 h 32, sur `db8f937`, la route publique est acceptée. Le navigateur
  atteint le formulaire Authentik. Les huit accès anonymes aux données
  et métriques sont refusés. Les 58 cibles et les 19 sondes répondent.
- Le retour OIDC a néanmoins échoué trois fois lors de la résolution du
  courriel. En son absence, Generic OAuth a reçu une réponse 404.
  Essai local sous Grafana 13.4.1 avec deux sujets distincts, un champ
  absent puis vide. Avec une adresse de repli par sujet, les deux rôles
  sont respectés. L’ajout d’un courriel conserve le même identifiant et
  le retrait des groupes empêche la connexion suivante.
- Réduire à une minute le délai de mise à jour des compteurs globaux de
  Grafana, dont le nombre de tableaux. Le réglage initial de 30 minutes
  laissait le compteur à zéro après le démarrage. Contrôler à nouveau
  l’accès et le compteur après remplacement du pod par Argo CD.

## 1er janvier 2027 · 00 h 37 UTC · Reprise des quatre sites et thème Authentik

- L'[incident 0011](../incidents/INCIDENT-0011-noeuds.md) consigne les
  échecs de synchronisation, les bascules PostgreSQL automatiques, la
  suspension des seules API et bases de recette, puis le passage à 16 Gio
  par VM. Les six déploiements sont revenus à un réplica. Les cinq volumes
  sont liés. Vérifier les écritures contemporaines des bascules avant toute
  opération de production. Les anciens systèmes et les données sont conservés.
- Les contrôles après reprise ont vérifié Actif MAIN en lecture seule et
  Actif DEV par comparaison SQL, puis les relations CAP et les accès aux
  fichiers. Les 203 images de chaque catalogue et neuf postes de chaque
  Actif répondent. Les deux MAIN de recette refusent les accès anonymes.
  Les quatre démarrages de connexion OIDC atteignent les clients attendus.
- Le premier essai du thème en laboratoire a détecté le retour du titre
  natif du flux. Après correction, la
  [CI sur main](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53062368839)
  vérifie l’application répétée et le retour arrière. Les deux Jobs PostSync
  de `f1c1d30` ont réussi. L’API et les ressources servies correspondent au
  paquet contrôlé. Vérification du formulaire à 320, 390 et 1 280 pixels,
  boutons en français et titre de flux natif en anglais. Le modèle de
  confirmation DEV est référencé, sans envoi de courriel ni changement de
  méthode de connexion, de droits ou de session des utilisateurs.
- `2ae78a1` publie les guides et contrôles hors ligne après revue des
  champs sensibles. Les 13 tests de revue et les sept tests du thème
  passent. Les relevés détaillés, les sauvegardes et les décisions par
  personne restent privés. Aucune fusion n'est autorisée par les seuls
  rapprochements techniques.

## 2027-01-01 00:41 UTC — Contrôles de production après reprise

- Les 20 applications Argo CD sont synchronisées, saines et leur dernière
  opération a réussi. Les huit environnements applicatifs ont les révisions
  des charts et les 14 empreintes d’images attendues. Les 16 déploiements
  ont 22 pods prêts. Les huit routes applicatives sont acceptées.
  Après redémarrage, les 32 pages par environnement de Site Fédé concordent
  avec le build. Les 144 lectures HTTPS, dont les neuf PDF par environnement,
  ont renvoyé les résultats attendus. Une variante WebP identique entre
  DEV et MAIN présente une différence d’encodage mineure avec le build local.
  Les deux DEV de CAP et Actif servent leur catalogue et les disponibilités.
  Les deux MAIN de recette refusent les accès anonymes.
- Sur `641a4a0`, le fichier de configuration monté dans le nouveau pod
  Grafana est identique à Git. Le laboratoire avec Authentik, PostgreSQL
  et Grafana a reproduit la 404 puis validé deux comptes sans courriel,
  l’un en lecture et l’autre en édition. Le retrait des groupes entraîne
  un refus. Le passage à une adresse renseignée, puis son retrait, conserve
  le même compte. Sur le cluster, les compteurs ont confirmé une connexion
  OIDC réussie et des requêtes authentifiées par session après correction.
  Le navigateur d’essai anonyme atteint le formulaire du fournisseur.
  Aucun accès réel créé ou réattribué.
- Les deux SealedSecrets passent la validation du contrôleur et les
  39 vérifications d’autorisations Kubernetes sont conformes. Depuis le
  pod Grafana, Prometheus et les deux URL publiques de découverte et de
  clés sont accessibles. Les connexions directes aux deux exporteurs
  de service échouent comme prévu. Le pod ne monte aucun jeton Kubernetes.
- Les 17 collecteurs ont 58 cibles disponibles et les 19 contrôles HTTPS
  passent, refus attendus compris. Les 433 requêtes et les 19 sélecteurs
  de variables donnent des résultats finis sur les dix dernières minutes.
  Avec un Grafana local et un profil de test, les 29 vérifications de
  lecture contre le Prometheus réel couvrent les 21 tableaux et douze
  sélections d’environnement. Les 64 tests PromQL du suivi des volumes
  passent. Forcer l’affichage du nom du PVC même avec une seule série.
- À 00 h 41, sur dix minutes, 59 488 échantillons conservés pour
  1 096 839 présentés aux filtres, soit 94,58 % écartés. Le nombre
  d’échantillons précède la compression. Aucun bloc compacté à cet instant.
- Le rejeu de la règle `RefusOIDCGrafana` sur les mesures de l’incident
  a détecté les trois premiers refus puis les deux suivants. Le nouveau
  contrôle `--require-login` distingue une session effectivement observée
  de la seule disponibilité du formulaire.

## 2027-01-01 00:58 UTC — Vérification des accès et de la collecte

- À 00 h 51 UTC, le nouveau processus Grafana a compté deux connexions
  OIDC réussies et des requêtes sous session, sans nouvel échec de connexion.
  Les 19 règles sont évaluées. Les 58 cibles et les 19 sondes répondent.
  Le total des tableaux atteint bien 21. Le premier calcul prend parfois
  plusieurs collectes, indépendamment de la période de mise à jour suivante.
- Le [workflow de supervision](../../.github/workflows/monitoring.yaml)
  contrôle les rendus et les 452 expressions avec promtool. Sept mutations
  du rendu et une expression invalide ont été détectées en essai local.
  Les deux enveloppes ont aussi passé la validation du contrôleur du cluster.
- Le test de connexion utilise des services et des comptes éphémères.
  Le client a validé les permissions et l’inventaire des tableaux sur les
  services natifs isolés. La première exécution Compose revient à la CI.
  Aucun accès GitHub Actions au cluster ni changement des identités réelles.

## 2027-01-01 01:03 UTC — Mesure du filtrage sur une fenêtre commune

- La [CI du commit `043c207`](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53065871134)
  a réussi. Le client a validé le parcours HTTPS complet avec Authentik et
  Grafana dans le réseau interne Compose. Les deux rôles sans courriel, la
  continuité du compte, le refus hors groupe, les 21 tableaux et la source
  Prometheus sont vérifiés.
- À 00 h 59 UTC, la somme du dernier passage de chaque cible donnait
  95,81 % de filtrage. En dix minutes les filtres ont conservé 61 763 des
  1 130 219 échantillons proposés, soit 94,54 % écartés. Le premier calcul
  surpondère les trois API collectées toutes les deux minutes. Aligner les
  trois panneaux de volume et de filtrage sur dix minutes glissantes.
  Essais promtool à cadences mixtes, fenêtre partielle, vide et sans
  échantillon proposé. Le rendu passe l’admission serveur sans écriture.

## 2027-01-01 01:04 UTC — CAP, Actif et sauvegarde du SSO

- Les [quatre publications](../repositories.md#publications-automatiques)
  de CAP et Actif ont réussi automatiquement. Les empreintes des huit images
  publiques, les branches de promotion et les déploiements concordent.
  Les deux frontends de chaque environnement occupent des nœuds distincts.
- [CAP](../applications/site-cap.md) conserve les commandes annulées et limite
  la vérification des cartes. Les 17 tests passent sur SQLite et PostgreSQL.
  [Actif](../applications/site-actif.md) conserve les événements anciens et
  vérifie les autorisations avant notification. Les 20 tests et le scénario
  MySQL passent. Le premier démarrage MySQL en bac à sable a échoué.
  La reprise locale a utilisé un socket privé sans réseau.
- Les contrôles HTTPS, les 406 images du catalogue sur les deux hôtes,
  les neuf états de poste et les vérifications en lecture seule des copies
  de recette sont conformes. Les écritures restent sur les VM.
- Le responsable a validé le titre français, le lien d’aide commun, les clés
  d’accès facultatives et un second facteur obligatoire pour les administrateurs.
  La sauvegarde chiffrée préalable du SSO a été restaurée sans réseau.
  L’inventaire des relations et les décomptes correspondent. Les essais de
  connexion commencent sur une installation isolée avec des comptes fictifs.

## 2027-01-01 01:15 UTC — Répétition de la reprise des écritures

- Nouvelle capture chiffrée CAP et Actif à 01 h 08 UTC hors Git.
  Les deux [imports](rehearsal.md) avec les images MAIN ont réussi sur
  les copies isolées. Les schémas sont rejouables. Les lignes historiques,
  les relations et les fichiers sont conservés sans rattachement de compte.
- [Comparaison](../../scripts/restore/changes.py) avec le premier lot.
  Les contrôles CAP concordent. Les lignes d’activité Actif ont évolué.
  Le code de sortie 1 a signalé cet écart attendu. L’essai local détecte
  aussi une modification à décompte constant et refuse les entrées d’archive
  ambiguës. Les espaces temporaires ont disparu. Aucune copie de recette
  remplacée et aucun changement de flux sur les VM.

## 2027-01-01 01:20 UTC — Connexion et second facteur en laboratoire

- Accord du responsable sur le titre français, l’aide commune, les clés
  d’accès volontaires et la double authentification des administrateurs.
  La [configuration](../../manifests/authentik/login/reconcile.py) passe
  par le Job PostSync existant. La marque, les clients et les appartenances
  restent gérés séparément. La configuration de connexion est transactionnelle.
- Le premier client de test s’arrêtait sur le HTTP 302 de l’étape suivante.
  Le second cherchait le code dans une session Django interne. Suivre
  uniquement les redirections vers la même étape d’exécution, puis
  inscrire le client TOTP fictif avec le QR fourni par le serveur.
  Le [scénario corrigé](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53066835419)
  vérifie l’inscription, le refus d’une réponse vide et la connexion suivante.
- Le [test FIDO2 et récupération](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53066936724)
  utilise une clé éphémère et un compte jetable. Le secours n’a été exercé
  que dans le laboratoire. Le [bouton natif](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53067563363)
  et la suggestion du navigateur exigent la vérification de l’utilisateur.
  Un compte désactivé reste refusé. Un administrateur doit confirmer
  un code indépendant après une connexion par clé.
- Les [droits hérités](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53067685485)
  et les [contrôles publics](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53067977758)
  passent. Le [scénario complet](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53068087343)
  confirme aussi le maintien de la connexion par mot de passe puis clé
  de sécurité pour un administrateur déjà équipé. Les deux Jobs du rendu
  Kustomize ont passé l’admission serveur sans écriture. Contrôler ensuite
  le SSO partagé et les clients DEV selon le [guide](../authentik/connexion.md).

## 2027-01-01 01:28 UTC — Préparation des notifications

- À 01 h 19 UTC, Prometheus évaluait les 19 règles toutes les minutes.
  Aucun Alertmanager découvert, aucune alerte active. Les 21 tableaux
  montés correspondaient aux fichiers de Git. Les 433 requêtes et les
  19 sélecteurs avaient renvoyé des résultats finis. Deux lectures du port
  de métriques du serveur Authentik avaient échoué, sans échec des sondes
  publiques correspondantes. Un HTTP 503 d’Actif DEV coïncidait avec le
  remplacement du backend unique. Le passage suivant a réussi.
- Le mandat inclut désormais les notifications. Préparer deux volumes
  locaux indépendants pour la déduplication et les abonnements, sans
  modifier le volume Prometheus. Autoriser la résolution DNS des deux
  nouveaux composants. Les autres flux restent interdits par défaut.
- Le relais SMTP commun accepte STARTTLS et l’authentification de la
  boîte technique. La vérification IMAP en lecture seule permet de
  rechercher exclusivement les identifiants de test. Aucun envoi à ce stade.

## 2027-01-01 01:25 UTC — SSO partagé et retour dans les applications

- [Révision f41c975](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/f41c97549797ef294a0237cd35eeb829f3a2cd9b)
  synchronisée à 01 h 23 UTC. Les trois Jobs PostSync sont terminés.
  La [CI sur main](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53068579301)
  passe. La ConfigMap de connexion correspond au fichier versionné.
  Les deux parcours appliquent le contrôle administratif avant la session.
- L’API publique confirme le titre, le français, l’aide et les deux
  demandes WebAuthn. Un formulaire ouvert avant le déploiement conservait
  le choix initial. Le bouton de clé est visible sur un nouveau parcours
  lancé depuis CAP DEV. La grille du pied de page contraint le lien d’aide
  sur téléphone. Préparer une correction du thème.
- Le compte fictif a ouvert les deux applications en DEV avec une seule
  saisie, obtenu le refus des fonctions administratives, puis fermé
  chaque session locale. Les protections MAIN, les 406 lectures d’images
  et les neuf états de poste sur chaque hôte Actif sont conformes.
  Aucun accès réel créé ou modifié par ce test.
- Restauration isolée de la sauvegarde chiffrée prise après livraison.
  L’inventaire concorde. Le rapport privé confirme que les appartenances
  aux groupes sont identiques avant et après. Les changements antérieurs
  nécessitent une validation distincte. Les contrôles des dix historiques
  Git ne retrouvent aucune des archives privées comparées.

## 2027-01-01 01:40 — Livraison des alertes, identité et services

- Le socle 94cf1aa et le client ntfy bf86c51 sont synchronisés et sains.
  Les deux Jobs OIDC ont réussi, les six enveloppes sont acceptées et le
  fournisseur ntfy répond sur son URL de découverte HTTPS. Aucun compte
  personnel ou droit global ajouté. La [CI du client](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53070096683)
  vérifie aussi le refus hors groupe et l’annulation transactionnelle.
- Préparation d’Alertmanager interne et de ntfy derrière OAuth2 Proxy.
  Les essais isolés ont révélé un nombre JSON traité comme une chaîne
  dans le modèle ntfy. Après correction, le regroupement, les priorités,
  le retour à la normale et les deux canaux de secours sont conformes.
  Raccorder Prometheus après vérification de la route et de l’isolation,
  puis contrôler la réception effective des deux canaux en production.

## 2027-01-01 01:41 à 01:56 — ntfy et courriels en production

- Services d4fe7e3, collecte et routage 4511532. Révisions synchronisées,
  volumes liés et route ntfy acceptée. Les 22 contrôles HTTPS de la route
  passent. Le serveur interne refuse la lecture anonyme, le jeton émetteur
  en lecture et l’accès à un autre sujet. Le proxy requiert le groupe du
  client Authentik et PKCE. Aucun accès public à Alertmanager.
- [CI de livraison](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53070675768)
  validée sur SMTP jetable avec refus sans STARTTLS, reprise, regroupement,
  routage de secours et conservation du cache. Contrôle séparé dans Chrome
  avec un fournisseur OIDC synthétique sur boucle locale. Le sujet est
  ajouté automatiquement après connexion, le WebSocket reçoit un message
  à 390 px et le message reste visible à 1 280 px. Le réglage Web Push
  apparaît après autorisation. La langue fr-BE se replie sur le français.
- Test GitOps e333235 limité à une fenêtre absolue entre 01 h 48 et 01 h 52.
  Deux signaux critiques et un avertissement évalués par Prometheus, reçus
  par Alertmanager et regroupés en deux incidents. Abonné ntfy connecté
  avant déclenchement. Réception à 01 h 48 min 58 s (priorité 5) et
  01 h 49 min 23 s (priorité 2), puis deux résolutions de priorité 2 à
  01 h 51 min 58 s et 01 h 52 min 23 s. Les quatre messages distincts
  sont aussi dans le cache. L’alias technique de supervision reçoit un
  déclenchement critique et un rétablissement, aucun avertissement.
  Contrôle IMAP en lecture seule limité aux en-têtes du test et à leurs
  deux identifiants de message distincts. Aucune adresse de membre utilisée.
- Les profils Chrome jetables ont reçu par Web Push la critique et les
  deux résolutions. Le premier profil s’est fermé avant l’avertissement
  initial. Ce cas a été revérifié à 08 h 20. Les abonnements d’essai ont été
  retirés. Le contrôle a utilisé Chrome sur ordinateur, sans téléphone physique.
- b906411 retire les deux règles temporaires. Le fichier permanent est
  identique à 4511532. Les 22 règles sont évaluées sans erreur. Les
  21 fichiers montés dans Grafana correspondent au dépôt. Les 460 requêtes
  de panneaux et les 19 sélecteurs donnent 479 résultats finis et non vides.

## 2027-01-01 08:15 à 08:21 — Suivi de la remise et de la rétention

- Après plus de six heures, les 61 cibles et les 20 contrôles HTTPS
  répondent. Aucun redémarrage imprévu de ntfy ou d’Alertmanager.
  Trois blocs Prometheus totalisent 2 335 434 échantillons sur 5,53 h,
  soit environ 2,41 octets par échantillon, index compris. Le débit mesuré
  sur une heure conduit à une estimation provisoire de 379 Mio sur 15 jours
  avec le journal et les fragments observés, 473 Mio avec 25 % de marge.
  Ce calcul repose sur moins de 24 h de blocs. Le filtrage a retiré 94,45 %
  des échantillons présentés sur dix minutes. Le gain en octets dépend
  également de la cardinalité et de la compression.
- Le seuil de rappel Web Push coïncidait avec la suppression des
  inscriptions. c19c94e l’avance à 20 h pour une expiration à 24 h.
  Sur quatre inscriptions de laboratoire, une seule déclenche un rappel,
  l’inscription expirée est retirée. La configuration montée correspond au
  dépôt et les quatre messages antérieurs survivent au remplacement du pod.
- Deuxième test ciblé en production via l’API privée d’Alertmanager après
  redémarrage, sans modification de configuration. L’avertissement et son
  rétablissement sont tous deux reçus par Web Push dans Chrome et par un
  abonné ntfy en ligne. Aucun courriel avec cet identifiant. Les deux
  profils ont retiré leurs abonnements. Bilan cumulé des deux essais,
  six messages ntfy, deux courriels et aucune tentative en échec.
- La [sonde externe sur push](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53071012082)
  a réussi. Aucun événement planifié observé sur la première période.
  Une exécution à la demande a échoué sur les quatre points à 08 h 16
  alors que les contrôles locaux réussissaient. Cause non établie.
  8b24bd5 précise le diagnostic sans afficher de réponse, de cookie ni
  d’URL de connexion. Il réenregistre le quart d’heure hors du début
  d’heure. Les essais [sur push](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53112106584)
  et [à la demande](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53112149194)
  réussissent à nouveau.

## 2027-01-01 09:09 — Contrôle après livraison

- `root`, `monitoring-identity` et `monitoring` synchronisés sur 8b24bd5,
  sains et dernière opération réussie. La [CI](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53112106599)
  passe. Les 22 règles sont inactives. Les compteurs de Prometheus et
  d’Alertmanager ne signalent aucune alerte perdue ni notification abandonnée.
  Les six messages d’essai sont présents dans le cache de ntfy.
- Le workflow de sonde publique est actif sur la branche principale. Aucun
  passage planifié observé dans l’API avant 09 h 09. Réactivation de ce
  seul workflow alors qu’aucune exécution n’était en cours. Les contrôles
  internes fonctionnent indépendamment de ce déclencheur.
