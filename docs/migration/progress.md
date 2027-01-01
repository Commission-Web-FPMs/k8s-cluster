# Avancement au 1er janvier 2027 à 00 h 58 UTC

Chaque statut qualifie le travail de la colonne. Un MAIN déployé peut
rester différent de la production. [URL et vérifications](../environments.md).

La présentation d’origine est rétablie dans les deux environnements de Site
Fédé, CAP et Actif. Les parcours mobiles et les contrôles d’accès sont conservés.
Les huit environnements ont repris après [l’incident des nœuds](../incidents/INCIDENT-0011-noeuds.md).
Voir [l’état vérifié](../handover/current-state.md) pour les révisions en service.
La [supervision](../monitoring.md) est en ligne. Les 21 tableaux Grafana
couvrent les applications, les environnements et les services du cluster.
Une connexion OIDC aboutie a été observée après le correctif `641a4a0`.

| Application | DEV | MAIN | Données et authentification | Prochaine décision |
| --- | --- | --- | --- | --- |
| [Carte Fédé](../applications/carte-fede.md) | DEPLOYED | DEPLOYED | OIDC en DEV, base active MAIN conservée et restauration VALIDATED | Identités et configuration SSO de production BLOCKED |
| [Site Fédé](../applications/site-fede.md) | DEPLOYED | DEPLOYED | 32 pages par hôte, 9 PDF, pas de comptes | Éléments exclus sur décision humaine, Vercel et bascule BLOCKED |
| [CAP](../applications/site-cap.md) | DEPLOYED | DEPLOYED | Catalogue public DEV, copie de 272 profils MAIN, SSO DEV VALIDATED | Prix d’un article, raccordements et reprise des commandes BLOCKED |
| [Actif](../applications/site-actif.md) | DEPLOYED | DEPLOYED | 9 postes en direct, copie de 21 comptes MAIN, SSO DEV VALIDATED | Raccordements, collecte et reprise des écritures BLOCKED |

Les [historiques privés](../repositories.md), les [restaurations](../backup-restore.md)
et les [imports](rehearsal.md) ont été contrôlés. Les domaines historiques
restent en service. Les builds principaux de CAP et Actif ont nécessité
workflow_dispatch. Les empreintes sont ensuite promues par CI et Argo CD.
La publication sur push est VALIDATED sur les quatre branches de livraison
CAP et Actif. Voir les [preuves de livraison](../repositories.md#publications-automatiques).
Le [thème FPMs](../authentik/theme.md) est DEPLOYED et vérifié sur le SSO partagé.
Voir le [journal](worklog.md), les [incidents](../incidents/README.md)
et les [prochaines actions](../handover/next-actions.md).
