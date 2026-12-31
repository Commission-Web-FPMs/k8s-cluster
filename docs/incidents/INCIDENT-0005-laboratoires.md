# INCIDENT-0005 — Refus de création du pod de répétition

**Statut au 31 décembre 2026 à 21 h 34 UTC.** Les conversions CAP et Actif ont abouti dans des laboratoires éphémères. Aucune identité de production n’a été rattachée.

## Contexte et symptôme

La Commission répétait les imports des archives de 21 h 09 UTC avec les images backend de recette. Le pod devait contenir le moteur de base et le backend, sans accès réseau ni jeton d’API. Kubernetes a refusé la création **avant le chargement des données**. Le [rapport de répétition](../migration/rehearsal.md#reproduire-sur-des-copies) conserve le motif. Aucun texte supplémentaire d’erreur n’est attesté.

## Tentative échouée et cause

Le rendu local de kubectl avait renseigné `metadata.namespace=default`. Cibler le namespace de laboratoire par l’option `-n` ne corrigeait pas cette valeur explicite du manifeste. Le rejet précédait tout appel à PostgreSQL ou MySQL. Changer les données ou les droits SQL n’aurait pas traité cette cause.

## Correction

Le [constructeur du laboratoire](../../scripts/rehearsal/pod.py) génère un nom `rehearse-<application>-*` et l’écrit dans `metadata.namespace` avant la création. Il pose une NetworkPolicy de refus par défaut, crée le pod dans le même namespace, utilise un socket Unix entre les deux conteneurs et demande le retrait du laboratoire dans le bloc de sortie.

## Validation et reproduction

Le 31 décembre à 21 h 31 et 21 h 32, CAP `5e46e22` et Actif `b057949` ont terminé leurs conversions. Actif a été rejoué à 21 h 34 avec `e036c78`. PostgreSQL 18.6 conserve les cinq tables CAP de PostgreSQL 15 et les 2 900 lignes d’origine. Les six tables historiques sous MySQL 8.0.44 conservent leurs 8 934 lignes et leurs empreintes agrégées. Le rejeu des conversions n’a modifié aucune ligne historique.

Pour reproduire, utiliser le [contexte commun](README.md#contrôles-communs), Python 3.11 ou supérieur, les chemins privés d’une seule campagne et les digests de la [répétition vérifiée](../migration/rehearsal.md). Contrôler les capacités. **Ces commandes créent puis suppriment chacune un namespace de laboratoire.** Les réserver à une répétition autorisée.

```bash
kincident top nodes
python3 -B scripts/rehearsal/rehearse.py cap --backend "$CAP_DIGEST" \
  --identity "$AGE_IDENTITY" --dump "$SOURCES"/cap-pg-*.age --files "$SOURCES"/cap-files-*.age
python3 -B scripts/rehearsal/rehearse.py actif --backend "$ACTIF_DIGEST" \
  --identity "$AGE_IDENTITY" --dump "$SOURCES"/actif-mysql-*.age
kincident get namespaces -o name | grep 'namespace/rehearse-' || true
```

## Prévention et reprise

Vérifier le namespace du manifeste rendu avant toute création puis l’absence du namespace de l’essai après sortie. En cas d’interruption, confirmer l’appartenance et le contenu du laboratoire avant toute suppression autorisée. Reprendre sur une nouvelle copie privée. Ne pas relancer dans `default`, DEV ou MAIN. Cette répétition n’a pas testé le routage public, la reprise de service ou le gel des VM.

## Commits associés

[5367ce1](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/5367ce125573d1d291fe4ace49cff06a473ff5ff) contient les outils de restauration initiale. [6e2e5ce](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/6e2e5ceccc0b928ac6d3d4f0e940ed5d3d0ec9b8) consigne les répétitions applicatives et le choix explicite du namespace.
