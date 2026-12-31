# Sauvegardes et répétition de restauration

## Avant de publier

Ce dépôt contient les procédures et les scripts. Les deux fichiers SQL
sont du code. `inventory.sql` calcule les décomptes et les empreintes.
`identities.sql` lit les entrées privées dans des tables temporaires sur
la restauration isolée, puis annule la transaction. Garder hors du clone
les exports, les tableaux d'identités, les clés et les journaux de contrôle.
Les SealedSecrets du cluster servent au déploiement.

Après avoir ajouté les seuls chemins voulus à l'index, vérifier les objets
Git. Après le commit, vérifier aussi les versions intermédiaires depuis
la dernière tête distante connue. Exécuter depuis la racine du clone.

```bash
set -euo pipefail
git diff --cached --stat
python3 -B scripts/review/publication.py
git fetch origin main
python3 -B scripts/review/publication.py --since origin/main
```

Le [contrôle local](../scripts/review/publication.py) signale les chemins
à risque, les signatures d'archives, les exports SQL et les clés, y compris
certains fichiers renommés. Il ne consulte aucun fichier privé externe.
En cas d'alerte, interrompre le push et préserver les originaux hors Git.
Compléter par une revue des changements et une recherche de secrets et de
données nominatives. Les noms et formats seuls ne suffisent pas.

## Ce qui a été vérifié le 31 décembre 2026

Les exports ponctuels des VM CAP et Actif datent de 21 h 09 UTC. Ceux
de Carte Fédé et d'Authentik datent de 21 h 11 UTC. Chaque base a son
propre instantané. Le trafic est resté ouvert. Les archives sont chiffrées
avec age et conservées hors cluster dans le dossier privé des sauvegardes
Commission Web du poste opérateur (répertoires 0700, fichiers 0600).
Seuls les administrateurs autorisés doivent y accéder. La clé privée
n'est pas dans Git. Avant toute bascule, confier les archives et une
procédure d'accès à la clé au coffre de l'équipe, avec conservation
séparée de la clé et test par un second opérateur.

| Source | Relecture effective | Résultat dans le laboratoire |
| --- | --- | --- |
| Ancienne VM Carte Fédé, PG 15.15 | PG 18.6, ICU en-US | 9 tables, 661 lignes |
| Carte Fédé MAIN, PG 18.6 | PG 18.6, ICU en-US | 9 tables, 673 lignes |
| Carte Fédé DEV, PG 18.6 | PG 18.6, ICU en-US | 11 tables, 987 lignes |
| Authentik, PG 18.6 | PG 18.6, locale C | 230 tables, une vue matérialisée, 401 512 lignes |
| Site CAP, PG 15.14 | PG 18.6, ICU en-US | 5 tables, 2 900 lignes, identiques à la source contrôlée |
| Site Actif, MySQL 8.0.44 | MySQL 8.0.44 | 6 tables InnoDB, 8 934 lignes, contrôle des six tables réussi |
| Fichiers CAP | Extraction et SHA-256 | 1 269 fichiers, 113 382 357 octets, dont 279 téléversements |
| Fichiers Actif | Extraction et SHA-256 | 271 fichiers, 1 746 008 octets |

Les quatre inventaires Carte Fédé et Authentik correspondent aux données
restaurées. Le contrôle porte sur les lignes de chaque table publique et
vue matérialisée (empreinte SHA-256 de la liste triée des empreintes des
lignes JSONB), l'état des séquences et les nombres de contraintes et
d'index valides. Les séquences peuvent évoluer hors instantané pendant
les écritures. CAP a 272 utilisateurs, 421 commandes et 2 206 lignes de
commande. Aucun propriétaire de carte, de commande ou de ligne de commande
ne manque. Le test ne restaure ni propriétaires ni ACL de production.
Les bases de répétition sont créées sous un rôle sans connexion. Recréer
les propriétaires et droits dédiés depuis les manifests pour la mise en
service, puis tester les autorisations avec le compte réel de chaque application.

