# Diagnostic d'un site

Préparer les [variables et le contexte](README.md#préparer-une-intervention).
Noter l'heure UTC, le symptôme, le dernier succès et le premier échec.
La collecte ci-dessous ne modifie aucun objet. Garder les sorties sur
le poste privé. Les actions de correction sont indiquées séparément.

## GitHub Actions et publication

```bash
gh workflow list -R "$ORG/$APP" --all
SHA=$(gh api "repos/$ORG/$APP/commits/$BRANCH" --jq .sha)
gh run list -R "$ORG/$APP" --commit "$SHA" --limit 8 \
  --json event,headBranch,headSha,status,conclusion,databaseId
gh run view "$RUN_ID" -R "$ORG/$APP" --json jobs \
  --jq '.jobs[] | [.name,.status,.conclusion] | @tsv'
```

Le SHA doit correspondre au commit effectivement poussé. Si aucune
exécution n'apparaît, contrôler le fichier de workflow de cette branche,
les filtres et les permissions Actions. Vérifier la file et le dernier
commit avant de lancer un traitement manuel. Pour CAP et Actif uniquement,
la commande suivante **publie et déploie** si les tests réussissent.
Un lancement concurrent risque de livrer une autre révision.

```bash
test "$(gh api "repos/$ORG/$APP/commits/$BRANCH" --jq .sha)" = "$SHA"
gh workflow run build.yml -R "$ORG/$APP" --ref "$BRANCH"
```

En cas d'échec, identifier le premier job en défaut et vérifier si la
branche d'images a changé. Un build réussi sans promotion n'a pas livré
la version. Corriger sur DEV, ou restaurer la [paire précédente](../migration/rollback.md).

## Argo CD et pods

```bash
commission_kube -n argocd get application root "$NS" -o json | jq -r \
  '.items[] | [.metadata.name,.status.sync.status,.status.health.status,.status.operationState.phase,.status.operationState.retryCount] | @tsv'
commission_kube -n "$NS" get deployment,job,replicaset,pod -o wide
commission_kube -n "$NS" get events --sort-by=.lastTimestamp \
  -o custom-columns='HEURE:.lastTimestamp,TYPE:.type,RAISON:.reason,OBJET:.involvedObject.name'
commission_kube -n "$NS" get pod "$POD" -o json | jq \
  '[.status.initContainerStatuses[]?,.status.containerStatuses[]?] | map([.name,.ready,.restartCount,.state.waiting.reason,.lastState.terminated.reason,.lastState.terminated.exitCode])'
```

Une révision synchronisée peut encore attendre une sonde. Vérifier aussi les
conditions de l'ApplicationSet et les hooks de la racine dans le namespace
réel. Pour `CrashLoopBackOff`, distinguer la phase d'initialisation du
processus HTTP. Comparer les sondes au port écouté, les références de
secrets, les accès à la base et la mémoire. Lire les journaux antérieurs
du seul conteneur concerné, sur le poste habilité. Ils peuvent contenir
des informations personnelles.

```bash
umask 077
LOG_DIR=$(mktemp -d)
commission_kube -n "$NS" logs "$POD" -c "$CONTAINER" --previous --tail=80 > "$LOG_DIR/previous.log"
commission_kube -n "$NS" top pods
commission_kube -n "$NS" get sealedsecrets
```

Rétablir les références ou la version fonctionnelle dans Git. Attendre
la fin de l'opération et vérifier les compteurs de redémarrage. Éviter
les relances successives d'un hook sous pression. Ne jamais retirer un
finalizer ou forcer l'effacement d'un pod pour résoudre une attente.

## Nœud ou volume indisponible

```bash
commission_kube get nodes
commission_kube -n kube-node-lease get leases -o custom-columns='NŒUD:.metadata.name,UTC:.spec.renewTime'
commission_kube -n "$NS" get pvc
commission_kube get storageclass
commission_kube get pv -o custom-columns='VOLUME:.metadata.name,ÉTAT:.status.phase,NS:.spec.claimRef.namespace,CLASSE:.spec.storageClassName,REPLI:.spec.persistentVolumeReclaimPolicy'
commission_kube -n comweb-db get clusters
commission_kube -n comweb-db get endpointslices -l kubernetes.io/service-name=comweb-db-rw \
  -o json | jq '[.items[].endpoints[]? | [.nodeName,.conditions.ready]]'
```

Un PVC en attente peut nécessiter un premier consommateur. Voir
[l'incident de liaison](../incidents/INCIDENT-0003-stockage.md).
En cas de nœud perdu, suspendre les nouvelles livraisons. Vérifier les
baux, les événements, les ressources et la redondance. Pour un nœud
accessible et approuvé, relever en SSH `uptime`, `free -m`, `df -h /`,
`vmstat 2 3`, `cat /proc/pressure/io` et `cat /proc/pressure/memory`.
Un service avec un endpoint non prêt peut renvoyer 503 même lorsque son
conteneur est marqué Running.

Ne pas monter une base sur un deuxième nœud tant que le premier peut
écrire. Un redémarrage d'hôte, un changement de primaire ou un déplacement
de volume constitue une **intervention à risque d'interruption**. Après
accord, privilégier la reprise du nœud d'origine ou la restauration vers
une nouvelle destination isolée. Conserver l'original. Contrôler le
primaire, la réplication, les données puis les accès avant de reprendre
les déploiements. Revenir aux destinations précédentes uniquement si elles
sont cohérentes. Voir [le cas réel](../incidents/INCIDENT-0011-noeuds.md).

## DNS, HTTPS et passerelle

```bash
dig +short "$HOST" A
dig +short "$HOST" AAAA
curl -sS --max-time 10 -o /dev/null -w '%{http_code} %{time_total}\\n' "https://$HOST/"
commission_kube -n "$NS" get httproute,service,endpointslice
commission_kube -n "$NS" get httproute -o json | jq \
  '[.items[].status.parents[].conditions[] | [.type,.status,.reason]]'
commission_kube -n "$NS" get networkpolicies
commission_kube -n traefik get daemonset
```

Comparer la destination DNS et le certificat au nom prévu. Exiger une
route acceptée et des références résolues. Un 401 anonyme est normal sur
les deux MAIN protégés. Sur 500, examiner la résolution des middlewares.
Sur 502 ou 503, vérifier les endpoints prêts, le port cible et les
politiques réseau. Rétablir la dernière configuration du chart si une
régression est confirmée. Ne jamais contourner la vérification TLS ou
désactiver la protection pour obtenir un 200. Pour tout changement partagé,
obtenir l'accord requis et conserver la configuration précédente.

## OIDC, groupes et autorisations

```bash
ISSUER="https://auth.fede.fpms.ac.be/application/o/$NS/"
curl -fsS --max-time 10 "${ISSUER}.well-known/openid-configuration" | jq -e \
  --arg issuer "$ISSUER" '.issuer==$issuer and (.authorization_endpoint|startswith("https://"))'
python3 -B scripts/review/https.py
```

Sur CAP et Actif, contrôler le client de cet environnement, le callback
HTTPS strict, l'issuer complet, PKCE et la session. En cas de refus
après connexion, vérifier successivement le groupe autorisé pour le
client, le lien du sujet avec le profil local et le rôle métier. Un 403
sur une fonction d'administration est attendu pour un membre.

Pour Carte Fédé DEV, vérifier l'étape d'inscription et les permissions
sur les seuls objets appartenant au parcours. Ne jamais octroyer de
rôle global pour contourner un refus. Consulter [la revue des droits](../identity-migration.md)
avant toute décision. Rétablir la politique précédente par son blueprint.
Toute modification d'appartenance réelle exige un accord et un contrôle
des sessions déjà ouvertes.

## Renouveler un secret

**Interruption possible.** Recenser producteurs, consommateurs, namespaces
et usages du secret. Conserver au coffre le mécanisme de retour. Si le
service le permet, préparer une seconde valeur en parallèle. Créer le
fichier complet sur un support privé en mode 0600. Reprendre toutes les
clés du Secret attendu. Un remplacement incomplet peut supprimer les clés
omises. Employer les [instructions de scellement](../secrets.md).

```bash
umask 077
SEAL_DIR=$(mktemp -d)
commission_kube -n "$NS" create secret generic "$SECRET_NAME" \
  --from-env-file="$INPUT_PRIVATE" --dry-run=client -o json | \
  kubeseal --kubeconfig "$KUBECONFIG" --context comweb-k8s-dev \
    --controller-namespace sealed-secrets --controller-name sealed-secrets-controller \
    --scope strict --format yaml > "$SEAL_DIR/candidate.yaml"
kubeseal --kubeconfig "$KUBECONFIG" --context comweb-k8s-dev \
  --controller-namespace sealed-secrets --controller-name sealed-secrets-controller \
  --validate < "$SEAL_DIR/candidate.yaml"
```

Contrôler le nom, le namespace, les clés attendues et l'autorisation de
publication du seul fichier scellé. Après réconciliation, vérifier
`Synced`, le rechargement effectif des consommateurs et un parcours
fonctionnel. Révoquer l'ancienne valeur selon la procédure autorisée.
En cas d'échec, rétablir les deux côtés avec une valeur encore valide.
Une valeur compromise doit être remplacée immédiatement.
