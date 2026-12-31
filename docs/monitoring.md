# Supervision de la Commission Web

La supervision couvre le cluster k0s de la Commission, ses applications et
leurs points d’entrée HTTPS. Aucune VM historique ne reçoit d’agent.

## Socle

L’application Argo CD `root` lit [le socle](../manifests/monitoring/bootstrap/)
depuis `main`. Le namespace `monitoring` exige des pods non privilégiés
(profil Kubernetes Restricted v1.36). Les communications sont interdites
par défaut. Les seules exceptions communes concernent la résolution DNS de
Prometheus, des sondes HTTPS et de Grafana. Le quota borne le nombre de pods,
les réservations et les limites cumulées.

Le provisionneur local est déjà installé. La classe `monitoring-local`
conserve le volume en cas de perte du PVC et attend un premier consommateur.
Elle utilise la racine générale, sans écrire sur le chemin réservé à
PostgreSQL. La demande de 6 Gio ne crée pas de quota disque physique.
Sur les trois nœuds, le contrôle du 31 décembre 2026 à 21 h 45 UTC donnait
69 à 72 Gio disponibles et moins de 900 Mio de mémoire disponible par nœud.
Il faut limiter la collecte et son historique, et surveiller le disque de
l’hôte ainsi que le processus qui stocke les séries.

## Metrics Server

k0s gère déjà `kube-system/metrics-server` via la pile `metricserver`.
La version observée est `v0.9.0-k0s.1`, avec une résolution de 15 secondes.
Le [fichier k0sctl](../k0sctl.yaml) fixe la version de k0s. Un deuxième
contrôleur Argo CD sur ces objets entrerait en conflit avec la distribution.

```sh
export KUBECONFIG="$HOME/.kube/config.old"
kubectl config current-context
kubectl --context=comweb-k8s-dev get --raw=/version
kubectl --context=comweb-k8s-dev get nodes
kubectl --context=comweb-k8s-dev -n argocd get application root
kubectl --context=comweb-k8s-dev get apiservice v1beta1.metrics.k8s.io
kubectl --context=comweb-k8s-dev top nodes
kubectl --context=comweb-k8s-dev top pods -n monitoring
```

Attendre les trois nœuds Ready, l’API disponible et des mesures récentes.
Ces mesures instantanées servent à Kubernetes. L’historique relève de Prometheus.
