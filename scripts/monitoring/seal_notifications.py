#!/usr/bin/env python3
"""Sceller en mémoire les accès ntfy, OIDC et SMTP sans exporter les secrets source."""

import argparse
import base64
import json
import re
import secrets
import subprocess

from seal import DIRECTORY, check_cluster, kubectl, sealed

FILES = {
    ("authentik", "ntfy-authentik"): "identity/ntfy.sealed.yaml",
    ("monitoring", "ntfy-authentik"): "credentials/ntfy-authentik.sealed.yaml",
    ("monitoring", "ntfy-service"): "credentials/ntfy-service.sealed.yaml",
    ("monitoring", "alertmanager-delivery"): "credentials/alertmanager-delivery.sealed.yaml",
}


def read_keys(namespace, name, *keys):
    data = json.loads(kubectl("-n", namespace, "get", "secret", name, "-o", "json"))["data"]
    return {key: base64.b64decode(data[key], validate=True).decode().strip() for key in keys}


def generate(ntfy, rotate):
    def cli(*args, stdin=""):
        return subprocess.run([ntfy, *args], input=stdin, capture_output=True,
                              text=True, timeout=30, check=True).stdout.strip()

    def user(name):
        password = secrets.token_urlsafe(36)
        digest = cli("user", "hash", stdin=f"{password}\n{password}\n")
        if not re.fullmatch(r"\$2[aby]\$\d\d\$[a-zA-Z0-9./]{53}", digest):
            raise ValueError("Format du hachage ntfy")
        return f"{name}:{digest}:user"

    if rotate:
        vapid = read_keys("monitoring", "ntfy-service", "web-push-public-key", "web-push-private-key")
    else:
        vapid = dict(re.findall(r"^(web-push-(?:public|private)-key): (\S+)$",
                                cli("webpush", "keys"), re.M))
    if not all(vapid.get(f"web-push-{part}-key") for part in ("public", "private")):
        raise ValueError("Clés Web Push")
    reader, writer = cli("token", "generate"), cli("token", "generate")
    if reader == writer or not all(re.fullmatch(r"tk_[a-zA-Z0-9]{29}", x) for x in (reader, writer)):
        raise ValueError("Jetons ntfy")
    # Les mots de passe générés ne sont jamais conservés. Les deux services
    # utilisent des jetons différents, chacun limité à une seule opération.
    users = ",".join(user(name) for name in ("lecteur", "alertmanager"))
    mail = read_keys("carte-fede-main", "carte-fede-backend-credentials", "MAIL_ADDRESS", "MAIL_PASSWORD")
    sender = mail["MAIL_ADDRESS"]
    if not re.fullmatch(r"[a-zA-Z0-9._-]+@gmail\.com", sender) or not mail["MAIL_PASSWORD"]:
        raise ValueError("Relais SMTP inattendu")
    to = sender.replace("@", "+supervision@")
    oidc = {"client-id": "ntfy", "client-secret": secrets.token_hex(48)}
    return {
        ("authentik", "ntfy-authentik"): oidc,
        ("monitoring", "ntfy-authentik"): {
            **oidc, "cookie-secret": base64.urlsafe_b64encode(secrets.token_bytes(32)).decode(),
            "reader-header": "Bearer " + reader,
        },
        ("monitoring", "ntfy-service"): {
            **vapid, "web-push-email-address": to, "auth-users": users,
            "auth-tokens": f"lecteur:{reader}:web,alertmanager:{writer}:publication",
        },
        ("monitoring", "alertmanager-delivery"): {
            "ntfy-token": writer, "smtp-from": sender, "smtp-to": to, "smtp-password": mail["MAIL_PASSWORD"],
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--ntfy", default="ntfy", help="binaire ntfy incluant les commandes serveur")
    parser.add_argument("--rotate", action="store_true", help="renouveler les accès, conserver les clés Web Push")
    args = parser.parse_args()
    if not args.rotate and any((DIRECTORY / p).exists() for p in FILES.values()):
        raise SystemExit("Enveloppes existantes, utiliser --rotate pour un renouvellement coordonné.")
    check_cluster()
    try:
        # Toutes les enveloppes doivent être strictes et acceptées avant la première écriture.
        values = generate(args.ntfy, args.rotate)
        results = {path: sealed(ns, values[ns, name], name) for (ns, name), path in FILES.items()}
    except (ValueError, KeyError, OSError, subprocess.SubprocessError) as error:
        raise SystemExit(f"Échec du scellement, aucune écriture ({type(error).__name__})") from None
    for path, data in results.items():
        dest = DIRECTORY / path
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(data)
        print(path, "validé par le contrôleur")


if __name__ == "__main__":
    main()
