# Exploiter les sites de la Commission

Pour une alerte en cours, commencer par le [diagnostic](diagnostic.md).
Pour une bascule, lire la [procédure de migration et de retour](../migration/rollback.md).
Les exemples utilisent Bash, kubectl, jq, gh, Git et Helm. Choisir le bon
poste d'administration. Ne coller ni journaux bruts ni valeurs de secret
dans une issue. Les commandes ci-dessous sont en lecture seule sauf mention
expresse.

## Préparer une intervention

Relever l'environnement et le nom de l'Application dans
[l'inventaire](../handover/current-state.md). Adapter les variables d'exemple,
notamment pour Site Fédé qui conserve le nom `develop`.

```bash
set -euo pipefail
export KUBECONFIG="$HOME/.kube/config.old"
test "$(kubectl config current-context)" = comweb-k8s-dev
commission_kube() {
  kubectl --context comweb-k8s-dev --request-timeout=15s "$@"
}
ORG=Commission-Web-FPMs
APP=site-actif
BRANCH=develop
NS=site-actif-dev
HOST=actif-dev.web.magellan.fpms.ac.be
commission_kube get --raw=/readyz
commission_kube get nodes
commission_kube -n comweb-db get clusters
commission_kube -n argocd get application root "$NS"
git status --short --branch
git ls-remote origin refs/heads/main
```

Les trois nœuds doivent être prêts, les trois instances CNPG disponibles
et l'API accessible. En cas d'écart ou de synchronisation concurrente,
diagnostiquer avant de publier une nouvelle charge. Une opération de
lecture n'a pas d'effet à annuler.

## Ajouter une application ou un environnement

1. **Inventorier.** Confirmer le responsable, le droit de diffusion, les
   fonctions à conserver, les données, les fichiers hors Git, les envois et
   les tâches périodiques. Capturer et tester une sauvegarde avant de toucher
   à un système existant. Relever les ports, les sondes et la consommation.
2. **Créer les dépôts si absents.** Vérifier au préalable le périmètre et
   les droits dans l'organisation. Ne pas traiter une erreur 403 comme une
   preuve d'absence. Les deux commandes `create` ci-dessous **créent des
   ressources** et exigent l'autorisation de créer le projet. Choisir un
   nouveau nom et une visibilité adaptée avant de les utiliser.

```bash
gh repo list "$ORG" --limit 200 --json name,visibility,defaultBranchRef
test -n "${NEW_APP:?Choisir un nouveau nom approuvé}"
gh repo create "$ORG/$NEW_APP" --private
gh repo create "$ORG/$NEW_APP-deployment" --private
```

3. **Préparer le code.** Garder les historiques sensibles hors GitHub.
   Exporter dans un répertoire vierge les fichiers autorisés. Contrôler les
   données embarquées dans les images et les contextes Docker, les métadonnées,
   les auteurs et le contenu avant le premier push. Le scanner complète la
   relecture humaine. Si un dépôt est créé par erreur, le conserver privé et
   faire corriger les accès par son propriétaire.
4. **Préparer le chart.** Documenter les valeurs obligatoires, images
   immuables, sondes, ressources et volumes. Définir les branches `main`
   et `develop` dans les deux dépôts. Vérifier les valeurs du
   [modèle de validation](../../manifests/projects/validation/applications.yaml).
   Adapter les mécanismes au service, en particulier le mode de stockage
   et les accès. Ne jamais copier les secrets d'un autre site.
5. **Déployer DEV.** Ajouter un projet Argo CD limitant les dépôts, types
   et destinations, un namespace, le quota, les politiques réseau,
   les comptes techniques, les secrets scellés et la route. Utiliser une
   base vide ou un jeu de données public contrôlé. Tester les refus
   inter-environnements, l'accès membre et les fonctions d'administration.
6. **Préparer MAIN.** Reprendre la même version testée avec ses propres
   hôte, client, base, droits, volumes et paramètres. Avant toute copie,
   tester la protection anonyme sur la route entière, fichiers et API
   compris. Désactiver les envois et les écritures métier en recette.
   Rejouer les [contrôles](../environments.md). Pour retirer un accès
   erroné, rétablir les règles de protection et conserver les volumes.
   Une suppression de namespace ou d'Application peut entraîner des
   suppressions en cascade.

## Tester les manifests et exposer une URL

Depuis le dépôt du cluster et un clone à jour du chart, utiliser le
fichier de valeurs de la branche d'images correspondante. Ces commandes
de rendu concernent CAP et Actif. Le test serveur simule l'admission
des ressources dans un namespace déjà préparé.

```bash
umask 077
RENDER_DIR=$(mktemp -d)
git -C "$CODE_DIR" show "origin/images-$BRANCH:image.yaml" > "$RENDER_DIR/image.yaml"
helm lint "$CHART_DIR" -n "$NS" -f "$RENDER_DIR/image.yaml" --set-string hostname="$HOST"
helm template "$NS" "$CHART_DIR" -n "$NS" -f "$RENDER_DIR/image.yaml" \
  --set-string hostname="$HOST" > "$RENDER_DIR/chart.yaml"
commission_kube -n "$NS" apply --dry-run=server -f "$RENDER_DIR/chart.yaml"
kubectl kustomize manifests > "$RENDER_DIR/root.yaml"
commission_kube -n "$NS" get httproute -o json | jq -r \
  '.items[] | [.metadata.name,.spec.hostnames[],(.status.parents[].conditions[] | .type+"="+.status)] | @tsv'
dig +short "$HOST"
curl --max-time 10 -sS -o /dev/null -w '%{http_code}\\n' "https://$HOST/"
```

Vérifier le DNS, le certificat, le Gateway autorisé, le filtre éventuel
et le backend ciblé. Attendre `Accepted=True` et `ResolvedRefs=True` puis
tester le résultat applicatif, y compris les refus. Un nom déjà utilisé,
un certificat absent ou une route concurrente impose un arrêt. Revenir
au dernier hostname autorisé dans le chart. Une modification de DNS, du
proxy partagé ou d'un domaine historique exige l'accord correspondant.

## Livrer une nouvelle version

**Écritures et redémarrages possibles.** Vérifier la capacité, les
migrations de schéma, la version de repli et les travaux en cours.
Dans le clone source, réaliser les tests du dépôt et contrôler les fichiers
indexés. Ne pousser que le commit voulu. Exemple pour une branche existante
et un commit unique à livrer.

```bash
test "$(git branch --show-current)" = "$BRANCH"
test "$(git ls-remote origin "refs/heads/$BRANCH" | cut -f1)" = "$(git rev-parse HEAD^)"
git diff --check HEAD^ HEAD
gitleaks git --redact --log-opts='HEAD^..HEAD'
git push origin "$BRANCH"
SHA=$(git rev-parse HEAD)
gh run list -R "$ORG/$APP" --branch "$BRANCH" --commit "$SHA" --limit 5
```

Attendre la réussite des tests, de la publication et de la promotion.
Contrôler les deux empreintes et les révisions d'Argo CD avant MAIN.
Conserver les révisions distinctes du chart et des valeurs. Le déploiement
d'un backend en stratégie Recreate peut interrompre les demandes en cours.

```bash
git fetch origin "images-$BRANCH"
git show FETCH_HEAD:image.yaml
commission_kube -n argocd get application "$NS" -o json | jq \
  '[.status.sync.revisions,.status.sync.status,.status.health.status,.status.operationState.phase]'
commission_kube -n "$NS" get pods -o json | jq -r \
  '.items[] | .metadata.name as $name | .status.containerStatuses[]? | [$name,.ready,.image,.imageID] | @tsv'
```

Un registre multiarchitecture peut exposer des empreintes distinctes
pour l'index et l'image de la plateforme. Vérifier le manifeste choisi.
Rejouer les [tests HTTPS](../environments.md). Si une version est
incompatible, suivre [la procédure de repli](../migration/rollback.md).

## Reprendre un chantier interrompu

Repartir du [dossier de reprise](../handover/resume-prompt.md). Vérifier
les autorisations actuelles et le dernier commit distant, puis les opérations
Argo CD, les jobs en cours et les URLs. Avant de reprendre un import,
comparer les marqueurs en base et les totaux de l'archive privée. Un lot
incomplet doit être préservé et étudié sur une nouvelle copie. Ne pas
réinitialiser le schéma. Reprendre le premier contrôle sans effet de bord
qui manque au [journal](../migration/worklog.md) et enregistrer son résultat.
