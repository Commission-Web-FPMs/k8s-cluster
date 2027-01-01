# Incidents de migration

Les premiers constats datent du **31 décembre 2026**. Les heures sont en UTC. DEV et MAIN désignent ici des environnements de recette. Les contrôles portent sur les hôtes temporaires du cluster. Ils ne valident ni la bascule des domaines historiques ni l’ouverture des écritures de production.

## Trouver la fiche par symptôme

| Symptôme | État au dernier contrôle | Action à privilégier |
| --- | --- | --- |
| [0001 · GitHub refuse la clé de déploiement avec HTTP 422](INCIDENT-0001-cles-github.md) | Livraison validée avec deux sources Argo CD | Conserver les permissions de l’organisation et comparer les deux révisions. |
| [0002 · Push sans lancement visible du build](INCIDENT-0002-promotions.md) | Quatre promotions automatiques vérifiées, cause initiale ouverte | Vérifier le dernier événement, le SHA visé et l’absence de tâche active avant toute relance. |
| [0003 · Volumes en attente et synchronisation bloquée](INCIDENT-0003-stockage.md) | Quatre PVC liés, un seul nœud de stockage | Vérifier le consommateur de la première vague et préserver les volumes. |
| [0004 · Rôle CAP en erreur ou contrôle SQL ambigu](INCIDENT-0004-postgresql-cap.md) | Les deux bases initiales sont isolées | Relire les conditions CNPG et vérifier chaque paire rôle/base. |
| [0005 · Pod de laboratoire rejeté avant import](INCIDENT-0005-laboratoires.md) | Rejeu réussi dans des namespaces dédiés | Examiner le namespace écrit dans le manifeste rendu. |
| [0006 · HTTP 500 sur CAP et Actif malgré des routes acceptées](INCIDENT-0006-traefik.md) | Routage rétabli à 21 h 38 | Contrôler les filtres Traefik et les réponses anonymes et autorisées. |
| [0007 · HTTP 502 transitoire sur la vitrine MAIN](INCIDENT-0007-vitrine-502.md) | Deux passages réussis après stabilisation | Comparer les ports des pods, du Service et des règles réseau pendant le déploiement. |
| [0008 · Un prix vide risque d’apparaître comme gratuit sur CAP](INCIDENT-0008-prix-cap.md) | Affichage vérifié en DEV, tarif à confirmer | Vérifier la livraison MAIN et garder l’article hors commande jusqu’à confirmation du montant. |
| [0009 · Actif diffère de la VM après restauration](INCIDENT-0009-actif-delta.md) | Copie de 21 h 09 vérifiée, source toujours active | Refaire la capture sous gel avant la bascule. |
| [0010 · Contrôleur de secrets introuvable et alertes du scanner](INCIDENT-0010-secrets.md) | Contrôleur identifié, douze alertes analysées | Cibler le Service et le namespace corrects puis vérifier chaque nouveau lot. |
| [0011 · Nœuds intermittents et indisponibilité du SSO](INCIDENT-0011-noeuds.md) | Disponibilité rétablie après passage à 16 Gio par VM | Revoir les écritures contemporaines des bascules PostgreSQL et conserver les cinq volumes. |

## Contrôles communs

Les fiches distinguent l’observation historique, les hypothèses et les tests à refaire. Les commandes sont des reproductions expurgées. Lorsque le message brut manque au [journal](../migration/worklog.md), seul le motif attesté est repris. Les résultats d’un contrôle ultérieur doivent être datés séparément.

Depuis la racine du dépôt, ouvrir Bash avec un accès autorisé à la recette. Le [socle](../handover/current-state.md) relevait trois nœuds k0s de la série 1.36.4. La version [10.8.0](../../manifests/argocd/application.yaml) désigne le chart Argo CD. Vérifier la cible actuelle avant de poursuivre.

```bash
export KUBECONFIG="$HOME/.kube/config.old"
kubectl config current-context
kincident() {
  kubectl --kubeconfig "$KUBECONFIG" --context comweb-k8s-dev "$@"
}
kincident get --raw=/readyz
kincident get nodes
kincident -n argocd get application root
```

Arrêter le diagnostic si le contexte courant diffère de `comweb-k8s-dev`. Les branches et les images peuvent évoluer indépendamment. Relever successivement le commit attendu, les révisions synchronisées par Argo CD, les images des pods prêts puis la réponse HTTPS avec le niveau d’accès attendu. Les commandes de lecture omettent les valeurs de secrets. Conserver les sorties détaillées, identités, journaux applicatifs et rapports de rapprochement dans l’espace privé de la Commission.

Les relances, restaurations, rotations et changements de routage ont un effet sur le système. Les réserver aux interventions approuvées. Chaque fiche précise le risque et les limites du retour arrière. Une annulation Git ne restaure ni les données ni les droits modifiés en base.

## Autres tentatives consignées

- À 21 h 10, la connexion directe aux VM a expiré. L’accès a été rétabli par le bastion avec l’inventaire privé, sans changement des droits. Le [journal](../migration/worklog.md) conserve le contexte.
- À 21 h 35, le patch de l’interface CAP ne s’appliquait pas à la version nettoyée. Les deux exports ont été normalisés et comparés avant publication de `b4a070c`. Repartir du [dépôt assaini](../repositories.md) pour les changements suivants.
- À 21 h 48, une simulation serveur de création du namespace de supervision ne permettait pas de valider le quota dans ce namespace. La simulation des objets dans un namespace de substitution ne prouve pas l’admission sur la cible. Voir le [suivi de la supervision](../monitoring.md) et le [journal](../migration/worklog.md).

## Poursuivre la reprise

Consulter les fiches [Site Fédé](../applications/site-fede.md), [CAP](../applications/site-cap.md), [Actif](../applications/site-actif.md) et [Carte Fédé](../applications/carte-fede.md) pour les procédures propres à chaque service. Les [sauvegardes](../backup-restore.md) et la [répétition des imports](../migration/rehearsal.md) précisent les contrôles de données déjà réalisés.

Pour un nouvel incident significatif, conserver la chronologie, les symptômes et les essais infructueux. Ajouter les révisions, la preuve de rétablissement et les points encore ouverts selon le [mandat documentaire](../migration/goal.md). Ajouter la fiche au tableau sans effacer les anciens constats.
