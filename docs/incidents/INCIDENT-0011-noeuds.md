# INCIDENT-0011 — Perte temporaire de nœuds pendant la synchronisation

**Service rétabli le 1er janvier 2027.** L'exploitant a porté chaque VM à
16 Gio et redémarré les nœuds. Les contrôles de 00 h 27 à 00 h 37 UTC
confirment le retour des huit environnements et la réussite du cycle
de déploiement du thème. Les écritures contemporaines des bascules
asynchrones doivent encore être rapprochées par les responsables métier.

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
| 22 h 47 à 22 h 49 | Le nœud du primaire perd à nouveau son bail. L'API interne renvoie des erreurs TLS, le serveur de dépôts ne répond plus au contrôleur. Le nouveau PVC Actif DEV est lié et accessible sur un nœud distinct. |
| 22 h 50 à 22 h 54 | Le premier téléchargement de l'image MySQL sur le nouveau nœud prend 76 secondes. Deux baux expirent pendant cette période. Le client Kubernetes utilise un autre serveur d'API du même cluster avec vérification TLS et contrôle de l'UID du namespace système. |
| 22 h 55 | Le nouveau serveur Authentik répond 200, les six fichiers du thème correspondent aux originaux sur le serveur et le worker. Le serveur précédent est en cours de retrait. Les sondes des autres applications restent à contrôler. |
| 22 h 56 | La réexportation SQL d'Actif DEV sur le nouveau volume est identique à l'octet près à la sauvegarde, à deux reprises. La connexion de contrôle s'interrompt à l'arrêt du serveur temporaire. Le conteneur sort avec le code 0 et le Job est terminé avec succès. |
| 22 h 58 à 23 h 02 | Une reprise de l'ancienne révision réactive les deux MySQL. Anticipation du seul Deployment DEV au rendu de `37156f2`. La stratégie Recreate termine le pod initial. Un seul MySQL DEV utilise le second volume. Les huit tables et le rattachement de test sont présents. MAIN utilise son volume d'origine. |
| 23 h 04 | Les quatre contrôles HTTPS CAP et Actif réussissent et le SSO répond 200. |
| 23 h 05 à 23 h 11 | Les deux Jobs PostSync de provisionnement sont de nouveau affectés ensemble au nœud du primaire. Le renouvellement du bail s'interrompt. L'API Actif DEV répond encore 200 alors que la page statique renvoie 503. Le Job DEV dépasse sa limite de 240 secondes. |
| 23 h 10 à 23 h 15 | Application anticipée du seul Deployment frontend Actif DEV, à image inchangée, suivant le chart `e671fea`. Après reprise, Argo confirme la synchronisation et deux pods prêts sur deux nœuds. Les neuf postes sont visibles à 320 et 390 pixels. |
| 23 h 15 à 23 h 18 | Deux baux restent figés, malgré le statut Ready encore affiché. Les requêtes HTTPS Authentik renvoient 502 ou 503. Une sonde de vie échoue et le serveur redémarre automatiquement. |
| 23 h 19 | Bascule automatique de CNPG. Le Service en écriture n'a brièvement aucune cible prête, puis vise le nouveau primaire à 23 h 19 min 19. Les deux Jobs PostSync se trouvent encore sur le nœud de l'ancien primaire. |
| 23 h 20 à 23 h 23 | Lecture seule sur le réplica. Les décomptes des profils, cartes, inscriptions et commandes correspondent aux contrôles antérieurs. Deux réplicas asynchrones en streaming, écart de rejeu nul à 23 h 23. Le troisième nœud reperd son bail. Les lectures du SSO et des routes dépendantes de ses volumes restent perturbées. |
| 23 h 24 | Le seul endpoint du frontend Actif MAIN n'est plus prêt. Livraison progressive du chart `4b8933d` avec deux réplicas sur des nœuds distincts. |
| 23 h 25 à 23 h 27 | Le Job de base termine en 7 min 15. Le conteneur DEV termine aussi, après expiration du Job. Les deux sondes internes du serveur répondent 200 à 23 h 27 min 39 mais Kubernetes écarte encore son endpoint et le domaine renvoie 503. |
| 23 h 28 | Après cinq minutes de statut inconnu, Kubernetes remplace automatiquement le serveur et le worker sur le nœud du nouveau primaire. Les deux API CAP attendent leurs volumes locaux. Les charts CAP `69d49f9` en DEV et `cc1bea6` en MAIN maintiennent deux pods web distincts par version. |
| 23 h 29 à 23 h 31 | Le nœud du nouveau primaire passe à plus de 96 % de pression d'E/S sur dix secondes. Les lectures de l'API d'administration expirent sur plusieurs nœuds. Les pages CAP et Actif DEV et les refus anonymes de MAIN restent joignables au dernier essai. La connexion SSO reste indisponible. |
| 23 h 32 à 23 h 38 | Perte de la cible d'écriture. Carte Fédé devient indisponible. Nouvelle bascule automatique de PostgreSQL à 23 h 37. La révision `37156f2` épuise ses essais de synchronisation. |
| 23 h 39 à 23 h 45 | Un réplica rejoint le nouveau primaire. Deux nœuds sont de nouveau indisponibles simultanément. Réduction temporaire à zéro des quatre API de recette et des deux MySQL Actif, déjà indisponibles. Les cinq PVC restent liés. |
| 1er janvier, 00 h 27 | Après ajout de RAM et redémarrage par l'exploitant, les trois nœuds sont prêts. Argo CD a rétabli les six déploiements. Les cinq PVC sont liés. Les deux réplicas présentent un écart de rejeu nul au contrôle. |
| 00 h 27 à 00 h 32 | Les décomptes PostgreSQL concordent. Les 8 934 lignes Actif MAIN, l'export DEV, les relations et les 279 fichiers CAP passent les contrôles. Les deux catalogues renvoient chacun les 203 images attendues. Les neuf postes sont visibles sur chaque environnement Actif, noms masqués. |
| 00 h 29 à 00 h 37 | Le Job DEV du cycle précédent, arrêté pendant la relève, dépasse son délai. Argo CD gère son remplacement. Les deux nouveaux Jobs PostSync de `f1c1d30` réussissent. Les huit applications sont synchronisées et saines, les baux se renouvellent et l'écart de rejeu est nul au nouveau contrôle. |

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
L'exploitant a confirmé une insuffisance de RAM. Après passage de 4 à
16 Gio par VM, l'utilisation mesurée à 00 h 27 était de 24 à 30 %.
Les symptômes ont cessé pendant les contrôles, y compris au cours d'une
synchronisation complète. Aucune panne physique du disque n'a été établie.

