# Site CAP

La Centrale d’achat Polytech publie le catalogue et organise le retrait des articles à Mons. Elle suit les réservations, les demandes de pennes brodées et de pin’s sur mesure. Le comité gère les articles, catégories, prix, stocks, commandes, archives, profils et droits CAP.

**La VM qui dessert [cap.fede.fpms.ac.be](https://cap.fede.fpms.ac.be/) reste la référence pour les écritures.** DEV et MAIN sont des environnements de recette. Avant toute intervention, relire [l’état vérifié](../handover/current-state.md), [le journal](../migration/worklog.md) et [les points ouverts](../handover/known-issues.md). Une livraison Git, une synchronisation Argo CD et une connexion réussie depuis un navigateur se vérifient séparément.

## Origine et environnements

Le [dépôt CAP de la Commission](https://github.com/Commission-Web-FPMs/site-cap) reprend la révision `f5b8fec` du [dépôt d’origine](../repositories.md#origines-et-séparation-des-données) et les adaptations locales de cinq fichiers de code de la VM. L’export public écarte les données métier, les sauvegardes, les configurations locales et les anciens historiques Git. Ceux-ci restent dans les archives privées. Le [chart Helm](https://github.com/Commission-Web-FPMs/site-cap-deployment) et les [ressources du cluster](../../manifests/projects/site-cap/) sont distincts du code.

| Cible | URL de recette | Namespace, AppProject et Application Argo CD | Code et chart | Branche du code portant `image.yaml` | Base et rôle initiaux |
| --- | --- | --- | --- | --- | --- |
| DEV | [cap-dev.web.magellan.fpms.ac.be](https://cap-dev.web.magellan.fpms.ac.be/) | `site-cap-dev` | `develop` | `images-develop` | `site_cap_dev` |
| MAIN temporaire | [cap-main.web.magellan.fpms.ac.be](https://cap-main.web.magellan.fpms.ac.be/) | `site-cap-main` | `main` | `images-main` | `site_cap_review_20261231` (rôle `site_cap_main`) |

La première livraison du 31 décembre 2026 utilise [5e46e22](https://github.com/Commission-Web-FPMs/site-cap/commit/5e46e2204355ff30c1d6f6d8fdb5dd0e61c69768) et le [chart 385a281](https://github.com/Commission-Web-FPMs/site-cap-deployment/commit/385a2811113e6e724dc9bf6eed73a94b4025557c). La révision [b4a070c sur develop](https://github.com/Commission-Web-FPMs/site-cap/commit/b4a070ccd5ac224ac047f1537987d1ef2d13d069) revoit l’interface mobile, la recherche, la pagination, le panier, les formulaires et les écrans de gestion. Consulter les révisions effectivement servies avant de tester une fonction.

### Conservation des commandes et vérification des cartes

La [livraison du 1er janvier](../repositories.md#publications-automatiques)
conserve la commande et son contenu lorsqu’un membre annule après confirmation.
Le serveur vérifie le propriétaire, le statut en attente, l’absence d’archivage
et l’activation des écritures. L’annulation répétée conserve le même résultat.
Un administrateur doit restaurer une archive avant de la modifier.
La fiche personnelle affiche le QR à la demande. Une carte invalide ou
désactivée ne présente aucun renseignement nominatif. Ne jamais journaliser
le paramètre de vérification.

Les 17 tests passent sur SQLite et PostgreSQL isolé. Les contrôles HTTPS
de DEV confirment les refus anonymes sur les commandes et les annulations,
le message de carte invalide, les réponses privées sans cache et l’accès au
catalogue. MAIN conserve son accès protégé et sa copie en lecture seule.

### Retour à la présentation d’origine

La [révision 9ba8ab0](https://github.com/Commission-Web-FPMs/site-cap/commit/9ba8ab08dc37b4904232ba13b0db5c41385d1bc0)
rétablit la photo, la navigation, les cartes et le pied de page bleu de
`5e46e22`. Les formulaires, la recherche, le panier, les contrôles mobiles
et l’authentification centralisée sont conservés.
Les builds [DEV](https://github.com/Commission-Web-FPMs/site-cap/actions/runs/53044915181)
et [MAIN](https://github.com/Commission-Web-FPMs/site-cap/actions/runs/53045512312)
ont publié les références `b864553` et `6602df3` des branches d’images.

Le contrôle local a couvert 25 pages sur six largeurs dans les deux versions
et six parcours avec des données de test. L’analyse d’accessibilité automatisée
n’a relevé aucune violation sur les 50 pages testées. La recette HTTPS a
couvert les 25 pages de DEV et le refus anonyme sur MAIN. Trois pages MAIN
ont été vérifiées sur le service statique par tunnel local, sans ouvrir l’accès
externe. Voir [l’incident sur les nœuds](../incidents/INCIDENT-0011-noeuds.md)
pour les interruptions ultérieures.

### État en ligne le 31 décembre à 21 h 59 UTC

Code [f19c0ba](https://github.com/Commission-Web-FPMs/site-cap/commit/f19c0baf82c68e25abec9cd607e156fb57cea875),
chart DEV 385a281, chart MAIN 8bbd200. Les deux applications sont Synced et
Healthy. En DEV le prix vide reste vide dans les données. Le catalogue
affiche « Prix à confirmer » et la réservation d'un tel article est bloquée.
Une session OIDC de membre synthétique a permis de lire le profil et a été
refusée par l'administration. Après déconnexion le profil a répondu 401.

Sur MAIN, 272 comptes, 421 commandes et 2 206 lignes, cinq documents métier
et 279 fichiers ont été conservés. Aucun lien OIDC n'a été créé. Le rôle
n'a que SELECT sur les sept tables de la copie. Le volume est monté en
lecture seule. L'application a refusé un POST de commande vide avec 403.
Le domaine exige le contrôle d'accès de recette avant de servir l'API.
Les demandes d'inscription n'écrivent pas dans cette copie. L’ancienne base
d’amorçage est conservée à part. [Contrôles communs](../environments.md).

### Données de recette

- **Amorçage initial.** Sur une base vide sans fichier JSON, `CAP_VALIDATION=true` permet à `python -m app.bootstrap` de créer un article fictif et les cinq documents. Il ne crée ni membre ni administrateur. Les mutations autorisées restent persistantes. Le bandeau de test et l’absence de courrier ne gèlent aucune écriture.
- **DEV.** Depuis la reprise du 31 décembre 2026 à 21 h 47 UTC, seuls les articles, leurs catégories et les images publiques ont été repris. Aucun compte, comité nominatif, historique, formulaire, logo privé ou fichier sans référence n’a été importé. Le jeu d’amorçage reste disponible séparément.
- **MAIN.** La copie de 21 h 09 UTC dispose de la base dédiée `site_cap_review_20261231` et du chemin réservé `/data/review-20261231` sur le PVC. Garder la protection HTTPS de recette et bloquer les écritures métier avant l’ouverture. Vérifier également l’inscription, dont le retour OIDC peut enregistrer une demande. Ne jamais adresser la base de la VM. Une copie plus ancienne que la VM reste impropre à la bascule.

Consigner dans le journal la cible effectivement restaurée, les agrégats, le chemin du volume, le contrôle du gel et les tests d’accès. En cas de doute, garder la copie hors ligne et rétablir les références d’amorçage par GitOps.

## Architecture et conservation

| Composant | Contrat d’exploitation |
| --- | --- |
| Frontend | Astro 5, React, Tailwind et polices locales. Node 22 construit les pages. Nginx sert `/srv` sur 8080, sous UID 101. |
| Backend | Python 3.11, Flask, Flask-Login, Authlib, SQLAlchemy, psycopg2, Pillow et génération de QR. Gunicorn écoute sur 8000, sous UID 10001. Aucun envoi SMTP ou appel d’administration Authentik dans le parcours CAP. |
| Persistance | PostgreSQL 15 sur la VM, cible PostgreSQL 18 gérée par CloudNativePG, service `comweb-db-rw.comweb-db.svc.cluster.local:5432`, TLS, ICU `en-US`. Identifiants, autorisations et données séparés par environnement. |
| Fichiers | PVC `uploads` par namespace, 1 Gi, `ReadWriteOnce`, classe [comweb-validation-local](../../manifests/projects/validation/local.yaml), rétention `Retain`. Montage sous `/data`. Les fichiers applicatifs résident dans `$DATA_DIR/uploads/`. Le stockage local dépend du nœud. `/tmp` est éphémère. |

Le [routage](https://github.com/Commission-Web-FPMs/site-cap-deployment/blob/main/templates/route.yaml) conserve l’origine HTTPS publique. Le proxy TLS relaie la requête à la Gateway `traefik/public`, section `http`. La HTTPRoute du namespace envoie `/api`, `/uploads` et `/verify` vers `backend:8000`, le reste vers `frontend:8080`. `proxy-only` limite les appels au proxy autorisé. MAIN ajoute `preview`, qui vérifie l’accès de recette puis retire son en-tête d’autorisation. Le proxy doit fixer le schéma et préserver le Host et l’Origin du navigateur. Les mutations Flask vérifient l’égalité exacte avec `PUBLIC_BASE_URL`.

Les [politiques réseau](../../manifests/projects/validation/base/isolation.yaml) isolent les pods. Elles permettent les entrées Traefik, le DNS du backend sur 53 UDP/TCP, HTTPS vers les destinations OIDC prévues sur 443 et [PostgreSQL](../../manifests/projects/site-cap/base/database-access.yaml) sur 5432. Les conteneurs utilisent un système de fichiers racine en lecture seule et aucun jeton de ServiceAccount. Le chart prévoit un pod par composant. Le backend utilise `Recreate`, avec une interruption possible à chaque remplacement. Le conteneur initial `check-schema` exécute le bootstrap avant Gunicorn.

### Ce qui doit rester intact

- Conserver les UUID de `users`, les statuts, rôles, adhésions `membership`, commandes `"order"`, lignes `order_item`, relations et métadonnées `alembic_version`. Les anciens vérificateurs de mot de passe restent dans la sauvegarde et ne servent plus à se connecter à CAP.
- Le serveur fixe les prix à la commande. Le stock est contrôlé à l’expédition. Une correction des quantités expédiées doit ajuster le stock de la différence. Vérifier les montants historiques, les changements de statut et les archives après migration.
- Les cinq fichiers `pins.json`, `categories.json`, `committee.json`, `penne_requests.json` et `pins_requests.json` deviennent cinq enregistrements de `cap_document`. Les modifications suivantes passent par PostgreSQL avec verrouillage des documents. Un retour à la VM nécessite donc de réconcilier aussi les documents avec ses fichiers JSON.
- Le backend sert les images référencées par les articles. Un logo privé requiert une session du propriétaire ou d’un administrateur. Les autres accès et les fichiers sans référence donnent 404. Ne jamais publier le répertoire du volume dans Nginx. Contrôler séparément les pièces jointes conservées hors catalogue.

## Accès et secrets

La [déclaration Authentik](../../manifests/projects/validation/oidc/client.yaml) crée un client confidentiel par namespace. L’identifiant du client et le slug sont le nom du namespace. L’issuer exact est `https://auth.fede.fpms.ac.be/application/o/<namespace>/`, la redirection stricte `https://<hôte>/api/auth/oidc/callback`. Le parcours utilise le code d’autorisation, PKCE S256 et les scopes `openid email profile`. Le fournisseur émet un subject de type UUID. Les groupes de recette `<namespace>-reviewers` ou `carte-fede-dev-testers` ouvrent l’accès au fournisseur sans accorder de rôle CAP.

Le backend valide l’issuer, l’audience, la signature, l’expiration, le nonce et l’état du parcours. Il recherche le couple exact `issuer` et `subject` dans `cap_identity`. L’association est unique pour chaque profil CAP. Le cookie `__Host-cap` est Secure, HttpOnly et SameSite Lax. La session expire au premier des deux termes, expiration du jeton d’identité ou trente minutes. La déconnexion ferme la session CAP. La gestion des mots de passe revient à Authentik.

| Situation | Résultat attendu |
| --- | --- |
| Visiteur | Catalogue accessible sur DEV. Les routes de compte ou d’administration répondent 401 sans session. Sur MAIN, la barrière de recette s’applique d’abord. |
| Connexion sans association | `unlinked`. La connexion seule ne crée aucun profil. Une demande explicite sur `/register/` passe par OIDC et reste en attente. |
| Nouveau membre | Après vérification humaine et absence d’ancien profil, l’administrateur approuve la création avec le rôle `member`. Une adresse déjà connue impose un rapprochement manuel, avec réponse 409. |
| Ancien membre | Rattachement au profil conservé. Aucune fusion selon le nom, l’adresse, le matricule ou un groupe. Les profils désactivés et le rôle `en attente` restent bloqués. |
| `member` ou `verifier` | Accès à ses propres demandes, commandes et cartes. Le rôle historique `verifier` ne confère aucun droit d’administration. Les QR signés sont vérifiés avec les données de carte correspondantes. |
| `admin` | Administration métier CAP et validation des demandes. Une désactivation conserve le profil et l’historique. Aucun droit d’administration globale du fournisseur. |

Les chemins suivants sont relatifs à [manifests/projects](../../manifests/projects/). Les clés sont des noms de champs. Conserver les valeurs et les rapports d’identité dans le coffre privé.

| Namespace | Secret | Champs ou usage | Source scellée |
| --- | --- | --- | --- |
| `site-cap-<stage>` | `backend-credentials` | `DATABASE_URL`, `OIDC_CLIENT_SECRET`, `SECRET_KEY` | `site-cap/<stage>/backend.sealed.yaml` |
| `comweb-db` | `site-cap-<stage>-db-credentials` | `username`, `password` du rôle initial | `site-cap/<stage>-db.sealed.yaml` |
| `site-cap-main` | `preview-access` | `users`, protection de recette | `site-cap/main/access.sealed.yaml` |
| `authentik` | `commission-preview-oidc` | clés `site-cap-dev` et `site-cap-main` du Job partagé | `validation/oidc/clients.sealed.yaml` |

Le Job `commission-preview-oidc` utilise aussi `authentik-secret` dans `authentik`. CAP ne monte jamais ce secret. Le workflow utilise uniquement le `GITHUB_TOKEN` éphémère pour publier et promouvoir les images.

## Installer ou mettre à jour la recette

Utiliser des clones propres du code et du chart, Git, GitHub CLI, Helm, Bash, kubectl et un kubeconfig Commission dédié. Définir `APP` et `CHART` comme chemins absolus vers ces clones, `KUBECONFIG` comme chemin vers le fichier autorisé. Exécuter depuis la racine de `k8s-cluster`. Commencer par DEV. Pour MAIN, changer explicitement `stage` et refaire tous les contrôles.

```bash
set -euo pipefail
: "${APP:?}" "${CHART:?}" "${KUBECONFIG:?}"
stage=dev
case "$stage" in
  dev) branch=develop ;;
  main) branch=main ;;
  *) exit 2 ;;
esac
ns="site-cap-$stage"
host="cap-$stage.web.magellan.fpms.ac.be"
repo=Commission-Web-FPMs/site-cap
ctx=comweb-k8s-dev
kcap() { kubectl --kubeconfig "$KUBECONFIG" --context "$ctx" "$@"; }
kcap get --raw=/readyz
kcap get nodes
kcap -n argocd get application root
git -C "$APP" fetch origin
git -C "$CHART" fetch origin
git -C "$APP" rev-parse "origin/$branch" "origin/images-$branch"
git -C "$CHART" rev-parse "origin/$branch"
```

1. Vérifier le contexte, les nœuds prêts, les révisions du dépôt racine et les capacités. L’[ApplicationSet commission-validation](../../manifests/projects/validation/applications.yaml) est géré par la racine GitOps. Vérifier d’abord les namespaces, quotas, réseau, stockage, bases et secrets scellés dans `manifests/projects`. Le hook `bind-uploads-v1` teste la lecture du montage. Le hook `limit-cap-access` retire les droits publics sur les bases initiales. Contrôler les droits de connexion croisés pour toute nouvelle base.
2. Tester le changement dans un clone de développement et une base jetable. Le test par défaut utilise SQLite. Pour PostgreSQL, `CAP_TEST_DATABASE_URL` doit désigner exclusivement une base de laboratoire dont le nom finit par `_test`. Le test crée puis supprime son propre schéma.
3. Après revue, publier le changement sur `develop`. Le [workflow build.yml](https://github.com/Commission-Web-FPMs/site-cap/blob/develop/.github/workflows/build.yml) teste sous Python 3.11 et PostgreSQL 18, construit les images et écrit les deux empreintes dans `image.yaml` si la branche pointe encore sur le commit testé. Les images sont `ghcr.io/commission-web-fpms/site-cap` et `ghcr.io/commission-web-fpms/site-cap-frontend`. Chacune porte `:<SHA complet>-<stage>@sha256:<empreinte>`.
4. Comparer le rendu et les pods. Le chart vient de la branche du dépôt de déploiement, le fichier des images de la branche `images-*` du dépôt applicatif. Argo CD corrige les écarts et élague les ressources retirées. Éviter les modifications à la main. Après recette DEV, promouvoir le code revu sur `main` et le chart correspondant si nécessaire. MAIN reconstruit sa propre paire d’images.

```bash
(cd "$APP/backend" && python -m unittest discover -s tests -v)
(cd "$APP/frontend" && npm ci && PUBLIC_BASE_URL="https://$host" CAP_VALIDATION=true npm run build)
gh run list -R "$repo" --workflow build.yml --branch "$branch" --limit 3 \
  --json databaseId,headSha,status,conclusion
git -C "$APP" fetch origin
git -C "$APP" show "origin/images-$branch:image.yaml"
test "$(git -C "$CHART" rev-parse HEAD)" = "$(git -C "$CHART" rev-parse "origin/$branch")"
test -z "$(git -C "$CHART" status --porcelain)"
git -C "$APP" show "origin/images-$branch:image.yaml" |
  helm template "$ns" "$CHART" --namespace "$ns" --values - --set-string hostname="$host" |
  kcap --namespace "$ns" apply --dry-run=server -f - -o name
kcap -n argocd get application "$ns" \
  -o jsonpath='{.status.sync.revisions}{" "}{.status.sync.status}{" "}{.status.health.status}{"\n"}'
kcap -n "$ns" get pods -o custom-columns='NAME:.metadata.name,READY:.status.containerStatuses[*].ready,IMAGE:.spec.containers[*].image,ID:.status.containerStatuses[*].imageID'
```

Le rendu initial doit contenir deux Deployments, deux Services et une HTTPRoute. Attendre `Synced`, `Healthy`, les deux révisions attendues et les images par empreinte. Une exécution dépassée peut réussir sans promotion. En cas d’écart, suspendre la promotion et suivre le diagnostic ci-dessous. Le retour applicatif utilise la paire d’images précédente.

## Diagnostiquer un incident

Réutiliser le contexte et les variables de la procédure précédente. Ces contrôles se limitent à la lecture. Ne joindre à un ticket que les statuts, compteurs, heures UTC et révisions. Conserver hors Git les journaux, en-têtes HTTP, liens QR, paramètres de callback, noms de fichiers et identités.

### Actions ou Argo CD en échec

Pour le run concerné, définir `RUN_ID` à partir de `gh run list`. Comparer les têtes distantes et les révisions d’Argo CD avant toute relance.

```bash
gh run view "$RUN_ID" -R "$repo" --json headSha,status,conclusion,jobs \
  --jq '{headSha,status,conclusion,jobs:[.jobs[]|{name,conclusion}]}'
git -C "$APP" ls-remote origin "refs/heads/$branch" "refs/heads/images-$branch"
git -C "$CHART" ls-remote origin "refs/heads/$branch"
kcap -n argocd get applicationset commission-validation
kcap -n argocd get appproject "$ns"
kcap -n argocd get application "$ns" \
  -o jsonpath='{.status.conditions[*].type}{" "}{.status.operationState.phase}{"\n"}'
```

- **Test ou construction en échec.** Reproduire sur la révision exacte. Vérifier la connexion au PostgreSQL jetable, les dépendances, le build Astro et `packages: write`. Pour une promotion absente, contrôler `contents: write`, la tête de branche et les deux empreintes. Si aucun run n’a démarré, une relance autorisée via `gh workflow run build.yml -R "$repo" --ref "$branch"` **peut déployer et interrompre le backend**. Ne pas relancer une ancienne version pour la promouvoir.
- **Échec de comparaison.** Contrôler l’accès aux deux dépôts, le nom `$images/image.yaml`, la branche du chart, la destination de l’AppProject puis le rendu Helm. Vérifier les hooks de la racine en cas de dépendance absente. Corriger la cause via Git. Revenir au dernier chart ou fichier d’images compatible si la synchronisation demeure bloquée.

### Pod en redémarrage, volume indisponible ou perte d’un nœud

```bash
kcap -n "$ns" get deploy,replicaset,pods,pvc,resourcequota
kcap -n "$ns" get pods -l app=backend \
  -o custom-columns='NAME:.metadata.name,NODE:.spec.nodeName,INIT:.status.initContainerStatuses[*].state.terminated.reason,WAIT:.status.containerStatuses[*].state.waiting.reason,EXIT:.status.containerStatuses[*].lastState.terminated.reason'
kcap -n "$ns" get events --field-selector type=Warning \
  -o custom-columns='KIND:.involvedObject.kind,REASON:.reason,COUNT:.count'
kcap -n "$ns" get sealedsecrets
kcap -n comweb-db get databases.postgresql.cnpg.io,databaseroles.postgresql.cnpg.io
kcap -n comweb-db get clusters.postgresql.cnpg.io
kcap get nodes
```

- **`check-schema` bloqué.** Vérifier les Secrets synchronisés, la disponibilité CNPG, les ressources Database et DatabaseRole appliquées, le rôle et la base attendus, TLS et l’accès en lecture au répertoire. Un schéma ancien sans les cinq documents nécessite l’import explicite sur une copie. Un état partiel doit faire interrompre la migration. Ne pas réinitialiser le catalogue.
- **`CrashLoopBackOff` ou 503.** Comparer le motif de sortie, les limites mémoire, les variables requises et les résultats des sondes. `/api/health` vérifie le processus. `/api/ready` vérifie le document des articles et l’existence du dossier des fichiers. Ni l’écriture sur le volume ni le SSO ne sont prouvés par ces deux sondes. Examiner les logs précédents uniquement dans un terminal privé si le motif est insuffisant.
- **Stockage.** `WaitForFirstConsumer` permet un PVC temporairement en attente avant le premier pod. Après montage, exiger `Bound`. Avec autorisation d’exécution dans le pod, vérifier sans lister les fichiers via `kcap -n "$ns" exec deploy/backend -- sh -c 'test -r "$DATA_DIR/uploads" && df -h "$DATA_DIR"'`. Contrôler le propriétaire, le groupe 10001 et, sur une cible inscriptible uniquement, les droits d’écriture. Un rejet 413 peut provenir de la limite Flask de 10 Mio par requête ou du plafond de 32 millions de pixels.
- **Nœud indisponible.** Isoler les écritures et confirmer l’arrêt de l’ancien écrivain. Vérifier l’affinité du PV et l’état du primaire CNPG. Le stockage de recette ne suit pas le pod sur un autre nœud. Ne pas forcer de détachement, supprimer le PVC ou réamorcer une base. Attendre le retour du nœud ou restaurer le couple base et fichiers sur une cible distincte, puis comparer avant de rétablir le service. Conserver le PV initial pour le retour arrière.

### DNS, TLS, routage ou erreur 500

```bash
dig +short "$host"
kcap -n traefik get gateway public
kcap -n "$ns" get httproute "$ns" \
  -o jsonpath='{range .status.parents[*].conditions[*]}{.type}{" "}{.status}{" "}{.reason}{"\n"}{end}'
kcap -n "$ns" get middleware.traefik.io,service,endpointslice
for path in / /api/health /api/ready /api/me /api/admin/users; do
  curl -sS --max-time 12 -o /dev/null -w "%{http_code} $path\n" "https://$host$path"
done
```

La résolution doit atteindre le proxy attendu et TLS doit réussir sans exception. Sur DEV, attendre 200 pour les trois premières URL, puis 401 sans session. Sur MAIN, attendre 401 partout sans accès de recette. Avec l’accès autorisé, refaire le contrôle dans un navigateur privé ou employer un fichier curl privé protégé avec `--netrc-file`. Vérifier ensuite les mêmes statuts que sur DEV.

Les conditions `Accepted` et `ResolvedRefs` doivent être vraies et les deux Services avoir des endpoints prêts. Le [journal](../migration/worklog.md) décrit le cas du 31 décembre où les routes acceptées renvoyaient encore 500. Vérifier les namespaces autorisés par le [fournisseur kubernetesCRD de Traefik](../../manifests/traefik/application.yaml) et les filtres `ExtensionRef`. Ne pas supprimer `proxy-only` ou `preview` pour faire passer un test. Toute modification d’un composant partagé nécessite une validation humaine et le contrôle des autres services avant et après. En cas de régression, annuler le changement ciblé par Git.

### Connexion OIDC et autorisations

```bash
issuer="https://auth.fede.fpms.ac.be/application/o/$ns/"
curl -fsS --max-time 12 "${issuer}.well-known/openid-configuration" |
  jq -e --arg issuer "$issuer" '.issuer == $issuer and (.jwks_uri | startswith("https://"))'
kcap -n authentik get sealedsecret commission-preview-oidc
kcap -n "$ns" get networkpolicy backend-oidc
```

La comparaison doit rendre `true`. Depuis le navigateur autorisé, vérifier que `/api/auth/oidc/login` redirige vers le bon client avec PKCE S256. Conclure la connexion avec un compte approuvé, vérifier `/api/me`, le refus des fonctions administratives à un membre, la déconnexion puis le retour à 401. Une redirection seule ne valide pas cette séquence.

- **`unavailable` ou `invalid`.** Vérifier la résolution et la sortie HTTPS depuis le backend, l’horloge, l’issuer avec slash final, le secret du client, le callback exact, le cookie et le délai de retour de dix minutes. Reprendre le flux depuis la page de connexion. Ne jamais copier le code OIDC dans une commande.
- **Refus Authentik.** Faire contrôler le client et les liaisons des groupes de recette par un administrateur autorisé. Un refus métier après connexion se traite dans CAP. Vérifier les statuts `pending`, `inactive` et `unlinked`, puis l’association validée. Un 403 lors d’une écriture peut aussi venir de l’Origin ou du gel. Ne jamais élargir les droits globaux pour débloquer un essai.
- **Erreur après changement.** Revenir à la paire client et configuration précédemment vérifiée, sauf si elle est compromise. Faire réexaminer individuellement toute association erronée. Ne pas restaurer l’ensemble d’Authentik.

### Rotation d’un secret

Préparer les nouvelles valeurs hors Git et coordonner les deux extrémités concernées avec les administrateurs. Utiliser le [guide de scellement](../secrets.md) en mode strict avec le nom et le namespace exacts. Pour un manifeste scellé déjà préparé, définir `SEALED` et vérifier son déchiffrement sans afficher son contenu.

```bash
kubeseal --kubeconfig "$KUBECONFIG" --context "$ctx" \
  --controller-namespace sealed-secrets --validate < "$SEALED"
kcap -n "$ns" get sealedsecret backend-credentials
```

Pour PostgreSQL, coordonner le Secret du rôle et `DATABASE_URL`. Pour OIDC, coordonner `commission-preview-oidc` et `OIDC_CLIENT_SECRET` en préservant les autres clients. La rotation de `SECRET_KEY` invalide les sessions et peut invalider les QR déjà distribués. Préparer leur renouvellement avant de l’approuver. Un Secret injecté par environnement impose un **remplacement du pod avec interruption possible**. Déclencher ce remplacement via une révision du modèle de pod dans le chart, puis contrôler les sondes, les droits et le SSO. Si une valeur a fuité, émettre une autre valeur neuve en cas d’échec.

## Catalogue public DEV

Le [script de reprise](../../scripts/review/catalogue.py) est limité à `~/.kube/config.old`, contexte `comweb-k8s-dev`, namespace `site-cap-dev` et base de validation `site_cap_dev` avec son rôle propre. Depuis le poste opérateur, il lit exclusivement `/api/pins/`, `/api/categories/` et les images locales référencées par les articles de `https://cap.fede.fpms.ac.be`. Les redirections sont refusées. Les images JPEG et PNG sont décodées puis réencodées en PNG à partir des pixels orientés. Aucune métadonnée ou ancien nom de fichier n’est repris. Les autres champs des articles sont conservés à l’identique.

**Résultat du 31 décembre 2026 à 21 h 48 UTC.** Le backend `b4a070c` était stable, l’application Argo CD synchronisée et saine. Le contrôle initial a retrouvé les cinq documents de démonstration, aucun membre, aucune identité, demande ou commande. Les libellés, descriptions et six planches de visuels ont été examinés avant diffusion. Parmi les 203 sources, 83 contenaient des informations annexes, pas nécessairement des données personnelles. Le lot final compte 203 articles, 14 catégories et 203 PNG sans métadonnées, soit 27 449 728 octets. L’empreinte SHA-256 de l’index contrôlé est `368b09b98f58dfd148057b60ce3aaab4f55ec7d2c06ac038fafbfebc33b33534`.

La première exécution a changé deux documents, `pins` et `categories`, dans une même transaction. Une seconde exécution a vérifié les 203 fichiers avec zéro mise à jour. La relecture anonyme en HTTPS sur DEV a confirmé les deux documents et les 203 empreintes, octet par octet. La source contient un prix vide pour « Coq Carolo ». Cette valeur reste vide. Vérifier l’affichage « Prix à confirmer » et le refus de mise au panier avant tout essai de réservation.

### Reproduire le contrôle

Utiliser Python 3.11 ou plus récent avec la version de Pillow du backend et un répertoire privé hors Git. Attendre la fin de tout déploiement. La première commande prépare les images et les planches de contrôle sur le poste, puis interroge DEV en lecture seule. Le dossier contient les seuls fichiers publics normalisés, `index.json` et les planches numérotées.

```bash
umask 077
REVIEW=$(mktemp -d)
python3 -B scripts/review/catalogue.py --directory "$REVIEW"
```

Examiner toutes les entrées de l’index et les planches. Vérifier qu’aucun texte ou visuel ne contient de personne, de contact ou de document privé. Un contrôle automatique des formats ne suffit pas. Si la source, le nombre d’articles ou une empreinte diffère, reprendre le contrôle depuis un dossier neuf. Un lot différent du catalogue déjà publié est refusé.

**Écriture DEV uniquement.** Après examen et autorisation, renseigner `APPROVED` avec l’empreinte de l’index examiné. Pour une simple vérification d’un lot déjà importé, utiliser uniquement la seconde commande.

```bash
python3 -B scripts/review/catalogue.py --directory "$REVIEW" --apply --approved-sha256 "$APPROVED"
python3 -B scripts/review/catalogue.py --directory "$REVIEW" --verify-public
```

Le script vérifie à nouveau le pod, l’environnement et le contenu initial. Il archive les deux documents de démonstration hors de la table dans `/data/catalogue-archive/demo.json` et conserve `/data/uploads/catalogue-test.png`. Les fichiers sont copiés sans écrasement et contrôlés avant publication. Le verrouillage des tables et le dernier contrôle précèdent le changement des références. Une interruption peut laisser des images non référencées sur le volume. Reprendre avec le même lot après un contrôle à blanc. Ne pas supprimer les fichiers. Si une demande ou une commande existe, interrompre la procédure. Pour un retour à la démonstration autorisé, suspendre les écritures, sauvegarder l’état courant et restaurer uniquement les deux documents archivés dans une transaction après avoir vérifié l’absence de données métier dépendantes.

## Sauvegarder, restaurer et vérifier les données

### Capture de la VM

Les [sauvegardes du 31 décembre](../backup-restore.md) et la [répétition de l’import CAP](../migration/rehearsal.md#site-cap) ont été réalisées alors que les VM acceptaient encore du trafic. Pour une bascule, demander une fenêtre de gel des écritures CAP et vérifier l’absence de tâches concurrentes. **Ce gel interrompt la prise des commandes.** Prévoir deux copies chiffrées, les clés conservées séparément et un second opérateur capable de restaurer.

Utiliser un dossier privé vide hors Git, les chemins `AGE_RECIPIENTS` et `AGE_IDENTITY` et un alias SSH `CAP_HOST` dont la clé a été vérifiée. Le [script de collecte commun](../../scripts/restore/collect.sh) couvre aussi Actif. Pour une collecte limitée à CAP, vérifier le nom du conteneur et les chemins de la VM, puis utiliser le même [connecteur](../../scripts/restore/vm-ssh.sh) et le même format de contrôle.

```bash
set -euo pipefail
umask 077
: "${BACKUP_DIR:?}" "${AGE_RECIPIENTS:?}" "${AGE_IDENTITY:?}"
runner=${VM_RUNNER:-scripts/restore/vm-ssh.sh}
stamp=$(date -u +%Y%m%dT%H%M%SZ)
SOURCES="$BACKUP_DIR/sources-$stamp"
mkdir -m 700 "$SOURCES"
"$runner" cap 'sudo -n docker exec site-cap-db-1 sh -c '\''pg_dump --lock-wait-timeout=5s -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"'\''' |
  age -R "$AGE_RECIPIENTS" > "$SOURCES/cap-pg-$stamp.age"
"$runner" cap 'cd site-cap && sudo -n tar -czf - backend/pins.json backend/categories.json backend/committee.json backend/penne_requests.json backend/pins_requests.json frontend/public/uploads' |
  age -R "$AGE_RECIPIENTS" > "$SOURCES/cap-files-$stamp.age"
for archive in "$SOURCES"/cap-*.age; do
  age -d -i "$AGE_IDENTITY" "$archive" | shasum -a 256 > "$archive.sha256"
done
```

Cette variante sauvegarde les données applicatives de la VM. Elle ne remplace ni l’archive des sources ni une sauvegarde après conversion. Une fois CAP sur Kubernetes, capturer ensemble PostgreSQL, y compris les deux nouvelles tables, et le répertoire des images de la même fenêtre. Un échec de pipeline invalide le lot entier. Recommencer dans un autre dossier en gardant le dernier lot valide.

### Restaurer sur une copie isolée

Choisir un lot complet et une empreinte backend vérifiée. Le [script de répétition](../../scripts/rehearsal/rehearse.py) crée puis **supprime un namespace de laboratoire**. Il restaure la base, contrôle les empreintes, sélectionne les fichiers nécessaires, teste l’import à blanc, l’applique sur la copie et contrôle l’idempotence. Vérifier la capacité et l’autorisation de créer ce laboratoire avant de lancer la commande.

```bash
: "${SOURCES:?}" "${AGE_IDENTITY:?}" "${BACKEND_DIGEST:?}"
kcap top nodes
python3 -B scripts/rehearsal/rehearse.py cap \
  --backend "$BACKEND_DIGEST" --identity "$AGE_IDENTITY" \
  --dump "$SOURCES"/cap-pg-*.age --files "$SOURCES"/cap-files-*.age
kcap get namespace -o name | grep 'rehearse-cap-' || true
```

Sur la copie de 21 h 09 UTC, la répétition avec `5e46e22` conserve 5 tables et 2 900 lignes, dont 272 profils, 421 commandes et 2 206 lignes de commande. Les 43 profils inactifs et les cinq administrateurs restent distincts. Aucun lien OIDC n’est créé. Les 203 articles, 14 catégories, 7 demandes de pin’s et 279 fichiers ont été contrôlés. Les 203 images publiques sont identiques et les 76 autres fichiers renvoient 404 en l’absence de session. Pour une capture plus récente, comparer aux empreintes et agrégats de sa propre fenêtre.

Pour la recette MAIN, le [script spécifique](../../scripts/review/cap.py) cible uniquement la base de revue et le sous-répertoire réservé. Sur une cible déjà chargée, utiliser `python3 -B scripts/review/cap.py --check` avec le kubeconfig dédié et l’autorisation d’accès aux pods. Vérifier que le rôle applicatif ne peut pas modifier les tables. Le réglage `CAP_REVIEW_DATABASE=site_cap_review_20261231` doit être associé à `DATA_DIR=/data/review-20261231` et à l’origine HTTPS de MAIN dans une version qui prend en charge la lecture seule. Contrôler le rejet des mutations métier et des demandes d’inscription, y compris au retour OIDC. Conserver la déconnexion.

Pour une restauration durable, préparer une base neuve inaccessible depuis les services publics et un répertoire neuf. Le [manifeste de la copie MAIN](../../manifests/projects/site-cap/archive-db.yaml) déclare `site_cap_review_20261231` avec propriétaire `site_cap_archive` sans connexion. Son existence ne prouve ni l’import ni le gel des écritures. Vérifier séparément les droits du compte de lecture, l’absence de droits de mutation et le chemin réellement monté. La procédure nécessite les droits d’import uniquement pendant le chargement.

1. Restaurer le dump avec un rôle d’import limité à la cible vide. Utiliser PostgreSQL 18 et rétablir les propriétaires et ACL selon les rôles déclarés. Vérifier l’encodage, les séquences, les index valides, les références aux membres et aux commandes.
2. Sur un volume isolé et privé, extraire uniquement les cinq documents sous `$DATA_DIR` et les fichiers sous `$DATA_DIR/uploads/`. Le [lecteur de l’archive](../../scripts/rehearsal/cap_files.py) vérifie les chemins, types de fichiers et octets. Ne jamais extraire une ancienne configuration ou exécuter le contenu de l’archive.
3. Dans un conteneur de migration utilisant le backend audité, vérifier que `DATABASE_URL` et `DATA_DIR` visent exclusivement la copie. Définir `CAP_VALIDATION=false` pour interdire l’amorçage fictif. Exécuter explicitement les commandes ci-dessous avant le démarrage du serveur.

```bash
python -m app.bootstrap --import-legacy --dry-run
# Écriture dans la copie isolée, après contrôle du rapport
python -m app.bootstrap --import-legacy
python -m app.bootstrap --import-legacy --dry-run
```

Attendre cinq documents identiques et aucune modification des anciennes tables. Le bootstrap refuse une cible divergente, une référence de profil absente ou une image locale manquante. Lors d’une reprise, refaire le contrôle à blanc et comparer les empreintes avant toute écriture. Si les données ont évolué depuis l’import, conserver les deux états. Ne jamais écraser une cible partiellement restaurée. Écarter la copie en échec et reprendre depuis un lot cohérent sur une autre cible.

### Rattachement des anciens comptes

Préparer un CSV privé avec l’en-tête `user_id,issuer,subject,reviewed,privileged_reviewed`. Un responsable vérifie chaque UUID historique et les preuves de propriété du couple émis par le fournisseur cible. Exiger `reviewed=yes` et, pour `admin` ou `verifier`, une seconde validation `privileged_reviewed=yes`. Ne pas recopier une association DEV vers MAIN. Préparer l’accès du premier administrateur par ce même mécanisme.

```bash
python -m app.identities < "$MAPPING"
```

Exiger `ok=true`, aucun conflit et aucune validation manquante. Comparer les liens proposés et les profils sans correspondance au rapport privé. **L’écriture d’identités exige un accord humain distinct.** Après cet accord uniquement, exécuter `python -m app.identities --apply < "$MAPPING"` dans la cible autorisée, puis répéter la simulation. Les associations déjà traitées doivent rester inchangées. En cas d’écart, suspendre les nouveaux rattachements et vérifier chaque cas depuis le journal privé.

## Préparer la production

Avant de demander le changement du domaine historique, valider les éléments suivants dans un environnement isolé.

1. **Build et routage.** Modifier le workflow, le Dockerfile frontend et la configuration Helm pour accepter explicitement la cible approuvée. Le Dockerfile de la première recette ne déclare que `PUBLIC_BASE_URL`. Ajouter la prise en charge de `CAP_VALIDATION=false` au build et au runtime. Adapter les URL canoniques, le sitemap et le `X-Robots-Tag` de Nginx selon la politique de publication. Le chart actuel refuse tout autre domaine que les deux hôtes de recette. Préparer séparément la HTTPRoute, le DNS, le certificat, les contrôles du proxy et la fin de la protection temporaire.
2. **Authentik.** Préparer le fournisseur de production, le callback exact, la politique d’accès approuvée et un jeu de secrets distinct. Vérifier les associations, les refus et les droits locaux avant activation. Contrôler le devenir des anciens QR signés. Interdire la journalisation des paramètres de requête par les intermédiaires.
3. **Données.** Prévoir un stockage adapté à la perte d’un nœud, tester la restauration conjointe, le débit et les droits effectifs. Dimensionner le service et accepter ou résoudre l’interruption liée à `Recreate`. Préserver la VM. Refaire la dernière capture et la comparaison sous gel. Tester le catalogue, les commandes, les quantités, la confidentialité des fichiers et le SSO sur la cible autorisée.
4. **Décision humaine.** Faire approuver les identités, la fenêtre, le changement de routage et les critères de retour. N’activer qu’un seul écrivain. Relever les révisions, les agrégats avant ouverture et les contrôles après ouverture. Garder la VM et les sauvegardes disponibles pendant la période convenue.

## Revenir en arrière

### Livraison applicative

Suspendre les promotions concurrentes. Identifier dans Git un commit de la branche des images dont **les deux empreintes et le schéma** ont été vérifiés. Utiliser un clone de travail dédié et propre, car cette procédure détache HEAD. Définir `GOOD_IMAGES` à partir du journal de la branche, distinct du SHA de code. Le bloc suivant prépare un commit local.

```bash
git -C "$APP" fetch origin
git -C "$APP" log -5 --oneline "origin/images-$branch" -- image.yaml
git -C "$APP" merge-base --is-ancestor "$GOOD_IMAGES" "origin/images-$branch"
test -z "$(git -C "$APP" status --porcelain)"
git -C "$APP" switch --detach "origin/images-$branch"
git -C "$APP" restore --source="$GOOD_IMAGES" -- image.yaml
git -C "$APP" diff -- image.yaml
helm template "$ns" "$CHART" --namespace "$ns" --values "$APP/image.yaml" \
  --set-string hostname="$host" | kcap -n "$ns" apply --dry-run=server -f - -o name
git -C "$APP" add image.yaml
git -C "$APP" commit -m "Restore verified CAP images for $stage"
```

Après validation du diff, `git -C "$APP" push origin "HEAD:images-$branch"` **relance la livraison et peut interrompre le service**. En cas de refus, inspecter les changements concurrents. Ne jamais forcer le push. Si le défaut vient du chart, annuler le changement ciblé dans sa branche et vérifier la compatibilité des deux sources. Refaire les contrôles Argo, images, sondes, HTTPS et accès. Une promotion ultérieure remplacera ce fichier. Corriger la cause avant de reprendre les livraisons.

### Retour à la VM après une ouverture aux écritures

Geler le nouvel écrivain avec accord explicite. Archiver la base et les fichiers depuis le dernier point commun. Rapprocher hors ligne les utilisateurs, adhésions, commandes, lignes, demandes, pièces jointes et mouvements de stock. Convertir les cinq documents vers le format attendu par l’ancienne version sur une copie. Conserver les liens OIDC dans le journal privé et faire traiter les changements d’identité individuellement. Tester les anciens moyens de connexion et la reprise des écritures sur cette copie. En cas de divergence, maintenir le gel et faire trancher le responsable métier. Après validation, rétablir le routage historique et l’unique écrivain, vérifier les montants, droits et fichiers. Ne pas supprimer l’environnement de repli.

## Tests locaux du lot interface

Les tests ont porté sur l’export filtré utilisé pour préparer la révision `b4a070c`, avec des données synthétiques. Les deux builds Astro de validation et de publication, lancés directement via npm, ont produit 25 pages chacun et aucun diagnostic. Les 12 tests Flask ont réussi sur SQLite, puis sur PostgreSQL 17 isolé. Le workflow utilise PostgreSQL 18.

Chromium a vérifié 21 pages aux largeurs de 320, 390, 780 et 1 440 pixels. Le contrôle a révélé un débordement de l’ancien éditeur sur mobile, corrigé avant livraison. Les parcours simulés à 320 et 1 440 pixels couvrent menu au clavier, recherche, panier, changement de prix, réponse 409, demandes et administration. Une seconde passe à 375 pixels, reliée au client de test Flask sur SQLite, a traité 58 requêtes dont neuf écritures, avec ajout d’une image, relecture des demandes, changement de stock et de prix, correction de quantité, expédition et approbation manuelle. Le fournisseur OIDC était simulé. Ces essais ne concluent ni la recette HTTPS avec Authentik réel, ni la migration de production.
