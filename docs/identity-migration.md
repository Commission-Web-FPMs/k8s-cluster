# Revue des identités avant migration

**Aucun compte modifié, créé, fusionné ou réactivé par cette revue.**
Les instantanés du 31 décembre 2026 à 21 h 09 et 21 h 11 UTC donnent
585 comptes applicatifs et quatre demandes Carte Fédé à examiner. La revue
locale a produit un lot chiffré hors Git. Sa relecture vérifie 589 dossiers
en attente. Les chiffres portent sur des comptes, sans présumer du nombre
de personnes distinctes.

## Ce que les preuves permettent de conclure

| Source | Population | Contrôle et limites |
| --- | ---: | --- |
| Authentik | 311 | 307 comptes internes, quatre techniques. Dix désactivés au total. Un compte signalé superutilisateur par son groupe. Conserver tous les statuts et séparer les accès techniques. |
| Carte Fédé MAIN | 292 | 276 `MEMBER`, neuf `VERIFIER` et sept `ADMIN`. 285 UUID métier concordent à la fois avec un attribut historique Authentik et un lien DEV approuvé de même rôle. Les sept autres sont membres. |
| Carte Fédé, demandes | 4 | Demandes actuelles en attente. Ne pas les confondre avec les quatre demandes historiques désactivées. |
| CAP | 272 | 224 membres actifs, 43 membres inactifs et cinq administrateurs actifs. Aucun matricule renseigné dans la base métier contrôlée. |
| Actif | 21 | 17 utilisateurs et quatre administrateurs confirmés. Les 94 noms observés sur les postes ne sont pas des comptes. |
| Site Fédé | 0 | Vitrine statique sans population d’authentification identifiée. |
| Carte Fédé DEV | 304 dossiers, hors total | 296 couples issuer/subject approuvés et actifs, quatre références historiques, une demande et trois refus. Onze approbations DEV sans UUID commun avec MAIN, dont deux rôles privilégiés. |

Sur les 1 204 entrées du [rapport de comparaison](backup-restore.md),
**296 correspondances OIDC sont certaines uniquement dans DEV**. Zéro
association OIDC de production est prouvée par ce rapport. Aucun conflit de
rôle ou de référence sur les 285 rapprochements Carte communs. Les 285
incluent les 16 privilégiés de Carte et une adresse partagée avec CAP.
Le contrôle du [dossier Carte Fédé](applications/carte-fede.md) relève aussi
cinq anciennes références sans ligne actuelle, une active et quatre inactives.
Leur détail exige le journal privé d’octobre. Le rapport actuel part des
lignes présentes et ne peut pas reconstruire ces références disparues.

Les 300 autres comptes applicatifs sont les sept Carte, les 272 CAP et les
21 Actif. Parmi eux, 43 sont inactifs. L’absence de lien documenté ne prouve
pas l’absence d’identité. **Nombre d’imports autorisés par cette revue,
zéro. Le besoin réel de création reste à déterminer.** Aucune décision ne
peut reposer sur le nom, l’adresse seule ou l’absence de correspondance.

### Adresses et doublons potentiels

La comparaison d’origine a normalisé les adresses par suppression des espaces
périphériques et passage en minuscules. Aucun doublon non vide dans une même
population. Sur Carte MAIN, 282 comptes sur 292 n’ont pas d’adresse renseignée.
Le rapport conserve seulement les références des comptes qui coïncident.

- Neuf groupes réunissent uniquement un compte Carte et un compte Authentik
  déjà rapprochés par l’historique.
- Un groupe réunit Carte, Authentik et CAP. Il compte une seule fois.
- Sept groupes réunissent CAP et Actif. Trois impliquent au moins un
  administrateur et quatre comptes privilégiés au total.

Cela donne 17 groupes d’adresses communes, dont **huit groupes entre
applications métier**, soit 16 comptes applicatifs. Quatre apparaissent
dans la file privilégiée et les douze autres dans la file ambiguë. Une
confirmation locale Actif ou une simple égalité ne vérifie pas l’adresse.

### Ordre de revue et décisions à obtenir

Chaque dossier figure dans une seule colonne. Les alertes additionnelles
sont conservées dans `flags`. Une contradiction d’identité, de statut ou
de rôle bloque tout rattachement. Aucune contradiction de ce type n’a été
détectée sur les références comparables du lot.

| Source | Historique à contrôler | Propriété à établir | Privilégiés | Inactifs | Demandes | Autres ambiguïtés | Total |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Carte Fédé | 268 | 7 | 16 | 0 | 4 | 1 | 296 |
| CAP | 0 | 217 | 5 | 43 | 0 | 7 | 272 |
| Actif | 0 | 13 | 4 | 0 | 0 | 4 | 21 |
| **Total** | **268** | **237** | **25** | **43** | **4** | **12** | **589** |

