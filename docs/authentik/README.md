# Gestion d'Authentik

Authentik est accessible sur <https://auth.fede.fpms.ac.be>. Ces guides
décrivent la gestion des personnes et le provisionnement des accès de carte-fede.

- [Connexion, clés d’accès facultatives et second facteur des administrateurs](connexion.md).
- [Audit et délégation Carte Fédé](audit.md).
- [Thème FPMs, essais et retour à l’aspect initial](theme.md).
- [Créer et gérer les utilisateurs](./utilisateurs.md).
- [Provisionner les groupes, le compte de service et le client OIDC de carte-fede](./carte-fede.md).
- [Bootstrap du compte initial](../../manifests/authentik/authentik-bootstrap.md).
- [Scellement et sauvegarde des secrets](../secrets.md).

## Répartition des données

| Données | Source de vérité |
| --- | --- |
| Utilisateurs humains, mots de passe, MFA, appartenances aux groupes | Authentik, via son interface ou l'API |
| Groupes `membres`, `comite`, `admin`, `default` | Blueprints versionnés |
| Comptes de service, permissions, définition des tokens | Blueprints versionnés |
| Applications et providers OIDC, URLs et client IDs | Configuration versionnée |
| Clés des tokens API et secrets des clients OIDC | SealedSecrets versionnés |

Les blueprints ne doivent déclarer aucun utilisateur humain, ni remplacer
les membres des groupes. Les comptes de service sont les seules entrées
`authentik_core.user` prévues dans les exemples.

La reconstruction depuis Git recrée la configuration technique. Les personnes
et leurs credentials nécessitent une sauvegarde PostgreSQL. La restauration
des SealedSecrets nécessite aussi la clé privée du contrôleur, conservée hors
Git suivant la [procédure de sauvegarde](../secrets.md).

## État de ces guides

Le blueprint [fede.yaml](../../manifests/authentik/blueprints/fede.yaml) est
référencé par Kustomize et monté dans le worker Authentik 2026.8.2. Un Job
PostSync Argo CD valide et applique ce même fichier après la synchronisation.
Les secrets des deux environnements sont scellés. [Carte Fédé](../applications/carte-fede.md)
utilise déjà le SSO en DEV. La production garde sa connexion locale.
Le client préparé pour MAIN ne constitue pas une preuve de bascule.

Les clients [CAP](../applications/site-cap.md) et [Actif](../applications/site-actif.md)
sont distincts par environnement. La connexion SSO doit correspondre à un
profil local autorisé. Les groupes du portail n’accordent aucun droit
d’administration métier implicite.

## Convention des groupes

| Groupe | Usage proposé dans carte-fede |
| --- | --- |
| `membres` | Accès membre |
| `comite` | Fonctions du comité |
| `admin` | Administration de l'application |
| `default` | Connexion à carte-fede sans rôle métier particulier |

Ces groupes sont indépendants, sans hiérarchie implicite. Une personne peut
appartenir à plusieurs groupes. Le code de carte-fede doit interpréter ces
appartenances pour autoriser ses opérations.

Le groupe `admin` n'accorde aucun droit d'administration d'Authentik. Les
quatre groupes ont `is_superuser: false` et aucun rôle d'administration associé.
L'administration de l'identité reste un accès distinct de l'administration
de l'application.

Le nom `default` ne provoque pas d'affectation automatique. Ajouter les
personnes à ce groupe via l'interface ou l'API, comme pour les autres groupes.
