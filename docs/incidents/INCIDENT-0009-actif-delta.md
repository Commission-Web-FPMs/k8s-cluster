# INCIDENT-0009 — Les données Actif évoluent après la sauvegarde

**Statut au 31 décembre 2026 à 21 h 45 UTC.** Restauration de l’instantané vérifiée en recette MAIN. Une capture finale reste indispensable avant de déplacer le trafic.

## Contexte, symptôme et impact

L’export MySQL 8.0.44 du 31 décembre à 21 h 09 contient 8 934 lignes réparties sur six tables. Les postes ont continué à alimenter la VM. Lors de la [comparaison avec la source active](../backup-restore.md), un événement supplémentaire, une session clôturée et des horodatages mis à jour ont été constatés. Une ouverture de cette copie aux écritures rendrait les historiques divergents.

Le [comparateur](../../scripts/restore/compare.py) distingue trois résultats. Le code de sortie `3` indique que la restauration a abouti mais que la comparaison a détecté un écart. Un autre code non nul indique une erreur ou un contrôle incomplet. Même un retour `0` ne dispense pas de contrôler les écritures intervenues après la comparaison.

## Hypothèses et investigation

Une perte à la restauration, une mauvaise définition des fichiers comparés ou le trafic entre les captures pouvaient produire un écart. Les contrôles ont distingué ces trois cas.

- Les 5 976 événements jusqu’au dernier identifiant de l’archive concordent avec la source, ainsi que les comptes et les alertes. Les attributs stables des sessions, des postes et des profils observés concordent. Les différences portent sur des changements postérieurs à l’export.
- Les premières comparaisons des fichiers incluaient des caches exclus de la collecte et appliquaient une empreinte au flux chiffré. La vérification a été reprise sur le flux déchiffré et avec les mêmes exclusions des deux côtés. Les 271 fichiers de l’archive Actif ont été relus. À 21 h 24, 87 fichiers hors métadonnées Git et caches concordaient avec la VM. Ces deux nombres portent sur deux périmètres différents.
- Les [répétitions applicatives](INCIDENT-0005-laboratoires.md) ont conservé les six tables et leurs empreintes. Le rejeu des conversions n’a pas restauré les événements postérieurs à l’export.

## Mesure retenue et validation

À 21 h 45, la restauration a alimenté une nouvelle base de recette dans `site-actif-main`. Les sept contrôles `CHECK TABLE` ont réussi. Les empreintes triées par clé primaire et les prochains identifiants des six tables historiques concordent avec l’archive. La table supplémentaire `oidc_identities` est vide et le compte applicatif dispose uniquement de `SELECT` sur cette copie. La simulation d’un nouvel import refuse la cible existante. C’est la protection attendue contre un écrasement.

Pour contrôler **cette copie** sans réimporter, suivre le [contexte commun](README.md#contrôles-communs) et les [prérequis Actif](../applications/site-actif.md#contrôler-la-restauration-privée-de-main). `SOURCES` désigne le lot chiffré privé avec son fichier de contrôle et `AGE_IDENTITY` le chemin de la clé hors Git.

```bash
python3 -B scripts/review/actif.py --verify-only \
  --dump "$SOURCES/actif-mysql-20261231T210938Z.age" --identity "$AGE_IDENTITY"
```

Ce test compare MAIN à la capture. La [comparaison avec les sources actives](../backup-restore.md#répéter-sans-joindre-les-services-publics) est une opération distincte, qui crée puis supprime des laboratoires et nécessite l’accès aux sources autorisées.

## Prévention et reprise

Avant bascule, convenir d’une fenêtre de gel, arrêter les écritures du collecteur et de l’application, garder les notifications désactivées sur la copie et refaire une capture complète. **Le gel interrompt la collecte.** Vérifier avec l’équipe comment traiter les événements reçus en retard, les sessions ouvertes et les alertes déjà envoyées. Comparer à nouveau toutes les tables et garder un seul système en écriture.

En cas d’écart, conserver la VM comme référence, isoler la copie et reprendre la comparaison. Après ouverture aux écritures, inventorier et rapprocher les modifications des deux côtés avant tout retour de trafic. Ne pas fusionner automatiquement les profils observés avec les comptes.

## Commits associés

[5367ce1](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/5367ce125573d1d291fe4ace49cff06a473ff5ff) décrit les restaurations et les écarts. [6e2e5ce](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/6e2e5ceccc0b928ac6d3d4f0e940ed5d3d0ec9b8) couvre la répétition des conversions. La [fiche Actif](../applications/site-actif.md#préparer-une-bascule-ultérieure) suit la préparation de la bascule.
