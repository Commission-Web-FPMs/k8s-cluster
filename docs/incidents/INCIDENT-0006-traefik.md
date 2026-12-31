# INCIDENT-0006 — Quatre HTTP 500 malgré des routes acceptées

**Statut au 31 décembre 2026 à 21 h 57 UTC.** Routage rétabli à 21 h 38, protections de recette contrôlées et parcours OIDC complet vérifié en DEV.

## Contexte, symptômes et impact

À 21 h 35, les hôtes DEV et MAIN temporaires de CAP et Actif renvoyaient **HTTP 500**, y compris les sondes applicatives appelées depuis l’extérieur. Les quatre Applications Argo CD étaient synchronisées et saines, dix pods prêts, les HTTPRoutes `Accepted` et `ResolvedRefs`. Le chart Traefik est en version 41.4.0.

Avant la publication des routes, le retour 404 sous certificat valide était attendu. Il correspond à une étape antérieure de l’installation. Le 500 après publication a nécessité une correction.

## Hypothèses et investigation

Une erreur applicative, une route non résolue ou une défaillance de la couche commune pouvaient expliquer l’échec. La simultanéité sur deux applications, les états Ready et les conditions des routes ont conduit au contrôle du fournisseur Traefik. Son journal signalait le refus de charger les filtres `ExtensionRef` dans les quatre nouveaux namespaces.

Avec le [contexte de lecture](README.md#contrôles-communs), vérifier les états et les codes sans imprimer d’en-têtes.

```bash
kincident -n traefik get gateway public
kincident -n traefik get daemonset
for app in cap actif; do
  for stage in dev main; do
    ns="site-$app-$stage"
    kincident -n "$ns" get httproute "$ns" \
      -o jsonpath='{range .status.parents[*].conditions[*]}{.type}{" "}{.status}{" "}{.reason}{"\n"}{end}'
    kincident -n "$ns" get middleware.traefik.io,endpointslice
    for path in / /api/health /api/ready; do
      curl -sS --max-time 12 -o /dev/null -w "$ns $path %{http_code}\n" \
        "https://$app-$stage.web.magellan.fpms.ac.be$path"
    done
  done
done
```

## Cause et correction

Les rendus Helm, l’admission Kubernetes et les conditions de route ne détectaient pas la restriction du fournisseur `kubernetesCRD`. La [liste des namespaces](../../manifests/traefik/application.yaml) couvrait seulement les deux environnements Carte Fédé. Les objets Middleware des nouveaux namespaces restaient invisibles au fournisseur chargé de les appliquer.

Après validation humaine, l’équipe a ajouté uniquement `site-cap-dev`, `site-cap-main`, `site-actif-dev` et `site-actif-main`. Le rendu Kustomize et la simulation serveur ont réussi. Le changement a conservé l’interdiction des références entre namespaces, `proxy-only`, la protection de MAIN et le proxy TLS existant. Le DaemonSet a été renouvelé progressivement avec `maxUnavailable=0`.

## Validation et prévention

Le [journal à 21 h 38](../migration/worklog.md) constate trois instances Traefik mises à jour et prêtes. Les quatre sites et sondes renvoient 200 avec les accès prévus. En anonyme, attendre 200 sur DEV et 401 sur MAIN pour l’accueil et les sondes testées. Les quatre entrées de connexion redirigent vers les clients attendus, avec HTTPS et PKCE S256.

Le contrôle complémentaire en navigateur a suivi un profil synthétique en DEV. Après connexion à Actif via Authentik, CAP a réutilisé la session sans nouvelle demande d’identifiants. Sur chaque application, le profil local a obtenu 200 sur `/api/me`, 403 sur l’accès administrateur, 200 à la déconnexion puis 401 sur `/api/me`. Ce test porte sur les deux DEV. Conserver un contrôle séparé pour le parcours complet sur MAIN.

À chaque nouveau namespace, comparer les namespaces du fournisseur aux références émises par le chart et tester le chemin externe. Conserver des contrôles anonymes et autorisés séparés. Si une nouvelle modification perturbe les autres services, demander la validation nécessaire avant tout retour Git du changement Traefik. **Une reconfiguration du proxy commun peut toucher tous les sites.** Revenir à l’ancienne liste couperait les quatre nouveaux hôtes. Garder les filtres de protection en place et suspendre la publication des hôtes concernés.

## Commits associés

[0ed9fe5](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/0ed9fe501cef6d1cfd629d821111733eb7125992) active les quatre recettes. [f8294d1](https://github.com/Commission-Web-FPMs/k8s-cluster/commit/f8294d1289300a1720deff2b15f6d46059434bcc) ajuste le fournisseur Traefik.