1. Pour les 268 historiques, vérifier la propriété dans le journal privé
   et les changements depuis l’export. Récupérer une preuve OIDC du client
   cible lors d’une connexion contrôlée. Ne jamais recopier le subject DEV.
2. Pour les 237 dossiers sans preuve et les huit groupes entre applications,
   rechercher d’abord une identité Authentik existante. Faire contrôler
   une preuve indépendante, par exemple un matricule attesté ou une adresse
   vérifiée et non partagée. En cas d’incertitude, maintenir les profils
   séparés. Une création exige une recherche négative étayée et un accord.
3. Pour les 25 dossiers privilégiés, exiger un contrôle individuel de
   propriété et une validation distincte du responsable de l’application.
   Ne déduire aucun rôle des autres applications. Aucun droit global requis.
4. Conserver les 43 inactifs et les quatre demandes sans ouvrir d’accès.
   Vérifier les cinq anciennes références sans ligne courante séparément.
   Archiver la décision d’un responsable pour tout changement de statut.

## Reproduire et annoter la revue hors ligne

Le [script local](../scripts/identity-review/review.py) prend le rapport JSONL
chiffré issu de [la comparaison](../scripts/restore/identities.sql). Il ne
sollicite ni les VM, ni Kubernetes, ni les API. Il ne traite aucun mot de
passe. Python 3.11 ou supérieur et age suffisent. Utiliser un poste privé,
un dossier hors Git en mode 0700, des fichiers chiffrés en 0600 et les clés
stockées séparément. Les variables de l’exemple désignent des chemins.
`REPORT` est le rapport original, `REVIEW` le lot de revue et `AGE_RECIPIENTS`
la liste de destinataires approuvés comprenant l’opérateur de contrôle.

```bash
set -euo pipefail
umask 077
python3 -B -m unittest discover -s scripts/identity-review
review=(python3 -B scripts/identity-review/review.py --report "$REPORT" --identity "$AGE_IDENTITY")
"${review[@]}"
"${review[@]}" --check "$REVIEW"
```

S’il manque le lot, exécuter la commande suivante avant `--check`. La
création refuse toute destination existante. Les données restent en mémoire
jusqu’au chiffrement age. La relecture vérifie le flux puis le fichier écrit.

```bash
"${review[@]}" --recipients "$AGE_RECIPIENTS" --create "$REVIEW"
```

Le contrôle vérifie les populations attendues, la structure JSON, les clés
historiques par source, la réciprocité des rapprochements d’adresses et
l’unicité des liens DEV. Les dossiers ont un numéro stable pour ce lot,
leur rôle et statut d’origine, les références historiques et, si disponibles,
une piste d’identité et une référence au dossier DEV. Le couple de production
reste vide. L’inventaire Authentik et les preuves DEV sont séparés du tableau
`cases`. Le contrôle compare l’empreinte du rapport déchiffré et reconstruit
toutes les données immuables. Conserver une copie originale de confiance au
coffre. Ces contrôles ne prouvent pas qui a pris une décision.

Pour annoter une **nouvelle copie**, consulter le lot uniquement dans un espace
privé habilité. Préparer en mémoire un tableau JSON d’objets contenant
`case_number`, `outcome` et `ticket`. Le numéro identifie le dossier dans
ce lot. La référence `REV-` suivie d’un entier positif renvoie à la décision
dans le registre sécurisé de l’équipe, avec preuve, date et responsable.
Ne pas mettre de nom ni de texte libre dans l’annotation. `ANNOTATIONS`
désigne ici un fichier age déjà chiffré par le responsable et `NEXT_REVIEW`
un nouveau chemin privé.

```bash
age -d -i "$AGE_IDENTITY" "$ANNOTATIONS" |
  "${review[@]}" --annotate-from "$REVIEW" --create "$NEXT_REVIEW" --recipients "$AGE_RECIPIENTS"
"${review[@]}" --check "$NEXT_REVIEW"
```

`request_proof` demande des pièces, `keep_separate` maintient la séparation.
Seule la file `history_to_check` accepte `history_checked`. Cela atteste
la revue de l’historique uniquement. Les comptes privilégiés, les conflits,
les statuts suspendus et les ambiguïtés ne peuvent pas recevoir cette mention.
Toute annotation invalide bloque la production du nouveau fichier. Pour
annuler une annotation, conserver les versions et repartir de la version
précédente approuvée. Le script ne propose aucune option d’application.

