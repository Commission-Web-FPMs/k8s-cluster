# INCIDENT-0010 — Validation des objets scellés CAP et Actif

**Statut au 31 décembre 2026 à 21 h 23 UTC.** Contrôleur identifié, objets vérifiés et périmètre de publication confirmé pour les deux recettes. Les contrôles restent nécessaires pour chaque nouveau lot.

## Contexte, symptômes et impact

Pendant la préparation des environnements DEV et MAIN temporaires, un mauvais nom de Service a empêché la première vérification des SealedSecrets. Le [journal de la préparation](../migration/worklog.md) conserve le motif sans reproduire la sortie brute. L’analyse des deux répertoires applicatifs a également produit douze alertes. La publication a été suspendue pour déterminer si des données en clair risquaient d’être exposées.

## Hypothèses et tentatives

Un service mal ciblé et un objet rejeté par le contrôleur nécessitent des traitements différents. L’échec initial ne démontre ni une clé invalide ni une corruption du contenu. Le [chart 2.19.3](../../manifests/sealed-secrets/application.yaml) porte le nom de release `sealed-secrets` mais fixe le nom du Service à `sealed-secrets-controller`. Le namespace est `sealed-secrets`.

La détection de chaînes ressemblant à des secrets a nécessité une seconde vérification, indépendante du nom du Service. Les douze alertes correspondaient aux champs `spec.encryptedData` des objets scellés. L’analyse du code des deux applications n’a relevé aucune alerte. Ces constats portent uniquement sur les fichiers examinés.

## Correction et contrôles

Avec le [contexte commun](README.md#contrôles-communs), kubeseal et Gitleaks, vérifier le Service et chaque objet du lot. Les commandes suivantes ne lisent pas les valeurs des Secrets Kubernetes. Garder les sorties détaillées hors des journaux publics.

```bash
kincident -n sealed-secrets get service sealed-secrets-controller
kincident -n argocd get application sealed-secrets
(
  for app in site-cap site-actif; do
    for sealed in manifests/projects/"$app"/*.sealed.yaml manifests/projects/"$app"/*/*.sealed.yaml; do
      test -f "$sealed" || continue
      kubeseal --kubeconfig "$KUBECONFIG" --context comweb-k8s-dev \
        --controller-namespace sealed-secrets --controller-name sealed-secrets-controller \
        --validate < "$sealed" || exit 1
    done
  done
)
gitleaks dir --redact manifests/projects/site-cap
gitleaks dir --redact manifests/projects/site-actif
```

Vérifier le code de sortie de chaque contrôle avant de continuer. Le contrôleur a validé le lot initial après correction de la cible. La publication a repris avec l’autorisation explicite de la Commission. La validation de déchiffrement ne démontre ni que les applications disposent des droits attendus, ni qu’elles utilisent les bonnes valeurs. Contrôler ensuite les conditions des objets, la disponibilité des pods et les sondes applicatives. Le [cas PostgreSQL](INCIDENT-0004-postgresql-cap.md) illustre la distinction.

## Prévention et retour arrière

Reprendre la [procédure de scellement](../secrets.md) avec le nom et le namespace finaux. Examiner chaque détection du lot courant. Éviter les exclusions globales du scanner et toute copie de clés ou de sortie déchiffrée dans Git. Si un objet échoue, interrompre la livraison et vérifier la destination avant de le sceller à nouveau. Si une valeur en clair a été exposée, arrêter sa diffusion et coordonner sa révocation puis sa rotation.

Une restauration d’anciennes valeurs ne convient que si les identifiants restent valides et intègres. **Une rotation peut interrompre les connexions.** Planifier le redémarrage des consommateurs et valider leur accès. Conserver le contrôleur et ses clés de reprise.

## Commits associés

[3bb12d0](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/3bb12d0ec0aea8528e787b8dfeb93b35f3008b6c) livre les objets de recette. [3c24091](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/3c2409158e1ea254c1bd31e8b57c31fc6801df78) ajoute les clients OIDC distincts. La [revue des dépôts](../repositories.md) précise les contrôles de publication.