## Actions et vérification

Les relances automatiques seules n'ont pas évité la récidive. Le redémarrage
des VM a été réalisé par l'exploitant. Aucune promotion forcée de réplica,
aucun retrait manuel de finalizer ni écrasement de volume.
Le chart Actif DEV `6cd8d41` attribue une préférence
de placement à l'API sans volume, à distance de MySQL et de l'autre API.
La préférence laisse un repli si les autres nœuds sont indisponibles.
Le chart MAIN `def0eff` reprend ce placement. Le changement `81c603f`
éloigne le prochain job de recette des nœuds d'identité et du primaire.

Les arrêts temporaires ont utilisé `kubectl scale` de un à zéro pour
MySQL en recette Actif, puis les API CAP et Actif en fin d'incident.
GitOps a rétabli un réplica de chacun. Les bases historiques des VM
sources sont restées en service. Les sauvegardes restent hors du dépôt.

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

Le lot `42edb11` déclare le quota DEV, `mysql-b` et son premier montage.
Pendant le blocage de la synchronisation, ces trois objets seuls ont été
appliqués par anticipation depuis le rendu Git. Les sept demandes de
simulation côté serveur sont acceptées après mise en place du quota.
Le Job temporaire `restore-dev-mysql-b-v1` a contrôlé le volume vierge
avant de lancer la même version de MySQL, sans Service, sans réseau TCP,
sans jeton Kubernetes ni connexion de l'application. L'import utilise le
compte applicatif sur une base vide. L'export ordonné sans date vérifie
les huit tables, le marqueur de validation et le lien de test. L'arrêt
propre a précédé le changement de cible du déploiement DEV. L'ancien
volume reste lié. Le changement de cible n'affecte pas MAIN.

La bascule de PostgreSQL a rétabli une cible d'écriture sur un autre
nœud. Les vérifications de décomptes et du retard de réplication sont
ponctuelles. Elles ne démontrent pas la conservation de chaque transaction
pendant une bascule asynchrone. Contrôler les écritures contemporaines
avec les responsables avant toute migration. Éviter les démarrages
simultanés du serveur, du worker et des Jobs de provisionnement.
Toute modification sensible du service d'identité partagé reste soumise
à validation. Des réplicas de pages statiques ne suffisent pas à rétablir
les API dépendant des volumes locaux ou de la disponibilité du SSO.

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
