# Journal opérationnel (UTC)

## 2026-12-31 21:10 — Inventaire et préservation

- Base k8s-cluster 6ee602e. Relecture du mandat, création de AGENTS.md, de
  l'index et du suivi. Le dépôt public reçoit une copie expurgée du mandat.
- Vérification GitHub, nœuds, applications Argo CD, routes, images et VM.
  L'accès direct aux VM a expiré. Connexion établie par le bastion avec
  l'inventaire privé, sans changer les accès. Les trois VM sont identifiées.
- Création des quatre dépôts privés CAP et Actif, sans modification des originaux.
  CAP contient des changements locaux applicatifs en plus des données.
  Actif est issu de dashboard-mag et a aussi des changements locaux.
- Première livraison du chart Site Fédé develop c7c75c3. HTTPS valide sur la
  vitrine, une page interne et les ressources statiques. CI source en cours.
- Sauvegardes logiques de CAP et Actif et archives des fichiers des deux VM,
  chiffrées hors Git. Contrôle du déchiffrement en flux. Poursuivre les
  restaurations isolées et le rapprochement des sources.
