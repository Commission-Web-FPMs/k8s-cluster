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
       AND (SELECT count(*) FROM authentik_blueprints_blueprintinstance
            WHERE path IN ('default/default-brand.yaml', 'default/flow-default-authentication-flow.yaml',
                           'default/flow-default-authenticator-totp-setup.yaml')
              AND status = 'successful') = 3
       AND (SELECT count(*) FROM authentik_flows_flowstagebinding s WHERE s.target_id = f.flow_uuid) = 4" | grep -q 1; then
    break
  fi
  test "$attempt" -lt 60 || { echo "Missing initial flow"; exit 1; }
  sleep 3
done
verify_theme() {
  compose exec -T server python -B /tests/verify.py --isolated "$@"
}
login_flow() {
  compose exec -T database psql -X -U authentik -v ON_ERROR_STOP=1 -Atc \
    "SELECT f.flow_uuid, f.name, f.title, f.slug, f.layout, f.authentication,
            s.stage_id, s.\"order\", b.flow_authentication_id
     FROM authentik_flows_flow f JOIN authentik_flows_flowstagebinding s ON s.target_id = f.flow_uuid
     CROSS JOIN authentik_brands_brand b
     WHERE b.\"default\" AND f.slug = 'default-authentication-flow' ORDER BY s.\"order\""
}
initial_flow="$(login_flow)"
test -n "$initial_flow"
verify_theme --defaults
compose exec -T server ak shell -c '
from pathlib import Path
scope = {}
exec(compile(Path("/tests/brand.py").read_text(), "/tests/brand.py", "exec"), scope)
scope["reconcile"]()
assert scope["Brand"].objects.get(default=True).attributes["settings"]["locale"] == "fr"
'
verify_theme
test "$(login_flow)" = "$initial_flow"
compose exec -T server ak shell -c '
from pathlib import Path
from authentik.brands.models import Brand
assert Brand.objects.get(default=True).attributes["settings"]["locale"] == "fr"
scope = {}
script = Path("/tests/brand.py").read_text().replace("RESTORE_DEFAULTS = False", "RESTORE_DEFAULTS = True")
exec(compile(script, "/tests/brand.py", "exec"), scope)
scope["reconcile"](restore=True)
assert "locale" not in scope["Brand"].objects.get(default=True).attributes.get("settings", {})
'
verify_theme --defaults
test "$(login_flow)" = "$initial_flow"
echo "Login flow, stage order and brand routing preserved"
compose exec -T server ak shell -c '
from pathlib import Path
scope = {}
for name in ("brand", "login"):
    exec(compile(Path(f"/tests/{name}.py").read_text(), name, "exec"), scope)
scope["reconcile"]()
'
verify_theme --login
compose exec -T server ak shell -c '
from pathlib import Path
exec(compile(Path("/tests/exercise_login.py").read_text(), "exercise_login.py", "exec"), {})
' 2>&1 | awk '
  /^[A-Za-z ]+ OK$/ {print}
  /File "exercise_login.py", line [0-9]+/ {print}
  /^RuntimeError: [a-zA-Z0-9 ._,-]+$/ {print}
  /^[a-zA-Z.]+Error:/ {split($0, p, ":"); print "Isolated login test failed:", p[1]}
'
