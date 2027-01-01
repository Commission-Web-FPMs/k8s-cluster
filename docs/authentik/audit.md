# Vérifier Authentik et les délégations Carte Fédé

## Ce que Git peut reconstruire

Le 31 décembre 2026, la version du chart et celle des images contrôlées
étaient 2026.8.2. L’[Application](../../manifests/authentik/application.yaml)
fixe le chart, l’image et les volumes. Le
[blueprint de base](../../manifests/authentik/blueprints/fede.yaml),
[Carte Fédé DEV](../../manifests/projects/carte-fede/dev/kustomization.yaml)
et [les clients CAP et Actif](../../manifests/projects/validation/oidc/job.yaml)
sont provisionnés par des Jobs Argo CD. Les deux environnements de chaque
site ont des clients distincts. Pour les quatre clients de recette, vérifier
le mode confidentiel, le certificat de signature, le mode d’émetteur par
client, le callback strict et les groupes autorisés.

La reconstruction des personnes, des appartenances et des moyens de
connexion repose sur PostgreSQL. Un changement dans l’interface peut
aussi toucher un objet absent des blueprints ou une propriété que Git
ne gère pas. Comparer les résultats au dernier état autorisé, même
lorsqu’Argo CD indique `Synced`. Le portail, les flux livrés par défaut,
les politiques de récupération et les droits effectifs nécessitent un
contrôle indépendant. La [restauration](../backup-restore.md) et la
[revue des identités](../identity-migration.md) sont complémentaires.

## Contrôle reproductible sans mutation

Relire un export PostgreSQL connu. Ne pas l’exécuter contre une base.
Le script extrait des colonnes ciblées des blocs COPY, produit des agrégats
et s’arrête si les tables attendues manquent. Utiliser un terminal privé,
sans trace des commandes ni journal de CI. L’audit détaillé du 31 décembre
est chiffré dans le dossier opérateur Carte et Authentik, sous le préfixe
`audit-authentik-`. Conserver hors Git les résultats détaillés, les noms
et les écarts de droits. Refaire la comparaison sur un nouvel export
avant toute décision.

```bash
set -euo pipefail
test -r "${AUTHENTIK_DUMP:?archive chiffrée requise}"
test -r "${AGE_IDENTITY:?identité de lecture requise}"
age -d -i "$AGE_IDENTITY" "$AUTHENTIK_DUMP" |
  pg_restore --no-owner --no-acl --data-only -f - |
  python3 -B scripts/identity-review/authentik.py
python3 -B -m unittest discover -s scripts/identity-review
```

1. Lire les accès d’administration directs et hérités, les appartenances
   imbriquées, les groupes de recette et les événements de modification.
   Vérifier chaque différence avec le responsable et le journal privé.
   Les comptages d’adhésions directes ne suffisent pas à déterminer tous
   les droits effectifs ou l’auteur d’une opération.
2. Examiner les rôles globaux et les droits par objet, les comptes de
   service, les dates de validité et les consommateurs des jetons. Le
   script donne les types de permission. L’interface d’administration
   permet de contrôler les objets associés et la portée finale.
3. Vérifier les méthodes réellement utilisables sur le parcours par défaut,
   les conditions de passage du second facteur, les comptes de secours,
   les parcours d’inscription et de récupération, le TLS et les expirations.
   Un champ de configuration renseigné ne prouve pas une connexion réussie.
4. Comparer les claims et les refus sur des comptes synthétiques autorisés.
   Exiger un refus sur un mauvais émetteur, une mauvaise audience, un état
   ou un nonce incorrect, un compte suspendu ou sans rattachement. Vérifier
   les cookies sécurisés et la déconnexion locale. Le SSO peut rester actif.

## Administrer les utilisateurs depuis Carte Fédé

Authentik garde l’identité et les moyens de connexion. Carte Fédé garde
les cartes, les décisions métier et les autorisations propres au site.
Le périmètre DEV actuel peut être voulu. Le contrôler sur les comptes
autorisés avant de proposer un changement. Les droits de MAIN méritent
une revue indépendante des usages de DEV.

| Action demandée | Où l’exécuter | Contrôle |
| --- | --- | --- |
| Modifier son mot de passe ou sa clé d’accès | Portail Authentik | Session de l’utilisateur et vérification fournie par le flux |
| Valider une cotisation ou une fonction locale | Serveur Carte Fédé | Rôle local relu pour la requête et journal métier |
| Corriger un attribut d’un membre déjà rattaché | Serveur Carte Fédé, identité technique dédiée à l’environnement | Droit sur cet objet, attributs autorisés, protection des comptes hors périmètre |
| Créer une identité ou modifier une fonction globale | Parcours d’inscription ou administration Authentik | Décision distincte, identité de l’opérateur et validation des privilèges |

Le navigateur reçoit une session locale. Ne jamais lui remettre le jeton
de gestion. Un jeton OIDC destiné au client Carte Fédé sert dans le cadre
de ce client. Ne pas le transmettre tel quel à une API d’administration.
La délégation envisagée utilise une identité technique côté serveur.
Le backend vérifie d’abord l’acteur connecté, la cible immuable et l’action.
Limiter les propriétés modifiables, refuser les comptes techniques et les
comptes privilégiés. Enregistrer acteur, cible, action et issue dans un
journal privé. Écarter les jetons et les valeurs des attributs de ce journal.

Avant tout changement MAIN, inventorier les appels indispensables, tester
les [permissions par objet](https://docs.goauthentik.io/users-sources/access-control/permissions/)
dans une cible isolée, tester un refus hors périmètre et prévoir une rotation
avec une période de recouvrement contrôlée. Vérifier le nouveau secret
avant révocation. Faire approuver la réduction des droits et le retrait
d’un jeton séparément. Ne pas accorder une administration globale au site.

## Clés d’accès et secours

Préparer un pilote distinct pour les testeurs volontaires. Vérifier
l’enregistrement d’une clé WebAuthn sur le domaine du SSO, puis sa sélection
dans une [étape d’identification](https://docs.goauthentik.io/add-secure-apps/flows-stages/stages/identification/).
Conserver une solution de repli pendant les essais. Tester sur ordinateur
et téléphone la clé de plateforme, une clé externe et la perte d’un appareil.
Préparer un moyen de secours indépendant et le tester avant de rendre un
second facteur obligatoire. Vérifier le refus d’un accès administrateur
sans second facteur sur le pilote. Un retour arrière doit rétablir les
liaisons de flux antérieures en conservant les appareils enregistrés.

La modification des politiques globales, des moyens de récupération,
des droits de production ou des appartenances reste soumise à validation.
L’habillage du formulaire ne change pas ces décisions.
