#!/usr/bin/env bash
# Use local SSH aliases (including a ProxyJump if needed). Never store credentials here.
set -euo pipefail
[[ $# == 2 ]] || exit 2
case "$1" in
  cap) host=${CAP_HOST:?Set CAP_HOST to the CAP SSH alias} ;;
  actif) host=${ACTIF_HOST:?Set ACTIF_HOST to the Actif SSH alias} ;;
  *) exit 2 ;;
esac
[[ "$host" =~ ^[a-zA-Z0-9][a-zA-Z0-9._@-]+$ ]] || exit 2
exec ssh -S none -o BatchMode=yes -o StrictHostKeyChecking=yes "$host" "$2"
