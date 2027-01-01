# Dépôts et chaîne de livraison

Tous les dépôts actifs se trouvent dans [Commission-Web-FPMs](https://github.com/Commission-Web-FPMs).
Les sources et les charts sont séparés. Les dépôts du cluster, de Carte Fédé et
de Site Fédé étaient publics avant migration. Les nouveaux dépôts ont été créés
privés puis rendus publics **vides** après confirmation du droit de diffusion
du code assaini et des images. Aucun secret opérationnel n'a été transmis à Actions.

| Projet | Code | Chart | Référence de la première recette |
|---|---|---|---|
| Carte Fédé | [carte-fede](https://github.com/Commission-Web-FPMs/carte-fede) | [carte-fede-deployment](https://github.com/Commission-Web-FPMs/carte-fede-deployment) | [État](handover/current-state.md) |
| Vitrine | [site-fede](https://github.com/Commission-Web-FPMs/site-fede) | [site-fede-deployment](https://github.com/Commission-Web-FPMs/site-fede-deployment) | [Contrôles](applications/site-fede.md) |
| CAP | [site-cap](https://github.com/Commission-Web-FPMs/site-cap) | [site-cap-deployment](https://github.com/Commission-Web-FPMs/site-cap-deployment) | code 5e46e22, chart 385a281 |
| Actif | [site-actif](https://github.com/Commission-Web-FPMs/site-actif) | [site-actif-deployment](https://github.com/Commission-Web-FPMs/site-actif-deployment) | code b057949, chart 3d5caa6 |

## Publications automatiques

Le 1er janvier, les quatre pushes sur les branches de livraison ont produit
un événement `push`, vérifié les fichiers et les tests, publié les deux
images et mis à jour les empreintes. Argo CD a déployé chaque paire.
Les révisions DEV et MAIN désignent les commits de la branche portant les
empreintes dans le dépôt de code. Les liens ouvrent les exécutions de la CI.

| Projet | Code | DEV | MAIN de recette |
| --- | --- | --- | --- |
| CAP | `289da52` | [b694915](https://github.com/Commission-Web-FPMs/site-cap/actions/runs/53063212183) | [eb7e1d7](https://github.com/Commission-Web-FPMs/site-cap/actions/runs/53063753316) |
| Actif | `73b8634` | [80a6ae5](https://github.com/Commission-Web-FPMs/site-actif/actions/runs/53064205451) | [aff9e16](https://github.com/Commission-Web-FPMs/site-actif/actions/runs/53064771283) |

Les autres branches de travail exécutent les contrôles sans publication
d’images. Pour éviter une fuite avant le passage en CI, exécuter localement
`python3 -B .github/review_files.py` sur l’index de chaque dépôt applicatif,
puis `python3 -B .github/review_files.py --since origin/develop` sur les commits
de la branche issue de develop. La CI seule arrive après le push.

## Origines et séparation des données

CAP reprend le code de [site-cap](https://github.com/theau-pauwels/site-cap)
à la révision de la VM f5b8fec, les cinq modifications locales de code
et les adaptations SSO. La différence avec 722f7d1 sur main était documentaire.
Actif reprend le code réellement monté de dashboard-mag à la révision 7d4888f
avec ses changements locaux. Le distant privé ne répond pas avec les droits
de la session. La copie de la VM fait foi pour ce lot.

Les anciens arbres contiennent des données métier, des sauvegardes et des
configurations locales. La demande d'assainissement impose de démarrer deux
historiques publics propres. Les archives privées conservent les répertoires
Git des VM et un bundle de CAP. Les dépôts d'origine sont inchangés. Pour Actif
il reste à comparer les références avec le propriétaire du distant, y compris
les éventuelles releases non présentes sur la VM. Ne jamais pousser un miroir
brut. Les tests utilisent des personnes fictives et des bases jetables.

## Contrôles de publication du 31 décembre 2026

- Export explicite du code, sans dumps, fichiers de configuration locaux,
  données JSON métier, répertoires de téléversement, journaux ou dépendances
  installées. Actif conserve un script SQL de structure, sans lignes métier.
- Inspection des chemins, domaines, contacts, métadonnées des images et motifs
  de secrets. Les exemples de tests ne représentent pas des membres.
  Gitleaks 8.30.1 en mode expurgé sur les exports et historiques publiés,
  sans alerte. Ces contrôles ne prouvent pas l'absence de toute information sensible.
- Sur neuf dépôts, aucun collaborateur externe ni équipe directement affectée
  lors du contrôle API. Droit de base de l'organisation en lecture. Pas de
  modification des droits globaux. Les clés de déploiement sont désactivées
  pour les nouveaux dépôts. Les droits effectifs des applications et les
  politiques d'organisation doivent être revus par le responsable GitHub.

## Livraison CAP et Actif

GitHub Actions teste chaque branche main et develop, publie deux images GHCR,
puis inscrit leurs empreintes dans image.yaml sur images-main ou images-develop
du même dépôt. Le job qui écrit ne construit ni n'exécute le code du projet.
Aucun secret d'écriture inter-dépôts. Le chart lit ce fichier via la seconde
source Argo CD. Les deux empreintes et le SHA applicatif sont obligatoires.
Un échec de construction ne promeut aucune image. En cas d'incident, rétablir
par commit le fichier image.yaml précédent après contrôle de compatibilité
avec la base. Une livraison ultérieure le remplacera.

Chaque changement de ressources de cluster passe dans manifests du dépôt
k8s-cluster. Une mise à jour de la configuration de recette ne bascule aucun
domaine historique.
