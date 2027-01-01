# État vérifié le 1er janvier 2027 à 01 h 25 UTC

Les huit environnements sont synchronisés et sains. Les trois nœuds
k0s v1.36.4+k0s disposent désormais de 16 Gio chacun. Les trois instances
PostgreSQL répondent. Les deux réplicas asynchrones ont un écart de rejeu
nul au contrôle. Voir [l’incident et les vérifications](../incidents/INCIDENT-0011-noeuds.md)
et les [contrôles HTTPS](../environments.md).

[Authentik 2026.8.2](../authentik/README.md) utilise le [thème FPMs](../authentik/theme.md)
livré par GitOps. Le titre de marque, la langue par défaut, le CSS, les deux
logos et le favicon sont vérifiés. La révision `f41c975` ajoute le titre
français et l’aide. Le [second facteur des administrateurs](../authentik/connexion.md)
précède la session sur les deux parcours, avec ou sans clé d’accès.
Les appartenances sont identiques avant et après le déploiement.
Les deux sauvegardes du SSO ont été restaurées en environnement isolé.
La confirmation de courriel DEV utilise le modèle FPMs. Aucun envoi réel
lors du contrôle.

| Application | Code actif | Chart actif | Situation |
|---|---|---|---|
| Carte Fédé MAIN | 585a287e | 16f5ca85 | Domaine historique sur Kubernetes, base active PostgreSQL 18 |
| Carte Fédé DEV | b1ecff56 | 00fcae45 | SSO de développement isolé |
| Site Fédé MAIN | 92a6670 | e452a64 | Présentation d’origine, deux réplicas prêts, Vercel conservé |
| Site Fédé DEV | 1947af0 | c82a55c | 32 pages vérifiées, 9 PDF, alias et responsive |
| CAP MAIN | 289da52 | cc1bea6 | Copie protégée en lecture seule, images eb7e1d7 |
| CAP DEV | 289da52 | 69d49f9 | 25 pages, historique des annulations, images b694915 |
| Actif MAIN | 73b8634 | 4b8933d | Copie MySQL protégée en lecture seule, images aff9e16 |
| Actif DEV | 73b8634 | e671fea | Neuf postes, volume mysql-b vérifié, images 80a6ae5 |

CAP et Actif utilisent chacun deux clients OIDC, deux namespaces, des secrets
et des volumes distincts. Les quatre volumes initiaux sont sur un seul nœud.
Actif DEV utilise un second volume sur un autre nœud. L’original est conservé. Les
versions sont épinglées par digest dans les branches images. Le [journal](../migration/worklog.md)
donne les tests de restauration et les quatre publications automatiques
du 1er janvier. Les deux images de chaque environnement sont lisibles sur
GHCR sans identifiants. Leurs empreintes correspondent au déploiement.
Aucun domaine n'a basculé, aucune identité réelle n'a été rapprochée.
Les VM CAP et Actif restent les seules sources pour les écritures.
Les copies du 31 décembre à 21 h 09 exigent une reprise finale des écritures.
La [répétition du 1er janvier](../migration/rehearsal.md#écarts-entre-deux-captures)
a confirmé des écarts sur Actif. Les deux lots privés ont été conservés.

## Supervision en service

[Grafana](https://grafana.web.magellan.fpms.ac.be/) et
[ntfy](https://ntfy.web.magellan.fpms.ac.be/comweb-alertes) utilisent
Authentik. Les [groupes, les tableaux et les contrôles](../monitoring.md)
sont documentés. Les deux applications Argo CD de supervision sont saines.
Les 61 cibles Prometheus, 20 contrôles HTTPS et 21 tableaux sont vérifiés.
Le retour OIDC a échoué avant `641a4a0` pour les comptes sans courriel.
Une connexion réussie et des requêtes avec session ont été mesurées
après déploiement du correctif. Aucune identité n’a été modifiée.

Le [tableau des alertes](https://grafana.web.magellan.fpms.ac.be/d/comweb-alerts)
affiche la livraison par Alertmanager. Sur les 22 règles, 20 passent par
Alertmanager et deux surveillent le trajet vers lui en local. Les critiques
arrivent sur ntfy et dans la boîte technique. Les avertissements arrivent
sur ntfy. Les deux canaux signalent le rétablissement. Les essais du
1er janvier ont confirmé les réceptions en temps réel, par Web Push sur
Chrome et dans la boîte de réception, sans modifier un compte personnel.
Le [guide d’abonnement](../monitoring.md#recevoir-les-alertes) décrit le
renouvellement quotidien et les limites en cas de panne complète du cluster.

Metrics Server reste géré par k0s. Les neuf pods de supervision sont prêts,
les six SealedSecrets synchronisés et les trois volumes liés. La rétention Prometheus
est bornée à 15 jours ou 4 Gio selon le premier seuil atteint. Le volume
local de 6 Gio conserve les mesures sur un seul nœud. Le [journal](../migration/worklog.md)
distingue la réduction d’échantillons du gain de place sur disque.

## Relevés antérieurs du 31 décembre 2026

Ces observations datées précèdent la reprise décrite ci-dessus.

### Supervision et disponibilité à 22 h 27 UTC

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

### Disponibilité à 22 h 53 UTC

L’[incident de disponibilité](../incidents/INCIDENT-0011-noeuds.md) continue.
Deux nœuds ont simultanément perdu leur condition Ready. Le premier
contrôleur ne répond plus dans le délai. La lecture sur le troisième
contrôleur, avec le même contexte et validation TLS, confirme que les deux
Applications de supervision n’ont pas encore été créées. L’amorçage GitOps
est limité aux configurations, aux tableaux et aux SealedSecrets pendant
la reprise. Vérifier les baux, les services, le SSO et le primaire avant
d’activer successivement le Job OIDC, les collecteurs et Grafana.

### Reprise à 23 h 06 UTC

Sur `37156f2`, Argo CD a créé les deux Applications de supervision. Les
deux SealedSecrets sont synchronisés et les 21 définitions de tableau
en place correspondent à Git. Les deux MySQL répondent sur des nœuds
distincts. Les deux API DEV et le SSO ont répondu 200. Les opérations
PostSync de la racine restent à surveiller. Le déploiement du client
Grafana, puis celui de la collecte et de la route, restent à confirmer.

### Supervision à 23 h 23 UTC

Client Grafana créé et contrôlé dans Authentik. L’application
`monitoring-identity` est saine. Les trois agents de nœud répondent.
Les sondes et kube-state-metrics sont affectés au nœud de l’ancien primaire
et n’ont pas encore démarré. Le point d’écriture PostgreSQL est passé sur
un autre nœud à 23 h 19. Contrôler à nouveau les trois instances et le SSO.
Vérifier le placement des deux collecteurs avant la suite du déploiement.
