#!/usr/bin/env python3
"""Vérifier hors ligne les frontières GitOps et les cibles HTTPS du rendu Kustomize."""

import base64
import os
from pathlib import Path
import re
import subprocess
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from verify import DASHBOARDS, GRAFANA, expected_probes


def render(path):
    output = subprocess.check_output(
        ["kubectl", "kustomize", str(path)], env={**os.environ, "KUBECONFIG": os.devnull}
    )
    objects = {}
    for obj in yaml.safe_load_all(output):
        if not obj:
            continue
        meta = obj["metadata"]
        key = obj["kind"], meta.get("namespace"), meta["name"]
        assert key not in objects, "Ressource en double"
        objects[key] = obj
    return objects


def check_application(bootstrap, name, objects, namespace, secrets):
    project = bootstrap["AppProject", "argocd", name]["spec"]
    app = bootstrap["Application", "argocd", name]["spec"]
    assert app["project"] == name and app["source"]["targetRevision"] == "main"
    assert app["source"]["path"] == "manifests/monitoring" + ("/identity" if namespace == "authentik" else "")
    assert project["sourceRepos"] == [app["source"]["repoURL"]]
    assert project["clusterResourceWhitelist"] == []
    assert project["destinations"] == [app["destination"]]
    assert app["destination"]["namespace"] == namespace
    assert app["destination"]["server"] == "https://kubernetes.default.svc"
    for (kind, ns, resource), obj in objects.items():
        assert ns == namespace and kind != "Secret", "Namespace ou secret non conforme"
        group = obj["apiVersion"].rpartition("/")[0]
        assert {"group": group, "kind": kind} in project["namespaceResourceWhitelist"]
        if kind == "Service":
            assert obj["spec"].get("type", "ClusterIP") == "ClusterIP" and not obj["spec"].get("externalIPs")
        if kind in {"Deployment", "DaemonSet", "Job"}:
            pod = obj["spec"]["template"]["spec"]
            needs_api = ns == "monitoring" and resource in ("prometheus", "kube-state-metrics")
            assert pod["automountServiceAccountToken"] is needs_api
            if needs_api:
                assert pod["serviceAccountName"] == resource
            assert pod["securityContext"]["runAsNonRoot"] is True
            for container in pod.get("initContainers", []) + pod["containers"]:
                assert re.search(r"@sha256:[0-9a-f]{64}$", container["image"]), "Image non épinglée"
                security = container["securityContext"]
                assert security["allowPrivilegeEscalation"] is False
                assert security["capabilities"] == {"drop": ["ALL"]}
    assert {name for kind, _, name in objects if kind == "SealedSecret"} == set(secrets)
    for secret, keys in secrets.items():
        check_secret(objects["SealedSecret", namespace, secret], namespace, secret, keys)


def check_secret(sealed, namespace, name, keys):
    for scope in ("cluster-wide", "namespace-wide"):
        assert f"sealedsecrets.bitnami.com/{scope}" not in sealed["metadata"].get("annotations", {})
    spec = sealed["spec"]
    assert set(spec) == {"template", "encryptedData"}
    assert set(spec["template"]) == {"metadata", "type"}
    assert spec["template"]["metadata"] == {"name": name, "namespace": namespace}
    assert spec["template"]["type"] == "Opaque"
    assert set(spec["encryptedData"]) == keys
    for value in spec["encryptedData"].values():
        assert len(base64.b64decode(value, validate=True)) > 256, "Enveloppe de secret trop courte"


def main():
    if not __debug__:
        sys.exit("Exécuter sans optimisation Python")
    root = DASHBOARDS.parent
    sources = yaml.safe_load((root.parent / "kustomization.yaml").read_text())["resources"]
    assert [s.rstrip("/") for s in sources if s.startswith("monitoring/")] == ["monitoring/bootstrap"]
    bootstrap = render(root / "bootstrap")
    monitoring = render(root)
    identity = render(root / "identity")
    assert not (bootstrap.keys() & monitoring.keys() or bootstrap.keys() & identity.keys())
    assert not any(kind == "Secret" for kind, _, _ in bootstrap)
    isolation = bootstrap["NetworkPolicy", "monitoring", "isolation"]["spec"]
    assert isolation["podSelector"] == {} and set(isolation["policyTypes"]) == {"Ingress", "Egress"}
    assert isolation["ingress"] == isolation["egress"] == []
    labels = bootstrap["Namespace", None, "monitoring"]["metadata"]["labels"]
    assert labels["pod-security.kubernetes.io/enforce"] == "restricted"
    common = {"client-id", "client-secret"}
    check_application(bootstrap, "monitoring-identity", identity, "authentik", {
        "grafana-authentik": common, "ntfy-authentik": common,
    })
    check_application(bootstrap, "monitoring", monitoring, "monitoring", {
        "grafana-authentik": common | {"secret-key", "metrics-password", "bootstrap-password"},
        "ntfy-authentik": common | {"cookie-secret", "reader-header"},
        "ntfy-service": {"auth-users", "auth-tokens", "web-push-private-key", "web-push-public-key",
                         "web-push-email-address"},
        "alertmanager-delivery": {"smtp-from", "smtp-to", "smtp-password", "ntfy-token"},
    })

    routes = [obj["spec"] for (kind, _, _), obj in monitoring.items() if kind == "HTTPRoute"]
    assert len(routes) == 1 and routes[0]["hostnames"] == [GRAFANA] and routes[0]["rules"]
    for rule in routes[0]["rules"]:
        assert rule["backendRefs"] == [{"name": "grafana", "port": 3000}]
        assert any("Authorization" in f.get("requestHeaderModifier", {}).get("remove", [])
                   for f in rule["filters"])
    configs = {k: v for (kind, _, _), obj in monitoring.items() if kind == "ConfigMap"
               for k, v in obj["data"].items()}
    assert {k: v for k, v in configs.items() if k.endswith(".json")} == {
        f.name: f.read_text() for f in DASHBOARDS.glob("*.json")
    }
    jobs = yaml.safe_load(configs["prometheus.yml"])["scrape_configs"]
    probes = next(job["static_configs"] for job in jobs if job["job_name"] == "blackbox")
    modules = yaml.safe_load(configs["blackbox.yml"])["modules"]
    expected = expected_probes()
    for probe in probes:
        labels = probe["labels"]
        url, module = expected.pop((labels["namespace"], labels["endpoint"]))
        assert probe["targets"] == [url] and labels["module"] == module
        http = modules[module]["http"]
        assert http["fail_if_not_ssl"] and not http["follow_redirects"]
    assert not expected
    print(f"Deux applications isolées, six enveloppes, {len(routes)} routes et {len(probes)} sondes HTTPS")


if __name__ == "__main__":
    main()
