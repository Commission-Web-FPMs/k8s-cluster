# Se connecter à la Fédé

## Ajouter une clé d’accès

1. Se connecter au [portail de la Fédé](https://auth.fede.fpms.ac.be/if/user/)
   avec son compte habituel.
2. Sur un appareil personnel, ouvrir [Ajouter une clé d’accès](https://auth.fede.fpms.ac.be/if/flow/fpms-passkey-setup/).
   Si la session est fermée, revenir au portail puis rouvrir ce lien.
3. Choisir le téléphone, l’ordinateur, le gestionnaire de mots de passe
   ou une clé de sécurité compatible. Confirmer sur l’appareil.
4. Garder la première session ouverte. Dans une fenêtre privée, ouvrir
   [Connexion à la Fédé](https://auth.fede.fpms.ac.be/if/flow/default-authentication-flow/).
   Choisir la clé proposée dans le champ d’identification ou utiliser
   le bouton de connexion par clé de sécurité.

La clé d’accès est facultative. Le courriel ou le nom d’utilisateur et
le mot de passe restent utilisables. Quand un deuxième facteur est déjà
configuré, le parcours par mot de passe le demande toujours.
Vérifier le domaine `auth.fede.fpms.ac.be` avant tout enregistrement.

## Si le compte dispose de droits administratifs

Un second facteur est obligatoire à chaque nouvelle connexion interactive
pour les superutilisateurs Authentik et les membres du groupe `admin`,
y compris par héritage. Les sessions déjà ouvertes conservent leur échéance.

| Première étape | Étape suivante |
|---|---|
| Mot de passe | Facteur déjà enregistré, par exemple un code TOTP ou une clé de sécurité. Sans appareil configuré, inscrire une application TOTP. |
| Clé d’accès | Code TOTP indépendant. En l’absence de TOTP, l’inscrire et confirmer son premier code. |

Pour inscrire une application TOTP, scanner le QR affiché par le portail,
puis saisir le code à six chiffres. Ne jamais transmettre le QR, son secret
ou un code à un tiers. Conserver un moyen de secours indépendant et tester
la connexion avant de fermer la dernière session.

En cas de perte d’un appareil, contacter la
[Commission Web](https://fede.fpms.ac.be/cercles&commissions/commission-web/).
Indiquer le nom du site, l’heure et le texte du message. Ne pas joindre de
capture contenant un code ou un lien de récupération.

## Contrôles pour l’exploitation

Le [Job PostSync](../../manifests/authentik/provisioning-job.yaml) applique
le blueprint, puis la [marque](theme.md) et enfin la
[politique de connexion](../../manifests/authentik/login/reconcile.py).
Le Job lit ses fichiers depuis des ConfigMaps en lecture seule. La politique
agit en transaction et s’arrête si un réglage existant est incompatible.
Elle conserve la route d’identification et les étapes natives aux positions
10, 20, 30 et 100. Le contrôle administratif à la position 40 intervient
avant l’ouverture de session. Il se fonde sur la personne en cours
d’authentification. Un deuxième facteur déjà validé après le mot de passe
est pris en compte. Une clé utilisée comme premier facteur ne l’est jamais.

Le parcours séparé du bouton exige WebAuthn, applique le même contrôle
administratif et réutilise la même étape de session. Les deux modes
de connexion par clé exigent la vérification de l’utilisateur. Le nouveau
parcours d’inscription exige une session et une clé détectable.
Les applications, leurs groupes métier, les jetons API et la politique
de durée des sessions sont gérés séparément.

```bash
export KUBECONFIG="$HOME/.kube/config.old"
kubectl --context comweb-k8s-dev -n argocd get application root authentik
python3 -B scripts/authentik-theme/verify.py --login
```

Le test HTTPS vérifie le français, l’aide, l’identité graphique, les deux
demandes WebAuthn et le refus d’enregistrement anonyme. Ne pas se contenter
de l’état de synchronisation Argo CD. Après une mise à jour des blueprints
natifs, contrôler à nouveau le titre, le routage, les conditions des étapes
et l’absence de nouveau chemin de connexion non protégé.

Le [laboratoire](../../scripts/authentik-theme/integration.sh) utilise le
même serveur épinglé, des comptes fictifs, des clés FIDO2 éphémères et
un réseau Docker interne. Il vérifie aussi le refus d’un compte désactivé,
le premier et le deuxième accès avec TOTP, les droits hérités et
la récupération d’un compte de test. Vérifier séparément le navigateur,
le gestionnaire de clés et l’appareil du titulaire.

## Perte d’accès ou retour arrière

1. Conserver les sessions actives et les appareils enregistrés. Identifier
   le parcours en cause avec les contrôles ci-dessus. Vérifier l’horloge
   du second appareil si les codes sont rejetés.
2. En cas de perte de tous les facteurs, vérifier l’identité du titulaire et
   son habilitation par un canal indépendant. Un opérateur autorisé peut
   appliquer la [procédure de secours Authentik](https://docs.goauthentik.io/troubleshooting/login/)
   depuis un terminal privé. Le lien donne accès au compte. Prévoir une
   durée brève, un canal privé et un contrôle de son utilisation. Ne jamais
   le publier dans un ticket, un journal ou Git.
3. Enregistrer et tester le nouveau facteur avant de clore l’incident.
   Une suspension de la règle administrative ou le retrait d’un moyen
   de connexion réel requiert une décision distincte.
4. Si la configuration est en cause, reproduire l’écart en laboratoire.
   Un retour Git seul ne rétablit pas les données PostgreSQL. Pour retirer
   l’option de connexion par clé après accord, suspendre les deux références
   de l’identification vers les parcours FPMs et bloquer l’accès direct
   au parcours concerné. Préserver la validation administrative sur
   le parcours principal. Rejouer les tests avant tout changement PostSync.
   Une restauration globale risquerait de perdre les changements ultérieurs.

Références Authentik pour [l’identification](https://docs.goauthentik.io/add-secure-apps/flows-stages/stages/identification/),
[l’inscription WebAuthn](https://docs.goauthentik.io/add-secure-apps/flows-stages/stages/authenticator_webauthn/)
et [la validation du second facteur](https://docs.goauthentik.io/add-secure-apps/flows-stages/stages/authenticator_validate/).
