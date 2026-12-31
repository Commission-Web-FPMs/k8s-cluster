# Identifiants de Grafana

Les deux objets `grafana-authentik` utilisent le mode strict de Sealed Secrets.
Le client OIDC est commun au fournisseur et au consommateur. Les enveloppes
sont indépendantes et liées chacune au nom et au namespace de destination.

| Namespace | Champs | Consommateur |
| --- | --- | --- |
| [authentik](../identity/authentik.sealed.yaml) | `client-id`, `client-secret` | Job de configuration du seul client Grafana |
| [monitoring](monitoring.sealed.yaml) | `client-id`, `client-secret`, `secret-key`, `bootstrap-password`, `metrics-password` | Grafana. Prometheus monte uniquement `metrics-password`. |

L’administrateur interne permet la synchronisation des rôles entre deux
connexions. Sans administrateur, Grafana 13.4.1 a refusé la rétrogradation
Editor vers Viewer lors des essais. Le formulaire de connexion, les
identifiants locaux et HTTP Basic pour les utilisateurs sont désactivés.
Le mot de passe de collecte ne permet que la lecture interne de `/metrics`.

## Rotation

1. Vérifier le [contexte, les nœuds et Argo CD](../../../docs/monitoring.md).
   Prévoir une interruption des sessions et une courte indisponibilité du SSO.
2. À la racine du dépôt, lancer `python3 -B scripts/monitoring/seal.py --rotate`.
   Le script produit et valide les deux enveloppes en mémoire avant de les
   écrire. Ne jamais afficher les valeurs ni les passer en arguments.
3. Incrémenter `web.magellan.fpms.ac.be/secret-version` dans le
   [Deployment](../grafana/deployment.yaml). Vérifier que les deux manifestes
   contiennent exclusivement du contenu chiffré sous `spec.encryptedData`.
   Rendre Kustomize, valider côté serveur et publier ensemble ces trois changements.
4. Contrôler les applications Argo CD `monitoring-identity` et `monitoring`,
   la synchronisation des deux SealedSecrets, le remplacement du
   pod Grafana, le succès du hook `grafana-oidc`, la connexion et la cible
   de collecte Grafana. La route existante reste protégée durant la rotation.
   En cas de panne, corriger la configuration et resceler. Ne pas réactiver
   une ancienne valeur potentiellement compromise.

La clé privée du contrôleur ne doit jamais quitter la procédure de
[sauvegarde des clés](../../../docs/secrets.md). La perte des clés du
contrôleur impose de régénérer les enveloppes.
