# État vérifié le 31 décembre 2026 à 21 h 10 UTC

Trois nœuds k0s v1.36.4+k0s prêts. Trois instances PostgreSQL CNPG prêtes.
Argo CD 10.8.0, application root synchronisée sur 6ee602e avant ce lot.
Authentik 2026.8.2 synchronisé. Les révisions ci-dessous sont celles observées
pendant l'inventaire. Contrôler à nouveau avant toute intervention.

| Application | Chart ou source | Image ou base | État observé |
|---|---|---|---|
| Carte Fédé MAIN | 16f5ca85 | 585a287e | HTTPS 200 sur carte.fede.fpms.ac.be, PostgreSQL 18 |
| Carte Fédé DEV | 00fcae45 | b1ecff56 | HTTPS 200 sur carte-dev.fede.fpms.ac.be |
| Site Fédé MAIN | b56f2729 | cb909848 | HTTPS 200 sur fede-main.web.magellan.fpms.ac.be |
| Site Fédé DEV | c7c75c3 | voir journal | Première recette HTTPS sur fede-develop.web.magellan.fpms.ac.be |
| Site CAP | f5b8fec + écarts locaux | PostgreSQL 15, JSON et fichiers | Compose sur VM |
| Site Actif | 7d4888f + écarts locaux | MySQL 8 | Compose sur VM |

Les identités de production restent en place. Aucun rapprochement appliqué.
Archives CAP et Actif chiffrées hors Git, leur restauration reste à prouver.
