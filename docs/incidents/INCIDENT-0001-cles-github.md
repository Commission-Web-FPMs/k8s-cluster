# INCIDENT-0001 — GitHub refuse la clé de déploiement

**Statut au 31 décembre 2026, 21 h 35 UTC.** Livraison opérationnelle par deux sources Argo CD. La restriction de l’organisation reste active.

## Contexte et impact

Le [journal de 21 h 23](../migration/worklog.md) signale une réponse **HTTP 422** lors de la création d’une clé de déploiement. La Commission préparait les branches `develop` et `main` des nouveaux dépôts CAP et Actif. Le workflow devait publier la référence de deux images dans un second dépôt. Aucun domaine historique n’a été basculé.

## Hypothèse, investigation et tentative échouée

Une erreur de clé et une restriction d’organisation pouvaient produire un refus. Le contrôle des [droits et dépôts](../repositories.md) a confirmé que les clés de déploiement étaient désactivées pour ces dépôts. Le seul statut HTTP n’aurait pas suffi à l’établir. La tentative de création n’a donc pas fourni de moyen d’écriture inter-dépôts. Aucune règle globale n’a été assouplie.

## Correction et validation

Le workflow publie les images dans GHCR. Un job distinct écrit `image.yaml` dans le dépôt applicatif sur `images-develop` ou `images-main`. Il vérifie la tête de branche et les deux empreintes SHA-256. Les branches de code restent intactes. L’[ApplicationSet](../../manifests/projects/validation/applications.yaml) d’Argo CD associe ce fichier au chart du dépôt de déploiement. Les AppProjects limitent chaque application à ses deux dépôts et à sa destination.

Quatre constructions ont abouti et huit empreintes GHCR ont été vérifiées anonymement. Les quatre rendus Helm ont passé les contrôles client puis la simulation serveur. À 21 h 35, les quatre applications étaient synchronisées et saines. Les tests réseau ont révélé un [incident indépendant](INCIDENT-0006-traefik.md).

## Contrôle et retour arrière

Avec GitHub CLI en lecture et le [contexte de la Commission](README.md#contrôles-communs), vérifier les deux sources de chaque environnement. Pour MAIN, remplacer `images-develop` par `images-main` et `-dev` par `-main`.

```bash
for app in site-cap site-actif; do
  gh api "repos/Commission-Web-FPMs/$app/contents/image.yaml?ref=images-develop" --jq .sha
  kincident -n argocd get application "$app-dev" \
    -o jsonpath='{.spec.sources[*].targetRevision}{" "}{.status.sync.revisions}{"\n"}'
done
```

Le SHA retourné par l’API de contenu identifie le fichier. Comparer les révisions d’Argo aux commits de branches avec la [procédure de promotion](INCIDENT-0002-promotions.md). Si une source est inaccessible, maintenir la paire d’images en service et rétablir les dernières références valides par Git. Une modification de l’ApplicationSet peut affecter les quatre recettes. Examiner le rendu de chacune avant publication.

## Prévention et références

Tester les permissions disponibles dès la création des dépôts. Préserver la séparation entre le job de build et celui de promotion. Un changement de chart ou de branche d’images requiert deux contrôles distincts.

- CAP, code `5e46e22`, chart `f78f30f` puis `385a281`. Actif, code `b057949`, chart `e486ce3` puis `3d5caa6`. Voir les [dépôts et la chaîne retenue](../repositories.md#livraison-cap-et-actif).
- [0ed9fe5](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/0ed9fe501cef6d1cfd629d821111733eb7125992) déclare les quatre Applications et leurs projets.
