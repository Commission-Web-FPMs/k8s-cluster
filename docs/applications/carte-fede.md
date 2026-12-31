# Carte Fédé

## État constaté le 31 décembre 2026 à 21 h UTC

Les deux environnements sont en service. Les routes ont les conditions
`Accepted=True` et `ResolvedRefs=True`. Les contrôles HTTPS avec vérification
du certificat renvoient 200 sur la page d'accueil et 401 sans connexion sur
`/api/me`, `/api/admin/users` et `/api/memberships`. Les applications Argo CD
sont synchronisées et saines, avec un frontend et un backend prêts chacune.
Ces contrôles ne constituent pas une recette authentifiée.

| | MAIN | DEV |
|---|---|---|
| Accès | [carte.fede.fpms.ac.be](https://carte.fede.fpms.ac.be) | [carte-dev.fede.fpms.ac.be](https://carte-dev.fede.fpms.ac.be) |
| Code et images | [main, 585a287e](https://github.com/Commission-Web-FPMs/carte-fede/commit/585a287eaa0f56b6001d879bc31a2a517cf9f944) | [develop, b1ecff56](https://github.com/Commission-Web-FPMs/carte-fede/commit/b1ecff561fc48a60884aefe34786bf970d4b8813) |
| Chart | [main, 16f5ca85](https://github.com/Commission-Web-FPMs/carte-fede-deployment/commit/16f5ca85d093510016147dc4f07eb4e4fc0bcfd2) | [develop, 00fcae45](https://github.com/Commission-Web-FPMs/carte-fede-deployment/commit/00fcae45595557795a555aca90a7e05b5ddeaf0b) |
| CI réussie | [38057484919](https://github.com/Commission-Web-FPMs/carte-fede/actions/runs/38057484919) | [38419247578](https://github.com/Commission-Web-FPMs/carte-fede/actions/runs/38419247578) |
| Namespace et application Argo | `carte-fede-main` | `carte-fede-dev` |
| Base et rôle CNPG | `carte_fede_main` | `carte_fede_dev` |
| Connexion | Flask-Login locale | Authentik OIDC |
| Utilisateurs / cartes | 292 / 376 | 296 / 371 |
| Demandes d'inscription / de carte | 4 / 0 | 5 / 4 |

### Architecture et exploitation

L'application gère les inscriptions, les cartes annuelles, les paiements,
la validation de QR, les demandes, les salles et les votes. Astro/Nginx sert
le frontend sur le Service HTTP 80, Flask/Gunicorn expose l'API sur 8000.
Le proxy existant termine TLS devant Traefik. Les
[politiques MAIN](../../manifests/projects/carte-fede/access.networkpolicy.yaml)
et [DEV](../../manifests/projects/carte-fede/dev/networkpolicy.yaml) encadrent les flux.
La base PostgreSQL 18.6 sur trois instances est le stockage métier.
Les deux bases sont en UTF-8 et ICU en-US. Aucun PVC applicatif n'est monté
sur les déploiements. Les sessions DEV en cache local peuvent être perdues lors
d'un remplacement du backend. Le rôle de chaque base a zéro droit de lecture,
d'insertion, de modification et de suppression sur les tables publiques des deux
autres bases parmi MAIN, DEV et Authentik. Un droit de connexion PostgreSQL
peut subsister indépendamment de ces permissions.

Le workflow `.github/workflows/build.yml` publie sur GHCR une paire d'images
par commit sous `commission-web-fpms`. MAIN utilise `carte-fede` et
`carte-fede-frontend`. DEV utilise `carte-fede-dev` et `carte-fede-dev-frontend`.
La GitHub App actualise les tags dans `values.yaml` sur la branche correspondante.
Vérifier le rendu Helm, les deux images et la santé Argo après publication.
En DEV, respecter le garde-fou contre la réinitialisation de la copie réelle.
N'utiliser que des comptes de recette explicitement autorisés.

Les Secrets MAIN sont `postgresql-credentials`, `carte-fede-backend-credentials`
et `authentik-credentials`, avec la ConfigMap `authentik-config`. DEV utilise
`carte-fede-dev-credentials` et `carte-fede-dev-identity-api`. Les règles
de [scellement](../secrets.md) s'appliquent séparément par namespace.
Voir les [manifests MAIN](../../manifests/projects/carte-fede/application.yaml),
[DEV](../../manifests/projects/carte-fede/dev/application.yaml) et le
[rapport de recette antérieur](../../manifests/projects/carte-fede/dev/ACCEPTANCE.md).

### Ancienne VM et autorité des données

La VM historique utilise le dépôt `theau-pauwels/carte-fede-v2` au commit
`175327d5` sur main, dans le projet Compose `carte-fede-test`. Le backend
est arrêté depuis le 10 octobre, Nginx redémarre en boucle sur une erreur
d'upstream. Aucun port HTTP n'écoute sur l'hôte. Aucun accès HTTP observé
dans les sept derniers jours de logs Nginx disponibles. PostgreSQL 15.15
reste actif avec son volume `carte-fede-test_db_data`, sans port publié.
Le bind mount du backend vise le dossier du code. Préserver la VM et son
volume. Les unités SQLite de supervision ne sont pas des données Carte Fédé.

Les neuf tables de cette VM correspondent ligne pour ligne, par empreintes
agrégées des lignes JSONB, aux deux bases de répétition de migration d'octobre
dans CNPG. Ces copies ont 288 utilisateurs et 367 cartes. La base MAIN
répondant au domaine historique a continué d'évoluer. Entre la copie VM
et MAIN, sept comptes sont nouveaux, trois anciens UUID ne se retrouvent
plus parmi les utilisateurs de MAIN, 45 comptes sont passés d'ATTENTE à
MEMBER. Les quatre demandes d'inscription n'ont plus les mêmes identifiants.
Les nombres seuls masquent les changements. **La base active MAIN fait
autorité pour les opérations courantes.** Ne pas restaurer par-dessus elle.

### Identités et décision de bascule

Les 292 comptes MAIN utilisent des vérificateurs scrypt. Les rôles métier
restent en base (276 MEMBER, 7 ADMIN et 9 VERIFIER). Les cartes et demandes
n'ont aucun propriétaire manquant. Les 286 UUID actifs et les quatre UUID
en attente de l'import Authentik d'octobre se retrouvent dans la copie
historique. Sur MAIN, 285 UUID actifs correspondent encore, dont les 16
privilégiés. Il manque le rattachement de sept utilisateurs actuels et des
quatre demandes actuelles. Une identité active historique et quatre
identités historiques inactives sont sans référence actuelle. Conserver
ces comptes, examiner le journal de propriété hors Git et faire approuver
chaque cas avant d'agir. L'attribut métier seul ne justifie aucune fusion.

Le provider DEV utilise `user_uuid`. Le provider MAIN a `hashed_user_id`
et sa redirection attend encore le domaine temporaire. Ne pas recopier le
subject DEV vers MAIN. L'application DEV vérifie son issuer spécifique,
la base, le rôle et l'origine. Une simple promotion de develop en production
est inadaptée. Il faut un client MAIN, des associations approuvées par
issuer et subject réels, la réconciliation des nouveaux comptes et des
mots de passe depuis le snapshot, la vérification des rôles et une recette
de capacité avant la bascule. [Détails Authentik](../authentik/carte-fede.md).

### Diagnostic et retour arrière

Avec le kubeconfig dédié, exécuter `bash scripts/carte-fede/audit.sh`.
Un code 2 signale un écart d'identité à traiter. Les requêtes utilisent des
sessions distinctes en lecture seule. Répéter pendant le gel final des écritures.
Comparer les révisions Argo, les routes et les tags des deux déploiements.
En cas de 401 sur une session attendue, contrôler l'issuer et l'association
locale sans journaliser de token. En cas de redémarrage, vérifier les événements,
les limites de mémoire, les sondes et la connexion CNPG.

Suivre la [procédure de restauration](../backup-restore.md). En cas d'échec
d'une version, suspendre les écritures avec validation, conserver le delta de
MAIN et vérifier la compatibilité du schéma avec l'ancienne image. Revenir
par commit au dernier couple frontend/backend validé. Traiter séparément
les changements d'identité à partir du journal de propriété. Avant réouverture,
contrôler les utilisateurs, cartes, paiements et demandes postérieurs au
snapshot, tester les rôles et s'assurer d'un seul écrivain. Maintenir
l'ancienne VM isolée. Aucun retour de trafic ni changement d'identité sans accord.
