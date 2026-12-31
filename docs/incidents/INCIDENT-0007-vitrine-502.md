# INCIDENT-0007 — HTTP 502 transitoire sur la vitrine MAIN

**Statut au 31 décembre 2026 à 21 h 45 UTC.** Service rétabli après le retrait de l’ancien pod. La stratégie de transition sur deux ports reste à tester lors d’un prochain changement.

## Contexte et impact

Sur `fede-main.web.magellan.fpms.ac.be`, le premier contrôle pendant le remplacement des pods a rencontré **HTTP 502**. Le nouveau Nginx sans privilèges écoute sur 8080. Le précédent écoutait sur 80. Le Service conserve son entrée sur 80. L’hôte temporaire a subi des échecs pendant la transition. Le domaine historique, servi indépendamment, a gardé la même empreinte d’accueil avant et après.

## Hypothèses et investigation

Un décalage entre les ports d’écoute des deux générations de pods, les destinations du Service et les ports permis par la NetworkPolicy est compatible avec la chronologie. La cause exacte du 502 n’est pas attribuée à une couche unique. Les preuves conservées ne permettent pas d’établir quelle destination a échoué sur chaque requête.

Contrôle reproductible avec le [contexte de la Commission](README.md#contrôles-communs). Observer les ports pendant le déploiement, puis effectuer au moins deux requêtes HTTPS après stabilisation.

```bash
ns=site-fede-main
kincident -n "$ns" get deployment,pod,httproute
kincident -n "$ns" get services \
  -o custom-columns='SERVICE:.metadata.name,PORT:.spec.ports[*].port,TARGET:.spec.ports[*].targetPort'
kincident -n "$ns" get endpointslices \
  -o custom-columns='READY:.endpoints[*].conditions.ready,PORTS:.ports[*].port'
kincident -n "$ns" get networkpolicies \
  -o custom-columns='NAME:.metadata.name,ALLOWED:.spec.ingress[*].ports[*].port'
for pass in 1 2; do
  curl -sS -o /dev/null --max-time 12 -w "Essai $pass %{http_code}\n" \
    https://fede-main.web.magellan.fpms.ac.be/
done
```

## Tentative initiale et validation

Le contrôle lancé avant la fin du remplacement a échoué. Les deux contrôles suivants ont réussi après le retrait de l’ancien pod. Aucun changement de DNS ou de proxy n’est documenté comme nécessaire. Les [résultats de recette](../applications/site-fede.md#recette) confirment les deux applications `Synced` et `Healthy`, les routes acceptées et les références résolues. Les 32 URL HTML et neuf PDF par hôte ont répondu avec un certificat valide. Les PDF correspondent aux fichiers du dépôt.

## Prévention et retour arrière

Dans DEV, préparer d’abord une règle limitée aux entrées Traefik qui accepte temporairement les deux ports. Vérifier le port cible du Service et les sondes pour chaque génération de pod. Attendre que tous les endpoints prêts utilisent 8080 avant de retirer l’ancien port. Cette mesure est une proposition préventive. Elle n’a pas résolu le premier incident par intervention manuelle.

**Un retour à l’ancien port peut interrompre le service.** Si l’échec persiste, restaurer par Git la paire chart et image cohérente avec l’ancienne écoute, en gardant la règle transitoire jusqu’à stabilisation des EndpointSlices. Vérifier les deux hôtes, les redirections et le domaine historique. Ne pas modifier le routage Vercel pour traiter cet incident de recette.

## Commits et preuves

- MAIN, [code 93d267d](https://github.com/Commission-Web-FPMs/site-fede/commit/93d267d532bbbad6bbf08803d1fe9a0b09e35fb0), [chart d68e365](https://github.com/Commission-Web-FPMs/site-fede-deployment/commit/d68e365f7ace2521eaa6692a204cb48bbaf79566), [Actions 53042870598](https://github.com/Commission-Web-FPMs/site-fede/actions/runs/53042870598).
- DEV de comparaison, [code 5302444](https://github.com/Commission-Web-FPMs/site-fede/commit/53024448e141b2d9c3277914a3be3d0d63102db8), [chart b356853](https://github.com/Commission-Web-FPMs/site-fede-deployment/commit/b3568533f08de65dc17f1f4815bb496bd5706097).
