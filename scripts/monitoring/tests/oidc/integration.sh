#!/usr/bin/env bash
# Exécuter uniquement dans le projet Compose éphémère créé ci-dessous.
set -euo pipefail
cd "$(dirname "$0")/../../../.."
umask 077
monitoring=manifests/monitoring
project="fpms-oidc-$(openssl rand -hex 8)"
export TEST_DIR TEST_DB TEST_KEY TEST_BOOTSTRAP TEST_GRAFANA_IMAGE
TEST_DIR="$(mktemp -d)"
trap 'rm -rf -- "${TEST_DIR:?}"' EXIT
TEST_DB="$(openssl rand -hex 24)"
TEST_KEY="$(openssl rand -hex 48)"
TEST_BOOTSTRAP="$(openssl rand -hex 32)"
TEST_GRAFANA_IMAGE="$(awk '$1 == "image:" && $2 == "&grafana" {print $3}' "$monitoring/grafana/deployment.yaml")"
[[ "$TEST_GRAFANA_IMAGE" =~ ^grafana/grafana:[0-9.]+@sha256:[a-f0-9]{64}$ ]]

compose() {
  docker compose --env-file /dev/null -p "$project" -f scripts/authentik-theme/compose.yaml \
    -f scripts/monitoring/tests/oidc/compose.yaml "$@"
}
mkdir "$TEST_DIR"/{identity,credentials,tls}
printf grafana > "$TEST_DIR/credentials/client-id"
for key in client-secret secret-key metrics-password bootstrap-password; do
  printf %s "$(openssl rand -hex 40)" > "$TEST_DIR/credentials/$key"
done

# Autorité privée et certificat valables seulement pour les deux alias Compose.
openssl req -x509 -newkey rsa:2048 -nodes -days 1 -subj /CN=OIDC-test-CA \
  -addext 'basicConstraints=critical,CA:TRUE' -addext 'keyUsage=critical,keyCertSign,cRLSign' \
  -addext 'subjectKeyIdentifier=hash' \
  -keyout "$TEST_DIR/ca.key" -out "$TEST_DIR/tls/ca.crt" 2>/dev/null
openssl req -new -newkey rsa:2048 -nodes -subj /CN=auth.test \
  -keyout "$TEST_DIR/tls/server.key" -out "$TEST_DIR/server.csr" 2>/dev/null
openssl x509 -req -days 1 -in "$TEST_DIR/server.csr" -CA "$TEST_DIR/tls/ca.crt" \
  -CAkey "$TEST_DIR/ca.key" -set_serial 2 -out "$TEST_DIR/tls/server.crt" \
  -extfile <(printf '%s\n' 'subjectAltName=DNS:auth.test,DNS:grafana.test' 'extendedKeyUsage=serverAuth' \
    'basicConstraints=critical,CA:FALSE' 'authorityKeyIdentifier=keyid:always')

for file in identity/client.yaml identity/provision.py grafana/grafana.ini; do
  target="$TEST_DIR/${file#grafana/}"
  sed -e 's|https://grafana\.web\.magellan\.fpms\.ac\.be|https://grafana.test:3000|g' \
      -e 's|^domain = .*|domain = grafana.test|' \
      -e 's|https://auth\.fede\.fpms\.ac\.be|https://auth.test:9443|g' "$monitoring/$file" > "$target"
  if grep -q 'fpms\.ac\.be' "$target"; then exit 1; fi
done
# Le répertoire parent reste privé. Les conteneurs lisent les seuls montages en lecture seule.
chmod -R a+rX "$TEST_DIR"/{identity,credentials,tls,grafana.ini}

run_test() {
  # Ne jamais envoyer une erreur contenant un cookie ou une URL de retour à la CI.
  local script="${2:-oidc}"
  local marker="OIDC · $script $1 OK"
  compose exec -T server ak shell -c \
    "from runpy import run_path; run_path('/tests/$script.py')['$1'](); print('$marker')" \
    2>/dev/null | awk -v marker="$marker" '/^OIDC · / {print} $0 == marker {ok=1} END {exit !ok}'
}
trap 'compose down --volumes || { rm -rf -- "${TEST_DIR:?}"; exit 1; }; rm -rf -- "${TEST_DIR:?}"' EXIT
compose up --wait --wait-timeout 480 -d database server worker grafana
run_test prepare
# Le serveur relit le certificat de sa marque au démarrage.
compose up --wait --wait-timeout 180 -d --force-recreate --no-deps server
run_test verify
run_test verify ntfy-identity
