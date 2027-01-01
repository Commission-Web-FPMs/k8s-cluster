# Identifiants de supervision

## Grafana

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

### Rotation de Grafana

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

## ntfy, OAuth2 Proxy et Alertmanager

Les quatre enveloppes strictes isolent les lecteurs, l’émetteur et le SSO.

| Secret | Contenu et utilisation |
| --- | --- |
| [authentik/ntfy-authentik](../identity/ntfy.sealed.yaml) | Identifiant et secret du client OIDC, pour le Job ntfy uniquement |
| [monitoring/ntfy-authentik](ntfy-authentik.sealed.yaml) | Client OIDC, signature du cookie et jeton de lecture injecté par le proxy |
| [monitoring/ntfy-service](ntfy-service.sealed.yaml) | Comptes non administrateurs, hachages, jetons et clés Web Push du serveur |
| [monitoring/alertmanager-delivery](alertmanager-delivery.sealed.yaml) | Adresses techniques, mot de passe SMTP et jeton de publication |

Le navigateur reçoit un cookie de session. Le proxy lit son jeton en fichier.
Le serveur ntfy ne reçoit ni les cookies ni le secret OIDC. Le conteneur
d’initialisation d’Alertmanager ne monte que les adresses. Il rend le fichier
de configuration en mémoire, avec des droits limités. Le processus principal
lit le mot de passe et le jeton depuis deux fichiers distincts.

### Rotation des accès de livraison

1. Vérifier le [cluster et la révision GitOps](../../../docs/monitoring.md).
   Prévoir une interruption brève de la diffusion et des sessions ntfy.
2. Utiliser un binaire serveur ntfy v2.41.0 et kubeseal. Exécuter
   `python3 -B scripts/monitoring/seal_notifications.py --ntfy /chemin/ntfy --rotate`.
   Le script relit en mémoire les accès du relais technique commun déjà déployé
   et les clés Web Push de ntfy. Il renouvelle les jetons, les hachages, la
   signature du cookie et le secret OIDC. Le mot de passe du relais et la paire
   Web Push restent inchangés. Pour un changement du relais, resceler après
   la rotation du compte source. Ne pas imprimer de valeur déchiffrée.
3. Incrémenter `comweb.fpms.ac.be/credentials-revision` dans les deux
   Deployments [ntfy](../ntfy/deployment.yaml) et [Alertmanager](../alertmanager/deployment.yaml).
   Les variables de démarrage et le fichier rendu doivent être relus.
   Vérifier les quatre enveloppes, les rendus et le diff. Publier ensemble.
4. Attendre la fin du Job `ntfy-oidc`, le déchiffrement confirmé des quatre
   enveloppes et le remplacement des deux pods. Contrôler les droits de
   lecture, la redirection OIDC et le tableau de livraison. Un envoi réel
   nécessite une autorisation explicite. La CI utilise un SMTP jetable.

La clé privée du contrôleur ne doit jamais quitter la procédure de
[sauvegarde des clés](../../../docs/secrets.md). La perte des clés du
contrôleur impose de régénérer les enveloppes.
