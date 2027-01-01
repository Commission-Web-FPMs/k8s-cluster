# INCIDENT-0002 — Push sans lancement visible de la construction

**Statut au 1er janvier 2027.** Les [quatre dernières livraisons](../repositories.md#publications-automatiques) ont abouti sur des événements `push`, en DEV puis en MAIN. Les huit empreintes GHCR concordent avec les images déployées. La cause des premiers lancements manquants reste à établir.

## Contexte et symptômes

Le [journal à 21 h 23, 21 h 30 et 21 h 38 UTC](../migration/worklog.md) relève des pushes sans exécution Actions visible sur les nouveaux dépôts CAP et Actif. Le phénomène s’est reproduit sur Actif DEV à la révision `e036c78`. Aucune erreur de compilation n’est associée à un run absent.

En l’absence d’une nouvelle promotion, Argo CD peut rester `Synced` et `Healthy` sur les anciennes images. La révision de code seule ne prouve donc pas la version servie.

## Hypothèses et investigation

Vérifier la branche, le type d’événement, l’état du workflow et les droits des jobs. Un commit plus récent peut aussi faire sortir le job de promotion en succès sans mise à jour. Aucun de ces mécanismes n’a été identifié comme cause certaine des lancements manquants. Le refus de clé [INCIDENT-0001](INCIDENT-0001-cles-github.md) portait sur une autre opération.

Avec Git, GitHub CLI et le [contexte de la Commission](README.md#contrôles-communs), choisir `app=site-cap` ou `app=site-actif`. Pour MAIN, choisir `branch=main` et `stage=main` ensemble.

```bash
app=site-cap
branch=develop
stage=dev
repo="Commission-Web-FPMs/$app"
gh workflow view build.yml -R "$repo" --ref "$branch"
gh run list -R "$repo" --workflow build.yml --branch "$branch" --limit 5 \
  --json databaseId,headSha,event,status,conclusion
git ls-remote "https://github.com/$repo.git" "refs/heads/$branch" "refs/heads/images-$branch"
git ls-remote "https://github.com/$repo-deployment.git" "refs/heads/$branch"
gh api "repos/$repo/contents/image.yaml?ref=images-$branch" -H 'Accept: application/vnd.github.raw+json'
kincident -n argocd get application "$app-$stage" \
  -o jsonpath='{.status.sync.revisions}{" "}{.status.health.status}{"\n"}'
kincident -n "$app-$stage" get pods \
  -o custom-columns='READY:.status.containerStatuses[*].ready,IMAGE:.spec.containers[*].image,ID:.status.containerStatuses[*].imageID'
```

Comparer le SHA du code au champ `image.tag`, les deux commits Git du chart et des images aux deux révisions Argo, puis les empreintes des conteneurs aux images publiées. Un passage de synchronisation en cours peut se terminer sans intervention, comme sur CAP à 21 h 48. Éviter les relances concurrentes.

## Mesure temporaire et validation

Le push initial n’a pas suffi. Après contrôle de l’absence de run actif sur la branche et autorisation de publier, déclencher `gh workflow run build.yml -R "$repo" --ref "$branch"`. **Une promotion peut redémarrer les pods et interrompre le backend.** Vérifier les étapes de test, construction et promotion avant les contrôles de routage.

Les runs `53040191697`, `53040196893`, `53040230072` et `53040235021` ont réussi pour les deux premières versions de CAP et Actif. La version CAP mobile [b4a070c](https://github.com/Commission-Web-FPMs/site-cap/commit/b4a070ccd5ac224ac047f1537987d1ef2d13d069) a aussi été déclenchée manuellement avec [53042232966](https://github.com/Commission-Web-FPMs/site-cap/actions/runs/53042232966).

Au point de contrôle de 21 h 57 UTC, les quatre lancements manuels suivants ont réussi. L’équipe a constaté des déclenchements automatiques sur Site Fédé. Elle n’en a observé aucun sur CAP et Actif pendant cette campagne.

| Code | DEV | MAIN |
| --- | --- | --- |
| [Actif 0e2d41b](https://github.com/Commission-Web-FPMs/site-actif/commit/0e2d41b56e48dedaea7392e6f9cb5bbc6545c8de) | [53042949487](https://github.com/Commission-Web-FPMs/site-actif/actions/runs/53042949487) | [53043492129](https://github.com/Commission-Web-FPMs/site-actif/actions/runs/53043492129) |
| [CAP f19c0ba](https://github.com/Commission-Web-FPMs/site-cap/commit/f19c0baf82c68e25abec9cd607e156fb57cea875) | [53043760461](https://github.com/Commission-Web-FPMs/site-cap/actions/runs/53043760461) | [53044400730](https://github.com/Commission-Web-FPMs/site-cap/actions/runs/53044400730) |

Le [contrôle du prix sur CAP](INCIDENT-0008-prix-cap.md) distingue la réussite de ces deux workflows et les résultats effectivement observés sur les sites.

## Prévention et retour arrière

À chaque livraison, vérifier l’événement et l’heure du lancement. Un succès de `workflow_dispatch` ne valide pas le déclencheur `push`. Si le nouveau couple d’images régresse, suspendre les promotions, rétablir par un nouveau commit le dernier `image.yaml` compatible avec le schéma et contrôler les deux images après synchronisation.

Les workflows [CAP](https://github.com/Commission-Web-FPMs/site-cap/blob/develop/.github/workflows/build.yml) et [Actif](https://github.com/Commission-Web-FPMs/site-actif/blob/develop/.github/workflows/build.yml) sont associés au [lot GitOps 0ed9fe5](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/0ed9fe501cef6d1cfd629d821111733eb7125992). Aucune correction permanente du déclencheur n’est démontrée.
