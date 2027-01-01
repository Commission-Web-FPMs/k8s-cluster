#!/usr/bin/env python3
"""Sceller les paramètres Grafana en mémoire, avec une enveloppe par namespace."""

import argparse
import base64
import json
from pathlib import Path
import secrets
import subprocess

CONTEXT = "comweb-k8s-dev"
CONFIG = str(Path.home() / ".kube/config.old")
DIRECTORY = Path(__file__).resolve().parents[2] / "manifests/monitoring"
NAME = "grafana-authentik"
SEAL = ["kubeseal", "--kubeconfig", CONFIG, "--context", CONTEXT,
        "--controller-namespace", "sealed-secrets", "--controller-name", "sealed-secrets-controller"]


def kubectl(*args):
    return subprocess.check_output(["kubectl", "--kubeconfig", CONFIG, "--context", CONTEXT,
                                    "--request-timeout=15s", *args])


def sealed(namespace, values, name=NAME):
    metadata = {"name": name, "namespace": namespace}
    secret = {"apiVersion": "v1", "kind": "Secret", "metadata": metadata, "type": "Opaque",
              "data": {k: base64.b64encode(v.encode()).decode() for k, v in values.items()}}
    result = subprocess.check_output([*SEAL, "--scope", "strict", "--format", "yaml"],
                                     input=json.dumps(secret).encode())
    if b"kind: SealedSecret" not in result or b"encryptedData:" not in result:
        raise SystemExit("Sortie kubeseal inattendue")
    subprocess.run([*SEAL, "--validate"], input=result, check=True, stdout=subprocess.DEVNULL)
    return result


def check_cluster():
    if subprocess.check_output(["kubectl", "--kubeconfig", CONFIG, "config", "current-context"],
                               text=True).strip() != CONTEXT:
        raise SystemExit("Contexte inattendu")
    kubectl("get", "--raw=/version")
    nodes = json.loads(kubectl("get", "nodes", "-o", "json"))["items"]
    ready = {node["metadata"]["name"] for node in nodes if any(
        c["type"] == "Ready" and c["status"] == "True" for c in node["status"]["conditions"])}
    if ready != {f"k8s-dev-vm{i}" for i in range(3)} or len(nodes) != 3:
        raise SystemExit("Vérifier le cluster et ses trois nœuds")
    root = json.loads(kubectl("get", "application.argoproj.io", "root", "-n", "argocd", "-o", "json"))
    if root["spec"]["source"]["repoURL"] != "https://github.com/Commission-Web-FPMs/k8s-cluster.git":
        raise SystemExit("Source GitOps inattendue")
    print("Révision de root", root["status"]["sync"]["revision"])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rotate", action="store_true", help="remplacer les deux enveloppes existantes")
    args = parser.parse_args()
    paths = {"authentik": DIRECTORY / "identity/authentik.sealed.yaml",
             "monitoring": DIRECTORY / "credentials/monitoring.sealed.yaml"}
    if any(p.exists() for p in paths.values()) and not args.rotate:
        raise SystemExit("Enveloppes existantes. Utiliser --rotate pour un renouvellement coordonné.")
    check_cluster()
    oidc = {"client-id": "grafana", "client-secret": secrets.token_hex(48)}
    grafana = {**oidc, "secret-key": secrets.token_hex(32), "metrics-password": secrets.token_hex(32),
               "bootstrap-password": secrets.token_hex(48)}
    # Ne rien écrire, même chiffré, avant validation des deux enveloppes.
    results = [sealed("authentik", oidc), sealed("monitoring", grafana)]
    for path, data in zip(paths.values(), results):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
        print(path.name, "validé par le contrôleur")


if __name__ == "__main__":
    main()
