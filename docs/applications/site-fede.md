# Site Fédé

La vitrine de la Fédération publie les pages des cercles, commissions et événements ainsi que les procès-verbaux. Astro, React et Tailwind génèrent les pages statiques. Les consulter ne demande ni compte ni accès à une base de données. Le dépôt ne contient pas de backend, de téléversement, ni de tâche planifiée. Le lien d’adhésion renvoie vers Carte Fédé, qui gère sa propre authentification.

## Publication et domaines

État du 31 décembre 2026, en UTC. Les images se trouvent sous `ghcr.io/commission-web-fpms/site-fede`. Le tag est le SHA applicatif complet.

| Environnement | URL | Branche et namespace Argo CD | Code / chart |
| --- | --- | --- | --- |
| DEV | [fede-develop](https://fede-develop.web.magellan.fpms.ac.be/) | `develop` · `site-fede-develop` | [1947af0](https://github.com/Commission-Web-FPMs/site-fede/commit/1947af07f93c9baecd85b5ffb180f28060f27dd1) / [c82a55c](https://github.com/Commission-Web-FPMs/site-fede-deployment/commit/c82a55cc623ed9a37f54c948bff3a67f9a76ac4f) |
| MAIN temporaire | [fede-main](https://fede-main.web.magellan.fpms.ac.be/) | `main` · `site-fede-main` | [92a6670](https://github.com/Commission-Web-FPMs/site-fede/commit/92a6670983536a5add92e6265bc6f9fef75cabdd) / [e452a64](https://github.com/Commission-Web-FPMs/site-fede-deployment/commit/e452a6416c6289232cbe3060649fc55885dea942) |
| Historique | [fede.fpms.ac.be](https://fede.fpms.ac.be/) | Vercel d’après les en-têtes HTTPS | Révision du domaine de production à confirmer dans Vercel |

Le [workflow de l’application](https://github.com/Commission-Web-FPMs/site-fede/blob/develop/.github/workflows/build.yml) exécute la compilation et les tests avec Node 22 dans Docker, publie sur GHCR et fait modifier `image.tag` par la GitHub App sur la même branche du [dépôt Helm](https://github.com/Commission-Web-FPMs/site-fede-deployment). Il utilise `GITHUB_TOKEN`, `DEPLOY_APP_CLIENT_ID` et `DEPLOY_APP_PRIVATE_KEY` dans GitHub Actions. Aucun secret applicatif n’est requis dans les pods.

`SITE_ORIGIN` détermine les URL canoniques, l’image Open Graph et les sitemaps de chaque hôte. Comme les images Docker portent le tag du commit, déployer un SHA distinct par branche, par exemple avec une fusion sans avance rapide. Les polices sont locales. Le site ne charge pas les statistiques Vercel. Il attend un clic pour charger une vidéo YouTube.

L’[ApplicationSet](../../manifests/projects/site-fede/application.yaml) suit uniquement `develop` et `main`. Il fournit le nom d’hôte, la règle HTTPRoute et le namespace. La Gateway publique de Traefik transmet au Service sur le port 80. Nginx écoute sur 8080, sans privilèges, avec un système de fichiers en lecture seule et un volume temporaire. Le ServiceAccount ne monte pas de jeton. La NetworkPolicy autorise les entrées de Traefik et interdit les sorties des pods. L’en-tête `X-Robots-Tag` demande aux moteurs de ne pas indexer les deux hôtes temporaires. Ces URL restent publiques.

## Retour à la présentation d’origine

La référence visuelle est la [vitrine avant migration](https://github.com/Commission-Web-FPMs/site-fede/tree/cb9098485de1210779b83fc02e5768a79a608535).
La composition du bandeau, la photo, les titres et les couleurs ont été
rétablis. Les adaptations mobiles, le clavier, les alias et les corrections
de contenu sont conservés. Les exclusions de médias ci-dessous restent en vigueur.

Les builds [DEV](https://github.com/Commission-Web-FPMs/site-fede/actions/runs/53045723085)
et [MAIN](https://github.com/Commission-Web-FPMs/site-fede/actions/runs/53050015143)
partagent le même arbre. Empreintes observées sur Kubernetes, respectivement
`bfb76d3cb190` et `0115abd366fd`. Chaque environnement utilise deux réplicas
sur deux nœuds distincts. Vérifier les EndpointSlices quand un nœud revient,
le conteneur peut être prêt avant que le pod reçoive du trafic.

Les 32 pages par hôte, les alias et le statut 404 ont été vérifiés en HTTPS.
Les 160 contrôles locaux par origine couvrent cinq largeurs de 320 à 1 440 px.
Les comparaisons à 1 024 et 1 440 px placent le titre et la photo aux mêmes
coordonnées que sur la référence. À 1 440 px, 0,19 % des pixels du bandeau
diffèrent. La compression des images et le rendu des polices peuvent varier.

## Recette initiale avant rétablissement du rendu

- Les [tests du site généré](https://github.com/Commission-Web-FPMs/site-fede/blob/develop/tests/site.test.mjs) vérifient les liens et ancres internes, les alias, les PV, les origines et les ressources tierces. Les deux compilations locales donnent zéro erreur, avertissement ou suggestion Astro. Les quatre tests passent sur chaque origine. Les 305 variantes d’images générées localement diffèrent des originaux et le contrôle n’y a détecté aucune balise EXIF. Le scan Gitleaks des modifications ne remonte aucun secret.
- [GitHub Actions DEV](https://github.com/Commission-Web-FPMs/site-fede/actions/runs/53042448431) et [GitHub Actions MAIN](https://github.com/Commission-Web-FPMs/site-fede/actions/runs/53042870598) ont publié les images. Les deux branches du chart ont passé `helm lint`, `helm template` et un contrôle client de kubectl avec les valeurs de l’ApplicationSet.
- À 21 h 45 UTC, les applications sont `Synced` et `Healthy`. Les routes sont `Accepted` avec `ResolvedRefs`. Les images observées sur les pods prêts sont `sha256:a3702bbbdd89f2ab8bf061865f296de538948b6ed6dbaa6bca5a77c83476f622` sur DEV et `sha256:5a0b727236781a06f46c0663367c8666c66e4f0e2f9de7c3d3beef8fb87dc62d` sur MAIN.
- Sur chaque hôte Kubernetes, 32 URL HTML, 9 PDF, le favicon, la licence Poppins, les deux sitemaps et `robots.txt` répondent en HTTPS avec un certificat valide. Les 9 PDF correspondent octet par octet aux fichiers du dépôt. Les liens depuis `/a-propos/` pointent bien vers `/pv/`. Nginx renvoie un 301 pour `/cercles` et `/houzeau`, avec ou sans slash final et en conservant les paramètres. L’image Open Graph de l’accueil est accessible. Un chemin inconnu renvoie 404.
- La comparaison des 32 pages des deux hôtes confirme que les textes, les liens, les chemins canoniques et les sources des images sont identiques, une fois le domaine remplacé. La page d’accueil historique a gardé le même SHA-256 avant et après la promotion sur MAIN.
- Pendant le passage de MAIN du port 80 au port 8080, le premier contrôle a rencontré des erreurs 502 sur l’hôte temporaire. Après le retrait de l’ancien pod, les deux contrôles successifs ont réussi. Lors d’un futur changement de port, prévoir une transition où la NetworkPolicy accepte les deux ports, puis retirer le précédent quand les EndpointSlices indiquent uniquement le nouveau port.
- La recette Chrome locale a couvert 32 pages à 320, 390, 844, 1 024 et 1 440 pixels. Sur chaque hôte, les tests couvrent les 32 pages à 390 et 1 440 pixels et cinq pages aux trois autres largeurs. Ces tests n’ont détecté aucun débordement horizontal ni chargement tiers initial. Ils vérifient l’ouverture du menu, sa fermeture avec Échap, le carrousel et le lien vers le GAME. Un lecteur simulé remplace YouTube après le clic.

## Contenu rapproché et points à valider avant bascule

Le domaine historique continue à répondre via Vercel. Le [dépôt amont](https://github.com/CommissionWebFPMsAdmin/site-fpms/tree/719abb4c041066fe9775a72bd21b13061d2667e2) porte un statut de déploiement Vercel réussi. [La comparaison initiale](https://github.com/Commission-Web-FPMs/site-fede/compare/cb9098485de1210779b83fc02e5768a79a608535...CommissionWebFPMsAdmin:719abb4c041066fe9775a72bd21b13061d2667e2) donne une base commune `821f855`, 10 commits propres à l’amont, 4 propres à l’ancien MAIN et 18 fichiers modifiés.

Le rapprochement reprend les informations publiques sur le Magellan, le 500, le GAME et les projets étudiants, ainsi que l’intitulé du GAME et la correction de la Revue. La Commission Historique propose son contact institutionnel. Trois ancres de locaux ont été réparées. Le Crasino et la Saint-Nic renvoient vers le cercle qui les organise. La salle PP et l’ISW restent mentionnés sans renvoyer vers des pages inexistantes.

1. Confirmer la révision active du domaine dans Vercel. Le statut GitHub seul ne prouve pas quelle révision sert ce domaine.
2. **Décision du 31 décembre 2026.** La Commission demande de conserver hors de GitHub le PV supplémentaire du 10 février 2026, les neuf médias et la liste nominative du comité historique. Ne pas les importer depuis l’amont. Aucun de ces neuf changements de médias n’a été repris. Un fichier est identique à une image régionale déjà présente dès le premier commit. L’ancienne composition du comité subsiste dans l’historique Git. Les neuf PDF déjà présents dans le dépôt officiel, le déploiement historique et les anciennes versions sont conservés.
3. Préparer l’origine canonique définitive, contrôler les redirections et le référencement, puis vérifier les modifications intervenues depuis la recette. Ne changer le domaine historique qu’après approbation explicite. Pendant le changement, suspendre les publications concurrentes.

## Reprise et diagnostic

Les sources et les médias sont versionnés. Il n’y a pas de volume métier. Pour chaque version candidate, conserver la paire de SHA et le digest d’image, puis vérifier dans DEV qu’une reconstruction depuis Git restitue les médias attendus. La conservation externe des dépôts et du déploiement Vercel reste à confirmer. Un test de reconstruction ne garantit pas la restauration d’une sauvegarde hors site.

En cas d’erreur, comparer successivement le dernier run Actions, `values.yaml` sur la branche concernée, la révision Argo CD, les conditions `Accepted` et `ResolvedRefs` de la route, le Pod Ready et son image. Utiliser uniquement le contexte du cluster de la Commission Web.

```sh
kubectl -n argocd get applications site-fede-develop site-fede-main
for branch in develop main
do
  kubectl -n "site-fede-${branch}" get deploy,pods,svc,httproutes,networkpolicies,endpointslices
  curl -fsSI "https://fede-${branch}.web.magellan.fpms.ac.be/"
  curl -fsSI "https://fede-${branch}.web.magellan.fpms.ac.be/cercles"
done
```

En cas de régression, restaurer par commit sur la branche concernée la version précédente du chart et son tag d’image. Vérifier le retour à l’état Synced et Healthy, puis refaire la recette HTTPS. Après une éventuelle bascule, conserver la version Vercel et les publications réalisées depuis, les réconcilier et faire approuver tout rétablissement du routage historique.
