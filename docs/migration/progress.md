# Suivi de migration

Chaque statut qualifie le travail de la ligne. Le détail des domaines et des
versions est dans [l'état vérifié](../handover/current-state.md).

| Application | Code / chart sous Commission-Web-FPMs | DEV | MAIN | Identité et données | Validation restante |
|---|---|---|---|---|---|
| Carte Fédé | carte-fede / carte-fede-deployment | DEPLOYED | DEPLOYED | OIDC DEV, données MAIN en place | Rapprochement, restauration, autorisation MAIN |
| Site Fédé | site-fede / site-fede-deployment | DEPLOYED | DEPLOYED | Vitrine statique | [Réconcilier le contenu Vercel](../applications/site-fede.md) |
| Site CAP | site-cap / site-cap-deployment | IN_PROGRESS | TODO | VM conservée | Intégration, restauration, tests de réservation |
| Site Actif | site-actif / site-actif-deployment | IN_PROGRESS | TODO | VM conservée | Intégration, restauration, tests métier |

[Sources assainies et images publiées](../repositories.md). Les VM historiques restent en service.
