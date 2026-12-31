# INCIDENT-0008 — Prix absent dans le catalogue public CAP

**Statut au 31 décembre 2026 à 21 h 57 UTC.** Donnée conservée et affichage corrigé sur DEV. Les deux constructions de `f19c0ba` ont réussi. La vérification finale du chart MAIN reste à faire, ainsi que la confirmation du montant par le comité.

## Contexte, symptôme et impact

Le contrôle des données publiques à partir de 21 h 43 UTC a rencontré un prix vide sur « Coq Carolo », un article parmi 203. L’API historique renvoie une chaîne vide dans le champ `price`. L’article indique un stock disponible. Rien ne permet d’en déduire qu’il est gratuit.

Dans `b4a070c`, `Number("")` produit zéro côté interface. Le backend appliquait `float("")` à la création d’une commande, ce qui lève une exception. Il s’agit d’un risque déduit du code. Aucune commande réelle en échec ou facturation incorrecte n’a été constatée.

## Investigation et solutions écartées

La valeur est présente dans la réponse de la source avant conversion. Une perte de précision liée à la migration n’explique pas le champ vide. Écarter la conversion à zéro, l’attribution d’un prix par analogie et la suppression de l’article. Ne tester aucun achat sur la VM pour reproduire le problème.

Le [script DEV](../../scripts/review/catalogue.py) reconnaît ce cas précis. Il a relu 14 catégories, 203 articles et 203 images publiques. La [fiche CAP](../applications/site-cap.md#catalogue-public-dev) consigne les garde-fous et le contrôle de contenu. À 21 h 47, deux documents de démonstration ont été archivés puis remplacés sur DEV sans importer de comptes ni de demandes. Une deuxième application n’a changé aucun document. À 21 h 48, les 203 empreintes des images et les données de catalogue ont été relues en HTTPS.

## Correction et validation locale

[Le correctif f19c0ba](https://github.com/Commission-Web-FPMs/site-cap/commit/f19c0baf82c68e25abec9cd607e156fb57cea875) affiche « Prix à confirmer », retire l’ajout au panier pour ce prix et filtre les anciennes lignes de panier concernées. L’API vérifie la valeur décimale du catalogue avant de créer la commande. Un prix absent ou invalide renvoie **HTTP 409** avec « Prix à confirmer auprès du comité CAP. ». Un prix explicitement nul reste distinct d’un prix inconnu.

La suite locale du lot compte 14 tests réussis, dont `test_missing_price_does_not_create_order` et `test_review_blocks_writes_but_preserves_reads_and_logout`. La base du test utilise des données fictives. Pour reproduire depuis le dépôt applicatif au commit corrigé, utiliser un environnement Python 3.11 doté des dépendances du backend et sans connexion réelle.

```bash
(cd backend && unset CAP_TEST_DATABASE_URL && python -m unittest discover -s tests -v)
gh run list -R Commission-Web-FPMs/site-cap --workflow build.yml \
  --branch develop --limit 5 --json databaseId,headSha,event,conclusion
curl -fsS --max-time 12 https://cap-dev.web.magellan.fpms.ac.be/api/pins/ |
  jq '{articles:length,prix_absents:map(select(.price==""))|length}'
```

## Vérification de la livraison et retour arrière

La première paire contrôlée pour l’import était [b4a070c](https://github.com/Commission-Web-FPMs/site-cap/commit/b4a070ccd5ac224ac047f1537987d1ef2d13d069). Le correctif a ensuite été construit via `workflow_dispatch` en [DEV, 53043760461](https://github.com/Commission-Web-FPMs/site-cap/actions/runs/53043760461) et [MAIN, 53044400730](https://github.com/Commission-Web-FPMs/site-cap/actions/runs/53044400730). Les deux exécutions ont réussi.

Après redéploiement, Argo CD indiquait `Synced` et `Healthy` sur DEV. Le catalogue comptait toujours 203 articles et 14 catégories. Le navigateur a affiché « Prix à confirmer » pour « Coq Carolo ». Au même point de contrôle, le chart final de MAIN était en cours de livraison. Vérifier [les deux révisions et les images](INCIDENT-0002-promotions.md) puis relire l’article derrière la protection MAIN.

Avant correction métier de la source, conserver le décompte de 203 articles dont un sans prix. Vérifier le refus d’achat sur une base d’essai inscriptible. Une réponse 403 sous le gel général de MAIN ne teste pas le refus 409 du prix.

En cas de régression, conserver le catalogue et suspendre les réservations de l’article. **Un retour applicatif vers `b4a070c` réintroduirait le risque de faux prix et pourrait lever le gel de la copie MAIN.** Ne pas le promouvoir sur les données protégées. Garder cette copie isolée jusqu’à validation d’une paire d’images compatible, puis faire vérifier le tarif par le comité.
