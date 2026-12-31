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

## Supervision et disponibilité à 22 h 27 UTC

Socle 4a5a8a3 appliqué. Après trois interruptions du nœud de stockage,
Metrics Server mesure les trois nœuds de nouveau prêts. Le primaire
PostgreSQL répond. CAP DEV et Site Fédé MAIN répondent 200, Actif DEV
et Authentik renvoient encore 503. Les deux nouveaux pods Site Fédé DEV
du chart `c82a55c` sont prêts sur deux nœuds distincts.

L’opération root `90b9c07` attend MySQL. La [supervision](../monitoring.md)
n’a pas démarré. Les projets séparés `monitoring-identity` et `monitoring`
ont passé la simulation côté serveur. Vérifier leur réconciliation, le
fournisseur OIDC et la collecte une fois les services stabilisés.

À 22 h 35 UTC, l’opération `90b9c07` a épuisé ses cinq réessais sur
`commission-preview-oidc`. Le serveur et le worker Authentik répondent de
nouveau. La version `dc4ffdb` de la supervision est publiée. Vérifier le
nouveau placement du Job de recette, ses résultats et l’opération suivante.

## Disponibilité à 22 h 53 UTC

L’[incident de disponibilité](../incidents/INCIDENT-0011-noeuds.md) continue.
Deux nœuds ont simultanément perdu leur condition Ready. Le premier
contrôleur ne répond plus dans le délai. La lecture sur le troisième
contrôleur, avec le même contexte et validation TLS, confirme que les deux
Applications de supervision n’ont pas encore été créées. L’amorçage GitOps
est limité aux configurations, aux tableaux et aux SealedSecrets pendant
la reprise. Vérifier les baux, les services, le SSO et le primaire avant
d’activer successivement le Job OIDC, les collecteurs et Grafana.
