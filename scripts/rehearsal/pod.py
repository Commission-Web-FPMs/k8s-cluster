"""One disposable database and one exact backend image. No exposed ports."""
from contextlib import contextmanager
import json
from pathlib import Path
import re
import secrets
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "restore"))
from archives import KUBE


def manifest(target, digest):
    if target not in ("cap", "actif") or not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
        raise ValueError("Expected the backend digest from a verified Commission Web build")
    cap = target == "cap"
    base = HERE.parent / "restore"
    command = (["create", "--dry-run=client"] if cap else
               ["patch", "--local", "--type=strategic", "--patch-file", base / "with-mysql.yaml"])
    pod = json.loads(sp.check_output(KUBE + command + ["-f", base / "restore-pod.yaml", "-o", "json"]))
    spec = pod["spec"]
    engine = "postgres" if cap else "mysql"
    db = next(c for c in spec["containers"] if c["name"] == engine)
    # Share only the local database socket. The backend never mounts a data directory.
    if cap:
        db["command"][-1] = db["command"][-1].replace("-k /tmp", "-k /socket")
        next(e for e in db["env"] if e["name"] == "PGHOST")["value"] = "/socket"
        uri = "postgresql+psycopg2://rehearsal@/test_cap?host=/socket"
    else:
        db["command"][-1] = db["command"][-1].replace("/tmp/mysql.sock", "/socket/mysql.sock")
        db["readinessProbe"]["exec"]["command"] = [
            arg.replace("/tmp/mysql.sock", "/socket/mysql.sock") for arg in db["readinessProbe"]["exec"]["command"]
        ]
        uri = "mysql+pymysql://rehearsal@localhost/membres?unix_socket=/socket/mysql.sock"
    db["volumeMounts"] = [m for m in db["volumeMounts"] if m["mountPath"] == "/tmp"]
    db["volumeMounts"].append({"name": "socket", "mountPath": "/socket"})
    spec["volumes"] = [v for v in spec["volumes"] if v["name"] == db["volumeMounts"][0]["name"]]
    spec["volumes"].extend([
        {"name": "socket", "emptyDir": {"medium": "Memory", "sizeLimit": "1Mi"}},
        {"name": "scratch", "emptyDir": {"sizeLimit": "256Mi"}},
    ])
    env = {
        "PUBLIC_BASE_URL": "https://rehearsal.invalid",
        "OIDC_ISSUER": "https://identity.invalid/application/o/rehearsal/",
        "OIDC_CLIENT_ID": "offline-rehearsal",
        "DATABASE_URL": uri,
        "CAP_VALIDATION": "false", "ACTIF_VALIDATION": "false",
        "FIREBASE_SYNC_ENABLED": "false", "MAIL_ENABLED": "false",
        "PC_PURGE_ENABLED": "false", "MAIL_SUPPRESS_SEND": "true", "DATA_DIR": "/tmp/legacy",
    }
    app = {
        "name": "backend", "image": f"ghcr.io/commission-web-fpms/site-{target}@{digest}",
        "command": ["python", "-c", "import time; time.sleep(900)"],
        "securityContext": {
            "allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True,
            "capabilities": {"drop": ["ALL"]}, "runAsUser": 10001, "runAsGroup": 10001,
        },
        "env": [{"name": k, "value": v} for k, v in env.items()],
        "resources": {
            "requests": {"cpu": "50m", "memory": "96Mi", "ephemeral-storage": "128Mi"},
            "limits": {"cpu": "500m", "memory": "256Mi", "ephemeral-storage": "320Mi"},
        },
        "volumeMounts": [
            {"name": "socket", "mountPath": "/socket", "readOnly": True},
            {"name": "scratch", "mountPath": "/tmp"},
        ],
    }
    spec["containers"] = [db, app]
    return pod


@contextmanager
def laboratory(target, digest):
    pod = manifest(target, digest)
    ns = "rehearse-" + target + "-" + secrets.token_hex(5)
    pod["metadata"]["namespace"] = ns
    kube = KUBE + ["-n", ns]
    sp.run(KUBE + ["create", "namespace", ns], check=True)
    try:
        deny = {"apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": {"name": "deny-all"},
                "spec": {"podSelector": {}, "policyTypes": ["Ingress", "Egress"]}}
        for item in (deny, pod):
            sp.run(kube + ["create", "-f", "-"], input=json.dumps(item).encode(), check=True)
        sp.run(kube + ["wait", "pod/rehearsal", "--for=condition=Ready", "--timeout=150s"], check=True)
        prefix = kube + ["exec", "-i", "rehearsal", "-c"]
        db = prefix + [pod["spec"]["containers"][0]["name"], "--"]
        app = prefix + ["backend", "--", "sh", "-ec",
                        'export SECRET_KEY="$(python -c \'import secrets; print(secrets.token_hex(32))\')" '
                        'OIDC_CLIENT_SECRET="$(python -c \'import secrets; print(secrets.token_hex(32))\')"; '
                        'exec "$@"', "rehearsal"]
        yield db, app
    finally:
        sp.run(KUBE + ["delete", "namespace", ns, "--timeout=120s"], check=True)
