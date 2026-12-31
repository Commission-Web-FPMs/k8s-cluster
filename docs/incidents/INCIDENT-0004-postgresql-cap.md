# INCIDENT-0004 — Rôle CAP en attente et contrôle de connexion PostgreSQL

**Statut au 31 décembre 2026 à 21 h 30 UTC.** Les deux bases initiales et leurs rôles sont appliqués. La séparation des droits de connexion DEV et MAIN a été vérifiée sur ces deux bases.

## Contexte et impact

Dans `comweb-db`, CloudNativePG gère PostgreSQL 18 et les ressources `DatabaseRole` et `Database` de CAP. Le premier accès des pods dépend du Secret du rôle, du propriétaire de la base et des permissions du schéma. Deux difficultés successives sont consignées dans le [journal entre 21 h 27 et 21 h 30](../migration/worklog.md).

## Symptômes, hypothèses et vérifications

1. **Rôle MAIN.** La première réconciliation a signalé une erreur en attendant le droit de lecture du Secret. La règle a ensuite été créée automatiquement. À 21 h 27, les deux rôles et les deux bases indiquaient `Applied=true`. L’hypothèse d’une autorisation manuelle durable à ajouter n’a pas été retenue. Le texte brut de l’erreur n’est pas archivé.
2. **Connexion de contrôle.** L’essai local en lecture seule dans le conteneur a montré que l’URI complète transmise via `PGDATABASE` ne sélectionnait pas la base comme attendu. Cette tentative ne validait donc pas les droits de connexion. Il s’agit du chemin testé pour ce Job, sans généralisation à tous les clients PostgreSQL.

Exécuter les contrôles suivants avec le [contexte de la Commission](README.md#contrôles-communs). Ne jamais afficher les données des Secrets ou les variables de connexion.

```bash
for resource in databases.postgresql.cnpg.io databaseroles.postgresql.cnpg.io; do
  kincident -n comweb-db get "$resource" site-cap-dev site-cap-main \
    -o custom-columns='RESOURCE:.metadata.name,NAME:.spec.name,APPLIED:.status.applied'
done
kincident -n comweb-db get sealedsecret site-cap-dev-db-credentials site-cap-main-db-credentials
kincident -n comweb-db get clusters.postgresql.cnpg.io
```

Pour une session SQL autorisée en lecture seule, examiner uniquement la matrice des permissions des deux bases initiales.

```sql
SELECT role_name, db_name, has_database_privilege(role_name, db_name, 'CONNECT') AS allowed
FROM unnest(ARRAY['site_cap_dev','site_cap_main']) AS roles(role_name)
CROSS JOIN unnest(ARRAY['site_cap_dev','site_cap_main']) AS dbs(db_name)
ORDER BY 1, 2;
```

Attendre deux valeurs vraies sur la diagonale et deux fausses ailleurs. Une base de consultation supplémentaire exige son propre contrôle.

## Correction et validation

Le [Job limit-cap-access](../../manifests/projects/site-cap/base/permissions.yaml) sélectionne explicitement l’hôte, la base et le rôle à partir du namespace autorisé. Il impose TLS, vérifie la base et le rôle courants, retire les droits de `PUBLIC` sur cette seule base et son schéma puis accorde les droits de schéma au rôle correspondant. Le [journal](../migration/worklog.md) confirme que les deux droits `CONNECT` sont devenus mutuellement exclusifs.

## Prévention et retour arrière

Attendre la réconciliation CNPG avant de modifier le RBAC. Ne pas créer de rôle global de lecture des Secrets. **Une modification d’ACL peut couper les nouvelles connexions.** Si un contrôle échoue, suspendre la promotion, vérifier le propriétaire et comparer les ACL à l’état validé. Une annulation Git du Job ne restaure pas les ACL déjà écrites. Réparer uniquement les droits nécessaires après revue par le responsable de la base. Ne jamais rendre la base accessible à `PUBLIC` pour tester.

## Commits associés

[3bb12d0](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/3bb12d0ec0aea8528e787b8dfeb93b35f3008b6c) déclare les rôles et bases. [3c24091](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/3c2409158e1ea254c1bd31e8b57c31fc6801df78) ajoute le contrôle des droits et les politiques de sortie du Job.
