# INCIDENT-0011 — Perte temporaire de nœuds pendant la synchronisation

## Contexte et impact

Le 31 décembre 2026 en UTC, le cluster k0s de trois VM de 4 Go héberge à
la fois les plans de contrôle et les applications. Le nœud portant les
quatre volumes locaux CAP et Actif porte aussi le primaire CNPG. Lors du
déploiement des fichiers de marque, le nouveau serveur Authentik, le worker
et un job OIDC y ont démarré concurremment. La marque en base était encore
celle d'origine.

| Heure de contrôle | Constat |
| --- | --- |
| 21 h 59 | Les huit applications sont saines. L'opération racine rencontre des délais TLS avec l'API interne. |
| 22 h 06 | Argo CD a atteint la révision `90b9c07`. Le serveur précédent est prêt pendant le démarrage de son remplaçant. |
| 22 h 08 | Un nœud passe en `NotReady`. Actif DEV répond 503 et Authentik dépasse le délai. |
| 22 h 09 | Deux nœuds sont indisponibles pour Kubernetes. Les trois VM restent accessibles en SSH. |
| 22 h 11 | Les trois baux reprennent. L'endpoint d'écriture est encore indisponible. Carte, Authentik, Actif DEV et les deux vitrines temporaires ont renvoyé 503. CAP, Actif et Site Fédé historiques répondent 200. |
| 22 h 12 | Les trois instances CNPG et l'endpoint sont de nouveau prêts. Les huit hôtes répondent 200 ou 401 selon leur protection. Authentik répond encore 503. |
| 22 h 13 | Contrôle SQL du même primaire démarré en novembre, deux réplicas en streaming. |
| 22 h 15 | Nouvelle expiration du bail du nœud des volumes pendant une relance du job OIDC. |
| 22 h 22 à 22 h 35 | Récidive. Arrêt temporaire de MySQL de recette DEV à 22 h 23 puis MAIN à 22 h 31 par réduction à zéro du nombre de réplicas. La synchronisation les ramène à un à 22 h 34 sur les mêmes PVC. L'ancienne interface de connexion répond brièvement. |
| 22 h 36 et 22 h 41 | Le nœud de stockage repasse indisponible. Le job OIDC lancé avant la nouvelle préférence de placement expire sur ce nœud. |
| 22 h 42 à 22 h 44 | Sauvegarde logique chiffrée des deux MySQL de recette et relecture hors cluster. Deuxième interruption temporaire de DEV à 22 h 42 min 59 et de MAIN à 22 h 43 min 46. Les pods se terminent sans retrait de PVC. |
| 22 h 45 | Trois nœuds prêts, trois instances CNPG prêtes, quatre vérifications de volume terminées. L'API du SSO renvoie encore 503. |

## Investigation et hypothèses

Les agents de connexion Kubernetes ont signalé `No agent available`.
Les relances automatiques ont aussi rencontré des délais de découverte
de l'API, d'accès au serveur de dépôts et une échéance de job dépassée.
La requête `/readyz` sur un autre serveur d'API est restée positive.
Le statut de synthèse CNPG affichait encore un cluster sain avec une
seule instance prête. Ces deux indicateurs ne suffisaient pas.

Les lectures SSH ont montré une attente d'E/S élevée sur les deux nœuds
touchés, de la mémoire paginée et des processus en attente du disque.
Sur le nœud de stockage la pression d'E/S sur dix secondes a dépassé 90 %.
Les systèmes de fichiers n'étaient pas pleins. Aucun arrêt par manque de
mémoire n'a été identifié dans les extraits contrôlés. L'emplacement des
charges et la concurrence des démarrages sont des facteurs plausibles.
La cause physique exacte exige des mesures de l'hyperviseur.

## Actions et vérification

Les relances automatiques seules n'ont pas évité la récidive. Aucun
redémarrage de VM, promotion forcée de réplica, retrait de finalizer ou
remplacement de volume. Le chart Actif DEV `6cd8d41` attribue une préférence
de placement à l'API sans volume, à distance de MySQL et de l'autre API.
La préférence laisse un repli si les autres nœuds sont indisponibles.
Le chart MAIN `def0eff` reprend ce placement. Le changement `81c603f`
éloigne le prochain job de recette des nœuds d'identité et du primaire.

Les arrêts temporaires ont utilisé `kubectl scale deployment/mysql` de
un à zéro, uniquement dans les deux namespaces Actif de recette. Les
deux réplicas doivent revenir à un par GitOps. Ne pas modifier les VM
sources. Les sauvegardes de la recette restent hors du dépôt.

Les quatre hooks de stockage recréaient quatre pods sur le même nœud à
chaque synchronisation de la racine. Un Job standard terminé par volume
assure le premier montage sans ces relances. Pour une nouvelle vérification,
inspecter le PVC, le pod consommateur et la lecture via l'application.
Réserver le changement de version du nom du Job à une vérification
explicite ou à un changement de volume.

Un second PVC retenu dans Actif DEV permet une restauration isolée sur
un autre nœud. Le quota local passe à deux PVC et 4 Gio, une vague avant
la demande de stockage. La simulation de cette demande avant modification
effective du quota est refusée par le serveur. Conserver le premier PVC
et son contenu, vérifier la restauration et les accès avant de pointer
le déploiement vers le nouveau volume.

Avec le [contexte de lecture](README.md#contrôles-communs), comparer les
horloges des baux et l'état de distribution des requêtes.

```bash
kincident get nodes
kincident -n kube-node-lease get leases -o custom-columns='NŒUD:.metadata.name,UTC:.spec.renewTime'
kincident -n comweb-db get clusters
kincident -n comweb-db get endpointslices -l kubernetes.io/service-name=comweb-db-rw \
  -o jsonpath='{range .items[*].endpoints[*]}{.nodeName}{" "}{.conditions.ready}{"\\n"}{end}'
kincident -n authentik get pods -o wide
kincident -n argocd get application root authentik
curl -fsS --max-time 10 -o /dev/null https://auth.fede.fpms.ac.be/api/v3/core/brands/current/
```

Vérifier sur une période incluant un cycle complet de synchronisation
les trois baux, les trois instances CNPG, les pods prêts, les deux
réplicas, puis [les contrôles HTTPS](../environments.md). Pour revenir
sur le placement d'une API, rétablir les valeurs précédentes dans son
chart après stabilisation. La recréation de son pod interrompt brièvement
le service de recette. Ne pas déplacer à la main un volume local.
