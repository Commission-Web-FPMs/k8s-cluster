# Site Fédé

La vitrine de la Fédération publie les pages des cercles, commissions et événements ainsi que les statuts et procès-verbaux. Astro, React et Tailwind génèrent un site statique. Les pages sont publiques. Le code étudié n’a ni compte à migrer, ni backend, ni base, ni téléversement, ni tâche planifiée. Ajouter un écran Authentik empêcherait le public de consulter le site.

## Publication et domaines

État du 31 décembre 2026, en UTC. Les images se trouvent sous `ghcr.io/commission-web-fpms/site-fede`. Le tag est le SHA applicatif complet.

| Environnement | URL | Branche et namespace Argo CD | Code / chart |
| --- | --- | --- | --- |
| DEV | [fede-develop](https://fede-develop.web.magellan.fpms.ac.be/) | `develop` · `site-fede-develop` | [312d44e](https://github.com/Commission-Web-FPMs/site-fede/commit/312d44e9a0c8c49eafc31d83e821e32a1e54e404) / [d4b7508](https://github.com/Commission-Web-FPMs/site-fede-deployment/commit/d4b75080a05c98e5e6401358cbb48901c091b12c) |
| MAIN temporaire | [fede-main](https://fede-main.web.magellan.fpms.ac.be/) | `main` · `site-fede-main` | [cb90984](https://github.com/Commission-Web-FPMs/site-fede/commit/cb9098485de1210779b83fc02e5768a79a608535) / [b56f272](https://github.com/Commission-Web-FPMs/site-fede-deployment/commit/b56f2729a5f8b084d5d0da43b6b26a959dae3e50) |
| Historique | [fede.fpms.ac.be](https://fede.fpms.ac.be/) | Vercel d’après les en-têtes HTTPS | Révision de production à confirmer dans Vercel |

Le [workflow de l’application](https://github.com/Commission-Web-FPMs/site-fede/blob/develop/.github/workflows/build.yml) lance le build Docker avec Node 22, publie sur GHCR et fait modifier `image.tag` par la GitHub App sur la même branche du [dépôt Helm](https://github.com/Commission-Web-FPMs/site-fede-deployment). Le workflow utilise `GITHUB_TOKEN`, `DEPLOY_APP_CLIENT_ID` et `DEPLOY_APP_PRIVATE_KEY` dans GitHub Actions. Aucun secret applicatif n’est requis dans les pods.

L’[ApplicationSet](../../manifests/projects/site-fede/application.yaml) fournit le nom d’hôte, la règle HTTPRoute et le namespace. La Gateway publique de Traefik transmet au Service sur le port 80. MAIN écoute sur 80, DEV sur 8080. [Le chart DEV](https://github.com/Commission-Web-FPMs/site-fede-deployment/commit/c7c75c3767ccde10a6ca7c97b14256f6201e848c) limite les entrées à Traefik et interdit les sorties des pods. Nginx tourne sans privilèges avec un système de fichiers en lecture seule et un volume temporaire pour ses fichiers de travail. Le ServiceAccount ne monte pas de jeton. L’en-tête `X-Robots-Tag` signale aux moteurs de ne pas indexer l’aperçu. Seul du contenu public peut y être déployé.

## Recette et écarts avant bascule

- DEV passe `SITE_PREVIEW=true` au build pour produire les URL canoniques et les sitemaps de l’aperçu, sans les statistiques Vercel. Le contrôle local sous Node 22 a généré 32 pages, 2 redirections et 9 PDF, avec 0 erreur et 3 suggestions Astro. Le chart a passé `helm lint`, `helm template` et la validation client de kubectl avec les valeurs de l’ApplicationSet.
- [GitHub Actions 53038692215](https://github.com/Commission-Web-FPMs/site-fede/actions/runs/53038692215) a publié le code DEV et mis à jour le chart. Les branches MAIN n’ont pas changé.
- À 21 h 11 UTC, les deux applications sont `Synced` et `Healthy`. Le nouveau pod DEV sert l’image `sha256:aa16795ec26094e6507d84fc641d9a12f9934e0ee13ddc7abaf311c5b5162f19`. Sur DEV, 34 URL HTML dont les deux redirections Astro, 9 PDF, le favicon, les deux sitemaps et `robots.txt` répondent en HTTPS avec un certificat valide. Les 9 PDF sont identiques aux sources. Les URL canoniques et les sitemaps ciblent DEV, l’image Open Graph de l’accueil est accessible. Le chemin inconnu testé renvoie bien 404.
- L’hôte historique et MAIN répondent en HTTPS avec un certificat valide. Les 32 fichiers HTML issus des pages et les 9 PDF du dépôt officiel répondent en 200 sur les deux hôtes. Les 9 PDF correspondent octet par octet à ceux du dépôt. Les alias `/cercles` et `/houzeau` répondent en 301 sur l’hôte historique et en 404 sur MAIN. Le PV ajouté le 10 novembre dans le dépôt d’origine répond en 200 sur l’hôte historique et en 404 sur MAIN.

## Rapprocher le contenu avant de changer de domaine

1. Confirmer dans Vercel la révision à préserver. Le dépôt officiel est un fork. [La comparaison](https://github.com/Commission-Web-FPMs/site-fede/compare/main...CommissionWebFPMsAdmin:master) au 31 décembre donne une base commune `821f855`, 10 commits propres au [dépôt amont](https://github.com/CommissionWebFPMsAdmin/site-fpms/tree/719abb4c041066fe9775a72bd21b13061d2667e2) et 4 propres à MAIN. Les modifications portent sur 18 fichiers, notamment les événements, les commissions, des photos et un nouveau PDF. Vérifier les droits de republication et la confidentialité des médias avant tout import. Conserver les sources et les historiques.
2. Comparer les nouvelles révisions dans un clone de travail. Examiner les changements par rapport à la base commune. Réconcilier d’abord dans DEV en préservant la CI, les URL de prévisualisation et tout travail concurrent. Aucun écrasement de branche. Contrôler les publications, les redirections, les liens, le sitemap et le contenu du dossier public. Comparer les PDF par somme SHA-256 hors Git.
3. Valider le rendu DEV, porter les changements revus sur MAIN et contrôler de nouveau les URL temporaires. Vérifier que les statistiques Vercel et les deux redirections fonctionnent avec Nginx ou adapter le build statique. Ne changer le domaine historique qu’après approbation explicite. Pendant le changement, suspendre les publications concurrentes.

## Reprise et diagnostic

Les sources et les médias sont versionnés. Il n’y a pas de volume métier. Pour chaque version candidate, conserver la paire de SHA et le digest d’image, puis vérifier dans DEV qu’une reconstruction depuis Git restitue les médias attendus. La conservation externe des dépôts et du déploiement Vercel reste à confirmer. Un test de reconstruction ne garantit pas la restauration d’une sauvegarde hors site.

En cas d’erreur, comparer successivement le dernier run Actions, `values.yaml` sur la branche concernée, la révision Argo CD, les conditions `Accepted` et `ResolvedRefs` de la route, le Pod Ready et son image. Utiliser uniquement le contexte du cluster de la Commission Web.

```sh
kubectl -n argocd get applications site-fede-develop site-fede-main
kubectl -n site-fede-develop get deploy,pods,svc,httproutes,networkpolicies
curl -fsSI https://fede-develop.web.magellan.fpms.ac.be/
```

En cas de régression, restaurer par commit sur la branche concernée la version précédente du chart et son tag d’image. Vérifier le retour à l’état Synced et Healthy, puis refaire la recette HTTPS. Après une éventuelle bascule, conserver la version Vercel et les publications réalisées depuis, les réconcilier et faire approuver tout rétablissement du routage historique.
