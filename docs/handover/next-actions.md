# Prochaines actions

Commencer par [l'état constaté](current-state.md) et les
[limites connues](known-issues.md). Confronter les constats au cluster.

## P0 · Contrôler les écritures lors des bascules

Les services ont repris après l'augmentation de RAM. Consulter
[l'incident 0011](../incidents/INCIDENT-0011-noeuds.md) et le
[diagnostic](../runbooks/diagnostic.md). Faire rapprocher par les
responsables les écritures contemporaines des bascules asynchrones.
En cas de récidive, contrôler les baux, les sondes,
les trois instances PostgreSQL, le rejeu, la cible d'écriture et les pods
liés à des volumes locaux. Lire les phases des opérations Argo CD et
les révisions effectivement traitées. Un Job peut avoir expiré alors que
son conteneur a ensuite terminé sans erreur.

Comparer `manifests/authentik/provisioning-job.yaml`,
`manifests/projects/carte-fede/dev/authentik-job.yaml` et
`manifests/projects/validation/oidc/job.yaml`. Pour tout changement sensible
du service partagé, obtenir l'accord de l'exploitant. Éviter la concurrence
des démarrages, contrôler l'impact sur le primaire et l'accès à Carte Fédé.
Un cycle de synchronisation complet a réussi après la reprise.
Vérifier les [sondes](../monitoring.md)
et les [contrôles publics et protégés](../environments.md).

## P0 · Établir l'origine des changements de droits

Avec un administrateur habilité, reprendre [l'audit privé](../authentik/audit.md)
et les événements Authentik depuis la capture initiale. Vérifier les
appartenances privilégiées et de recette, les accès hérités, les détenteurs
des clés de secours et les permissions des clients techniques. Comparer aux
blueprints. Documenter les décisions hors Git. Ne retirer ni ajouter un
accès réel sans validation. Le [parcours de secours](../authentik/connexion.md)
a été testé avec une identité fictive. Confirmer l’accès des titulaires,
la disponibilité d’un opérateur de secours et la conservation des facteurs.

## P1 · Revalider les livraisons et les parcours métier

- Dans `k8s-cluster`, comparer la marque courante à la version épinglée
  d'`authentik-theme` avec `scripts/authentik-theme/verify.py`. Vérifier
  formulaires, logos, accessibilité et modèle de courriel DEV sans envoi.
  Une réussite du laboratoire ne valide pas le fournisseur partagé.
- Pour `site-cap` et `site-actif`, vérifier les workflows
  `.github/workflows/build.yml`, les deux empreintes du fichier `image.yaml`
  par branche d'images, les charts `*-deployment`, les réplicas et les
  parcours sur les deux hôtes. Utiliser uniquement des membres de test
  approuvés. Le refus anonyme en MAIN doit précéder les contrôles métier.
- Pour [CAP](../applications/site-cap.md), faire confirmer le prix manquant
  par le responsable, tester sur copie l'adhésion, les commandes, les
  pièces et les rôles. Pour [Actif](../applications/site-actif.md), isoler
  le flux de collecte, la fraîcheur des états, les refus et les envois.
  Retirer le relais historique avant de modifier la destination du domaine.
  Vérifier les écarts avec le dernier état des VM.
- Pour [Site Fédé](../applications/site-fede.md), comparer les deux révisions,
  les liens et les fichiers publics avant toute reprise du domaine. Maintenir
  les exclusions de contenu. Pour [Carte Fédé](../applications/carte-fede.md),
  vérifier le client DEV, l'inscription, la reprise des sessions, les cartes,
  les paiements et les refus sur données de test. L'authentification locale
  de MAIN doit rester utilisable tant que la transition n'est pas validée.

## P1 · Préparer la reprise des identités et des données

Rejouer les [contrôles de sauvegarde](../backup-restore.md) sur des copies
fraîches et [mesurer les écarts](../migration/rehearsal.md#écarts-entre-deux-captures)
avant la reprise. Utiliser ensuite les scripts `scripts/identity-review` et les simulations
des applications. Utiliser le [registre privé](../identity-migration.md)
pour la preuve de propriété, les décisions sur les doublons, les statuts
inactifs et les rôles. Tout rapprochement ambigu ou changement d'identité
de production requiert une décision humaine. Vérifier par application
que chaque identifiant conserve son historique et ses droits attendus.

## P2 · Décider de la bascule site par site

Après P0 et P1, relire la [procédure et le retour arrière](../migration/rollback.md).
Faire confirmer la fenêtre, le responsable, la destination du trafic et
la reprise des écritures avant d'intervenir sur le proxy ou les domaines.
Sous gel approuvé, reprendre les derniers écarts, les relire et contrôler
les relations métier. Une seule source d'écriture par flux. Au premier
écart inexpliqué, interrompre la bascule et préserver les deux états.
Les systèmes et les données historiques sont à conserver.
