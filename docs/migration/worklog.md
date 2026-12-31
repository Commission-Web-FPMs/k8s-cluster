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

## 2026-12-31 21:13 — Livraison de Site Fédé DEV

- Le lot documentaire c25c51e est publié sur main. Le dépôt de déploiement
  de la vitrine a exactement deux branches, main et develop. Limitation du
  générateur à ces deux branches afin de ne pas publier de branches de travail.
- Code 312d44e, workflow 53038692215, chart d4b7508. Les deux applications
  sont synchronisées et saines. [Résultats et écarts de contenu](../applications/site-fede.md).
- Les 47 URL contrôlées sur DEV répondent. La branche main et le domaine
  historique restent inchangés. Vérifier la réconciliation du filtre Argo CD.
