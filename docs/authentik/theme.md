# Thème de connexion FPMs

## Périmètre

La source est [authentik-theme 0.2.0](https://github.com/Commission-Web-FPMs/authentik-theme/tree/1feb7cf4bd92ce4cbbbaf07356630b24c7d5513c).
Le paquet destiné à Authentik 2026.8.2 contient la feuille de style avec
ses fontes, les logos clair et sombre, le favicon, la licence et deux
modèles de courriel. Aucun JavaScript, mot de passe, compte ni client OIDC.
La marque reprend les couleurs et le blason de la Fédération des étudiants
FPMs. Le français est la langue par défaut, sans écraser un choix personnel.

Le titre de marque et le titre du parcours sont deux champs différents.
Un [essai sur une installation vierge](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53056358980)
a constaté le retour du titre natif entre deux exécutions. Le
[modèle par défaut](https://docs.goauthentik.io/customize/blueprints/v1/example/)
déclare lui-même cette propriété. Le test attend désormais la fin de
l’initialisation native. Après accord, le Job applique le titre français,
l’aide commune et les [parcours de connexion](connexion.md) dans une
transaction distincte du thème. Contrôler à nouveau le titre après
une mise à jour des blueprints.

## Vérifier la source et le résultat attendu

Depuis la racine du dépôt du cluster, utiliser un clone propre du thème
sur la révision indiquée. Comparer les sept fichiers au paquet reproductible.
La commande de vérification ne remplace aucun fichier.

```bash
set -euo pipefail
test "$(git -C "$THEME_DIR" rev-parse HEAD)" = 1feb7cf4bd92ce4cbbbaf07356630b24c7d5513c
test -z "$(git -C "$THEME_DIR" status --porcelain)"
make -C "$THEME_DIR" test
python3 -B scripts/authentik-theme/sync.py "$THEME_DIR/dist/authentik-theme-0.2.0.zip"
python3 -B -m unittest discover -s scripts/authentik-theme
kubectl kustomize manifests >/dev/null
```

Le [test d'intégration](../../.github/workflows/theme.yaml) lance la version
épinglée d'Authentik sur un réseau Compose interne, sans port publié. La base
PostgreSQL est vide et en mémoire. Les clés de test sont générées à chaque
exécution. Le script rend les deux courriels avec un lien fictif, lit les
images par leurs URL signées et vérifie l'API de marque. L'application
répétée, le retour arrière, le titre natif, les quatre étapes et le routage
de connexion sont [vérifiés dans deux processus](https://github.com/Commission-Web-FPMs/k8s-cluster/actions/runs/53056761609).
Aucun accès à l'installation partagée n'est nécessaire pour ces tests.
La suite vérifie ensuite les nouvelles étapes et la récupération sur
comptes fictifs. L’option `--login` ajoute les contrôles HTTPS du formulaire.

## Livraison et contrôle réel

1. Examiner le [rendu](../../manifests/authentik/theme/kustomization.yaml)
   et les montages du [serveur et du worker](../../manifests/authentik/application.yaml).
   Seuls les SVG et la licence vont dans `/data/media/public/fpms`.
   Les modèles sont dans `/templates/email/fpms`. Le code de provisionnement
   et la configuration de connexion n'ont aucune place dans le volume public.
2. Vérifier les fichiers des deux pods avant d'activer la marque. Le
   [script](../../manifests/authentik/theme/brand.py) vérifie la feuille de
   style, les modèles et les trois images servies, avant d'ouvrir la
   transaction. Il n'accepte que l'aspect initial connu ou la version FPMs
   gérée. En cas d'écart, étudier la personnalisation existante hors Git.
3. Le Job PostSync applique les champs de présentation à la marque
   `authentik-default`. Le modèle de confirmation est prévu uniquement pour
   l'étape DEV Carte Fédé. Vérifier le chemin
   `email/fpms/fpms_account_confirmation.html` dans le stage après livraison.
   Le modèle de réinitialisation reste disponible sans activation de flux
   ni changement de serveur d'envoi.
4. Distinguer une validation du paquet, le montage des fichiers et
   [l'état réellement observé](../handover/current-state.md). Vérifier
   l'opération Argo CD, le formulaire, le refus d'une route interdite et
   le SSO sur compte de test. Vérifier à 320 et 390 pixels, puis au clavier
   sur grand écran. Contrôler le contraste, le focus, les messages d'erreur
   natifs et les logos. Ne pas conserver d'URL signée ou de capture nominative.

```bash
export KUBECONFIG="$HOME/.kube/config.old"
kubectl --context comweb-k8s-dev -n argocd get application root authentik
kubectl --context comweb-k8s-dev -n authentik get pods -o wide
python3 -B scripts/authentik-theme/verify.py --login
```

Le dernier contrôle utilise HTTPS, sans cookie ni jeton d'administration.
Il vérifie le titre, le CSS et les octets des trois images. Un accès direct
au dossier média sans la signature fournie par l'API n'est pas un test
valide. Une réponse 200 du seul formulaire ne démontre pas une connexion.

## Mise à jour et retour

Pour une mise à jour, revoir la version, l'empreinte du ZIP, les chemins
autorisés dans `sync.py` et la nouvelle empreinte CSS dans `brand.py`.
La mise à jour explicite du paquet utilise l'option `--write`.
Traiter le passage d'une version gérée à la suivante dans le contrôle de
propriété et dans les tests. Respecter les valeurs de marque inconnues.

Pour revenir à l'aspect d'origine après accord, conserver les fichiers
montés et la version de CSS active, passer `RESTORE_DEFAULTS` à `True` dans le
script du Job et rétablir `email/account_confirmation.html` dans le blueprint
DEV. Vérifier la synchronisation, puis exécuter
`python3 -B scripts/authentik-theme/verify.py --defaults`. Vérifier le
formulaire et les sessions. Rétablir ensuite les manifests antérieurs
au provisionnement de la marque. Retirer les seuls montages plus tard
si nécessaire, après contrôle de la capacité de redémarrage. Un retour
Git qui retire simplement le Job laisserait la marque en base.
