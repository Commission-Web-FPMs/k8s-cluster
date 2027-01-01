> Cahier des charges reçu le 31 décembre 2026. Version publique sans noms de personnes, adresses internes ni commande de lancement. Les autorisations sont celles de la mission en cours. Voir [état vérifié](../handover/current-state.md).

# Migration, adaptation et standardisation de l'écosystème applicatif de la Commission Web FPMs sur Kubernetes

## Compléments du 31 décembre 2026

- Préserver les données antérieures et conserver des sauvegardes. Livrer
  progressivement les versions publiques assainies de CAP et Actif et leurs
  images. Conserver les anciens historiques de manière privée.
- Le mandat inclut le thème [Authentik de la Commission](https://github.com/Commission-Web-FPMs/authentik-theme),
  l’amélioration des interfaces mobiles et le contrôle de confidentialité.
- Reprendre l’identité visuelle d’origine de Site Fédé, CAP et Actif.
  Conserver les améliorations de navigation, d’accessibilité et d’affichage
  sur mobile ainsi que les protections des données.
- Ajouter la [supervision GitOps](../monitoring.md) avec Metrics Server,
  Prometheus et Grafana, des tableaux adaptés aux applications et au cluster,
  un stockage borné et un accès limité par groupes Authentik.
- Acheminer les alertes et les rétablissements par ntfy auto-hébergé et par
  courriel pour les incidents critiques. Protéger la consultation par
  Authentik, sceller les secrets et vérifier la remise en production.
- Présenter les vrais contenus publics en DEV. Utiliser les copies restaurées
  dans les MAIN protégés, sans transfert du trafic ni des écritures courantes.
- La republication des nouveaux documents et médias de la vitrine est limitée
  par la [décision explicite sur les éléments exclus](../applications/site-fede.md).
  Ces précisions complètent le texte initial conservé ci-dessous.

## 1. Mission générale

Agis en tant qu'ingénieur DevOps, administrateur système, architecte logiciel et développeur full-stack pour la Commission Web de la Faculté Polytechnique de Mons.

Ta mission est de migrer, adapter, standardiser, sécuriser et documenter les applications existantes de la Commission Web sur son cluster Kubernetes.

Carte Fédé constitue l'application de référence pour l'architecture, les déploiements, les environnements DEV et MAIN, les workflows CI/CD, l'intégration Authentik et les conventions GitOps.

L'objectif est d'obtenir un écosystème applicatif homogène, maintenable, documenté et administrable par les membres de la Commission Web.

Tu dois réaliser concrètement les travaux nécessaires, et non simplement produire une étude ou un plan de migration.

### Objectifs permanents

- Migrer les applications encore hébergées sur des VM indépendantes.
- Adapter leurs codes sources à l'architecture Kubernetes existante.
- Standardiser les architectures applicatives sur le modèle de Carte Fédé.
- Disposer d'environnements DEV et MAIN pour chaque application.
- Exposer chaque environnement via son propre FQDN HTTPS.
- Disposer de FQDN temporaires pour les environnements MAIN avant la migration effective.
- Automatiser les déploiements via GitHub Actions et ArgoCD.
- Centraliser l'authentification via Authentik.
- Conserver impérativement tous les utilisateurs existants.
- Rapprocher les identités correspondant à une même personne.
- Préserver toutes les données métier, historiques, permissions et relations.
- Centraliser les repositories officiels dans l'organisation Commission-Web-FPMs.
- Centraliser la documentation dans le repository k8s-cluster.
- Documenter les changements, décisions, erreurs et tentatives échouées.
- Commit et push après chaque changement validé.
- Permettre la reprise intégrale de la mission par un autre agent.
- Garantir la continuité des services existants.

---

# PARTIE I — PÉRIMÈTRE ET INFRASTRUCTURE

## 2. Sources d'information

### Inventaire réseau et infrastructure

Utilise le fichier fourni :

`IPListing (extrait privé).xlsx`

Analyse les informations relatives aux machines, adresses IP, hostnames, réseaux, services et infrastructures.

Confronte systématiquement les informations de l'inventaire à l'état réel des machines.

Ne considère pas une information documentaire comme une preuve suffisante de l'état actuel de production.

### Organisation GitHub officielle

https://github.com/Commission-Web-FPMs

Cette organisation doit devenir la source de vérité pour les applications et leurs configurations de déploiement.

### Repository principal de l'infrastructure

https://github.com/Commission-Web-FPMs/k8s-cluster

Ce repository constitue la source de vérité pour :

- L'infrastructure Kubernetes.
- Les configurations GitOps.
- La documentation technique.
- Les décisions architecturales.
- Les procédures d'administration.
- Les procédures de dépannage.
- Le suivi de la migration.
- Les incidents et erreurs rencontrés.
- Les consignes permanentes des agents.
- Les informations nécessaires à la reprise de la mission.

### Repositories applicatifs connus

Carte Fédé :

- https://github.com/Commission-Web-FPMs/carte-fede
- https://github.com/Commission-Web-FPMs/carte-fede-deployment

Site Fédé :

- https://github.com/Commission-Web-FPMs/site-fede
- https://github.com/Commission-Web-FPMs/site-fede-deployment

Site CAP :

- https://github.com/theau-pauwels/site-cap

Site Actif :

- Repository à identifier à partir de l'inventaire, des organisations GitHub et de la VM existante.

Analyse les repositories, leurs branches, leurs historiques, leurs workflows et leurs configurations de déploiement.

## 3. Périmètre de migration

| Application | IP historique | Mission |
|---|---|---|
| Carte Fédé v2 | [adresse interne] | Vérifier le déploiement existant et utiliser son architecture comme référence |
| Site CAP | [adresse interne] | Migrer et adapter intégralement |
| Site Actif | [adresse interne] | Migrer et adapter intégralement |
| Site Fédé | À vérifier | Vérifier et compléter sa conformité au modèle de Carte Fédé |

Pour chaque application, vérifie si elle est déjà partiellement ou entièrement déployée sur Kubernetes.

Ne recrée pas inutilement un déploiement fonctionnel.

### Hors périmètre

Ne modifie pas :

- Game 25.
- Site web Magellan.
- Infrastructure Dokploy sur [adresse interne].
- DMZ 1 sur [adresse interne].
- DMZ 2 sur [adresse interne].
- Configuration CARP sur [adresse interne].
- Les autres services du Magellan non concernés par cette migration.

Aucune modification ne doit perturber les services hors périmètre.

## 4. Infrastructure Kubernetes existante

Le cluster Kubernetes existe déjà.

Ne le reconstruis pas et ne remplace pas ses composants fonctionnels sans nécessité démontrée.

### Configuration déclarée à vérifier

| Paramètre | Valeur |
|---|---|
| Nom du cluster | comweb-k8s-dev |
| Distribution | k0s |
| Version déclarée | v1.36.4+k0s.0 |
| Déploiement | k0sctl |
| GitOps | ArgoCD |
| Datastore | etcd |
| CNI | kube-router |
| Routage | BGP |
| Load balancing interne | Envoy Proxy |
| Authentification centralisée | Authentik |
| Architecture | 3 nœuds controller + worker |

### Nœuds

| Hostname | IP |
|---|---|
| k8s-dev-vm0 | [adresse interne] |
| k8s-dev-vm1 | [adresse interne] |
| k8s-dev-vm2 | [adresse interne] |

### Réseau

| Paramètre | Valeur |
|---|---|
| Réseau physique | [réseau interne] |
| Subnet | [adresse interne] |
| Pod CIDR | [adresse interne] |
| Service CIDR | [adresse interne] |
| Floating IP Pool | [adresse interne] |
| Destination actuelle des wildcards | [adresse interne]:80 |

### Reverse proxy

Nginx Proxy Manager est hébergé sur [adresse interne].

Les configurations connues comprennent :

- `*.fede.fpms.ac.be` → `http://[adresse interne]:80`
- `*.web.magellan.fpms.ac.be` → `http://[adresse interne]:80`

La terminaison TLS est assurée par Nginx Proxy Manager avec des certificats Let's Encrypt.

Réutilise les wildcards et l'architecture existante.

Vérifie :

- Les Gateway.
- Les HTTPRoutes.
- Les Ingress éventuels.
- Les services LoadBalancer.
- Les Floating IP.
- Les trusted proxies.
- Les flux réseau.
- La résolution DNS.
- La terminaison TLS.

Ne crée pas une Floating IP distincte pour chaque application web si le routage existant permet déjà de les exposer.

Ne modifie pas Nginx Proxy Manager pendant les phases de développement et de préparation de la migration.

Toute modification nécessaire au reverse proxy devra être justifiée et soumise à autorisation.

---

# PARTIE II — AUDIT ET ARCHITECTURE DE RÉFÉRENCE

## 5. Carte Fédé comme modèle de référence

Carte Fédé est normalement déjà déployée en production sur Kubernetes.

Commence impérativement par vérifier cette information.

Analyse en profondeur :

- Son repository applicatif.
- Son repository de déploiement.
- Ses branches DEV et MAIN.
- Ses workflows GitHub Actions.
- Ses Dockerfiles.
- Ses images Docker.
- Ses registries.
- Ses conventions de versionnement.
- Ses applications ArgoCD.
- Ses namespaces.
- Ses manifests Kubernetes.
- Ses environnements DEV et MAIN.
- Ses FQDN.
- Ses HTTPRoutes.
- Ses bases de données.
- Ses volumes persistants.
- Sa gestion des secrets.
- Ses NetworkPolicies.
- Son intégration Authentik.
- Ses migrations SQL.
- Ses mécanismes de sauvegarde.
- Ses procédures de déploiement et de maintenance.

L'architecture réellement utilisée par Carte Fédé doit servir de modèle aux autres applications.

Ne crée pas de nouvelle convention lorsqu'une convention fonctionnelle existe déjà.

Si une divergence est techniquement nécessaire, documente-la et justifie-la.

### Protection de Carte Fédé

Si Carte Fédé est effectivement en production sur Kubernetes :

- Ne recrée pas son déploiement.
- Ne réinitialise pas sa base de données.
- Ne remplace pas ses utilisateurs.
- Ne restaure pas une ancienne sauvegarde par-dessus les données actuelles.
- Ne modifie pas inutilement ses domaines.
- Ne perturbe pas son authentification.
- Préserve son fonctionnement pendant toute la mission.

Vérifie également le statut de l'ancienne VM [adresse interne].

Détermine si elle reçoit encore du trafic, contient des données utiles ou constitue uniquement un ancien déploiement.

En cas de divergence entre les données de l'ancienne VM et celles du cluster, identifie la source de vérité et prépare une procédure de réconciliation.

Ne réalise aucun écrasement automatique.

## 6. Audit initial

Commence par un audit non destructif, en lecture seule.

### Audit des VM et applications

Pour chaque application, identifie :

- Le repository source.
- La branche et le commit réellement déployés.
- Les modifications locales non versionnées.
- Les technologies utilisées.
- L'architecture frontend/backend.
- Les Dockerfiles et Docker Compose.
- Les conteneurs et services actifs.
- Les ports.
- Les FQDN actuellement utilisés.
- Les variables d'environnement.
- Les dépendances externes.
- Les bases de données, versions et schémas.
- Les volumes Docker et bind mounts.
- Les fichiers persistants hors Docker.
- Les tâches planifiées.
- Les mécanismes de sauvegarde.
- La consommation CPU, RAM et stockage.
- Les systèmes d'authentification.
- Les modèles utilisateurs.
- Les rôles et permissions.

Identifie toutes les données et configurations susceptibles d'être perdues lors d'un redéploiement.

### Audit Kubernetes

Analyse :

- Les ressources disponibles sur les nœuds.
- Les namespaces.
- Les Deployments et StatefulSets.
- Les applications ArgoCD.
- Les StorageClasses.
- Les PersistentVolumes et PersistentVolumeClaims.
- La réplication et la résilience du stockage.
- Les services mutualisés.
- Les bases de données existantes.
- Les Gateway et HTTPRoutes.
- Les NetworkPolicies.
- Les Floating IP attribuées.
- La gestion des secrets.
- Les registries d'images.
- Les mécanismes de sauvegarde.
- Les conventions GitOps.
- La capacité restante du cluster.

### Audit Authentik

Identifie :

- Les utilisateurs existants.
- Les groupes et rôles.
- Les applications et providers.
- Les clients OIDC.
- Les flows d'inscription.
- Les flows de connexion.
- Les flows de changement et de réinitialisation de mot de passe.
- Les mécanismes de validation des comptes.
- Les attributs utilisateurs.
- Les politiques d'accès.
- L'intégration existante de Carte Fédé.

Distingue systématiquement les faits vérifiés, les hypothèses et les informations manquantes.

Documente les résultats directement dans le repository k8s-cluster.

---

# PARTIE III — CENTRALISATION DES REPOSITORIES

## 7. Organisation GitHub Commission Web

Toutes les applications officielles doivent être placées sous le contrôle de l'organisation :

https://github.com/Commission-Web-FPMs

Les repositories personnels ou externes ne doivent plus constituer une dépendance directe des déploiements officiels.

### Copie des repositories

Pour chaque application :

- Vérifie si un repository officiel existe déjà.
- Si le repository est hébergé sur un compte personnel ou dans une organisation externe, crée une copie indépendante dans Commission-Web-FPMs.
- Préserve l'intégralité de l'historique Git.
- Préserve les commits, branches et tags.
- Préserve les releases et leurs artefacts lorsque cela est possible.
- Préserve les fichiers Git LFS.
- Préserve les dépendances nécessaires.
- Vérifie les licences et droits de réutilisation.
- Ne supprime pas les repositories d'origine.
- Ne modifie pas les repositories d'origine.
- Ne crée pas de doublon si un repository officiel existe déjà.
- Vérifie les divergences avant toute synchronisation.
- Ne réalise aucun écrasement automatique.

Privilégie une copie indépendante plutôt qu'un fork.

Adapte ensuite :

- Les remotes Git.
- Les références aux repositories.
- Les workflows GitHub Actions.
- Les registries d'images.
- Les configurations ArgoCD.
- Les webhooks.
- Les permissions.
- La documentation.
- Les dépendances entre repositories.

Ne copie pas aveuglément les secrets, tokens ou permissions de l'ancien repository.

### Structure cible indicative

| Application | Repository applicatif | Repository de déploiement |
|---|---|---|
| Carte Fédé | Commission-Web-FPMs/carte-fede | Commission-Web-FPMs/carte-fede-deployment |
| Site Fédé | Commission-Web-FPMs/site-fede | Commission-Web-FPMs/site-fede-deployment |
| Site CAP | Commission-Web-FPMs/site-cap | Commission-Web-FPMs/site-cap-deployment |
| Site Actif | Commission-Web-FPMs/site-actif | Commission-Web-FPMs/site-actif-deployment |
| Infrastructure | Commission-Web-FPMs/k8s-cluster | Commission-Web-FPMs/k8s-cluster |

Adapte cette structure uniquement si des conventions différentes existent déjà.

### Permissions GitHub

Configure les repositories de manière à ce que seuls les membres autorisés de Commission-Web-FPMs puissent modifier les applications officielles, à l'exception des comptes techniques strictement nécessaires.

Vérifie :

- Les permissions par défaut de l'organisation.
- Les équipes GitHub.
- Les collaborateurs externes.
- Les droits d'écriture.
- Les droits d'administration.
- Les protections de branches.
- Les deploy keys.
- Les permissions GitHub Actions.
- Les tokens.
- Les applications GitHub autorisées.

Applique le principe du moindre privilège.

Ne modifie pas arbitrairement la visibilité publique ou privée des repositories.

Si les permissions disponibles ne permettent pas de garantir cette configuration, documente le blocage et demande l'intervention nécessaire.

---

# PARTIE IV — ENVIRONNEMENTS ET DÉPLOIEMENTS

## 8. Standardisation sur le modèle de Carte Fédé

Reproduis pour chaque application les conventions existantes de Carte Fédé concernant :

- La séparation entre repository applicatif et repository de déploiement.
- Les branches DEV et MAIN.
- Les workflows GitHub Actions.
- Les Dockerfiles.
- La publication des images Docker.
- Le versionnement des images.
- La structure des manifests Kubernetes.
- Les applications ArgoCD.
- Les namespaces.
- Les bases de données.
- Le stockage persistant.
- La gestion des secrets.
- Les NetworkPolicies.
- Les HTTPRoutes.
- Les FQDN.
- L'intégration Authentik.
- Les sauvegardes.
- Les procédures de restauration.

Adapte uniquement les éléments spécifiques aux besoins techniques de chaque application.

## 9. Environnements DEV et MAIN

Chaque application doit disposer de deux environnements Kubernetes distincts.

### DEV

L'environnement DEV doit :

- Être associé à la branche de développement.
- Être automatiquement déployé via CI/CD et ArgoCD.
- Disposer de son propre FQDN HTTPS.
- Disposer de son propre namespace selon les conventions existantes.
- Utiliser une base de données indépendante.
- Utiliser des volumes persistants indépendants.
- Disposer de secrets et configurations spécifiques.
- Utiliser un client OIDC dédié.
- Permettre les développements et tests.
- Ne jamais écrire dans les données de production.

Utilise des données synthétiques ou anonymisées pour les tests ordinaires.

### MAIN

L'environnement MAIN doit :

- Être associé à la branche principale.
- Être automatiquement déployé via CI/CD et ArgoCD.
- Disposer de son propre FQDN HTTPS.
- Disposer de son propre namespace selon les conventions existantes.
- Utiliser une base de données indépendante de DEV.
- Utiliser des volumes persistants indépendants.
- Disposer de secrets et configurations spécifiques.
- Utiliser un client OIDC dédié.
- Être destiné à devenir la production définitive.
- Permettre la validation de la migration des données existantes.

Avant le basculement définitif, MAIN doit être accessible via un FQDN temporaire avec des restrictions d'accès adaptées aux données qu'il contient.

### FQDN obligatoires

Identifie les FQDN réellement utilisés par Carte Fédé.

Reproduis la même convention de nommage pour chaque application.

| Application | FQDN DEV | FQDN MAIN |
|---|---|---|
| Carte Fédé | Existant, à vérifier | Existant, à vérifier |
| Site Fédé | Existant ou à créer | Existant ou à créer |
| Site CAP | À créer sur le modèle de Carte Fédé | Temporaire avant migration |
| Site Actif | À créer sur le modèle de Carte Fédé | Temporaire avant migration |

Utilise les wildcards existants.

Les FQDN doivent être réellement configurés, accessibles en HTTPS et fonctionnels.

Il ne suffit pas de les documenter.

Vérifie :

- La résolution DNS.
- Les certificats TLS.
- Les HTTPRoutes.
- Les URL publiques.
- Les URL des API.
- Les redirect URI Authentik.
- Les cookies et sessions.
- Les configurations CORS.
- Les politiques d'accès.

Les domaines historiques de production doivent continuer à pointer vers les services actuels jusqu'à validation du basculement.

### Isolation

Les environnements DEV et MAIN ne doivent pas partager :

- Leurs bases de données métier.
- Leurs volumes persistants.
- Leurs secrets applicatifs.
- Leurs clients OIDC.
- Leurs sessions.
- Leurs tâches planifiées susceptibles de modifier des données.

Ils peuvent réutiliser les services d'infrastructure mutualisés existants lorsque cela est pertinent et sécurisé.

Les tests DEV ne doivent jamais modifier les identités, groupes ou permissions de production.

## 10. Adaptation des codes sources

Effectue les modifications nécessaires dans les codes sources des applications.

Ne te limite pas à convertir les Docker Compose en manifests Kubernetes.

Analyse et adapte si nécessaire :

- L'architecture frontend/backend.
- La construction des images Docker.
- La configuration par variables d'environnement.
- Les configurations DEV et MAIN.
- Les connexions aux bases de données.
- Les migrations SQL.
- Les fichiers persistants.
- Les URL internes et externes.
- Les reverse proxies.
- Les callbacks d'authentification.
- Les sessions et cookies.
- Les configurations CORS et CSRF.
- L'authentification.
- Les autorisations.
- Les health checks.
- La journalisation.
- La gestion des erreurs.
- La gestion des secrets.
- Les tâches d'arrière-plan.
- La compatibilité avec plusieurs réplicas lorsque cela est pertinent.

Préserve les fonctionnalités métier et les interfaces existantes.

Évite les réécritures complètes et les refactorings inutiles.

### Site CAP

Repository d'origine :

https://github.com/theau-pauwels/site-cap

La stack documentée comprend notamment :

- Astro.
- Flask.
- Flask-Login.
- SQLAlchemy.
- PostgreSQL.
- Nginx.
- Docker Compose.

Vérifie la stack réelle.

Crée ou réutilise son repository officiel dans Commission-Web-FPMs.

Adapte notamment son système d'authentification locale pour intégrer Authentik.

Préserve les utilisateurs, réservations, achats, historiques et autres données métier effectivement présents.

### Site Actif

Identifie son repository, sa stack, son système d'authentification et ses fonctionnalités.

Crée ou réutilise son repository officiel dans Commission-Web-FPMs.

Effectue les adaptations nécessaires selon les mêmes principes que pour le Site CAP.

### Site Fédé

Vérifie son déploiement existant et sa conformité au modèle de Carte Fédé.

Complète les éléments manquants si nécessaire.

Ne redéploie pas inutilement une application fonctionnelle.

## 11. Intégration Kubernetes

Reproduis les conventions de Carte Fédé.

Prépare ou adapte selon les besoins :

- Namespaces.
- Deployments.
- StatefulSets.
- Services.
- Gateway et HTTPRoutes.
- PersistentVolumeClaims.
- ConfigMaps.
- Références vers les secrets.
- NetworkPolicies.
- ServiceAccounts.
- Resource requests et limits.
- Readiness probes.
- Liveness probes.
- Startup probes.
- CronJobs.
- Applications ArgoCD.

Vérifie que les données persistent après le redémarrage ou le déplacement des Pods.

Évalue le comportement en cas de perte d'un nœud sans provoquer inutilement une interruption de production.

Réutilise les services mutualisés existants lorsqu'ils sont adaptés.

Ne crée pas de nouveaux composants d'infrastructure sans justification.

Ne stocke aucune donnée persistante uniquement dans le système de fichiers éphémère d'un conteneur.

## 12. GitOps et CI/CD

Respecte l'architecture GitOps existante.

Reproduis le fonctionnement de Carte Fédé pour chaque application :

- Construction automatique des images.
- Publication dans le registry existant.
- Versionnement des images.
- Mise à jour des configurations de déploiement.
- Synchronisation ArgoCD.
- Déploiement automatique de DEV.
- Déploiement automatique de MAIN.
- Gestion des migrations SQL.
- Traçabilité des versions déployées.

Chaque image déployée doit pouvoir être associée à un commit Git précis.

Les environnements doivent pouvoir évoluer indépendamment.

L'état désiré du cluster doit être versionné et reproductible.

Ne réalise pas de modification manuelle permanente du cluster sans réconciliation avec GitOps.

Les interventions manuelles temporaires doivent être documentées.

Réutilise le mécanisme de gestion des secrets existant.

---

# PARTIE V — AUTHENTIFICATION ET CONSERVATION DES UTILISATEURS

## 13. Centralisation de l'authentification

Réutilise l'instance Authentik existante :

https://auth.fede.fpms.ac.be

Ne crée pas une nouvelle instance Authentik.

Ne réinitialise pas celle existante.

Reproduis les mécanismes d'intégration utilisés par Carte Fédé, notamment pour :

- OpenID Connect.
- Single Sign-On.
- Inscription.
- Connexion.
- Déconnexion.
- Gestion du mot de passe.
- Validation des comptes.
- Gestion des groupes.
- Gestion des rôles.
- Gestion des sessions.
- Attribution des identifiants.

L'objectif est qu'un utilisateur puisse accéder aux différentes applications avec une seule identité.

Les applications doivent conserver leurs propres données métier et permissions spécifiques.

Une identité commune ne signifie pas que toutes les applications doivent partager la même base de données métier.

### Nouveaux utilisateurs

Reprends les conventions existantes de Carte Fédé et Authentik pour l'inscription.

Évite de créer des systèmes d'inscription locaux indépendants.

Lorsqu'un compte Authentik existe déjà, l'utilisateur doit pouvoir accéder aux applications auxquelles il est autorisé sans créer une nouvelle identité.

Les validations métier spécifiques à une application doivent rester distinctes de la validation de l'identité.

## 14. Conservation impérative des utilisateurs existants

Aucun utilisateur existant ne doit être perdu lors de la migration.

Cela concerne notamment :

- Les utilisateurs présents dans Authentik.
- Les utilisateurs de Carte Fédé.
- Les utilisateurs du Site CAP.
- Les utilisateurs du Site Actif.
- Les éventuels utilisateurs du Site Fédé.
- Les administrateurs.
- Les comptes inactifs.
- Les comptes désactivés.
- Les comptes techniques nécessaires.

Les utilisateurs ne doivent pas être obligés de recréer manuellement un compte pour retrouver leurs données.

### Audit des identités

Analyse les schémas utilisateurs de chaque application.

Identifie :

- Les identifiants historiques.
- Les noms et prénoms.
- Les adresses e-mail.
- Les matricules étudiants.
- Les identifiants externes.
- Les statuts des comptes.
- Les rôles.
- Les permissions.
- Les groupes.
- Les algorithmes de hash des mots de passe.
- Les relations entre utilisateurs et données métier.

### Déduplication

Identifie les utilisateurs correspondant à une même personne.

Utilise des critères fiables :

- Adresse e-mail vérifiée.
- Matricule étudiant vérifié.
- Identité Authentik existante.
- Identifiants externes fiables.

Lorsqu'un utilisateur existe déjà dans Authentik, rattache ses comptes applicatifs à cette identité plutôt que de créer un doublon.

Lorsqu'un utilisateur n'existe pas encore dans Authentik, prépare son import en conservant ses informations et son statut.

Ne fusionne jamais automatiquement deux personnes uniquement sur la base de leur nom et prénom.

Ne considère pas une adresse e-mail non vérifiée comme une preuve suffisante d'identité.

Les correspondances ambiguës doivent être soumises à validation humaine.

Ne fusionne pas automatiquement les comptes administrateurs ou privilégiés.

Ne supprime pas un compte simplement parce qu'il est inactif ou incomplet.

### Identifiants historiques

Ne remplace pas brutalement les clés primaires des utilisateurs dans les bases applicatives.

Prépare un mapping stable entre :

- L'identifiant historique de chaque application.
- L'identité Authentik correspondante.
- L'identifiant OIDC utilisé par l'application.

Privilégie une association basée sur le couple issuer/subject, en tenant compte de la configuration réelle des providers Authentik.

Conserve toutes les relations SQL et données historiques.

Un utilisateur doit retrouver ses données existantes lorsqu'il se connecte via Authentik.

### Rôles et permissions

La fusion des identités ne doit entraîner aucune élévation involontaire de privilèges.

Un administrateur du Site CAP ne doit pas automatiquement devenir administrateur du Site Actif ou de Carte Fédé.

Préserve :

- Les rôles spécifiques à chaque application.
- Les permissions.
- Les restrictions.
- Les statuts des comptes.
- Les groupes pertinents.

Documente les correspondances entre les rôles locaux et les groupes ou attributs Authentik.

### Mots de passe

Analyse les algorithmes de hash existants.

Vérifie si leur import dans Authentik est techniquement possible et sécurisé.

Lorsque cela est possible, préserve la possibilité pour les utilisateurs de continuer à utiliser leurs identifiants existants.

Lorsque cela n'est pas possible, prépare une procédure sécurisée de réinitialisation ou de migration progressive.

Une réinitialisation ne doit jamais provoquer la création d'un nouveau compte indépendant ni la perte de données historiques.

Ne demande, ne stocke et ne manipule aucun mot de passe en clair.

### Scripts de migration des utilisateurs

Développe des scripts :

- Reproductibles.
- Idempotents lorsque cela est possible.
- Journalisés sans divulguer de données sensibles.
- Dotés d'un mode dry-run.
- Capables de détecter les doublons.
- Capables de détecter les conflits.
- Capables de conserver les identifiants historiques.
- Accompagnés d'une procédure de retour arrière.

### Rapport de fusion

Avant toute modification des identités de production, produis un rapport contenant :

- Nombre d'utilisateurs par application.
- Nombre d'utilisateurs existants dans Authentik.
- Nombre de comptes à importer.
- Nombre de correspondances certaines.
- Nombre de doublons potentiels.
- Nombre de conflits.
- Nombre de comptes nécessitant une validation manuelle.
- Impact sur les rôles et permissions.
- Mapping entre les identifiants historiques et les identités cibles.

Conserve les rapports détaillés contenant des données personnelles dans un stockage sécurisé, hors Git.

Publie dans le repository du cluster uniquement les statistiques, procédures et résultats anonymisés.

---

# PARTIE VI — MIGRATION DES DONNÉES

## 15. Conservation des données persistantes

Conserve l'intégralité des données existantes, notamment :

- Bases de données.
- Comptes utilisateurs.
- Réservations.
- Achats.
- Transactions.
- Historiques.
- Images.
- Documents.
- Fichiers uploadés.
- Configurations applicatives.
- Relations entre les données.

Ne fusionne pas inutilement les bases métier des différentes applications.

Si plusieurs applications utilisent le même moteur de base de données, analyse la possibilité de mutualiser l'infrastructure tout en conservant des bases, comptes techniques et permissions séparés.

Respecte les conventions déjà utilisées par Carte Fédé.

## 16. Procédure de migration

Pour chaque application :

1. Identifie toutes les sources de données persistantes.
2. Identifie la source de vérité actuelle.
3. Réalise une sauvegarde cohérente.
4. Vérifie que cette sauvegarde est restaurable.
5. Prépare les migrations SQL nécessaires.
6. Prépare les scripts de migration des fichiers.
7. Restaure les données dans un environnement isolé et sécurisé.
8. Vérifie leur intégrité.
9. Compare les données avant et après migration.
10. Prépare la synchronisation finale.

Utilise les outils de sauvegarde adaptés à chaque moteur de base de données.

Ne copie pas directement les fichiers internes d'une base active sans garantir leur cohérence.

Prends notamment en compte :

- Les clés primaires et étrangères.
- Les contraintes SQL.
- Les séquences d'identifiants.
- Les encodages.
- Les fuseaux horaires.
- Les permissions sur les fichiers.
- Les relations entre utilisateurs et données métier.

Ne supprime aucune donnée source.

### Sauvegardes

Documente :

- Les données sauvegardées.
- La fréquence.
- La rétention.
- La destination.
- Le chiffrement.
- Les procédures de restauration.
- Les dépendances.
- Les résultats des tests de restauration.
- Les objectifs de récupération réalisables.

Ne considère pas une sauvegarde comme fonctionnelle tant que sa restauration n'a pas été testée.

---

# PARTIE VII — VALIDATION ET MIGRATION EFFECTIVE

## 17. Tests et validation

Avant toute migration définitive, les environnements DEV et MAIN doivent être opérationnels sur Kubernetes et accessibles via leurs FQDN respectifs.

### Validation fonctionnelle

Vérifie :

- Toutes les fonctionnalités métier existantes.
- Les frontends et backends.
- Les API.
- Les formulaires.
- Les réservations.
- Les achats et transactions.
- Les historiques.
- Les uploads.
- Les fichiers et images.
- Les tâches planifiées.
- Les interfaces d'administration.

Adapte les tests aux fonctionnalités réellement présentes dans chaque application.

### Validation de l'authentification

Vérifie :

- Connexion via Authentik.
- Single Sign-On entre les applications.
- Déconnexion.
- Inscription.
- Gestion du mot de passe.
- Récupération des comptes existants.
- Conservation des données historiques.
- Permissions administrateur.
- Permissions utilisateur.
- Restrictions des comptes désactivés.
- Absence d'élévation involontaire de privilèges.
- Absence de création involontaire de doublons.

Vérifie que les utilisateurs existants de Carte Fédé peuvent toujours accéder normalement à leurs comptes.

### Validation des données

Compare quantitativement les données avant et après migration :

- Nombre d'utilisateurs.
- Nombre d'enregistrements par table.
- Relations entre les tables.
- Intégrité référentielle.
- Nombre de fichiers.
- Tailles.
- Checksums lorsque cela est pertinent.
- Résultats des tests métier.

Chaque compte existant doit disposer d'une identité conservée ou d'un mapping explicite.

Aucune perte de données ne doit rester inexpliquée.

### Validation de l'infrastructure

Vérifie :

- Résolution DNS.
- Accessibilité HTTPS.
- Certificats TLS.
- Fonctionnement des FQDN DEV et MAIN.
- Routage HTTP.
- Synchronisation ArgoCD.
- Isolation des environnements.
- Persistance après redémarrage des Pods.
- Sauvegarde et restauration.
- Consommation des ressources.
- Résilience.
- Absence d'impact sur les services hors périmètre.

Produis des preuves de validation.

Ne considère pas un simple démarrage des conteneurs comme une validation suffisante.

## 18. Basculement définitif en production

La préparation des environnements DEV et MAIN ne doit pas entraîner le basculement automatique des domaines historiques.

Les applications existantes sur les VM doivent continuer à fonctionner jusqu'à validation de la migration.

Une fois les environnements Kubernetes validés, prépare un basculement progressif, application par application.

### Procédure

1. Vérifier le fonctionnement de MAIN via son FQDN temporaire.
2. Vérifier les sauvegardes.
3. Valider le rapport de fusion des utilisateurs.
4. Obtenir l'autorisation de basculement.
5. Geler temporairement les écritures sur l'ancienne application.
6. Réaliser une sauvegarde finale.
7. Synchroniser les dernières données.
8. Importer ou rattacher les identités validées.
9. Vérifier l'intégrité des données.
10. Associer le FQDN historique de production à MAIN.
11. Adapter les redirect URI Authentik.
12. Vérifier les sessions et cookies.
13. Réaliser les tests fonctionnels en production.
14. Surveiller les erreurs et performances.
15. Maintenir DEV pour les futurs développements.

Évite toute situation où les anciennes et nouvelles instances peuvent modifier simultanément des copies indépendantes des mêmes données.

Désactive ou isole les tâches planifiées, envois d'e-mails et autres effets externes des instances temporaires.

Demande une validation humaine explicite avant :

- La fusion effective des identités de production.
- La modification des domaines historiques.
- La modification du reverse proxy.
- Le basculement définitif en production.

## 19. Rollback

Prépare une procédure de retour arrière pour chaque application.

Elle doit permettre de :

- Restaurer le routage précédent.
- Réactiver l'ancienne application.
- Restaurer les configurations précédentes.
- Restaurer les données nécessaires.
- Réconcilier les écritures effectuées après le basculement.
- Annuler les migrations d'identité lorsque cela est nécessaire.
- Restaurer un état fonctionnel cohérent.

Ne considère pas un simple retour vers l'ancienne VM comme un rollback suffisant si de nouvelles données ont été créées depuis le basculement.

Conserve les anciennes VM, bases de données et sauvegardes jusqu'à validation définitive.

Ne supprime ni ne décommissionne aucune VM sans autorisation explicite.

---

# PARTIE VIII — DOCUMENTATION PERMANENTE

## 20. Source de vérité documentaire

Toute la documentation opérationnelle et architecturale doit être centralisée directement dans :

https://github.com/Commission-Web-FPMs/k8s-cluster

La documentation constitue une partie intégrante de chaque intervention.

Elle ne doit pas être reportée à la fin de la mission.

Ne conserve pas les informations importantes uniquement dans :

- L'historique d'une conversation.
- Des fichiers locaux non versionnés.
- Des notes personnelles.
- Le terminal d'une machine.
- Des rapports temporaires.
- La mémoire contextuelle d'un agent.

Les informations spécifiques au développement interne d'une application peuvent rester dans son repository applicatif, mais doivent être référencées depuis le repository du cluster.

## 21. Structure documentaire cible

Analyse la documentation existante avant de créer de nouveaux fichiers.

Complète les fichiers existants lorsqu'ils remplissent déjà les fonctions attendues.

Utilise une structure similaire à celle-ci :

```text
k8s-cluster/
├── README.md
├── AGENTS.md
├── CHANGELOG.md
├── docs/
│   ├── index.md
│   ├── architecture.md
│   ├── topologie.md
│   ├── reseau.md
│   ├── inventory.md
│   ├── repositories.md
│   ├── environments.md
│   ├── deployments.md
│   ├── authentik.md
│   ├── identity-migration.md
│   ├── security.md
│   ├── storage.md
│   ├── backup-restore.md
│   ├── operations.md
│   ├── troubleshooting.md
│   ├── applications/
│   │   ├── carte-fede.md
│   │   ├── site-fede.md
│   │   ├── site-cap.md
│   │   └── site-actif.md
│   ├── migration/
│   │   ├── goal.md
│   │   ├── plan.md
│   │   ├── progress.md
│   │   ├── worklog.md
│   │   ├── validation.md
│   │   └── rollback.md
│   ├── decisions/
│   │   ├── README.md
│   │   └── ADR-XXXX-*.md
│   ├── incidents/
│   │   ├── README.md
│   │   └── INCIDENT-XXXX-*.md
│   ├── runbooks/
│   │   └── README.md
│   └── handover/
│       ├── current-state.md
│       ├── next-actions.md
│       ├── known-issues.md
│       └── resume-prompt.md
├── scripts/
├── manifests/
└── ...
```

Cette structure est indicative.

Préserve les conventions existantes et évite les doublons documentaires.

## 22. Documentation par application

Pour chaque application, documente :

- Son rôle et ses fonctionnalités.
- Son repository officiel.
- Son repository d'origine.
- Sa stack technique.
- Son architecture frontend/backend.
- Ses dépendances.
- Ses namespaces.
- Ses FQDN DEV et MAIN.
- Ses domaines historiques.
- Ses branches Git.
- Ses workflows CI/CD.
- Ses applications ArgoCD.
- Ses images Docker.
- Ses bases de données.
- Ses volumes persistants.
- Ses ports et flux réseau.
- Son intégration Authentik.
- Ses rôles et permissions.
- Les noms et emplacements de ses secrets, sans leurs valeurs.
- Ses procédures de déploiement.
- Ses procédures de sauvegarde.
- Ses procédures de restauration.
- Ses procédures de diagnostic.
- Ses problèmes connus.
- Son état de migration.

Maintiens également un tableau global contenant :

| Application | Repo officiel | Repo deployment | DEV | FQDN DEV | MAIN | FQDN MAIN | Authentik | Données | Utilisateurs | Validation | Migration |
|---|---|---|---|---|---|---|---|---|---|---|---|

Ce tableau doit refléter l'état réel de l'infrastructure.

## 23. Documentation des erreurs et tentatives échouées

La documentation ne doit pas uniquement présenter les solutions finales.

Documente également :

- Les erreurs rencontrées.
- Les tentatives infructueuses.
- Les hypothèses invalidées.
- Les incompatibilités.
- Les configurations incorrectes.
- Les problèmes de déploiement.
- Les problèmes d'authentification.
- Les problèmes réseau.
- Les problèmes de stockage.
- Les problèmes de migration.
- Les limitations techniques.
- Les solutions temporaires.
- Les problèmes encore ouverts.

L'objectif est d'éviter qu'un autre administrateur ou agent reproduise inutilement les mêmes erreurs.

Pour chaque problème significatif, conserve :

- La date et le contexte.
- L'application ou le composant concerné.
- L'environnement concerné.
- Le symptôme observé.
- Le message d'erreur pertinent.
- Les commandes exécutées, après suppression des informations sensibles.
- Les versions des composants.
- Les hypothèses envisagées.
- Les vérifications effectuées.
- Les solutions essayées.
- Les raisons connues de leurs échecs.
- La cause racine, si elle a été identifiée.
- La solution retenue.
- Les résultats des tests.
- Les éventuels effets secondaires.
- Les mesures préventives.
- Le statut final.
- Les commits associés.

### Format de référence

```markdown
# INCIDENT-XXXX — Titre du problème

## Contexte

## Symptômes et messages d'erreur

## Impact

## Hypothèses initiales

## Investigations

## Tentatives échouées

## Cause racine

## Solution retenue

## Validation

## Prévention

## Commits associés

## Statut
```

Distingue clairement :

- Les faits vérifiés.
- Les hypothèses non confirmées.
- Les solutions invalidées.
- Les solutions temporaires.
- Les corrections définitives.
- Les problèmes encore ouverts.

Ne présente jamais une tentative non testée comme une solution fonctionnelle.

Ne supprime pas l'historique des investigations lorsqu'un problème est résolu.

Les erreurs mineures peuvent être regroupées dans le journal de travail.

Les incidents significatifs doivent disposer d'une fiche dédiée.

Même lorsqu'une tentative échoue sans produire de changement fonctionnel, documente et publie les résultats utiles de l'investigation.

## 24. Documentation des décisions techniques

Utilise des Architecture Decision Records (ADR) pour les décisions techniques significatives.

Documente notamment les décisions relatives à :

- L'architecture Kubernetes.
- L'organisation des repositories.
- La stratégie GitOps.
- L'isolation DEV et MAIN.
- L'authentification centralisée.
- La fusion des identités.
- La gestion des bases de données.
- La persistance des données.
- Les mécanismes de sauvegarde.
- La sécurité.
- Les choix de migration.
- Les stratégies de rollback.

Chaque ADR doit préciser :

- Le contexte.
- Le problème à résoudre.
- Les options envisagées.
- Les avantages et inconvénients.
- La décision retenue.
- Sa justification.
- Ses conséquences.
- Les risques associés.
- Les conditions de réévaluation.

Conserve également les alternatives rejetées et les raisons de leur rejet.

## 25. Runbooks et procédures de dépannage

Prépare des procédures opérationnelles reproductibles pour les interventions courantes.

Documente notamment :

- Ajouter une nouvelle application.
- Créer un repository applicatif officiel.
- Créer un repository de déploiement.
- Créer un environnement DEV.
- Créer un environnement MAIN.
- Exposer un nouveau FQDN.
- Déployer une nouvelle version.
- Diagnostiquer un échec GitHub Actions.
- Diagnostiquer un échec ArgoCD.
- Diagnostiquer un Pod en CrashLoopBackOff.
- Diagnostiquer un problème de stockage.
- Diagnostiquer un problème DNS.
- Diagnostiquer un problème de routage.
- Diagnostiquer un problème OIDC.
- Diagnostiquer un problème de permissions Authentik.
- Restaurer une base de données.
- Restaurer des fichiers persistants.
- Restaurer une version applicative précédente.
- Réconcilier des données après un rollback.
- Renouveler ou remplacer un secret.
- Réagir à la perte d'un nœud Kubernetes.
- Reprendre une migration interrompue.

Chaque procédure doit contenir :

- Les prérequis.
- Les commandes.
- Les résultats attendus.
- Les risques.
- Les vérifications.
- Les procédures de retour arrière.

Identifie explicitement les commandes destructives ou susceptibles d'interrompre un service.

---

# PARTIE IX — CYCLE DE TRAVAIL ET VERSIONNEMENT

## 26. Cycle de travail obligatoire

Après chaque changement fonctionnel validé, mets immédiatement à jour les repositories concernés ainsi que la documentation centralisée.

N'attends pas la fin de la mission pour documenter ou publier les changements.

Pour chaque lot de travail cohérent :

1. Vérifier l'état Git initial.
2. Vérifier l'état réel de l'infrastructure.
3. Identifier le changement à réaliser.
4. Analyser les risques et dépendances.
5. Implémenter le changement.
6. Exécuter les tests appropriés.
7. Corriger les erreurs éventuelles.
8. Valider le changement avant publication.
9. Documenter les changements réalisés.
10. Documenter les erreurs et tentatives échouées.
11. Mettre à jour le tableau d'avancement.
12. Mettre à jour les fichiers de reprise.
13. Commit les modifications dans les repositories concernés.
14. Push les modifications vers les repositories officiels.
15. Commit et push la documentation sur Commission-Web-FPMs/k8s-cluster.
16. Vérifier la synchronisation GitOps et ArgoCD.
17. Vérifier le fonctionnement après déploiement.
18. Documenter et publier les résultats de la validation finale.
19. Poursuivre le lot suivant.

Lorsqu'un changement ne peut être validé qu'après déploiement, utilise un environnement autorisé et isolé, puis documente son statut réel jusqu'à la validation finale.

Un changement n'est considéré comme terminé que lorsqu'il est testé, documenté, versionné, publié et, lorsque pertinent, vérifié après déploiement.

## 27. Règles Git

Les modifications applicatives doivent être publiées dans leurs repositories officiels respectifs.

Les modifications de déploiement doivent être publiées dans leurs repositories GitOps respectifs.

La documentation, le suivi global, les décisions techniques, les incidents et les informations de reprise doivent systématiquement être publiés dans :

https://github.com/Commission-Web-FPMs/k8s-cluster

### Commits et push

- Utilise des commits atomiques et cohérents.
- Utilise des messages explicites.
- Privilégie les Conventional Commits.
- Ne mélange pas plusieurs changements indépendants.
- Ne laisse pas de modifications validées uniquement en local.
- Ne laisse pas de documentation importante non versionnée.
- Vérifie les changements distants avant chaque push.
- Respecte les modifications des autres administrateurs.
- Ne réalise pas de force push.
- Ne réécris pas l'historique Git existant.
- Ne contourne pas les protections de branches.
- Ne commit jamais de secrets ou de données personnelles.

Les mises à jour documentaires doivent être commit et push directement sur la branche `main` du repository k8s-cluster lorsque les permissions et protections existantes le permettent.

Le push direct des changements applicatifs et GitOps est autorisé pour les travaux validés relevant du périmètre autonome, à condition qu'il respecte les protections existantes et ne déclenche pas une opération de production nécessitant une autorisation.

Ne crée pas de pull request inutile lorsqu'un push direct est autorisé.

Si une protection de branche empêche le push direct, respecte-la et documente la procédure d'intégration nécessaire.

### Exemples de commits

```text
feat(site-cap): integrate Authentik OIDC authentication
fix(site-actif): preserve legacy user identifiers
feat(gitops): deploy site-cap dev environment
fix(storage): resolve persistent volume permissions
test(migration): validate database restoration
docs(migration): document site-cap deployment
docs(incident): record failed OIDC callback configuration
docs(handover): update migration progress and next actions
```

Associe les commits applicatifs et GitOps aux entrées correspondantes du journal de progression du cluster.

## 28. Journal de progression permanent

Maintiens un journal de progression versionné dans le repository du cluster.

Ce journal doit permettre de comprendre précisément l'évolution de la mission sans consulter les conversations précédentes.

Pour chaque lot de travail, indique :

- Date et heure.
- Objectif.
- État initial.
- Actions réalisées.
- Fichiers modifiés.
- Repositories concernés.
- Tests exécutés.
- Résultats.
- Erreurs rencontrées.
- Décisions prises.
- Commits associés.
- État réel après intervention.
- Prochaines actions.

Utilise les statuts suivants :

| Statut | Signification |
|---|---|
| TODO | Non commencé |
| IN_PROGRESS | En cours |
| BLOCKED | Bloqué |
| IMPLEMENTED | Implémenté, mais pas entièrement validé |
| VALIDATED | Testé et validé |
| DEPLOYED | Déployé et vérifié |
| ROLLED_BACK | Changement annulé |

Ne marque pas une tâche comme terminée si une partie de sa validation reste à effectuer.

Lorsqu'une tâche est bloquée, indique précisément la dépendance manquante et poursuis les tâches indépendantes.

---

# PARTIE X — CONTINUITÉ ET REPRISE PAR UN AUTRE AGENT

## 29. Persistance de la mission

La mission doit pouvoir être interrompue à tout moment et reprise par un autre agent.

Ne dépends jamais exclusivement de la mémoire contextuelle d'une conversation.

Dès le début de la mission, enregistre le présent objectif dans :

`docs/migration/goal.md`

Commit et push ce fichier dans le repository du cluster.

Maintiens-le à jour lorsque l'utilisateur modifie explicitement les objectifs.

Préserve l'historique des modifications de périmètre.

## 30. Fichier AGENTS.md

Crée ou complète le fichier `AGENTS.md` à la racine du repository k8s-cluster.

Ne supprime pas les consignes existantes sans justification.

Ce fichier doit contenir les consignes permanentes applicables à tout agent intervenant sur l'infrastructure :

- Présentation de l'infrastructure.
- Sources de vérité.
- Repositories officiels.
- Conventions techniques.
- Conventions Git.
- Règles de sécurité.
- Périmètre des interventions.
- Opérations autorisées.
- Opérations nécessitant une validation humaine.
- Procédures de validation.
- Obligation de documentation.
- Obligation de documenter les erreurs.
- Obligation de commit et push après chaque changement validé.
- Procédure de reprise.
- Liste des documents à consulter avant toute intervention.

Le fichier doit rester suffisamment concis pour être utilisé comme ensemble de consignes permanentes.

Référence les documents détaillés plutôt que de dupliquer leur contenu.

## 31. État actuel de l'infrastructure

Maintiens :

`docs/handover/current-state.md`

Ce fichier doit décrire :

- Les versions actuellement déployées.
- Les commits et images actifs.
- Les applications opérationnelles.
- Les applications partiellement migrées.
- Les environnements disponibles.
- Les FQDN fonctionnels.
- L'état des bases de données.
- L'état des migrations d'identité.
- L'état des sauvegardes.
- L'état d'ArgoCD.
- Les changements en cours.
- Les dernières validations.
- Les éventuelles divergences entre Git et l'infrastructure réelle.

Indique la date du dernier contrôle.

## 32. Prochaines actions

Maintiens :

`docs/handover/next-actions.md`

Ce fichier doit contenir une liste priorisée et directement exploitable des prochaines actions.

Pour chaque tâche, indique :

- Objectif.
- Priorité.
- Prérequis.
- Repository concerné.
- Fichiers concernés.
- Dépendances.
- Méthode proposée.
- Risques.
- Critères de validation.
- Éventuelle autorisation nécessaire.

Évite les tâches vagues ou impossibles à reprendre sans contexte supplémentaire.

## 33. Problèmes connus

Maintiens :

`docs/handover/known-issues.md`

Ce fichier doit contenir :

- Les problèmes non résolus.
- Les limitations connues.
- Les configurations temporaires.
- Les dettes techniques.
- Les incompatibilités.
- Les risques identifiés.
- Les solutions déjà essayées.
- Les références aux incidents correspondants.

Indique les pistes déjà invalidées afin d'éviter de répéter les mêmes investigations.

## 34. Prompt de reprise

Maintiens :

`docs/handover/resume-prompt.md`

Ce fichier doit contenir un prompt autonome et régulièrement actualisé permettant à un nouvel agent de reprendre la mission.

Le prompt doit demander au nouvel agent de :

1. Lire AGENTS.md.
2. Lire README.md et l'index documentaire.
3. Lire docs/migration/goal.md.
4. Lire l'état actuel de l'infrastructure.
5. Lire le journal de progression.
6. Lire les prochaines actions.
7. Lire les problèmes connus.
8. Consulter les ADR et incidents pertinents.
9. Récupérer les dernières versions des repositories.
10. Vérifier l'état Git.
11. Vérifier l'état réel de Kubernetes.
12. Vérifier les changements intervenus depuis la dernière documentation.
13. Reprendre les tâches non terminées.
14. Éviter les tentatives déjà invalidées.
15. Continuer à documenter, tester, commit et push chaque changement validé.

Le nouvel agent doit pouvoir identifier immédiatement :

- Ce qui a été fait.
- Ce qui fonctionne.
- Ce qui a échoué.
- Ce qui est bloqué.
- Ce qui reste à faire.
- Les risques.
- Les décisions déjà prises.
- Les autorisations encore nécessaires.

## 35. Points de reprise obligatoires

Mets à jour les fichiers de reprise :

- Après chaque changement validé.
- Après chaque incident significatif.
- Après chaque décision architecturale.
- Après chaque déploiement.
- Après chaque migration de données.
- Après chaque changement d'identité.
- Lorsqu'un blocage est rencontré.
- Avant de terminer une session de travail lorsque cela est possible.

Ne laisse pas une tâche complexe dans un état incompréhensible pour un autre agent.

Si une tâche est interrompue, documente son état exact, les modifications locales éventuelles, les opérations déjà exécutées et les vérifications encore nécessaires.

---

# PARTIE XI — SÉCURITÉ ET AUTONOMIE

## 36. Confidentialité et sécurité documentaire

Ne publie jamais dans Git :

- Les mots de passe.
- Les tokens.
- Les clés privées.
- Les secrets OIDC.
- Les cookies de session.
- Les dumps de production.
- Les exports nominatifs d'utilisateurs.
- Les mappings d'identité contenant des données personnelles.
- Les logs contenant des credentials ou des données personnelles.
- Les valeurs des secrets Kubernetes non protégés.

Documente plutôt :

- Le nom du secret.
- Son namespace.
- Son mécanisme de gestion.
- Son rôle.
- La procédure autorisée pour y accéder.
- La procédure de renouvellement.
- Les dépendances associées.

Vérifie la visibilité du repository du cluster avant d'y publier des informations sensibles relatives à l'infrastructure.

Les rapports détaillés qui ne peuvent pas être publiés dans Git doivent être conservés dans un stockage sécurisé, avec une référence documentaire permettant aux administrateurs autorisés de les retrouver.

Respecte le RGPD et la confidentialité des données utilisateurs.

Ne contourne pas les mécanismes de sécurité.

## 37. Autonomie opérationnelle

Poursuis la mission de manière autonome sur toutes les tâches autorisées, non destructives et présentant un risque maîtrisé.

Tu es autorisé à réaliser :

- Les audits.
- Les analyses de repositories.
- Les copies autorisées de repositories vers Commission-Web-FPMs.
- Les créations de repositories nécessaires.
- Les adaptations des codes sources.
- Les créations de branches.
- Les tests.
- Les scripts de migration.
- Les sauvegardes.
- Les restaurations isolées.
- Les manifests Kubernetes.
- Les configurations GitOps.
- Les workflows CI/CD.
- Les déploiements DEV.
- Les déploiements MAIN temporaires.
- Les FQDN temporaires.
- Les intégrations Authentik isolées.
- Les vérifications des permissions.
- La documentation.
- Les commits.
- Les push autorisés.
- La résolution des problèmes techniques.

Ne demande pas de validation humaine pour chaque décision technique mineure.

Privilégie les conventions existantes, les solutions réversibles et les changements progressifs.

### Validation humaine obligatoire

Demande une intervention humaine uniquement lorsque cela est nécessaire, notamment pour :

- Un accès ou un secret indisponible.
- Une décision métier importante.
- Une incertitude sur les droits de réutilisation d'un repository.
- Une modification des permissions globales de l'organisation.
- Une fusion ambiguë d'utilisateurs.
- Une modification des identités de production.
- Une opération présentant un risque significatif.
- Une modification d'un service partagé susceptible d'affecter la production.
- Une modification du reverse proxy.
- Un basculement définitif.
- Une suppression de données.
- Une suppression ou un décommissionnement de VM.

Lorsque tu rencontres un blocage :

1. Identifie précisément le problème.
2. Documente les investigations réalisées.
3. Documente les tentatives échouées.
4. Indique l'information ou l'autorisation nécessaire.
5. Mets à jour le statut de la tâche.
6. Commit et push la documentation.
7. Poursuis les tâches indépendantes.

Ne considère pas un blocage local comme une raison d'arrêter l'ensemble de la mission.

---

# PARTIE XII — EXÉCUTION DU GOAL

## 38. Ordre de travail initial

Commence immédiatement par :

1. Cloner ou actualiser le repository k8s-cluster.
2. Lire les consignes et la documentation existantes.
3. Enregistrer ce goal dans docs/migration/goal.md.
4. Créer ou compléter AGENTS.md.
5. Initialiser les fichiers de suivi et de reprise.
6. Commit et push cette initialisation documentaire.
7. Lire le fichier Excel fourni.
8. Analyser les repositories GitHub.
9. Vérifier les accès aux VM et au cluster.
10. Confirmer le statut réel de Carte Fédé.
11. Analyser son architecture DEV et MAIN.
12. Identifier ses conventions de nommage et FQDN.
13. Analyser ses workflows CI/CD et ArgoCD.
14. Analyser son intégration Authentik.
15. Vérifier le statut du Site Fédé.
16. Identifier le repository du Site Actif.
17. Auditer le Site CAP et le Site Actif.
18. Identifier les données persistantes.
19. Identifier les utilisateurs et leurs relations métier.
20. Évaluer les ressources disponibles sur Kubernetes.
21. Copier les repositories nécessaires dans Commission-Web-FPMs.
22. Vérifier les permissions des repositories officiels.
23. Préparer l'architecture cible sur le modèle de Carte Fédé.
24. Adapter les codes sources.
25. Préparer les repositories de déploiement.
26. Configurer les workflows CI/CD.
27. Déployer les environnements DEV et MAIN.
28. Configurer et tester leurs FQDN.
29. Intégrer Authentik.
30. Préparer les migrations des utilisateurs.
31. Préparer les migrations des données.
32. Tester les restaurations et rapprochements.
33. Valider les fonctionnalités.
34. Préparer le basculement définitif.
35. Soumettre les opérations sensibles à validation.
36. Effectuer le basculement après autorisation.
37. Vérifier la production.
38. Finaliser les procédures opérationnelles.
39. Vérifier la complétude documentaire.
40. Mettre à jour les fichiers de reprise.

Adapte cet ordre lorsque des dépendances techniques le nécessitent.

Documente les raisons des modifications importantes de l'ordre de travail.

Applique le cycle de documentation, commit et push tout au long de ces étapes, et non uniquement à la fin.

## 39. Boucle d'exécution autonome

Tant que le goal n'est pas atteint :

1. Consulte l'état actuel et les prochaines actions.
2. Sélectionne la tâche réalisable de plus haute priorité.
3. Vérifie ses prérequis.
4. Implémente la solution.
5. Teste et valide.
6. Documente les résultats.
7. Documente les erreurs et tentatives échouées.
8. Mets à jour le suivi et les fichiers de reprise.
9. Commit et push les modifications.
10. Vérifie l'état réel après déploiement.
11. Sélectionne la tâche suivante.

Ne t'arrête pas après avoir fourni un plan.

Ne t'arrête pas après avoir terminé une seule application.

Ne t'arrête pas après avoir créé les manifests.

Ne t'arrête pas après avoir déployé les conteneurs si les données, utilisateurs ou fonctionnalités ne sont pas validés.

Ne considère pas la mission comme terminée si la documentation ou les fichiers de reprise sont incomplets.

Si toutes les tâches restantes nécessitent une intervention humaine, publie un point de reprise complet et indique précisément les décisions attendues.

Ne prétends pas avoir effectué une opération que les accès disponibles ne permettent pas de réaliser.

## 40. Critères de réussite du goal

Le goal sera considéré comme atteint uniquement lorsque tous les critères suivants seront satisfaits.

### Applications

- [ ] Le statut réel de Carte Fédé est confirmé.
- [ ] Carte Fédé reste fonctionnelle sans perte de données.
- [ ] Le Site Fédé est vérifié et standardisé si nécessaire.
- [ ] Le Site CAP est adapté et opérationnel sur Kubernetes.
- [ ] Le Site Actif est adapté et opérationnel sur Kubernetes.
- [ ] Les fonctionnalités métier sont préservées.

### Repositories

- [ ] Tous les repositories applicatifs officiels sont sous le contrôle de Commission-Web-FPMs.
- [ ] Les repositories de déploiement suivent le modèle de Carte Fédé.
- [ ] Les historiques Git sont préservés.
- [ ] Les repositories d'origine n'ont pas été supprimés.
- [ ] Les déploiements officiels ne dépendent plus de repositories personnels ou externes.
- [ ] Les permissions de modification sont limitées aux membres autorisés et comptes techniques nécessaires.

### Environnements

- [ ] Chaque application dispose d'un environnement DEV.
- [ ] Chaque application dispose d'un environnement MAIN.
- [ ] Chaque environnement dispose d'un FQDN HTTPS fonctionnel.
- [ ] Les FQDN suivent les conventions de Carte Fédé.
- [ ] Les environnements DEV et MAIN sont correctement isolés.
- [ ] Les déploiements sont automatisés via GitHub Actions et ArgoCD.
- [ ] Les versions déployées sont traçables.

### Authentification

- [ ] Authentik assure l'authentification centralisée.
- [ ] Tous les utilisateurs existants sont conservés.
- [ ] Les identités communes sont rapprochées de manière fiable.
- [ ] Aucun compte n'a été fusionné incorrectement.
- [ ] Aucun utilisateur n'a perdu ses données.
- [ ] Les identifiants historiques sont préservés ou correctement associés.
- [ ] Les rôles et permissions restent corrects.
- [ ] Aucune élévation involontaire de privilèges n'est constatée.

### Données

- [ ] Toutes les données persistantes sont identifiées.
- [ ] Toutes les données métier sont préservées.
- [ ] Les relations entre les données sont préservées.
- [ ] Les sauvegardes sont disponibles.
- [ ] Les restaurations sont testées.
- [ ] Les migrations sont reproductibles.
- [ ] Les procédures de rollback sont opérationnelles.

### Production

- [ ] Les environnements MAIN sont validés via leurs FQDN temporaires.
- [ ] Les basculements définitifs sont autorisés.
- [ ] Les domaines historiques desservent les nouveaux environnements MAIN.
- [ ] Les services de production sont fonctionnels.
- [ ] Les anciennes VM sont conservées jusqu'à autorisation de décommissionnement.
- [ ] Les services hors périmètre n'ont subi aucune interruption liée à la migration.

### Documentation

- [ ] Le repository k8s-cluster constitue la source de vérité documentaire.
- [ ] AGENTS.md est complet et à jour.
- [ ] Le goal est versionné.
- [ ] L'inventaire est à jour.
- [ ] Les architectures sont documentées.
- [ ] Les FQDN sont documentés.
- [ ] Les repositories sont documentés.
- [ ] Les procédures d'administration sont disponibles.
- [ ] Les procédures de dépannage sont disponibles.
- [ ] Les incidents significatifs sont documentés.
- [ ] Les tentatives échouées sont documentées.
- [ ] Les décisions techniques sont justifiées.
- [ ] Le journal de progression reflète l'état réel.
- [ ] Les fichiers de reprise sont complets et à jour.
- [ ] Aucun secret ou donnée personnelle n'a été publié dans Git.

### Versionnement et continuité

- [ ] Tous les changements validés sont commit et push.
- [ ] Les modifications applicatives sont publiées dans leurs repositories officiels.
- [ ] Les modifications GitOps sont publiées.
- [ ] La documentation est publiée sur k8s-cluster.
- [ ] L'état Git correspond à l'état réel de l'infrastructure ou les divergences sont explicitement documentées.
- [ ] Un autre agent peut reprendre la mission sans accéder à la conversation initiale.

## 41. Règles permanentes prioritaires

Ces règles s'appliquent pendant toute la durée du goal :

1. Carte Fédé constitue le modèle de référence.
2. Ne reconstruis pas inutilement ce qui fonctionne déjà.
3. Aucun utilisateur existant ne doit être perdu.
4. Aucune donnée métier ne doit être perdue.
5. Chaque application doit disposer d'environnements DEV et MAIN.
6. Chaque environnement doit disposer d'un FQDN HTTPS fonctionnel.
7. Les repositories officiels doivent appartenir à Commission-Web-FPMs.
8. Le repository k8s-cluster constitue la source de vérité documentaire.
9. Chaque changement validé doit être documenté, commit et push avant de poursuivre le lot suivant.
10. Les erreurs et tentatives échouées doivent également être documentées.
11. Les décisions importantes doivent être justifiées.
12. Les opérations sensibles nécessitent une validation humaine.
13. Aucun secret ou donnée personnelle ne doit être publié dans Git.
14. Aucun service hors périmètre ne doit être perturbé.
15. La mission doit pouvoir être reprise par un autre agent à tout moment.
16. Ne déclare jamais un résultat comme validé sans preuve suffisante.
17. Poursuis les tâches indépendantes lorsqu'un blocage survient.
18. Continue jusqu'à satisfaction de l'ensemble des critères de réussite ou jusqu'à ce que toutes les tâches restantes nécessitent une intervention humaine.



La priorité initiale est de rendre la mission persistante dans le repository k8s-cluster, puis de vérifier l'état réel de Carte Fédé et d'utiliser son architecture comme modèle pour la migration et l'adaptation des autres applications.
