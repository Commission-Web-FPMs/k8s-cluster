# Rapport de migration du 1er janvier 2027

À 01 h 25 UTC, **les huit environnements sont en ligne**. Carte Fédé est
le seul site qui dessert déjà son domaine historique depuis Kubernetes.
Site Fédé reste sur Vercel. Les VM CAP et Actif continuent à recevoir
les écritures. Les liens MAIN de ces deux sites ouvrent des copies
protégées en lecture seule. [URL et contrôles](../environments.md).

| Site | DEV | MAIN | Résultat vérifié | Avant la bascule |
|---|---|---|---|---|
| [Carte Fédé](../applications/carte-fede.md) | [Ouvrir](https://carte-dev.fede.fpms.ac.be/) | [En service](https://carte.fede.fpms.ac.be/) | SSO en DEV, base de production conservée et restauration vérifiée | Valider le titulaire et les rôles avant le passage au SSO de MAIN |
| [Site Fédé](../applications/site-fede.md) | [Ouvrir](https://fede-develop.web.magellan.fpms.ac.be/) | [Recette](https://fede-main.web.magellan.fpms.ac.be/) | 32 pages par hôte, 9 PDF, exclusions respectées | Valider la vitrine et autoriser la redirection du domaine |
| [CAP](../applications/site-cap.md) | [Catalogue](https://cap-dev.web.magellan.fpms.ac.be/pins/) | [Recette](https://cap-main.web.magellan.fpms.ac.be/pins/) | 203 articles, 272 profils et 421 commandes conservés, SSO en DEV | Confirmer un prix, vérifier les comptes et reprendre les dernières commandes |
| [Actif](../applications/site-actif.md) | [Disponibilités](https://actif-dev.web.magellan.fpms.ac.be/) | [Recette](https://actif-main.web.magellan.fpms.ac.be/) | 9 postes en direct, 21 comptes dans la copie, SSO en DEV | Vérifier les profils, transférer la collecte et les alertes une seule fois |

## Connexion et données

Le [thème FPMs](../authentik/theme.md), le titre français, l’aide commune,
les [clés d’accès facultatives et la double authentification des administrateurs](../authentik/connexion.md)
sont déployés sur Authentik. Un membre de test a ouvert CAP puis Actif
en DEV avec une seule connexion. Les deux sites ont refusé les fonctions
administratives et fermé la session locale à la déconnexion.
Le [contrôle en laboratoire](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53068579301)
couvre les deux parcours par clé et la récupération sur compte fictif.

La [revue initiale](../identity-migration.md) porte sur 585 profils et
4 demandes. Aucun rapprochement de compte réel n’a été appliqué.
Les [sauvegardes](../backup-restore.md) sont chiffrées hors Git.
Les [deux captures](rehearsal.md#écarts-entre-deux-captures) ont confirmé
de nouvelles écritures sur Actif. Son tableau interroge l’ancienne API
en lecture seule. Les nouvelles écritures ne sont pas recopiées en continu.

Avant le changement de chaque domaine, faire approuver la fenêtre,
reprendre les derniers écarts sous gel et vérifier les relations métier.
Conserver les sources, les sauvegardes et la possibilité de
[retour arrière](rollback.md).

## Livraison et exploitation

La présentation d’origine est rétablie dans les deux environnements de Site
Fédé, CAP et Actif. Les parcours mobiles et les contrôles d’accès sont conservés.
Les huit environnements ont repris après [l’incident des nœuds](../incidents/INCIDENT-0011-noeuds.md).
Voir [l’état vérifié](../handover/current-state.md) pour les révisions en service.
La [supervision](../monitoring.md) est en ligne. Les 21 tableaux Grafana
couvrent les applications, les environnements et les services du cluster.
Une connexion OIDC aboutie a été observée après le correctif `641a4a0`.
Les [notifications](../monitoring.md#recevoir-les-alertes) utilisent ntfy et
la boîte technique de la Commission. Les déclenchements et les rétablissements
ont été vérifiés en production avec des signaux de test.

Les [quatre dernières publications](../repositories.md#publications-automatiques)
de CAP et Actif ont abouti automatiquement sur les branches main et develop.
Voir le [journal](worklog.md), les [incidents](../incidents/README.md)
et les [prochaines actions](../handover/next-actions.md).