Sur Actif, les 21 utilisateurs, les quatre alertes et les 5 976 événements
jusqu'au dernier identifiant de l'archive correspondent à la source.
Les identifiants et attributs stables des 94 profils observés, 2 830 sessions
et neuf états de poste concordent. Un événement supplémentaire, une session
clôturée et l'actualisation des horodatages ont été observés après l'export.
Le contrôle strict signale cette divergence. Aucun compte d'authentification
ne doit être créé à partir de la table des personnes observées sur les postes.
Le script vérifie les relations des alertes aux comptes et celles des sessions
et événements aux postes. Refaire une synchronisation finale sous gel.

Les deux archives de fichiers contiennent l'historique Git et des configurations
sensibles. Aucun contenu n'a été exécuté. Les chemins et octets de chaque
fichier extrait concordent avec les archives. À 21 h 24 UTC les 422 fichiers
CAP et 87 fichiers Actif hors métadonnées Git et caches correspondaient aux VM,
y compris les fichiers JSON et les téléversements CAP. La première comparaison
incluait les caches Python et npm exclus de la sauvegarde. La seconde a utilisé
la même sélection. Les répertoires `node_modules`, `.npm`, `.cache` et
`__pycache__` sont reconstruisibles. Les empreintes des archives CAP et Actif
s'appliquent au flux déchiffré. Une comparaison initiale sur le flux chiffré
a été écartée. Le fichier `cap-source` séparé est un bundle Git, pas un tar.

Une archive annexe de l'ancienne VM Carte Fédé contient la configuration locale
et cinq anciens exports. Déchiffrement et lecture intégrale des six entrées
réussis. Seul l'export PostgreSQL frais a fait l'objet d'une restauration SQL.
Pour Site Fédé, voir le [contrôle des ressources statiques](applications/site-fede.md).

**Limites.** La répétition valide la restauration des données, pas le redémarrage
intégral des services, la capacité de restaurer les clés de scellement ou la
reprise d'un cluster perdu. Les sauvegardes sont ponctuelles, sans rotation,
rétention automatique, archivage WAL ni engagement de délai de reprise démontré.
Le dernier point récupérable vérifié est celui de chaque export ci-dessus.
Conserver les originaux, les journaux de propriété et les nouveaux exports.
La réplication CNPG seule ne protège pas contre la perte du site.

## Reproduire les exports

Prérequis sur le poste d'administration autorisé : Python 3.11 ou supérieur,
Bash, kubectl, age, OpenSSH et shasum. Créer un dossier privé vide hors du
dépôt. Définir les variables ci-dessous sans écrire de secret dans l'historique.

- `KUBECONFIG` désigne le fichier dédié contenant le contexte `comweb-k8s-dev`.
- `BACKUP_DIR` désigne le dossier privé. `AGE_RECIPIENTS` et `AGE_IDENTITY`
  sont des chemins respectivement vers les destinataires publics et l'identité
  de déchiffrement.
- `CARTE_JUMP` et `CARTE_VM` désignent le bastion et l'ancienne VM Carte Fédé.
  `CAP_HOST` et `ACTIF_HOST` sont des alias SSH avec le saut approprié.
  Vérifier les clés d'hôte et les droits Docker au préalable.
- Pour un autre mécanisme de connexion, `VM_RUNNER` peut pointer vers une
  commande privée de confiance respectant [ce contrat](../scripts/restore/vm-ssh.sh).
  Elle reçoit `cap` ou `actif` puis la commande distante et relaie stdin, stdout
  et le code retour. Définir `CAP_GIT_DIR` seulement pour inclure un bundle
  de toutes les références d'un clone CAP préalablement vérifié.

Depuis la racine du dépôt, contrôler le contexte et la capacité, puis exporter
sur le poste privé. Les étapes requièrent un accès explicite aux seules cibles
concernées. Les requêtes d'audit ne modifient aucune identité.

```bash
set -euo pipefail
umask 077
kubectl --context comweb-k8s-dev get nodes
kubectl --context comweb-k8s-dev top nodes
kubectl --context comweb-k8s-dev -n comweb-db get clusters.postgresql.cnpg.io
for name in vm main dev authentik; do
  python3 -B scripts/restore/archives.py backup "$name" "$BACKUP_DIR" --recipients "$AGE_RECIPIENTS"
done
bash scripts/restore/collect.sh
```

