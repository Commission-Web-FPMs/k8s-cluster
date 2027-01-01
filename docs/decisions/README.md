# Décisions d'architecture de la migration

Décisions du 31 décembre 2026. Elles s'appliquent aux environnements de
[recette](../environments.md). Pour la production, consulter aussi les
[conditions de bascule](../migration/goal.md#18-basculement-définitif-en-production).

## ADR 01 · Conserver le cluster et séparer les environnements

**Contexte.** Carte Fédé est déjà servie par le Gateway et Argo CD. Les VM
CAP et Actif continuent à recevoir des écritures. Chaque nouvelle version
doit être testable sur une adresse stable.

**Options.** Une seule installation par site économiserait des ressources
mais partagerait les tests et les données de recette. Un nouveau cluster
permettrait une isolation physique au prix d'un second plan de contrôle
et d'une deuxième chaîne de déploiement.

**Décision.** Réutiliser k0s, Traefik, Gateway API et Argo CD. Déployer un
namespace et une route par environnement, avec identifiants, base et client
OIDC propres si nécessaires. Conserver les noms existants de Carte et de la
vitrine. Pour CAP et Actif, protéger MAIN au niveau du proxy, en plus du
contrôle de l'application. Laisser en DEV les données publiques filtrées et
les comptes de test.

**Conséquences et révision.** Les défaillances d'un nœud, du stockage,
du contrôleur ou de l'identité restent partagées. Revoir la capacité et
le placement avant toute charge supplémentaire, puis reconsidérer la
séparation physique si une panne commune dépasse la tolérance métier.

## ADR 02 · Distinguer provenance privée et livraison publique

**Contexte.** Les historiques et les fichiers montés diffèrent. Les arbres
des VM contiennent des données personnelles et des secrets. La Commission
a confirmé le droit de diffuser les versions assainies de CAP et Actif.

**Options.** Un miroir public conserverait les anciens commits mais exposerait
les données. Des images privées protègeraient l'accès au code, avec une clé
de lecture supplémentaire sur chaque environnement.

**Décision.** Conserver les sources originales et leur historique chiffrés
hors GitHub. Publier un nouvel arbre relu pour chaque application et un
chart distinct dans l'organisation. Garder les documents et médias exclus
de Site Fédé hors des dépôts. Ne publier que les secrets scellés autorisés.

**Conséquences et révision.** Les anciens identifiants de commit ne sont
pas des parents des nouvelles versions publiques. Garder une preuve
privée de provenance. Réexaminer chaque ajout d'archive, de média ou de
licence et suspendre toute diffusion en cas de doute.

## ADR 03 · Promouvoir une paire d'images identifiée

**Contexte.** CAP et Actif ont chacun un frontend et une API. Le jeton
GitHub Actions d'un dépôt ne doit pas écrire dans les autres dépôts.

**Options.** Un tag flottant masque la version servie. Une clé d'écriture
interdépôts ajoute un secret durable. La promotion d'un fichier de valeurs
dans le dépôt source permet un historique par environnement.

**Décision.** Pour ces deux sites, valider le code, construire les images,
enregistrer leurs deux empreintes ensemble sur `images-develop` ou
`images-main` et les lire avec le chart dans l'ApplicationSet. Les charts
et le dépôt du cluster restent sous contrôle de la Commission. Conserver
les circuits déjà actifs de Carte et Site Fédé.

**Conséquences et révision.** Un commit source seul ne prouve pas une
mise en service. Comparer les exécutions, les valeurs, le chart, les pods
et les réponses HTTPS. Sur anomalie de déclenchement, vérifier le SHA
avant tout lancement manuel. Réévaluer le mécanisme si des promotions
concurrentes ou la conservation des images compromettent un retour arrière.

## ADR 04 · Séparer identité et droits métier

**Contexte.** Des adresses se répètent dans plusieurs logiciels. Les rôles
et les identifiants historiques conditionnent l'accès aux cartes, alertes
et commandes.

**Options.** Une fusion automatique par email serait simple mais risquerait
une attribution erronée. Créer une personne par application multiplie les
comptes. Faire circuler une clé d'administration dans le navigateur donnerait
à chaque porteur les pouvoirs du compte technique.

**Décision.** Garder Authentik comme autorité d'identité, le couple exact
`iss` et `sub` du fournisseur comme référence et les clés métier locales
comme pivots des données. Requérir une preuve de propriété et une revue
des privilèges avant raccordement réel. Séparer chaque fournisseur, sa
liste de retours et son secret. Pour toute délégation future, limiter
l'action et la cible côté serveur et consigner le décideur.

**Conséquences et révision.** Les copies ne donnent aucun accès humain
par inférence. Vérifier de nouveau les couples à tout changement de
fournisseur ou de mode de sujet. Le [rapport de revue](../identity-migration.md)
ne vaut pas décision d'habilitation.

## ADR 05 · Conserver les moteurs et tester sur des copies

**Contexte.** Les commandes CAP dépendent de PostgreSQL, de documents
JSON et de fichiers. Actif utilise MySQL et le suivi de postes continue
pendant l'export.

**Options.** Une conversion générale de MySQL réduirait le nombre de
moteurs mais modifierait simultanément les requêtes, les collations et la
réplication. Restaurer par-dessus une base existante empêcherait d'isoler
les écarts et risquerait d'écraser des écritures.

**Décision.** Restaurer CAP dans une base CNPG distincte, isoler les
documents et fichiers, conserver MySQL 8.0.44 pour Actif. Garder des
[archives chiffrées](../backup-restore.md) et rejouer les restaurations
hors production. Limiter les comptes MAIN de recette à la lecture.

**Conséquences et révision.** Le stockage local MySQL et les fichiers
restent dépendants d'un nœud. Les sauvegardes ponctuelles ne couvrent
pas les écritures ultérieures. Revoir la redondance, la conservation
hors site et la restauration par un second opérateur avant la production.

## ADR 06 · Conserver un seul système d'écriture pendant la transition

**Contexte.** Les URL historiques reçoivent toujours des requêtes. Les
instantanés des applications n'ont pas été pris simultanément.

**Options.** Une double écriture réduirait l'arrêt apparent mais obligerait
à résoudre les conflits et les effets externes en double. Un remplacement
immédiat du routage risquerait de perdre le delta depuis la sauvegarde.

**Décision.** Conserver les systèmes historiques, valider les nouvelles URL
et effectuer une synchronisation finale sous gel autorisé, application par
application. Vérifier les lecteurs avant de déplacer le trafic. N'activer
qu'un seul collecteur et une seule chaîne d'envoi.

**Conséquences et révision.** Prévoir une fenêtre annoncée. Avant la première
écriture, un retour de routage peut suffire. Après la première écriture,
préserver les deux états et faire réconcilier le delta avant de rouvrir.
Revoir cette décision si la durée du gel mesurée devient inacceptable.
