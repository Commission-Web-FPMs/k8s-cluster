#!/usr/bin/env bash
# Tout le trafic de test reste sur le réseau interne du projet éphémère.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
umask 077
src=manifests/monitoring
project="fpms-delivery-$(openssl rand -hex 8)"
export DELIVERY_DIR DELIVERY_USER AM_IMAGE INIT_IMAGE NTFY_IMAGE
DELIVERY_USER="$(id -u):$(id -g)"
AM_IMAGE="$(awk '$1 == "image:" && $NF ~ /prometheus\/alertmanager:/ {print $NF}' "$src/alertmanager/deployment.yaml")"
INIT_IMAGE="$(awk '$1 == "image:" && $NF ~ /busybox:/ {print $NF}' "$src/alertmanager/deployment.yaml")"
NTFY_IMAGE="$(awk '$1 == "image:" && $NF ~ /binwiederhier\/ntfy:/ {print $NF}' "$src/ntfy/deployment.yaml")"
[[ "$AM_IMAGE" =~ ^quay\.io/prometheus/alertmanager:v[0-9.]+@sha256:[0-9a-f]{64}$ ]]
[[ "$INIT_IMAGE" =~ ^busybox:[0-9.]+@sha256:[0-9a-f]{64}$ ]]
[[ "$NTFY_IMAGE" =~ ^(docker\.io/)?binwiederhier/ntfy:v[0-9.]+@sha256:[0-9a-f]{64}$ ]]

compose() {
  docker compose --env-file /dev/null -p "$project" -f scripts/monitoring/tests/delivery/compose.yaml "$@"
}
ntfy_cli() {
  docker run --rm -i --network none --read-only --cap-drop ALL --user "$DELIVERY_USER" \
    "$NTFY_IMAGE" "$@" 2>/dev/null
}
hash_password() {
  local password
  password="$(openssl rand -hex 32)"
  printf '%s\n%s\n' "$password" "$password" | ntfy_cli user hash
}

DELIVERY_DIR="$(mktemp -d)"
trap 'rm -rf -- "${DELIVERY_DIR:?}"' EXIT
mkdir "$DELIVERY_DIR"/{access,addresses,config,db,templates,verify}
echo 'Livraison · Identités et certificat jetables'
access="$DELIVERY_DIR/access"
verify="$DELIVERY_DIR/verify"
printf 'expediteur@example.invalid' > "$DELIVERY_DIR/addresses/smtp-from"
printf 'destinataire@example.invalid' > "$DELIVERY_DIR/addresses/smtp-to"
openssl rand -hex 32 > "$access/smtp-password"
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=verify \
  -addext 'subjectAltName=DNS:verify' -keyout "$verify/smtp.key" -out "$access/smtp.crt" 2>/dev/null

export LAB_USERS LAB_TOKENS LAB_PUBLIC_KEY LAB_PRIVATE_KEY
reader="$(ntfy_cli token generate)"
writer="$(ntfy_cli token generate)"
[[ -n "$reader" && -n "$writer" && "$reader" != "$writer" ]]
printf %s "$reader" > "$verify/reader"
printf %s "$writer" > "$access/ntfy-token"
reader_hash="$(hash_password)"
writer_hash="$(hash_password)"
LAB_USERS="lecteur:$reader_hash:user,alertmanager:$writer_hash:user"
LAB_TOKENS="lecteur:$reader:web,alertmanager:$writer:publication"
vapid="$(ntfy_cli webpush keys)"
LAB_PUBLIC_KEY="$(awk '$1 == "web-push-public-key:" {print $2}' <<< "$vapid")"
LAB_PRIVATE_KEY="$(awk '$1 == "web-push-private-key:" {print $2}' <<< "$vapid")"

# Les règles de routage, les modèles et les ACL restent ceux du déploiement.
sed -e 's/smtp\.gmail\.com:587/verify:2525/' \
    -e '/^  smtp_require_tls: true$/a\
  smtp_tls_config: {ca_file: /etc/alertmanager/access/smtp.crt}
'   -e 's/group_wait: [0-9][0-9]*s/group_wait: 1s/' \
    -e 's/group_interval: 1m/group_interval: 12s/' \
    -e 's/grafana\.web\.magellan\.fpms\.ac\.be/grafana.test/g' \
    "$src/alertmanager/alertmanager.yml" > "$DELIVERY_DIR/templates/alertmanager.yml"
sed 's/ntfy\.web\.magellan\.fpms\.ac\.be/ntfy.test/g' "$src/ntfy/server.yml" > "$DELIVERY_DIR/server.yml"
grep -qx 'upstream-base-url: ""' "$DELIVERY_DIR/server.yml"
grep -qx '  smtp_smarthost: verify:2525' "$DELIVERY_DIR/templates/alertmanager.yml"
if grep -Eq 'gmail\.com|fpms\.ac\.be' "$DELIVERY_DIR"/{templates/alertmanager.yml,server.yml}; then exit 1; fi

trap 'compose down --volumes || { rm -rf -- "${DELIVERY_DIR:?}"; exit 1; }; rm -rf -- "${DELIVERY_DIR:?}"' EXIT
compose run --rm -T --no-deps render
compose up -d ntfy alertmanager verify
echo 'Livraison · Si un canal échoue, seul le second reçoit son alerte'
check_fallback() {
  compose exec -T alertmanager /bin/amtool --no-version-check config routes test \
    --config.file=/run/config/alertmanager.yml --verify.receivers="$2" \
    alertname=EchecNotification severity=critique integration="$1" >/dev/null 2>&1
}
check_fallback email ntfy-secours
check_fallback webhook mail-secours
compose exec -T verify python -Bu /verify.py
compose restart ntfy
compose exec -T verify python -Bu /verify.py --persistence