[archives.py](../scripts/restore/archives.py) exporte un instantané
`REPEATABLE READ READ ONLY` utilisé par pg_dump et l'inventaire. Il crée
`database.dump.age` puis `manifest.json.age`. Le manifeste contient l'empreinte
du fichier chiffré et les mesures de l'export. Au changement de primaire,
abandonner l'export partiel et recommencer. [collect.sh](../scripts/restore/collect.sh)
emploie pg_dump, mysqldump transactionnel et tar. Il crée un sous-dossier
`sources-<horodatage>` avec les archives et leurs fichiers `.age.sha256`.
Ces opérations ne créent pas un instantané commun entre bases et fichiers.

## Répéter sans joindre les services publics

Ces commandes créent un namespace temporaire `carte-restore-*` dans le cluster
autorisé, une politique interdisant entrées et sorties puis un Pod sans token
d'API. Il n'y a ni Service, ni PVC, ni écoute TCP des bases. Les images sont
épinglées par digest. La variante à deux moteurs demande 288 Mi de mémoire
et plafonne à 640 Mi. Attendre la fin de chaque test et vérifier la suppression
du namespace. En cas d'interruption, vérifier son propriétaire et son contenu
avant de retirer uniquement le laboratoire créé. Ne jamais utiliser un
namespace applicatif pour une répétition.

Définir `CARTE_VM_DUMP`, `CARTE_MAIN_DUMP`, `CARTE_DEV_DUMP` et `AUTH_DUMP`
avec les répertoires d'une même campagne, et `SOURCES` avec le répertoire
des quatre exports CAP et Actif. Sélectionner une seule archive par motif.
Le mode de comparaison effectue exclusivement une simulation des identités.

```bash
python3 -B scripts/restore/archives.py restore "$CARTE_VM_DUMP" --identity "$AGE_IDENTITY"
python3 -B scripts/restore/compare.py \
  --identity "$AGE_IDENTITY" --recipients "$AGE_RECIPIENTS" \
  --report "$BACKUP_DIR/identities-$(date -u +%Y%m%dT%H%M%SZ).jsonl.age" \
  --main "$CARTE_MAIN_DUMP" --dev "$CARTE_DEV_DUMP" --authentik "$AUTH_DUMP" \
  --cap-pg "$SOURCES"/cap-pg-*.age --actif-mysql "$SOURCES"/actif-mysql-*.age \
  --cap-files "$SOURCES"/cap-files-*.age --actif-files "$SOURCES"/actif-files-*.age
```

Pour un connecteur privé, ajouter `--vm-runner "$VM_RUNNER"` à la commande
de comparaison. Omettre `--report` pour n'obtenir que les agrégats. Aucune
écriture en base de production, aucun changement de droits, aucun appel
externe d'inscription. Les fichiers d'échange d'identité restent en mémoire
dans le Pod. Le rapport détaillé chiffré contient des identifiants personnels
et doit rester dans le stockage privé. Aucun rapprochement automatique.

Un code de sortie 3 indique que les restaurations ont abouti mais que la
comparaison aux sources vivantes détecte des écarts. Un autre code non nul
signale un contrôle incomplet ou une erreur. Ne jamais autoriser une bascule
sur un contrôle en erreur. Ne pas traiter une archive partielle comme validée.

## Rapport de rapprochement à blanc

Le rapport privé de 21 h 21 UTC contient 1 204 entrées JSONL chiffrées.
Le déchiffrement complet, le schéma et les décomptes ont été contrôlés.
Le même calcul a été répété à 21 h 26 UTC avec les mêmes agrégats. Les
comptages ci-dessous décrivent des comptes et références, pas des personnes
distinctes. Aucune fusion ni modification de rôle n'a été appliquée.

