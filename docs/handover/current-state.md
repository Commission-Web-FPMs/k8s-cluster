# État vérifié le 31 décembre 2026 à 22 h 54 UTC

Cluster k0s v1.36.4+k0s de trois nœuds, trois instances CNPG, Argo CD 10.8.0,
Authentik 2026.8.2. Les huit applications étaient synchronisées et saines
à 21 h 59. Depuis, l’incident de disponibilité est en cours. Les révisions
ci-dessous sont celles observées dans les pods. Vérifier les EndpointSlices,
les [accès HTTPS](../environments.md) et les dépendances avant toute recette.

| Application | Code actif | Chart actif | Situation |
|---|---|---|---|
| Carte Fédé MAIN | 585a287e | 16f5ca85 | Domaine historique sur Kubernetes, base active PostgreSQL 18 |
| Carte Fédé DEV | b1ecff56 | 00fcae45 | SSO de développement isolé |
| Site Fédé MAIN | 92a6670 | e452a64 | Présentation d’origine, deux réplicas demandés, Vercel conservé |
| Site Fédé DEV | 1947af0 | c82a55c | 32 pages vérifiées, 9 PDF, alias et responsive |
| CAP MAIN | 9ba8ab0 | 8bbd200 | Présentation d’origine, copie protégée en lecture seule |
| CAP DEV | 9ba8ab0 | 385a281 | 25 pages contrôlées, dépendance à CNPG |
| Actif MAIN | 536785f4 | def0eff | Cinq pages protégées, reprise MySQL à vérifier |
| Actif DEV | 536785f4 | 6cd8d41 | Présentation d’origine, reprise MySQL en cours |

CAP et Actif utilisent chacun deux clients OIDC, deux namespaces, des secrets
et des volumes distincts. Les quatre volumes initiaux sont sur un seul nœud.
Un second volume a été réservé sur un autre nœud pour Actif DEV. Les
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

## Reprise à 23 h 06 UTC

Sur `37156f2`, Argo CD a créé les deux Applications de supervision. Les
deux SealedSecrets sont synchronisés et les 21 définitions de tableau
en place correspondent à Git. Les deux MySQL répondent sur des nœuds
distincts. Les deux API DEV et le SSO ont répondu 200. Les opérations
PostSync de la racine restent à surveiller. Le déploiement du client
Grafana, puis celui de la collecte et de la route, restent à confirmer.

## Supervision à 23 h 23 UTC

Client Grafana créé et contrôlé dans Authentik. L’application
`monitoring-identity` est saine. Les trois agents de nœud répondent.
Les sondes et kube-state-metrics sont affectés au nœud de l’ancien primaire
et n’ont pas encore démarré. Le point d’écriture PostgreSQL est passé sur
un autre nœud à 23 h 19. Contrôler à nouveau les trois instances et le SSO.
Vérifier le placement des deux collecteurs avant la suite du déploiement.