**Double contrôle facultatif de l’historique.** Deux responsables distincts,
pour l’identité et le métier, relisent les dossiers `history_checked` et leurs
tickets dans le registre privé. Vérifier leurs habilitations et leurs clés
publiques Ed25519 par un canal indépendant. Chaque responsable signe les
mêmes octets du lot chiffré, avec `ROLE=identity` ou `ROLE=business`, dans
un shell avec `pipefail` et `umask 077`. Utiliser un chemin de preuve neuf
pour chacun et exécuter `ssh-keygen -Y sign -f "$KEY" -n "commission-web.history-review.v1.$ROLE" < "$REVIEW" | age -R "$AGE_RECIPIENTS" -o "$PROOF"`.
Le [contrôle hors ligne](../scripts/identity-review/decisions.py) s’exécute avec
`python3 -B scripts/identity-review/decisions.py --identity "$AGE_IDENTITY" --report "$REPORT" --review "$REVIEW" --identity-key "$ID_PUB" --business-key "$METIER_PUB" --identity-proof "$ID_PROOF" --business-proof "$METIER_PROOF"`.
Ajouter `--create "$RECEIPT" --recipients "$AGE_RECIPIENTS"` pour conserver
un reçu chiffré. Pour le revérifier après interruption, garder le rapport,
le lot et les clés publiques et remplacer les deux options de preuve par
`--check "$RECEIPT"`. Tout changement du lot exige deux nouvelles signatures.
Le reçu couvre uniquement les historiques admissibles avec un ticket unique.
Il ne valide ni une création de compte, ni une fusion, ni un droit d’accès.

## Identité, permissions et récupération

- **Authentik** gère inscription, vérification, authentification, récupération
  et sessions SSO. Rattacher un compte existant à son profil après preuve de
  propriété. Une nouvelle inscription métier ne doit pas obliger un membre
  historique à créer un second compte. La déconnexion locale peut laisser la
  session SSO ouverte. Vérifier les deux sessions lors d’une révocation.
- **[Carte Fédé](applications/carte-fede.md)** conserve ses UUID, cartes,
  rôles et demandes. Les [groupes Authentik](authentik/README.md) contrôlent
  l’accès au client. `default`, `membres`, `comite` et `admin` ne justifient
  aucune promotion métier ni administration générale. Le client DEV utilise
  `user_uuid`, MAIN a été audité en `hashed_user_id`. Relever le couple
  effectivement émis par le bon fournisseur.
- **[CAP](applications/site-cap.md)** garde l’UUID du profil, ses adhésions,
  commandes, lignes et pièces. Ses rôles `member`, `verifier` et `admin`
  restent locaux. **[Actif](applications/site-actif.md)** garde la clé entière
  du compte, ses alertes et les rôles `user` et `admin`. L’accès aux clients
  de recette ne valide aucune identité de production. Préparer le CSV CAP et
  le JSON Actif uniquement avec des couples attestés, puis utiliser en
  simulation les commandes applicatives documentées avant accord.
- **Limites des renseignements.** Ni noms, adresses et matricules en clair,
  ni appartenance exhaustive aux groupes et permissions individuelles ne
  figurent dans ce rapport. Les contrôler dans les sources habilitées et
  confronter chaque cas au journal de propriété. Les activations et les
  accès techniques exigent un contrôle distinct. Aucun changement de groupe,
  de rôle ou de permission n’est proposé par l’outil.

### Mots de passe et retour arrière

L’inventaire des 292 comptes Carte, 272 CAP et 21 Actif identifie des
vérificateurs scrypt. La [campagne Carte d’octobre](../manifests/authentik/scrypt/README.md)
documente 286 comptes actifs et quatre demandes désactivées. Le vérificateur
testé accepte le format Werkzeug scrypt avec N=32768, r=8, p=1 et 64 octets.
Les connexions réussies peuvent migrer vers Argon2. Le rapport ne contient
aucun vérificateur. Il ne permet pas de confirmer tous les paramètres CAP et
Actif ni les changements de mot de passe depuis octobre.

Avant un import, faire valider en laboratoire isolé la compatibilité des
paramètres, les statuts désactivés, les limites de mémoire et la capacité
de connexion. Conserver le secret Authentik existant si le compte existe.
Pour un format incompatible ou une modification concurrente, organiser
la récupération via Authentik sur l’identité déjà reliée, après contrôle
du détenteur et du canal de récupération. Ne demander ni traiter de mot
de passe en clair. Vérifier après connexion le profil, les droits et les
données historiques. Une récupération ne vaut pas réactivation d’un compte.

Avant une future opération autorisée, reprendre les exports sous gel,
revalider les décomptes de campagne dans le script et refaire les preuves
par fournisseur. Si un lien réel est erroné, suspendre uniquement l’accès
concerné, préserver le journal et les écritures postérieures, puis faire
valider sa correction individuelle. Ne pas écraser Authentik avec un ancien
instantané, rétrograder un mot de passe ou supprimer une identité partagée.
