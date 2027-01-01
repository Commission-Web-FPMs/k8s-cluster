# Environnements et recette HTTPS

Situation du 1er janvier 2027 à 01 h 25 UTC. Conserver les URL historiques
pour les opérations réelles. Un navigateur doit valider le certificat TLS
sans exception. Les FQDN temporaires passent par le proxy existant, le
Gateway public et les HTTPRoutes des namespaces applicatifs.

| Service | DEV | MAIN de validation | Historique en service |
| --- | --- | --- | --- |
| [Carte Fédé](applications/carte-fede.md) | [carte-dev](https://carte-dev.fede.fpms.ac.be/) | Déjà en service | [carte](https://carte.fede.fpms.ac.be/) |
| [Site Fédé](applications/site-fede.md) | [fede-develop](https://fede-develop.web.magellan.fpms.ac.be/) | [fede-main](https://fede-main.web.magellan.fpms.ac.be/) | [fede](https://fede.fpms.ac.be/) |
| [CAP](applications/site-cap.md) | [Catalogue](https://cap-dev.web.magellan.fpms.ac.be/pins/) | [Catalogue protégé](https://cap-main.web.magellan.fpms.ac.be/pins/) | [CAP](https://cap.fede.fpms.ac.be/) |
| [Actif](applications/site-actif.md) | [Disponibilités](https://actif-dev.web.magellan.fpms.ac.be/) | [Consultation protégée](https://actif-main.web.magellan.fpms.ac.be/) | [Actif](https://actif.magellan.fpms.ac.be/) |

## Ce qu'autorise chaque accès

Le domaine [Authentik](https://auth.fede.fpms.ac.be/) sert les clients OIDC.
La protection HTTP des deux nouveaux MAIN est indépendante du SSO. Elle
couvre aussi les fichiers et les API. Son mot de passe n'est ni un secret
OIDC ni un mot de passe utilisateur. Les personnes chargées de la recette
reçoivent leur accès par un canal privé. Le middleware retire l’en-tête
Authorization avant transmission au backend. Un compte Authentik doit
encore être autorisé pour le client, puis associé à un profil métier.

En DEV, un même membre synthétique préexistant a ouvert Actif via Authentik,
fermé sa session locale puis ouvert CAP sans seconde saisie. Le test inverse
CAP puis Actif a réussi après la livraison des [clés d’accès](authentik/connexion.md).
Pour les deux
applications le profil a répondu 200, les fonctions administratives 403,
la déconnexion 200 et le profil après déconnexion 401. Le cookie applicatif
est limité à l'hôte, Secure, HttpOnly et SameSite=Lax. Fermer la session
locale laisse ouverte la session du fournisseur. Sur un poste partagé,
fermer également la session centrale. Les associations de ce test n’accordent
aucun droit sur les bases historiques ou les MAIN protégés.

Les deux MAIN n'ont aucune association métier. Pour y tester un profil réel,
faire approuver le lien entre le compte local, l'issuer et le subject, puis
valider la procédure d'import sur une nouvelle copie. Ne pas modifier
directement les copies en lecture seule. La vitrine est publique et statique.

## Rejouer les contrôles

Depuis le dépôt, Python 3.11 ou ultérieur et age. Sans paramètre, les sites
DEV et les refus anonymes de MAIN sont testés. Pour l'essai complet, fournir
les chemins privés de l'identité age et du répertoire des deux fichiers
chiffrés de recette. Le script ne suit pas les redirections avec les
identifiants de recette. Les quatre URLs sont fixes. Les totaux attendus
sont ajustables si le catalogue évolue, après vérification de la source.

```bash
python3 -B scripts/review/https.py
python3 -B scripts/review/https.py --identity "$AGE_IDENTITY" --credentials "$REVIEW_DIR" --images
kubectl --context comweb-k8s-dev -n argocd get applications
kubectl --context comweb-k8s-dev -n traefik get daemonset traefik
```

[Le contrôle HTTPS](../scripts/review/https.py) vérifie routes, redirections
PKCE, issuer, cookie et protection anonyme. Il ne soumet aucun identifiant
utilisateur. Pour le parcours complet, ouvrir une session de navigateur
isolée, choisir Connexion sur Actif DEV, utiliser un membre de test autorisé,
vérifier le refus d'une route admin et fermer la session locale. Refaire la
connexion sur CAP DEV dans le même navigateur et constater l'absence de
nouvelle invite avant déconnexion. Refaire les vérifications avec chaque
profil validé, en particulier les profils refusés et privilégiés. Ne conserver
ni code OAuth, ni cookie, ni capture contenant des données privées.

Comparer les révisions d'Argo CD aux [dépôts](repositories.md), puis le SHA et
le digest des deux conteneurs. Une application saine ne suffit pas pour
valider l'entrée publique. Voir les [incidents](incidents/README.md).
