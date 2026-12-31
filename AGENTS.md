# Commission Web FPMs

Avant de reprendre une migration, lire [README](README.md), [index](docs/index.md),
[mandat](docs/migration/goal.md), [état](docs/handover/current-state.md),
[journal](docs/migration/worklog.md), [blocages](docs/handover/known-issues.md)
et [suite](docs/handover/next-actions.md). Vérifier que la demande actuelle autorise
les opérations envisagées. L'historique ne vaut pas autorisation.

- Cluster k0s de la Commission, GitOps Argo CD depuis main, répertoire manifests.
  Vérifier contexte, API, nœuds et révision avant toute intervention. Ne jamais
  choisir un cluster par défaut sur une machine qui en administre plusieurs.
- Périmètre Carte Fédé, Site Fédé, CAP et Actif. Ne pas modifier les autres
  services. Pour chaque projet, code et chart dans deux dépôts Commission-Web-FPMs.
  Utiliser main et develop, des images par commit, des namespaces distincts,
  des SealedSecrets, des bases et clients OIDC séparés.
- Auditer en lecture seule. Développer, tester et déployer dans les environnements
  autorisés. Ne pas exposer de copie de production, de dump, de donnée personnelle,
  de clé ou de journal brut. Tenir compte du caractère public du dépôt.
- Conserver les anciens systèmes et leurs données. Vérifier la restauration,
  les droits et les relations métier avant toute bascule. Validation humaine
  explicite pour les rapprochements ambigus, les identités de production,
  les droits globaux, un changement sensible d'un service partagé, le proxy,
  les domaines historiques, une bascule, une suppression ou un retrait de VM.
- Comparer Git, Argo CD et le service réel. Tester le rendu des manifests,
  HTTPS, l'isolation et les fonctions métier. Documenter preuves, limites,
  échecs et décisions. Mettre à jour la reprise à chaque lot.
  Dans le cadre de la migration autorisée, commit ciblé et push de chaque lot validé
  après vérification de la branche distante. Aucun push forcé.
