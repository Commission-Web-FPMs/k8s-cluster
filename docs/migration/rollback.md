# Migration, validation et retour arrière

## Décider si la bascule est possible

Un responsable métier et un opérateur consignent dans le registre privé le
site, les approbations, les versions, les preuves, l'heure de gel, le dernier
identifiant par flux et le responsable du retour. Aucune bascule de domaine,
de proxy, de compte ou d'écriture n'est autorisée par le seul fait que cette
procédure existe. Les [URL de validation](../environments.md) et les systèmes
historiques doivent rester disponibles séparément.

1. Relever les sources de vérité et les [versions réellement actives](../handover/current-state.md).
   Tester la restauration avec un deuxième opérateur. Examiner les écarts
   de données, l'accès aux pièces et les comptes de service. Préserver les
   secrets au coffre. Tester l'ancienne version avec le schéma cible isolé.
2. Vérifier la capacité du cluster pendant une synchronisation complète et
   sous charge. Aucun renouvellement de bail manquant, redémarrage inexpliqué,
   échec de sonde ou endpoint vide. Exiger une solution de reprise pour les
   données locales. La [perte d'un nœud](../incidents/INCIDENT-0011-noeuds.md)
   a déjà interrompu la recette et l'accès à la base partagée.
3. Vérifier les parcours anonymes, membre, personnel autorisé et rôle refusé
   sur la cible. Revalider les [identités](../identity-migration.md) sur la
   dernière capture. Pour une vitrine, contrôler contenu, liens, médias,
   accessibilité, mobile et référencement. Relever toute absence autorisée.
4. **Après accord de gel**, fermer les écritures à la source, y compris les
   imports asynchrones. Confirmer l'arrêt des files, relever les derniers
   événements et exporter de nouveau bases et fichiers ensemble.
   Restaurer sur des destinations neuves. Comparer les totaux, les clés,
   les rôles, les relations, les sommes métier et les octets. Laisser la
   cible en lecture seule et les envois désactivés.
5. **Après accord de routage**, appliquer la configuration approuvée du
   domaine, du certificat, du proxy et des retours OIDC. Conserver la
   configuration précédente, les TTL et l'origine exacte. Contrôler les
   liens depuis le réseau interne et externe. En cas d'échec, rétablir les
   paramètres précédents, vérifier l'ancienne version et clore le gel.
6. **Après accord d'ouverture**, activer un seul écrivain, un seul collecteur
   et une seule chaîne d'envoi. Vérifier l'accès aux anciennes données et
   une transaction approuvée de bout en bout. Surveiller les erreurs,
   doublons et délais. Garder les anciennes VM et les sauvegardes. Une
   autorisation de mise en service ne permet pas de les retirer.

## Points de contrôle par site

| Site | Validation avant ouverture | Retour spécifique |
| --- | --- | --- |
| [Carte Fédé](../applications/carte-fede.md) | La base active est déjà sur le cluster. Contrôler les UUID des titulaires, demandes, rôles, vérificateurs de mot de passe, retour OIDC et groupes. | Revenir à la révision applicative et à son client validés avec la base active compatible. L'ancien volume de VM est plus ancien. Ne pas s'en servir comme primaire. Rapprocher séparément les cartes éditées, renouvelées et invalidées. |
| [Site Fédé](../applications/site-fede.md) | Comparer les routes, les 32 pages par hôte, les neuf PDF, les alias, l'indexation et les URL canoniques. Garder les documents et médias exclus hors GitHub. | Rétablir l'origine Vercel précédente avec son déploiement identifié. Rejouer les liens et sondes. Conserver les changements de contenu arrivés pendant la fenêtre en vue d'une réconciliation. |
| [CAP](../applications/site-cap.md) | Rapprocher adhésions, commandes, montants, statuts, lignes, JSON et fichiers publics ou protégés. Résoudre le prix absent. Contrôler création, vérification, QR et administration sur copie inscriptible isolée. | Réconcilier par identifiant de commande et de ligne, mouvements de stock, paiements et références de fichiers. Vérifier les contrôles d'accès aux pièces et éviter une nouvelle notification ou validation d'une commande déjà traitée. |
| [Actif](../applications/site-actif.md) | Retirer le relais vers l'origine historique avant changement de domaine. Tester le nouveau collecteur sur données isolées, ses limites de temps, les sessions ouvertes, les alertes et la file d'envoi. | Isoler le nouveau collecteur. Intégrer le delta des événements, réconcilier les sessions ouvertes, les abonnements et l'état le plus récent par poste. Reprendre un seul collecteur depuis le dernier point validé. |

## Restaurer une base et ses fichiers

Prérequis et commandes complètes dans [les sauvegardes](../backup-restore.md#répéter-sans-joindre-les-services-publics)
et [les répétitions](rehearsal.md#reproduire-sur-des-copies). Un essai
crée des ressources temporaires et consomme de la mémoire. Lancer un seul
essai à la fois sur un environnement sain. Définir les chemins privés d'un
lot de confiance. Vérifier les empreintes des fichiers chiffrés depuis
leur répertoire avant toute relecture.

```bash
set -euo pipefail
(cd "$SOURCES" && shasum -a 256 -c ./*.age.sha256)
python3 -B scripts/restore/archives.py restore "$CARTE_VM_DUMP" --identity "$AGE_IDENTITY"
python3 -B scripts/rehearsal/rehearse.py cap --backend "$CAP_DIGEST" \
  --identity "$AGE_IDENTITY" --dump "$SOURCES"/cap-pg-*.age --files "$SOURCES"/cap-files-*.age
python3 -B scripts/rehearsal/rehearse.py actif --backend "$ACTIF_DIGEST" \
  --identity "$AGE_IDENTITY" --dump "$SOURCES"/actif-mysql-*.age
```

Le rapport de comparaison restaure également la base Authentik, les bases
Carte et les archives de fichiers Actif. Comparer au manifeste du lot.
Pour CAP, contrôler les répertoires autorisés, les références du catalogue,
les permissions et chaque fichier hors catalogue. Pour Actif, contrôler
chaque table, l'ordre des événements et les sessions. Si une relation ou
une empreinte diffère, conserver la destination à part et recommencer sur
une autre copie vérifiée. Ne jamais écraser l'état de référence.

## Restaurer une version applicative

Pour CAP ou Actif, charger les [variables d'exploitation](../runbooks/README.md).
Choisir dans le journal une **paire** de digests dont la présence dans
GHCR, les permissions et la compatibilité avec la base sont vérifiées.
Les commandes suivantes préparent un nouveau commit dans un clone privé
isolé. Vérifier au préalable que la dernière livraison est terminée.

```bash
WORK=$(mktemp -d)
git clone --branch "images-$BRANCH" --single-branch "https://github.com/$ORG/$APP.git" "$WORK/images"
git -C "$WORK/images" log -5 --oneline -- image.yaml
git -C "$WORK/images" merge-base --is-ancestor "$GOOD_IMAGES" HEAD
git -C "$WORK/images" restore --source="$GOOD_IMAGES" -- image.yaml
git -C "$WORK/images" diff -- image.yaml
helm template "$NS" "$CHART_DIR" -n "$NS" -f "$WORK/images/image.yaml" \
  --set-string hostname="$HOST" | commission_kube -n "$NS" apply --dry-run=server -f -
git -C "$WORK/images" add image.yaml
git -C "$WORK/images" commit -m "Restore verified images for $NS"
```

Avec l'autorisation de livraison, `git -C "$WORK/images" push origin "HEAD:images-$BRANCH"`
**redéploie les images et peut interrompre les demandes**. Sur refus, vérifier
les changements concurrents. Ne jamais forcer le push. Pour Carte et la
vitrine, corriger la référence d'image dans la branche du chart. Si le
défaut vient du chart, rétablir le changement ciblé dans son propre dépôt.
Contrôler le rendu, la réconciliation, les versions et les tests HTTPS.
Une nouvelle promotion remplacera la référence de repli.

## Après une écriture sur la nouvelle cible

Geler les deux côtés avec accord. Sauvegarder leurs bases, leurs fichiers et
le journal des changements. Définir le delta depuis la borne de gel initiale,
y compris les suppressions logiques, les traitements en attente, les envois
et les paiements. Pour chaque objet, distinguer création, modification
unique et conflit. Faire arbitrer les conflits et les privilèges. Tester
l'intégration sur une copie de la destination de repli puis la rejouer
une seconde fois pour prouver qu'elle ne crée aucun doublon.

Comparer les résultats métier et obtenir l'accord avant toute réintégration
réelle. Garder l'accès en lecture seule si un écart reste inexpliqué. Pour
un lien d'identité invalide, préserver les deux profils et faire corriger
le lien sur preuve. Ne jamais restaurer globalement Authentik pour annuler
un lien individuel. Rouvrir l'écrivain retenu puis vérifier les quatre
sites et les sessions. Archiver la décision et les preuves hors Git.
