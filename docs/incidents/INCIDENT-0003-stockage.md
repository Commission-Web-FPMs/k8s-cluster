# INCIDENT-0003 — Les volumes attendent des pods d’une vague ultérieure

**Statut au 31 décembre 2026 à 21 h 27 UTC.** Les quatre volumes de recette sont liés. La perte du nœud qui les héberge reste un risque commun.

## Contexte et impact

CAP et Actif utilisent chacun deux namespaces sur k0s `v1.36.4+k0s`. Les PVC `uploads` de CAP et `mysql` d’Actif utilisent la [classe comweb-validation-local](../../manifests/projects/validation/local.yaml) avec `WaitForFirstConsumer` et `Retain`. La synchronisation initiale ne progressait pas vers les consommateurs des volumes.

## Symptôme, investigation et cause

Le [journal de 21 h 27](../migration/worklog.md) documente un rafraîchissement Argo CD. Il a relancé la comparaison, mais les demandes de volume attendaient toujours leur premier consommateur. Les pods applicatifs devaient apparaître dans une vague ultérieure, bloquée par l’attente des PVC. Aucun défaut de capacité du provisionneur n’a été établi.

Avec le [contexte de lecture](README.md#contrôles-communs), vérifier la classe, le mode de liaison, les demandes et les contraintes de placement.

```bash
kincident get storageclass comweb-validation-local \
  -o custom-columns='MODE:.volumeBindingMode,RECLAIM:.reclaimPolicy,DRIVER:.provisioner'
for ns in site-cap-dev site-cap-main site-actif-dev site-actif-main; do
  kincident -n "$ns" get pvc,pod,job
  kincident -n "$ns" get events --field-selector involvedObject.kind=PersistentVolumeClaim \
    -o custom-columns='REASON:.reason,COUNT:.count'
done
```

Si un consommateur existe déjà, examiner aussi le quota, les nœuds disponibles et l’affinité du PV. Ne pas attribuer toute attente de PVC à cet incident.

## Intervention et validation

Quatre Jobs ponctuels `initial-storage-check`, sans réseau, ont monté les quatre demandes en lecture seule. Les quatre ont réussi. L’état est passé à `Bound`. Aucun volume de VM n’a été utilisé. Les quatre PV obtenus se trouvent sur le même nœud.

La correction versionnée ajoute un hook `Sync` nommé `validate-storage` en vague 0. Le conteneur BusyBox 1.38.0 teste le montage et sa lisibilité sous l’UID de l’application. Les hooks réussis sont supprimés automatiquement. Leur absence après la synchronisation est normale. Cette vérification ne démontre ni l’écriture ni une restauration après perte du nœud.

## Prévention et retour arrière

Lors d’une reconstruction, vérifier la liaison avant les services et relire le résultat du hook dans l’opération Argo. En cas d’échec, corriger la classe, le quota ou le placement par Git avant de poursuivre. Ne pas supprimer un PVC pour débloquer la synchronisation. **Un remplacement de stockage peut interrompre le service et isoler des données existantes.** Préserver les PV et valider une restauration indépendante avant migration. Si le hook lui-même régresse, annuler uniquement cette modification après avoir assuré la présence d’un consommateur compatible.

## Commits associés

[3bb12d0](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/3bb12d0ec0aea8528e787b8dfeb93b35f3008b6c) introduit les volumes. [5367ce1](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/5367ce125573d1d291fe4ace49cff06a473ff5ff) ajoute les hooks [CAP](../../manifests/projects/site-cap/base/storage-check.yaml) et [Actif](../../manifests/projects/site-actif/base/storage-check.yaml).
