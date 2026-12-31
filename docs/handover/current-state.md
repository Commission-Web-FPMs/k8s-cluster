# État vérifié le 31 décembre 2026 à 21 h 25 UTC

Trois nœuds k0s v1.36.4+k0s prêts. Trois instances PostgreSQL CNPG prêtes.
Argo CD 10.8.0, application root synchronisée sur c38748a.
Authentik 2026.8.2 synchronisé. Les révisions ci-dessous sont celles observées
pendant l'inventaire. Contrôler à nouveau avant toute intervention.

| Application | Chart ou source | Image ou base | État observé |
|---|---|---|---|
| Carte Fédé MAIN | 16f5ca85 | 585a287e | HTTPS 200 sur carte.fede.fpms.ac.be, PostgreSQL 18 |
| Carte Fédé DEV | 00fcae45 | b1ecff56 | HTTPS 200 sur carte-dev.fede.fpms.ac.be |
| Site Fédé MAIN | b56f2729 | cb909848 | HTTPS 200 sur fede-main.web.magellan.fpms.ac.be |
| Site Fédé DEV | d4b7508 | 312d44e | 47 URL vérifiées en HTTPS sur fede-develop.web.magellan.fpms.ac.be |
| Site CAP | f5b8fec + écarts locaux | PostgreSQL 15, JSON et fichiers | Compose sur VM |
| Site Actif | 7d4888f + écarts locaux | MySQL 8 | Compose sur VM |

Les identités de production restent en place. Aucun rapprochement appliqué.
Les bases historiques des quatre services avec état (Carte Fédé, CAP,
Actif et Authentik) ont été restaurées dans des laboratoires éphémères.
Les contenus CAP et Actif ont aussi été comparés sur fichiers. Les données
Actif évoluent sur la VM, prévoir une nouvelle capture pour la bascule.
Les quatre builds des nouveaux sites sont réussis. [Versions et dépôts](../repositories.md).
La présence d'une image ne démontre pas son déploiement.

## Préparation CAP et Actif à 21 h 30 UTC

Les namespaces site-cap-dev, site-cap-main, site-actif-dev et site-actif-main
ont chacun un stockage lié, des limites, une isolation réseau et un client
confidentiel distinct. Les quatre clients ont une découverte OIDC HTTPS
vérifiée. Les installations temporaires n'utilisent aucune base des VM.
L'état de leurs services publics doit être contrôlé après synchronisation
de l'ApplicationSet commission-validation.

## Supervision à 21 h 48 UTC

Metrics Server est opérationnel sur les trois nœuds. Déploiement du
[socle de supervision](../monitoring.md) en cours. Les contrôles applicatifs
et les migrations sur le même dépôt continuent indépendamment.

## Supervision à 21 h 56 UTC

Socle 4a5a8a3 appliqué. Namespace actif, quota, deux politiques réseau et
classe de stockage présents. L’application dédiée et ses 21 tableaux ont
passé la validation locale et l’admission serveur simulée. Contrôler leur
[réconciliation et les sondes](../monitoring.md) après publication.
