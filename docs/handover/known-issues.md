# Points ouverts avant de recevoir le trafic historique

## Disponibilité et stockage

- La [sonde externe](../monitoring.md#recevoir-les-alertes) est appelée par
  la CI de supervision sur `main` et à la demande. Au 1er janvier à 10 h 12 UTC,
  aucun départ planifié n’était visible dans GitHub Actions, même après
  réactivation. Ne pas compter sur le quart d’heure demandé pour détecter
  une perte de tout le cluster.

- [Incident 0011](../incidents/INCIDENT-0011-noeuds.md). Lors des démarrages
  concurrents, la pression disque a dépassé 90 % et des nœuds ont perdu leur
  bail. La disponibilité de l'API d'administration, le statut synthétique
  de CNPG ou une réponse 200 sur la page d'accueil n'ont pas suffi à prédire
  la disponibilité réelle. Les réessais déclenchés automatiquement ont
  reproduit les défaillances. Examiner aussi les EndpointSlices, le retard
  des réplicas et les appels métier. Après passage à 16 Gio par VM,
  les services et le déploiement GitOps sont rétablis. L'incident ne
  bloque plus les livraisons.
- La réplication de PostgreSQL est asynchrone. Contrôler les écritures
  contemporaines de la bascule avec les responsables métier. Le volume
  des téléversements CAP et le stockage MySQL de chaque environnement
  restent locaux. Doubler les serveurs web ne duplique pas ces données.
  Actif DEV utilise `mysql-b`. Conserver son premier volume lié.
- Les [restaurations](../backup-restore.md) et les [imports](../migration/rehearsal.md)
  ont été testés. Les captures n'ont pas été prises sous gel commun.
  Conserver séparément les originaux privés et les éléments de déchiffrement.
  Avant bascule, démontrer la reprise par un deuxième opérateur depuis le coffre.

## Accès et données personnelles

- Les [dossiers d'identité](../identity-migration.md) sont en attente de
  décision. Les UUID historiques et les correspondances de courriel orientent
  la revue. Ils ne prouvent ni le titulaire ni un rôle. Aucune fusion en
  production. Relire le rapport privé des écarts de droits, contrôler la
  récupération, les jetons et le MFA selon [l'audit](../authentik/audit.md).
- Carte Fédé MAIN utilise encore la connexion locale. Un client OIDC
  provisionné ne garantit pas la migration des sessions et des autorisations.
  Les deux MAIN de recette CAP et Actif combinent un contrôle HTTP, un
  groupe de recette et des contrôles métier. Un accès au premier niveau ne
  confère pas d'accès à un compte historique.
- La reconstruction depuis Git requiert les sauvegardes des bases, les
  fichiers utilisateurs et les clés du contrôleur de secrets. L'historique
  privé et les données de restauration restent hors des dépôts publics.
  Les [scripts de publication](../backup-restore.md#avant-de-publier)
  complètent la revue manuelle. Éviter les journaux bruts de provisionnement.

## Écarts métier et livraison

- [CAP](../applications/site-cap.md) conserve un prix inconnu. Ne pas
  attribuer un montant par défaut. Les écritures et le rapprochement des
  commandes doivent être validés sur une nouvelle copie avant ouverture.
- [Actif](../applications/site-actif.md) consulte les états publics de
  l'ancienne installation. Le relais deviendrait une boucle après bascule
  du domaine. Valider l'ingestion, les horodatages et les notifications en
  environnement isolé. Ne jamais activer deux émetteurs en parallèle.
- [Site Fédé](../applications/site-fede.md) garde son routage historique
  et son contenu distinct. Le PV du 10 février 2026, les neuf médias et
  la liste nominative identifiés lors de la comparaison restent exclus des
  nouveaux imports. Des versions antérieures peuvent déjà contenir des
  noms ou des images identiques. Ne pas réécrire ces historiques.
- Les [quatre promotions du 1er janvier](../repositories.md#publications-automatiques)
  se sont déclenchées automatiquement. La cause des premiers lancements
  manquants reste inconnue. Avant toute relance, confronter le SHA, l’événement,
  les branches d’images et la révision en service selon le [registre](../incidents/README.md).
