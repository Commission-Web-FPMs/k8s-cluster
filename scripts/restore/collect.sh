#!/usr/bin/env bash
# One-time logical database and filesystem backups. Freeze writers for the final copy.
set -euo pipefail
umask 077
here=$(cd "$(dirname "$0")" && pwd -P)
root=$(cd "$here/../.." && pwd -P)
vm=${VM_RUNNER:-"$here/vm-ssh.sh"}
output=$(cd "${BACKUP_DIR:?Private directory required}" && pwd -P)
case "$output/" in "$root/"*) echo "Select a private directory outside the repository" >&2; exit 2 ;; esac
: "${AGE_RECIPIENTS:?Public age recipients required}" "${AGE_IDENTITY:?Private identity for the readback required}"
stamp=$(date -u +%Y%m%dT%H%M%SZ)
output="$output/sources-$stamp"
mkdir -m 700 "$output"
save() {
  local name="$output/$1-$stamp.age"
  shift
  "$@" | age -R "$AGE_RECIPIENTS" > "$name"
  age -d -i "$AGE_IDENTITY" "$name" | shasum -a 256 > "$name.sha256"
  printf '%s: encrypted and fully decrypted for checksum\n' "$(basename "$name")"
}
save cap-pg "$vm" cap 'sudo -n docker exec site-cap-db-1 sh -c '\''pg_dump --lock-wait-timeout=5s -Fc -U "$POSTGRES_USER" -d "$POSTGRES_DB"'\'''
save actif-mysql "$vm" actif 'sudo -n docker exec dashboard-magellan-db-1 sh -c '\''MYSQL_PWD="$MYSQL_ROOT_PASSWORD" mysqldump -uroot --single-transaction --quick --hex-blob --routines --triggers --events --no-tablespaces --set-gtid-purged=OFF --databases membres'\'''
save actif-files "$vm" actif 'cd dashboard-magellan && sudo -n tar --exclude=node_modules --exclude=.npm --exclude=.cache --exclude=__pycache__ -czf - .'
save cap-files "$vm" cap 'cd site-cap && sudo -n tar --exclude=node_modules --exclude=.npm --exclude=.cache --exclude=__pycache__ -czf - .'
if [[ -n ${CAP_GIT_DIR:-} ]]; then
  save cap-source git -C "$CAP_GIT_DIR" bundle create - --all
fi
printf 'Source set: %s\n' "$(basename "$output")"
