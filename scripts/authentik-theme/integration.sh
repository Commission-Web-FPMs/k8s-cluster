#!/usr/bin/env bash
# Only for the disposable, isolated Compose project created in this process.
set -euo pipefail
cd "$(dirname "$0")"
export TEST_KEY="$(openssl rand -hex 48)" TEST_DB="$(openssl rand -hex 24)"
project="fpms-brand-$(openssl rand -hex 8)"
compose() {
  docker compose -p "$project" -f compose.yaml "$@"
}
trap 'compose down' EXIT
compose up --wait --wait-timeout 480 -d
for attempt in {1..60}; do
  if compose exec -T database psql -U authentik -tAc \
      "SELECT 1 FROM authentik_brands_brand b, authentik_flows_flow f
       WHERE b.\"default\" AND f.slug = 'default-authentication-flow'
       AND (SELECT count(*) FROM authentik_flows_flowstagebinding s WHERE s.target_id = f.flow_uuid) = 4" | grep -q 1; then
    break
  fi
  test "$attempt" -lt 60 || { echo "Missing initial flow"; exit 1; }
  sleep 3
done
verify_theme() {
  compose exec -T server python -B /tests/verify.py --isolated "$@"
}
verify_theme --defaults
compose exec -T server ak shell -c '
from pathlib import Path
scope = {}
exec(compile(Path("/tests/brand.py").read_text(), "/tests/brand.py", "exec"), scope)
scope["reconcile"]()
assert scope["Flow"].objects.get(slug="default-authentication-flow").title == scope["LOGIN_TITLE"]
assert scope["Brand"].objects.get(default=True).attributes["settings"]["locale"] == "fr"
'
verify_theme
compose exec -T server ak shell -c '
from pathlib import Path
from authentik.brands.models import Brand
from authentik.flows.models import Flow
assert Flow.objects.get(slug="default-authentication-flow").title == "Se connecter", "Login title drift"
assert Brand.objects.get(default=True).attributes["settings"]["locale"] == "fr"
scope = {}
script = Path("/tests/brand.py").read_text().replace("RESTORE_DEFAULTS = False", "RESTORE_DEFAULTS = True")
exec(compile(script, "/tests/brand.py", "exec"), scope)
scope["reconcile"](restore=True)
assert scope["Flow"].objects.get(slug="default-authentication-flow").title == scope["ORIGINAL_TITLE"]
assert "locale" not in scope["Brand"].objects.get(default=True).attributes.get("settings", {})
'
verify_theme --defaults
