# Répétition de l'import métier CAP et Actif

Le 31 décembre 2026 à 21 h 31 et 21 h 32 UTC, les deux images backend DEV
ont exécuté les conversions sur des **copies jetables** des archives de
21 h 09 UTC. Les VM sont restées actives. Aucun lien OIDC n'a été appliqué.
La répétition Actif a aussi été rejouée à 21 h 34 UTC avec le nouveau build
DEV. Le changement de ce dernier portait sur le frontend.

| Application | Commit | Backend GHCR |
| --- | --- | --- |
| CAP | [5e46e220](https://github.com/Commission-Web-FPMs/site-cap/commit/5e46e2204355ff30c1d6f6d8fdb5dd0e61c69768) | `ghcr.io/commission-web-fpms/site-cap@sha256:3176f9cb10082affe2900c3281847ed9a9a4c224fff13a5b58d2e8b33e15a1cb` |
| Actif | [b057949d](https://github.com/Commission-Web-FPMs/site-actif/commit/b057949db977c4d3d76cc55eda4662ecdaa07aa9) | `ghcr.io/commission-web-fpms/site-actif@sha256:a5855f3266b3e81223857b10b64c779c074de75d333aaeee325be0fd2ffd4ae7` |
| Actif DEV actualisé | [e036c78d](https://github.com/Commission-Web-FPMs/site-actif/commit/e036c78d2bd75546ac5a715a8afb14631ccc608a) | `ghcr.io/commission-web-fpms/site-actif@sha256:e3aaa285351e7b8b937146ec6a7afdfeeffa40bbad5df32ace4af848519aaa49` |

## Site CAP

- Restauration de PostgreSQL 15 dans PG 18.6 avec ICU en-US. Les 5 tables
  d'origine et 2 900 lignes ont été conservées. Les relations ont été vérifiées
  avant et après conversion. Les 272 profils sont restés sans lien OIDC.
- Extraction contrôlée de `backend/{pins,categories,committee,penne_requests,pins_requests}.json`
  et `frontend/public/uploads/` vers un répertoire temporaire, sans charger
  les anciennes configurations, le code embarqué ou le répertoire Git.
- `python -m app.bootstrap --import-legacy --dry-run` a validé le schéma,
  les références et les pièces jointes sans changement d'inventaire.
  L'exécution du même module avec `--import-legacy` a créé `cap_document`
  et `cap_identity`. La seconde exécution était idempotente. Les cinq
  documents relus dans PostgreSQL correspondent au contenu JSON original.
- 203 articles, 14 catégories, 2 entrées de comité, 2 aides, 7 demandes
  de pins et aucune demande de penne. Aucun doublon d'identifiant contrôlé,
  aucune demande sans utilisateur, aucune image manquante ou externe. Les
  279 fichiers ont été conservés à l'identique, dont 210 référencés.
- Le client de test Flask a obtenu 200 sur `/api/ready`, 401 sur
  `/api/admin/users` et le catalogue attendu sur `/api/pins/`. Les 203
  fichiers publics ont été lus et comparés octet par octet. Les 76 fichiers
  privés ou sans référence ont répondu 404 en l'absence de session.
- La commande `python -m app.identities` recevant le seul en-tête CSV a
  compté 272 utilisateurs, zéro lien existant et zéro création.

## Site Actif

- Restauration MySQL 8.0.44 avec le même moteur que la VM. Les six tables
  historiques conservent leurs 8 934 lignes et leurs empreintes agrégées
  après chaque exécution de `python -m identities --prepare-schema`.
- Création puis nouvelle vérification de `oidc_identities`. La clé étrangère
  vers `users`, l'unicité de l'utilisateur et celle du couple issuer/subject
  sont présentes. La commande de simulation `python -m identities` avec
  un tableau vide a reconnu les 21 utilisateurs, sans créer de lien.
- Le client Flask a vérifié la disponibilité de `/api/ready`, l'interdiction
  de `/api/admin/pcs/stats` sans session et le masquage des utilisateurs des
  neuf postes sur `/api/pcs`. Aucun heartbeat, envoi d'email ou accès
  Firebase n'a été déclenché. Les écritures postérieures à l'archive
  demeurent à synchroniser.

## Reproduire sur des copies

Utiliser des archives de confiance du même lot et leurs fichiers
`.age.sha256`. Voir les [prérequis et résultats des restaurations](../backup-restore.md).
Contrôler le contexte `comweb-k8s-dev`, les capacités et les images
officielles avant le test. La clé privée age reste sur le poste opérateur.
`SOURCES` cible le dossier d'une seule campagne. Les exemples ci-dessous
rejouent les builds audités. Pour un autre build, remplacer explicitement
les digests par ceux vérifiés dans le dépôt de déploiement.

```bash
set -euo pipefail
kubectl --context comweb-k8s-dev top nodes
python3 -B scripts/rehearsal/rehearse.py cap \
  --backend sha256:3176f9cb10082affe2900c3281847ed9a9a4c224fff13a5b58d2e8b33e15a1cb \
  --identity "$AGE_IDENTITY" --dump "$SOURCES"/cap-pg-*.age \
  --files "$SOURCES"/cap-files-*.age
python3 -B scripts/rehearsal/rehearse.py actif \
  --backend sha256:e3aaa285351e7b8b937146ec6a7afdfeeffa40bbad5df32ace4af848519aaa49 \
  --identity "$AGE_IDENTITY" --dump "$SOURCES"/actif-mysql-*.age
```

[Le script](../../scripts/rehearsal/rehearse.py) ne prend aucune adresse
de base ni référence de Secret en entrée. Chaque essai crée son propre
namespace `rehearse-<application>-*`, une politique interdisant le réseau
puis un seul pod à deux conteneurs. Le backend et le moteur se parlent par
socket Unix. Le backend ne monte pas les fichiers internes de la base.
Ni exposition HTTP, ni token Kubernetes, ni stockage persistant. Les
identifiants de test sont générés en mémoire et l'issuer pointe vers
un domaine invalide. Les modules sont exécutés avec un rôle de laboratoire.
Les contrôles HTTP passent par Flask dans le processus. Un échec arrête
l'essai et le script demande le retrait du namespace temporaire.
Contrôler sa disparition, notamment après une interruption du client.

Lors de la mise au point, le rendu local kubectl choisissait implicitement
le namespace `default`. Kubernetes a refusé la création du pod avant
chargement des données. Le script fixe désormais explicitement le namespace
aléatoire avant création.

## Avant tout basculement

Les versions de démonstration peuvent conserver leurs données synthétiques.
Ne pas lancer une initialisation de démonstration sur une copie de production.
Pour CAP, exécuter l'import explicite dans une base restaurée et préparer
le volume des images. Pour Actif, préparer le schéma sans `init_validation`
et sans `ACTIF_VALIDATION=true`, qui suppose une base synthétique.
Maintenir la collecte, les suppressions automatiques et le courrier désactivés
pendant la répétition. Tester les droits effectifs sur les volumes, la perte
d'un pod, les parcours authentifiés et les permissions du compte de service
cible. Comparer les sources sous gel final puis demander les accords pour
les identités et le routage. Cet essai ne valide ni une connexion SSO réelle,
ni la synchronisation finale des écritures des VM.
