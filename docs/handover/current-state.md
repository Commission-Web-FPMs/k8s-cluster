# État vérifié le 31 décembre 2026 à 21 h 59 UTC

Trois nœuds k0s v1.36.4+k0s et trois instances CNPG prêts. Argo CD 10.8.0,
Authentik 2026.8.2. Les huit applications étaient synchronisées et saines
à 21 h 59. L'application root réessayait une révision antérieure après un
délai TLS sur l'API interne. Contrôler sa révision réellement appliquée
avant d'annoncer le thème Authentik. [Accès et preuves](../environments.md).

| Application | Code actif | Chart actif | Situation |
|---|---|---|---|
| Carte Fédé MAIN | 585a287e | 16f5ca85 | Domaine historique sur Kubernetes, base active PostgreSQL 18 |
| Carte Fédé DEV | b1ecff56 | 00fcae45 | SSO de développement isolé |
| Site Fédé MAIN | 93d267d | d68e365 | 32 pages sur le domaine temporaire, Vercel conservé |
| Site Fédé DEV | 5302444 | b356853 | 32 pages vérifiées, 9 PDF, alias et responsive |
| CAP MAIN | f19c0ba | 8bbd200 | Copie PostgreSQL + volume, protégés en lecture seule |
| CAP DEV | f19c0ba | 385a281 | 203 articles et 14 catégories publics, SSO membre validé |
| Actif MAIN | 0e2d41b | 03a203e | Copie MySQL protégée, disponibilité des postes en direct |
| Actif DEV | 0e2d41b | 670ba45 | 9 postes sans noms, SSO membre validé |

CAP et Actif utilisent chacun deux clients OIDC, deux namespaces, des secrets
et des volumes distincts. Les quatre volumes sont sur un seul nœud. Les
versions sont épinglées par digest dans les branches images. Le [journal](../migration/worklog.md)
donne les tests de restauration et les déclenchements manuels des CI.
Aucun domaine n'a basculé, aucune identité réelle n'a été rapprochée.
Les VM CAP et Actif restent les seules sources pour les écritures.
Les copies du 31 décembre à 21 h 09 sont impropres à une reprise du trafic
sans synchronisation finale. Les sources et [archives](../backup-restore.md)
ont été conservées.

## Supervision à 21 h 48 UTC

Metrics Server est opérationnel sur les trois nœuds. Déploiement du
[socle de supervision](../monitoring.md) en cours. Les contrôles applicatifs
et les migrations sur le même dépôt continuent indépendamment.

## Supervision à 21 h 56 UTC

Socle 4a5a8a3 appliqué. Namespace actif, quota, deux politiques réseau et
classe de stockage présents. L’application dédiée et ses 21 tableaux ont
passé la validation locale et l’admission serveur simulée. Contrôler leur
[réconciliation et les sondes](../monitoring.md) après publication.

## Disponibilité à 22 h 15 UTC

Après un rétablissement des trois nœuds et des trois instances CNPG, le
nœud du primaire a de nouveau perdu le statut Ready. Les sondes publiques
de CAP DEV, Actif DEV, Site Fédé MAIN et Authentik renvoient 503. L’opération root
`90b9c07` réessaie son hook OIDC de recette, aucun pod de supervision
n’a démarré. Vérifier les services et les [contrôles](../monitoring.md)
après rétablissement. Les nouvelles préférences de placement concernent
uniquement Grafana, son provisionnement et Prometheus.