| Source | Population contrôlée | Résultat et action |
| --- | --- | --- |
| Authentik | 307 comptes internes, 4 techniques | 10 désactivés au total. Conserver les statuts, y compris les quatre demandes historiques inactives. |
| Carte Fédé MAIN | 292 utilisateurs, 4 demandes | 285 UUID métier concordent avec les attributs historiques, dont les 16 privilégiés à confirmer. Sept utilisateurs et les quatre demandes actuelles sont sans correspondance historique. Revoir aussi les cinq références historiques sans ligne actuelle. |
| Carte Fédé DEV | 304 associations | 296 associations approuvées correspondent au couple issuer/subject effectif et à une identité active. Quatre références historiques, une demande en attente et trois refus restent distincts. |
| CAP | 272 utilisateurs | 43 inactifs et cinq administrateurs. Aucun matricule renseigné dans la base métier. Aucun lien OIDC préexistant établi. |
| Actif | 21 utilisateurs | 21 confirmés dont quatre administrateurs. Aucun lien OIDC préexistant établi. Ne pas importer les 94 personnes observées comme des comptes. |

Les 296 associations validées sur DEV ont chacune un subject distinct. Parmi
elles, 285 retrouvent le même UUID métier sur MAIN. Seul DEV est lié par le
couple OIDC vérifié. Le rapport n'invente pas de subject sur MAIN, CAP ou
Actif. Ce résultat ne vaut pas autorisation de réutiliser un subject DEV.

Après suppression des espaces périphériques et passage en minuscules,
aucun doublon d'adresse non vide dans chaque population. Sept adresses
sont communes à CAP et Actif, dont trois impliquant au moins un compte
privilégié. Une adresse CAP apparaît dans Carte Fédé et une dans Authentik.
Les dix adresses non vides de Carte MAIN apparaissent dans Authentik.
Aucune adresse d'Actif ne correspond à Carte MAIN ni à Authentik. Ne pas
additionner les recoupements par paires. Parmi les 292 comptes MAIN,
282 n'ont aucune adresse. L'absence de correspondance ne justifie donc pas
de créer un compte. Les nombres exacts d'imports et de fusions restent
indéterminés avant contrôle des preuves de propriété.

Les vérificateurs de mot de passe observés pour les 292 comptes Carte,
272 comptes CAP et 21 comptes Actif sont au format scrypt. Vérifier les
paramètres et la compatibilité dans un laboratoire avant tout import.
Conserver les UUID historiques et les rôles au niveau de chaque application.
Demander une preuve indépendante et une décision humaine pour tout
rapprochement ambigu, compte privilégié ou changement d'identité de
production. Si une réinitialisation est requise, rattacher la demande au
compte existant. Ne pas déduire une identité d'un nom, d'une adresse
non vérifiée ou d'une simple appartenance à un groupe.

## Décisions avant bascule et retour arrière

1. Vérifier la disponibilité d'une deuxième copie chiffrée hors site et les
   clés de restauration de [Sealed Secrets](secrets.md). Définir avec l'équipe
   la rétention, les objectifs de reprise et la procédure de récupération
   séparée des clés. Tester les rôles, la configuration, les fichiers et les
   applications dans des environnements isolés.
2. Obtenir l'accord pour la bascule et le rapprochement des identités. Geler
   les écritures et les tâches externes de l'application concernée, puis
   refaire les exports finaux, les comparaisons et la recette. Vérifier
   notamment les séquences, la collation, les permissions et le propriétaire
   des fichiers restaurés. Ne réinjecter ni les anciens secrets ni le dossier
   Git dans les pods applicatifs.
3. En cas d'échec, isoler le nouvel écrivain, sauvegarder son delta et le
   réconcilier hors ligne avec la dernière base cohérente. Rejouer les
   événements et commandes métier acceptés depuis la bascule sous contrôle
   des clés uniques et comparer les rôles, quantités, montants et pièces
   jointes. Rétablir l'ancien routage après accord et une fois l'unicité de
   l'écrivain vérifiée. Aucune restauration globale d'Authentik pour corriger
   une application. Les changements d'identité se traitent individuellement
   avec le journal privé et l'autorisation de l'administrateur.
