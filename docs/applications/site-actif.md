# Site Actif

[Actif](https://actif.magellan.fpms.ac.be/) affiche les postes actifs,
verrouillés ou hors ligne et l’heure du dernier signal. Les administrateurs
consultent aussi les utilisateurs, les durées, les sessions et les alertes.
Le service historique continue à enregistrer les changements sur la VM.
**Un instantané restauré ne suffit pas pour reprendre le trafic.** La date
de capture et la source des états doivent rester visibles pendant la recette.

## Collecte et historique depuis le 1er janvier

La [livraison automatique](../repositories.md#publications-automatiques)
ajoute la vérification des autorisations au moment de la notification
et une procédure de création d’un profil membre déjà validé côté SSO.
Elle conserve les abonnements existants. Les 20 tests sur données
synthétiques et le scénario MySQL en CI couvrent notamment l’exclusion
entre collecteurs, les doublons, les erreurs, les refus et le transport SMTP.
Le test MySQL local a d’abord échoué à l’initialisation dans le bac à sable,
puis abouti sur socket privée, réseau désactivé. Les copies de recette
restent isolées des agents, de Firebase et du courrier sortant.

## Retour à la présentation d’origine

La [révision 536785f4](https://github.com/Commission-Web-FPMs/site-actif/commit/536785f4ef3b066bcca678a08bfc4056c6a2b581)
reprend la présentation Magellan de `b057949` sur les cinq pages et conserve
le comportement mobile, les contrôles d’accès et le masquage des identités.
Le service worker passe en version 5 pour renouveler les ressources du navigateur.
Les builds [DEV](https://github.com/Commission-Web-FPMs/site-actif/actions/runs/53044621254)
et [MAIN](https://github.com/Commission-Web-FPMs/site-actif/actions/runs/53045441561)
ont publié les références `ac39cda` et `39f7604` des branches d’images.

Les vérifications locales couvrent 18 largeurs entre 320 et 1 440 px et les
cinq écrans sur données de test. Les cinq pages et sept ressources servies
sur les deux environnements correspondent aux builds. La vérification MAIN
s’est faite par tunnel local vers le frontend. Les pages et API de recette
ont renvoyé 401 sans session. Les vérifications statiques restent distinctes
de la disponibilité de MySQL pendant [l’incident](../incidents/INCIDENT-0011-noeuds.md).

## État en ligne le 31 décembre à 21 h 59 UTC

Code 0e2d41b, chart DEV 670ba45 et chart MAIN 03a203e. Les deux
applications sont Synced et Healthy. Les neuf postes remontent de la
source active avec leurs identifiants et sans les utilisateurs. Les accès
à la copie MAIN exigent la protection de recette. Le processus du backend
lit bien `actif_review_20261231`, avec 21 profils, neuf postes et zéro
association OIDC. Seul SELECT est autorisé sur cette copie. La VM garde la
collecte. Sur DEV, le membre synthétique a obtenu le profil, un refus 403
sur les statistiques puis 401 sur le profil après sa déconnexion.
[Contrôles communs](../environments.md).

## Origine et environnements

L’ancienne application Compose `dashboard-magellan` s’appuie sur le dépôt
privé [`dashboard-mag`](../repositories.md#origines-et-séparation-des-données), révision `7d4888f` avec des modifications locales.
Le distant reste à comparer avec son propriétaire. L’arbre monté dans la VM
fait référence pour la sauvegarde. Il comprend le frontend, Nginx, le backend,
MySQL et l’outillage phpMyAdmin. Le volume `dashboard-magellan_db_data`
contient MySQL. Les configurations privées et l’historique Git sont archivés
hors du dépôt public. Le chart ne publie pas l’outil d’administration SQL.

| Usage | Adresse | Branche du code et du chart | Application Argo CD, projet et namespace |
| --- | --- | --- | --- |
| DEV | [actif-dev.web.magellan.fpms.ac.be](https://actif-dev.web.magellan.fpms.ac.be/) | `develop` | `site-actif-dev` |
| MAIN de recette | [actif-main.web.magellan.fpms.ac.be](https://actif-main.web.magellan.fpms.ac.be/) | `main` | `site-actif-main` |
| Service historique | [actif.magellan.fpms.ac.be](https://actif.magellan.fpms.ac.be/) | Copie locale de la VM | Docker Compose |

Le [code officiel](https://github.com/Commission-Web-FPMs/site-actif) et
[le chart](https://github.com/Commission-Web-FPMs/site-actif-deployment)
ont des historiques séparés. La répétition de restauration a utilisé la
[version DEV e036c78](https://github.com/Commission-Web-FPMs/site-actif/commit/e036c78d2bd75546ac5a715a8afb14631ccc608a)
après un premier test sur `b057949`. Le [chart initial 3d5caa6](https://github.com/Commission-Web-FPMs/site-actif-deployment/commit/3d5caa63a2889d4d12e418fbec1e6fd29e82e043)
décrit l’amorçage. Le [code 0e2d41b](https://github.com/Commission-Web-FPMs/site-actif/commit/0e2d41b56e48dedaea7392e6f9cb5bbc6545c8de)
et le [chart 670ba45](https://github.com/Commission-Web-FPMs/site-actif-deployment/commit/670ba45f7cc1e53144828d87b23fa91e910adbe6)
ajoutent les états publics et le mode de lecture d’une copie réelle.
Vérifier [l’état de reprise](../handover/current-state.md), [le journal de migration](../migration/worklog.md) et les révisions réellement synchronisées avant chaque intervention.

### Passage des exemples aux données réelles

- **Amorçage.** Le chart initial impose `ACTIF_VALIDATION=true` et exécute
  `python -m init_validation` dans `check-schema`. Il crée deux comptes et
  trois postes fictifs sur une base vide. Il refuse une base historique.
  Ne jamais ajouter le marqueur `actif_validation` à une restauration.
- **États publics en DEV et MAIN.** Avec `ACTIF_PUBLIC_LIVE=true`, le backend
  interroge [l’API historique](https://actif.magellan.fpms.ac.be/api/pcs)
  sans cookie ni jeton et sans suivre les redirections. Il garde en mémoire
  pendant dix secondes l’identifiant numérique du PC, son état et l’heure du
  dernier signal. Le champ `user` vaut toujours `---`, y compris pour un
  administrateur. Un échec de la source renvoie 503 et `degraded=true`.
  Vérifier `live=true` et la fraîcheur sur deux actualisations. Le flux ne
  met pas à jour la base de recette.
- **MAIN avec copie réelle.** La base `actif_review_20261231` est restaurée
  en lecture seule pour le compte applicatif. Pour l’utiliser, renseigner
  `reviewDatabase` dans le chart MAIN. Le chart omet l’initialisation et
  fournit `ACTIF_REVIEW_DATABASE` au backend. Le code remplace uniquement le
  nom de base de `DATABASE_URL` et conserve `ACTIF_VALIDATION=true`.
  Ce mode bloque les écritures d’alertes, l’ingestion, Firebase, le courrier
  et les purges. Il accepte le schéma historique sans marqueur de démo.
  Les comptes, historiques et alertes correspondent à la capture de 21 h 09
  UTC. L’affichage en direct des postes a sa propre source.
- **Bascule.** Maintenir les collecteurs et notifications sur la VM jusqu’au
  gel approuvé. Les adresses de recette n’autorisent aucun changement de DNS
  ou d’émetteur sur le domaine historique.

## Composants et flux

| Composant | Chemin et dépendances |
| --- | --- |
| Entrée HTTPS | Le proxy de Magellan transmet à la Gateway `public` de Traefik. La `HTTPRoute` applique `proxy-only` sur les deux chemins. MAIN ajoute `preview` avec authentification HTTP Basic et retrait de l’en-tête d’autorisation. |
| Frontend | Astro compilé avec Node 22, servi par Nginx 1.28 sur `frontend:8080` pour `/`. Le navigateur interroge la même origine sur `/api`, toutes les 15 secondes si l’onglet est visible. |
| Backend | `backend:8000` pour `/api`, Python 3.11, Flask, Gunicorn avec un processus et trois threads, Authlib, SQLAlchemy et PyMySQL. Un réplica, stratégie `Recreate`. |
| Persistance initiale | [MySQL 8.0.44](../../manifests/projects/site-actif/base/mysql.yaml), `mysql:3306`, base `membres`, un PVC `mysql` de 2 Gio par environnement, RWO, monté sur `/var/lib/mysql`. Les écritures applicatives durables vont dans MySQL. |
| Réseau | [Isolation par défaut](../../manifests/projects/validation/base/isolation.yaml). Seul Traefik accède aux deux Services HTTP. Le backend peut joindre MySQL dans son namespace, le DNS sur 53 TCP/UDP et les destinations HTTPS prévues pour Authentik sur 443. Prévoir des règles ciblées pour tout autre service externe. |

Le [stockage local](../../manifests/projects/validation/local.yaml) attend le
premier consommateur. Le Job `bind-mysql-v1` vérifie la lecture du répertoire.
La classe `comweb-validation-local` conserve le volume après libération.
Le [quota initial](../../manifests/projects/validation/base/quota.yaml)
limite le namespace à un PVC. La [surcharge DEV](../../manifests/projects/site-actif/dev/kustomization.yaml)
autorise deux PVC de 2 Gio. Le premier, `mysql`, reste lié avec ses données.
Le Job `bind-mysql-b-v1` prépare le volume actif `mysql-b` sur un autre
nœud. [Restauration et contrôles](../incidents/INCIDENT-0011-noeuds.md).
MAIN conserve le volume `mysql`. Vérifier la capacité avant de monter une
nouvelle copie. Ni réplication MySQL ni journal binaire sur cette instance.

### Postes, Firebase et alertes

Deux chemins d’ingestion existent dans le
[backend](https://github.com/Commission-Web-FPMs/site-actif/blob/e036c78d2bd75546ac5a715a8afb14631ccc608a/backend/wsgi.py).
Pour chaque parc, vérifier auprès du responsable des postes le chemin réellement
configuré, les droits Firebase et la fréquence des signaux. Le déploiement
du site ne reconfigure aucun agent.

1. Un agent peut envoyer un `POST /api/pcs/heartbeat` avec `X-PC-Token` ou
   un jeton Bearer. Le corps JSON comprend `pc_id` ou `id`, `statut` ou
   `status`, `last_seen` ou `lastSeen` et éventuellement `user`. Conserver
   l’horodatage UTC d’origine. Seul un agent direct peut omettre l’heure et
   utiliser celle de réception. Un horodatage invalide ou en avance de plus
   de cinq minutes est refusé. Ne jamais publier les réponses des agents.
   La protection Basic de MAIN empêche d’utiliser simultanément un Bearer. Ne pas utiliser cette
   route de recette comme cible des agents.
2. En exploitation, la boucle Firebase peut lire une liste JSON depuis
   `FIREBASE_PCS_URL` toutes les 15 secondes par défaut. Elle marque hors
   ligne les entrées reçues dont le signal dépasse `PC_OFFLINE_AFTER_SECONDS`
   (120 secondes par défaut). Une réponse vide ou un poste absent de la
   liste ne permettent pas de conclure à son arrêt. Le verrou MySQL
   `firebase_pc_sync` ne coordonne pas deux serveurs MySQL distincts.
3. Le backend ignore un signal antérieur au dernier état. Pour les statuts
   actifs (`active` ou `actif` par défaut), une session s’ouvre si un nom
   est présent. Un changement d’utilisateur ou une sortie ferme la session.
   Les changements sont enregistrés dans MySQL. Les notifications SMTP partent
   après validation de la transaction si elles sont activées. Garder un seul
   collecteur responsable par flux et suspendre les mails pendant un rejeu.

Dans le frontend étudié, un signal de plus de deux minutes apparaît hors
ligne en mode normal ou en direct. Les exemples statiques ignorent cette limite.
Contrôler l’heure de capture avant de diagnostiquer une panne générale.
L’ingestion ne supprime plus de données, y compris si l’ancien réglage
`PC_PURGE_ENABLED` subsiste. Depuis le répertoire backend, exécuter
`FIREBASE_SYNC_ENABLED=false flask --app wsgi retention-report` pour compter
les éléments anciens sans les effacer. Toute politique de suppression
nécessite une décision distincte.

## Accès et secrets

Le [client Authentik](../../manifests/projects/validation/oidc/client.yaml)
porte le nom du namespace. Authlib utilise Authorization Code, PKCE S256 et
les scopes `openid email profile`. L’issuer exact est
`https://auth.fede.fpms.ac.be/application/o/<namespace>/` et le callback
strict est `https://<hôte>/api/auth/oidc/callback`. L’accès à l’application
de recette passe par le groupe `<namespace>-reviewers` ou
`carte-fede-dev-testers`. Ce droit ne confère aucun rôle métier.

| Acteur | Autorisations |
| --- | --- |
| Visiteur admis par le proxy | `GET /api/pcs` avec `user` masqué par `---`. |
| Compte local confirmé et lié à Authentik | Consultation et profil `/api/me`. Le site relit le statut et le rôle local à chaque requête. |
| Rôle local `admin` | Noms des utilisateurs, statistiques `/api/admin/pcs/stats`, sessions `/api/admin/pcs/sessions` et ses propres alertes `/api/alerts/user-activity`. Modification des alertes par `PUT` en exploitation uniquement. |
| Agent | Dépôt d’un signal soumis au jeton d’ingestion. Aucun droit de connexion utilisateur. |

Le couple exact `issuer` et `sub` est unique par compte dans
`oidc_identities`. Un utilisateur reconnu par Authentik mais sans lien local
confirmé est refusé. Les anciens mots de passe locaux ne sont plus acceptés.
Le cookie signé est sécurisé, HttpOnly et SameSite Lax. La session dure
30 minutes. `POST /api/auth/logout` ferme la session du site, la session
Authentik peut subsister.

| Secret | Emplacement et clés |
| --- | --- |
| `backend-credentials` | `backend.sealed.yaml` dans [dev](../../manifests/projects/site-actif/dev/) ou [main](../../manifests/projects/site-actif/main/), clés `DATABASE_URL`, `SECRET_KEY`, `OIDC_CLIENT_SECRET`. |
| `mysql-credentials` | `mysql.sealed.yaml` du même environnement, clés `MYSQL_PASSWORD` et `MYSQL_ROOT_PASSWORD`. |
| `preview-access` | `main/access.sealed.yaml`, clé `users` de l’accès Basic. |
| `commission-preview-oidc` | [Clients scellés](../../manifests/projects/validation/oidc/clients.sealed.yaml) dans `authentik`, entrées `site-actif-dev` et `site-actif-main` utilisées par le Job de provisionnement. |

Les secrets de collecte et de courrier (`PC_INGEST_TOKEN`, `FIREBASE_PCS_URL`,
`MAIL_USERNAME`, `MAIL_PASSWORD`) restent hors de l’amorçage. Pour la
production, les sceller séparément dans le namespace concerné et limiter
leur lecture au processus qui en a besoin.

Pour une rotation, suivre [la procédure de scellement](../secrets.md).
Conserver les versions précédentes au coffre pendant la transition. Changer
ensemble la copie du secret OIDC côté client et celle du fournisseur.
Vérifier la connexion après réconciliation du Job et recréation du backend
par Git. Une rotation de
`SECRET_KEY` ferme les sessions. Sur un PVC initialisé, changer seulement
`MYSQL_PASSWORD` dans le Secret laisse le compte MySQL inchangé. Préparer
un compte de remplacement aux droits minimaux, tester sa connexion, basculer
`DATABASE_URL` puis retirer l’ancien accès après validation. Si le test échoue,
rétablir la configuration précédente encore valide. Révoquer immédiatement
tout identifiant compromis et émettre un nouveau secret sain.

## Déployer une version

Préparer Python 3.11 dans un environnement virtuel, Node 22, Git, Helm
et GitHub CLI. Définir `CHART` sur un clone propre
du chart à la branche correspondante. Exemple pour DEV, depuis `site-actif`.

```bash
set -euo pipefail
git status --short --branch
python -m pip install -r backend/requirements.txt
(cd backend && python -m unittest discover -s . -v)
(cd frontend && npm ci && npm run build)
```

1. Publier le changement relu sur `develop`. Le
   [workflow GitHub Actions](https://github.com/Commission-Web-FPMs/site-actif/blob/develop/.github/workflows/build.yml)
   teste le backend, construit les images GHCR `ghcr.io/commission-web-fpms/site-actif`
   et `ghcr.io/commission-web-fpms/site-actif-frontend` puis écrit
   `image.yaml` sur `images-develop` du **dépôt applicatif**. Le tag porte
   le SHA complet suivi de `-dev`. Chaque image est verrouillée par digest.
   Le jeton éphémère `GITHUB_TOKEN` sert à publier puis promouvoir le lot.
2. Contrôler le dernier run et le rendu. Le SHA dans `image.yaml` doit
   correspondre au commit attendu. En cas d’échec, repérer le premier job
   en erreur, vérifier les droits `packages: write` et `contents: write`
   des jobs concernés. Un commit dépassé par un push plus récent est ignoré.

```bash
gh run list --workflow build.yml --branch develop --limit 3
git fetch origin images-develop
git show FETCH_HEAD:image.yaml
git show FETCH_HEAD:image.yaml | helm template site-actif-dev "$CHART" \
  -n site-actif-dev -f - --set hostname=actif-dev.web.magellan.fpms.ac.be
```

3. L’[ApplicationSet](../../manifests/projects/validation/applications.yaml)
   joint le chart et les deux empreintes. Argo CD synchronise automatiquement
   et corrige les écarts. **Interruption brève possible** au remplacement
   de l’unique backend. Vérifier les pods et les parcours ci-dessous.
4. Promouvoir la version validée sur `main`, vérifier le chart `main`,
   `images-main`, le suffixe `-main` et les contrôles d’accès de MAIN.
   Pour une régression sans écriture métier, rétablir par un nouveau commit
   le précédent `image.yaml` compatible et, si nécessaire, la révision du
   chart. Éviter les changements directs sur les Deployments gérés par Argo CD.

## Diagnostic sans écriture

Utiliser le kubeconfig dédié, `kubectl`, `dig`, `curl` et `jq` depuis le
poste autorisé. Choisir `stage=dev` ou `stage=main`. Les requêtes anonymes
sur MAIN doivent d’abord rencontrer le contrôle Basic. Refaire les contrôles
fonctionnels dans une session de recette autorisée, sans copier de jeton,
d’en-tête de session ni de paramètre de callback.

```bash
export KUBECONFIG="$HOME/.kube/config.old"
stage=dev
ns="site-actif-$stage"
host="actif-$stage.web.magellan.fpms.ac.be"
kubectl --context comweb-k8s-dev -n argocd get applications "$ns" \
  -o json | jq '.status | {sync: .sync.status, health: .health.status, revisions: .sync.revisions}'
kubectl --context comweb-k8s-dev -n "$ns" get deploy,pods,svc,endpointslices,pvc,networkpolicies
kubectl --context comweb-k8s-dev -n "$ns" get httproute "$ns" \
  -o json | jq '.status.parents[].conditions[] | {type,status,reason}'
kubectl --context comweb-k8s-dev -n "$ns" get pods -l app=backend \
  -o json | jq '.items[].status | [.initContainerStatuses[]?, .containerStatuses[]?] | map({name, ready, restartCount, reason:(.state.waiting.reason // .lastState.terminated.reason)})'
dig +short "$host"
for endpoint in / /api/health /api/ready /api/me /api/admin/pcs/stats; do
  curl -sS -o /dev/null -w "%{http_code} $endpoint\n" "https://$host$endpoint"
done
curl -fsS "https://auth.fede.fpms.ac.be/application/o/$ns/.well-known/openid-configuration" | jq -r .issuer
```

Sur DEV, vérifier les réponses publiques sans afficher de nom ni de contenu
de session. Adapter le contrôle si le format de la projection évolue.

```bash
curl -fsS https://actif-dev.web.magellan.fpms.ac.be/api/pcs |
  jq -e '(.degraded != true) and (.pcs | type == "array") and
         (.live == true) and (.pcs | length > 0) and all(.pcs[];
           (keys - ["id","statut","lastSeen","user"] | length == 0) and
           (.user // "---") == "---")'
```

| Symptôme | Vérification puis action |
| --- | --- |
| Argo CD en échec | Attendre `Synced` et `Healthy`. Comparer les deux révisions à Git, les digests aux builds et la destination au projet. Un digest absent, un mauvais namespace ou un hôte inattendu font échouer le rendu Helm. Corriger la source concernée puis revérifier. |
| `CrashLoopBackOff` ou `503` | Contrôler le conteneur en erreur et les redémarrages. Si `check-schema` échoue, vérifier le mode attendu pour la base. `/api/health` teste le processus, `/api/ready` lit le schéma et le marqueur en démonstration. `/api/pcs` peut répondre 200 avec `degraded=true` lors d’une panne SQL. |
| PVC en attente ou nœud perdu | Vérifier `kubectl --context comweb-k8s-dev get nodes,pv`, le nœud du volume, le quota et `bind-mysql-v1`. Le PVC doit être `Bound`. Un volume local ne suit pas le pod sur un autre nœud. Isoler l’ancien écrivain, conserver son volume et restaurer sur un autre volume contrôlé si nécessaire. |
| DNS, TLS, 403 ou 502 | Comparer la résolution au proxy attendu, vérifier le certificat sans désactiver TLS, puis `Accepted=True`, `ResolvedRefs=True` et les endpoints prêts. Vérifier `proxy-only` et la protection MAIN avant de changer une règle. |
| Accès refusé | Sur DEV, attendre 200 sur `/`, `/api/health` et `/api/ready`, 401 sans session sur `/api/me` et les statistiques. Vérifier l’issuer exact, le callback, le groupe de recette puis le rattachement et le rôle local. `error=authentication` signale un échec OIDC et `error=access` une absence de lien confirmé. |
| États figés ou alertes doubles | Contrôler la date de capture, les horloges, la fraîcheur des signaux et le nombre de collecteurs. Vérifier séparément l’accès Firebase et l’envoi SMTP seulement en exploitation. En cas de doublons, suspendre les nouveaux envois et réconcilier avant reprise. |

## Sauvegarde, reprise et retour arrière

Le 31 décembre 2026 à 21 h 09 UTC, l’export MySQL de la VM contenait
**8 934 lignes** sur six tables. Les contrôles ont retrouvé 21 comptes
confirmés dont quatre administrateurs (`users`), quatre alertes
(`user_activity_alerts`), neuf postes (`pc_states`), 5 976 événements
(`pc_activity_events`), 2 830 sessions (`pc_sessions`) et 94 noms observés
(`observed_users`). Ne créer aucun compte à partir des 94 noms observés.
L’archive a restitué 271 fichiers. Les six tables ont passé `CHECK TABLE`
sur MySQL 8.0.44.
La comparaison à chaud a trouvé un événement supplémentaire, une session
clôturée et des horodatages actualisés sur la VM.

### Contrôler la restauration privée de MAIN

Le 31 décembre 2026 à 21 h 45 UTC, le [script de restauration Actif](../../scripts/review/actif.py)
a chargé l’archive de 21 h 09 dans une nouvelle base sur le même serveur
MySQL du namespace `site-actif-main`. La base d’amorçage `membres` et ses
droits restent intacts. Les sept contrôles `CHECK TABLE` ont réussi.
Les empreintes ordonnées par clé primaire et les prochains identifiants
des six tables concordent avec l’archive. Aucun lien orphelin détecté.
La septième table `oidc_identities` est vide. Sa clé étrangère pointe vers
`users.id`. L’utilisateur et le couple binaire issuer/subject sont uniques.

Le compte applicatif a relu les sept tables. Son seul privilège sur cette
base est `SELECT`. Les caractères de soulignement du nom de la base sont
échappés dans le droit MySQL pour éviter de couvrir d’autres noms.
L’ancien compte de chargement, limité au socket local pour cette opération,
reste verrouillé sans droit sur les tables. Le backend conserve ses droits
historiques sur la base de démonstration. La séparation repose sur les
privilèges de chaque base et le contrôle de l’origine MAIN.

Depuis la racine du dépôt, utiliser Python 3.11, age et kubectl. Définir
`SOURCES` sur le lot privé avec son fichier de contrôle `.age.sha256` et
`AGE_IDENTITY` sur le chemin privé de la clé. L’accès autorisé au conteneur
MySQL est nécessaire. Le contrôle ci-dessous relit les empreintes, les
contraintes et les permissions sans créer de table ni de compte.

```bash
export KUBECONFIG="$HOME/.kube/config.old"
python3 -B scripts/review/actif.py --verify-only \
  --dump "$SOURCES/actif-mysql-20261231T210938Z.age" --identity "$AGE_IDENTITY"
```

Sans option de mode, la simulation vérifie l’archive, l’état du pod,
l’espace disponible, les droits et l’absence de cible. Elle a réussi
avant l’import puis refusé la cible existante, comme prévu. Le script est
limité à cette campagne. Un autre lot exige une revue du schéma, des
volumes, des compteurs et du nom de la nouvelle base.

**Création persistante avec `--apply` uniquement sur une cible absente et
autorisée.** Le script ouvre le flux age en mémoire. Il contrôle la structure
du dump, écarte toutes ses directives et recrée le schéma validé depuis le
code. Il vérifie la syntaxe des valeurs, les réencode en hexadécimal et
charge les six tables dans une transaction avec un compte dédié à
`INSERT`. Les clés étrangères restent actives. Aucun SQL du dump n’est
transmis directement au client MySQL. Le droit de lecture applicatif
n’est attribué qu’après les contrôles d’intégrité.

Si une étape échoue, préserver la base partielle. Vérifier le verrouillage
du compte de chargement et ses droits, notamment après une coupure du pod.
Garder la copie hors service et revenir par Git à la dernière configuration
validée du chart. Ne pas supprimer la base ni rejouer l’import dessus.

### Préparer une bascule ultérieure

1. Depuis `k8s-cluster`, suivre les [prérequis d’export et de comparaison](../backup-restore.md).
   `bash scripts/restore/collect.sh` collecte **CAP et Actif** avec accès
   aux deux VM. Il chiffre en flux les archives `actif-mysql-*.age` et
   `actif-files-*.age`. Conserver les sommes de contrôle et une copie
   hors site, séparée des clés. Les scripts VM ne couvrent pas les futures
   écritures du cluster. Avant bascule, tester les sauvegardes et la
   restauration depuis le nouveau MySQL.
2. Sur un laboratoire isolé disposant de ressources suffisantes, suivre la
   [répétition Actif](../migration/rehearsal.md) avec le digest candidat.
   Elle crée un namespace temporaire, restaure une copie puis retire ce
   laboratoire. Sur les deux versions essayées, `python -m identities --prepare-schema`
   a créé puis revérifié la table de liaison sans modifier les six tables.
   Vérifier les séquences d’auto-incrément, les relations et les empreintes.
   Écarter les anciennes configurations et `.git` du déploiement.
3. En environnement privé, `python -m identities` lit sur l’entrée standard
   le tableau JSON approuvé pour simulation (`user_id`, `issuer` et `sub`).
   Le test à vide a retrouvé les 21 utilisateurs sans créer de lien. Un
   code 2 demande une revue et un code 1 signale une erreur. Aucun rapprochement
   automatique par adresse, nom de poste ou privilège sur une autre application.
   Réserver `--apply` aux lots explicitement validés et `--approved-admins`
   aux administrateurs approuvés individuellement.
4. **Bascule avec interruption des écritures.** Après accord, noter le point
   de coupure UTC, suspendre les alertes, le collecteur Firebase et les
   écritures de la VM puis retenir les signaux en attente avec leur heure.
   Un simple relevé Firebase de l’état courant peut manquer les transitions
   intermédiaires. Refaire la capture, la comparaison et la recette. Un code 3
   de `compare.py` indique un écart à résoudre. Valider à nouveau les comptes,
   rôles, sessions ouvertes et derniers événements. Adapter le chart, l’origine
   publique, le build frontend et le callback avant de changer le routage
   historique. Réactiver un seul collecteur et contrôler un signal de bout
   en bout avant de reprendre les notifications.

**Avant toute écriture sur la cible**, conserver ou rétablir la VM comme
unique source, vérifier le chemin des agents et reprendre les signaux en attente.
Si l’essai a échoué, garder la copie isolée pour diagnostic. Ne pas toucher
au volume historique.

**Après les premières écritures sur la cible**, geler les deux côtés, sauvegarder
les deux bases et conserver les événements en attente. Comparer depuis le point
de coupure les identifiants, heures, sessions ouvertes ou clôturées, états,
alertes et liens OIDC. Réconcilier sur une copie privée avant tout retour
de trafic. Vérifier les doublons et les trous dans les événements, les rôles
et les notifications déjà envoyées. Faire valider les écarts, restaurer le
routage approuvé puis un seul écrivain, et refaire les contrôles de disponibilité
et de fraîcheur. En cas d’interruption de la migration, retrouver d’abord le
dernier écrivain et le dernier export vérifié. Garder la collecte suspendue
si le point de reprise reste ambigu.
