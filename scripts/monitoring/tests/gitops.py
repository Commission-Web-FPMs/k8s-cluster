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
from verify import DASHBOARDS, GRAFANA, STATIC_TARGETS, expected_probes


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


def check_delivery(monitoring, route, configs):
    domain = "ntfy.web.magellan.fpms.ac.be"
    assert route["hostnames"] == [domain]
    assert route["parentRefs"] == [{"name": "public", "namespace": "traefik", "sectionName": "http"}]
    root, *rules = route["rules"]
    assert root["matches"] == [{"method": "GET", "path": {"type": "Exact", "value": "/"}}]
    assert not root.get("backendRefs") and root["filters"][0]["requestRedirect"] == {
        "scheme": "https", "path": {"type": "ReplaceFullPath", "replaceFullPath": "/comweb-alertes"},
        "statusCode": 302,
    }
    allowed = {("GET", "/" + path) for path in (
        "oauth2/start", "oauth2/callback", "oauth2/sign_out", "app.html", "config.js", "settings",
        "sw.js", "manifest.webmanifest", "v1/config", "static", "comweb-alertes",
        "comweb-alertes/auth", "comweb-alertes/json", "comweb-alertes/sse",
        "comweb-alertes/raw", "comweb-alertes/ws",
    )}
    allowed.update({("POST", "/v1/webpush"), ("DELETE", "/v1/webpush")})
    for rule in rules:
        assert rule["backendRefs"] == [{"name": "ntfy", "port": 4180}]
        assert any("Authorization" in f.get("requestHeaderModifier", {}).get("remove", [])
                   for f in rule["filters"])
        for match in rule["matches"]:
            value = match["path"]["value"]
            allowed.remove((match["method"], value))
            assert match["path"]["type"] == ("PathPrefix" if value == "/static" else "Exact")
            if value in {"/comweb-alertes/ws", "/v1/webpush"}:
                assert match["headers"] == [{"type": "Exact", "name": "Origin", "value": "https://" + domain}]
    assert not allowed

    for service, peers in (("ntfy", {"traefik": 4180, "alertmanager": 8080, "prometheus": 9090}),
                           ("alertmanager", {"prometheus": 9093})):
        policy = monitoring["NetworkPolicy", "monitoring", service]["spec"]
        assert policy["podSelector"]["matchLabels"] == {"app.kubernetes.io/name": service}
        for rule in policy["ingress"]:
            peer, = rule["from"]
            name = peer["podSelector"]["matchLabels"]["app.kubernetes.io/name"]
            expected = {"matchLabels": {"kubernetes.io/metadata.name": "traefik"}} if name == "traefik" else None
            assert peer.get("namespaceSelector") == expected
            assert rule["ports"] == [{"port": peers.pop(name), "protocol": "TCP"}]
        assert not peers
        pod = monitoring["Deployment", "monitoring", service]["spec"]["template"]["spec"]
        assert all(c["securityContext"]["readOnlyRootFilesystem"]
                   for c in pod["containers"] + pod.get("initContainers", []))
        for volume in pod["volumes"]:
            for source in volume.get("projected", {}).get("sources", []) + [volume]:
                if "configMap" in source:
                    assert ("ConfigMap", "monitoring", source["configMap"]["name"]) in monitoring
    server = yaml.safe_load(configs["server.yml"])
    containers = monitoring["Deployment", "monitoring", "ntfy"]["spec"]["template"]["spec"]["containers"]
    proxy_args = next(c["args"] for c in containers if c["name"] == "oauth2-proxy")
    assert {arg for arg in proxy_args if arg.startswith("--skip-auth-route")} == {
        "--skip-auth-route=GET=^/manifest[.]webmanifest$",
        "--skip-auth-route=GET=^/static/images/pwa-(192x192|512x512)[.]png$",
    }
    assert server["auth-default-access"] == "deny-all" and not server["upstream-base-url"]
    assert not server["enable-login"] and not server["enable-signup"]
    assert server["cache-duration"] == server["web-push-expiry-duration"] == "24h"
    assert server["web-push-expiry-warning-duration"] == "20h"
    assert server["auth-access"] == ["lecteur:comweb-alertes:ro", "alertmanager:comweb-alertes:wo"]
    proxy = yaml.safe_load(configs["oauth2-proxy.yaml"])
    provider, = proxy["providers"]
    assert provider["allowedGroups"] == ["ntfy-readers"] and provider["code_challenge_method"] == "S256"
    assert provider["scope"] == "openid profile email" and not provider["oidcConfig"]["insecureSkipNonce"]
    upstream, = proxy["upstreamConfig"]["upstreams"]
    assert upstream["uri"] == "http://127.0.0.1:8080"
    for forbidden in ("/v1/account", "/v1/account/token", "/metrics", "/comweb-alertes/publish", "/autre"):
        assert not re.match(upstream["path"], forbidden)
    auth, = [h for h in proxy["injectRequestHeaders"] if h["name"] == "Authorization"]
    assert not auth["preserveRequestValue"] and auth["values"] == [
        {"secretSource": {"fromFile": "/etc/ntfy/reader-header"}}]
    delivery = yaml.safe_load(configs["alertmanager.yml"])
    assert delivery["global"]["smtp_require_tls"]
    assert "smtp_auth_password" not in delivery["global"]
    assert delivery["global"]["smtp_auth_password_file"] == "/etc/alertmanager/access/smtp-password"
    for receiver in delivery["receivers"]:
        for hook in receiver.get("webhook_configs", []):
            assert hook["url"].startswith("http://ntfy:8080/comweb-alertes?template=comweb&")
            assert hook["send_resolved"] and not hook["http_config"]["follow_redirects"]
            assert set(hook["payload"]) == {"alertname", "status", "count", "severity"}
            assert hook["http_config"]["authorization"] == {
                "type": "Bearer", "credentials_file": "/etc/alertmanager/access/ntfy-token"}
        for email in receiver.get("email_configs", []):
            assert email["send_resolved"] and email["to"] == "__SMTP_TO__"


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

    routes = {name: obj["spec"] for (kind, _, name), obj in monitoring.items() if kind == "HTTPRoute"}
    assert set(routes) == {"grafana", "ntfy"} and routes["grafana"]["hostnames"] == [GRAFANA]
    assert routes["grafana"]["rules"]
    for rule in routes["grafana"]["rules"]:
        assert rule["backendRefs"] == [{"name": "grafana", "port": 3000}]
        assert any("Authorization" in f.get("requestHeaderModifier", {}).get("remove", [])
                   for f in rule["filters"])
    configs = {k: v for (kind, _, _), obj in monitoring.items() if kind == "ConfigMap"
               for k, v in obj["data"].items()}
    check_delivery(monitoring, routes["ntfy"], configs)
    assert {k: v for k, v in configs.items() if k.endswith(".json")} == {
        f.name: f.read_text() for f in DASHBOARDS.glob("*.json")
    }
    prometheus = yaml.safe_load(configs["prometheus.yml"])
    manager, = prometheus["alerting"]["alertmanagers"]
    assert manager == {"api_version": "v2", "follow_redirects": False,
                       "static_configs": [{"targets": [STATIC_TARGETS["alertmanager"]]}]}
    jobs = prometheus["scrape_configs"]
    for name, address in STATIC_TARGETS.items():
        target, = [job for job in jobs if job["job_name"] == name]
        assert target["static_configs"] == [{"targets": [address]}] and not target["follow_redirects"]
    probes = next(job["static_configs"] for job in jobs if job["job_name"] == "blackbox")
    modules = yaml.safe_load(configs["blackbox.yml"])["modules"]
    expected = expected_probes()
    for probe in probes:
        labels = probe["labels"]
        url, module = expected.pop((labels["namespace"], labels["endpoint"]))
        assert probe["targets"] == [url] and labels["module"] == module
        http = modules[module]["http"]
        assert http["fail_if_not_ssl"] and not http["follow_redirects"]
        if module == "https_ntfy_auth":
            matcher, = http["fail_if_header_not_matches"]
            assert http["valid_status_codes"] == [302]
            assert matcher["header"] == "Location" and not matcher["allow_missing"]
            assert re.match(matcher["regexp"], "https://auth.fede.fpms.ac.be/application/o/authorize/?client_id=ntfy&")
            assert not re.match(matcher["regexp"], "https://example.invalid/application/o/authorize/?client_id=ntfy")
    assert not expected
    print(f"Deux applications isolées, six enveloppes, {len(routes)} routes et {len(probes)} sondes HTTPS")


if __name__ == "__main__":
    main()
