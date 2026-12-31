#!/usr/bin/env python3
"""Snapshot, encrypt and rehearse a Carte Fédé or Authentik logical backup."""

import argparse
from contextlib import contextmanager
import datetime
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import shlex
import subprocess as sp
import sys

HERE = Path(__file__).resolve().parent
INVENTORY = (HERE / "inventory.sql").read_bytes()
KUBE = ["kubectl", "--context", "comweb-k8s-dev"]
PSQL = ["psql", "-XAtq", "-v", "ON_ERROR_STOP=1"]
DATABASES = {"main": "carte_fede_main", "dev": "carte_fede_dev", "authentik": "authentik", "vm": "membres"}


def source(name):
    """Resolve the primary once. A failover must abort, never switch snapshot."""
    db = DATABASES[name]
    if name == "vm":
        host = os.environ["CARTE_VM"]
        jump = os.environ["CARTE_JUMP"]
        if not all(re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9.@_-]+", h) for h in (host, jump)):
            raise ValueError("Invalid SSH target")
        ssh = ["ssh", "-S", "none", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes", "-J", jump, host]

        def vm_command(*args):
            cmd = 'exec "$@" -U "$POSTGRES_USER"'
            return ssh + [shlex.join(["docker", "exec", "-i", "carte-fede-test-db-1",
                                       "sh", "-ec", cmd, "pg-client", *args, "-d", db])]
        return vm_command
    pod = sp.check_output(KUBE + ["-n", "comweb-db", "get", "clusters.postgresql.cnpg.io", "comweb-db",
                                  "-o", "jsonpath={.status.currentPrimary}"]).decode()
    if not re.fullmatch(r"comweb-db-\d+", pod):
        raise ValueError("No current primary")
    prefix = KUBE + ["-n", "comweb-db", "exec", "-i", pod, "-c", "postgres", "--"]
    return lambda *args: prefix + [*args, "-d", db]


def inventory(data):
    lines = data.decode().splitlines()
    if not any(row.startswith("rows|") for row in lines) or "large_objects|0" not in lines:
        raise ValueError("Incomplete inventory or unsupported PostgreSQL large objects")
    return lines


def pipeline(producer, consumer, output):
    # Avoid logging server errors (they may include row contents).
    with sp.Popen(producer, stdin=sp.DEVNULL, stdout=sp.PIPE, stderr=sp.DEVNULL) as p:
        try:
            q = sp.run(consumer, stdin=p.stdout, stdout=output, stderr=sp.DEVNULL)
        finally:
            p.stdout.close()
        if p.wait() or q.returncode:
            raise RuntimeError(f"Pipeline failed ({p.returncode}, {q.returncode})")


def backup(args):
    db = source(args.target)
    dest = args.directory.resolve()
    if dest.is_relative_to(HERE.parents[1]):
        raise ValueError("Backups must stay outside the Git repository")
    dest.mkdir(parents=True, mode=0o700, exist_ok=True)
    suffix = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    directory = dest / f"{args.target}-{suffix}"
    directory.mkdir(mode=0o700)
    archive = directory / "database.dump.age"
    encrypt = ["age", "-R", args.recipients]
    print(f"Snapshot {directory.name}", flush=True)
    with sp.Popen(db(*PSQL), stdin=sp.PIPE, stdout=sp.PIPE, stderr=sp.DEVNULL) as tx:
        try:
            tx.stdin.write(b"BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\n"
                           b"SET LOCAL statement_timeout='90s';\n"
                           b"SET LOCAL idle_in_transaction_session_timeout='180s';\n"
                           b"SELECT pg_export_snapshot();\n")
            tx.stdin.flush()
            snapshot = tx.stdout.readline().strip().decode()
            if not re.fullmatch(r"[A-Fa-f0-9]+-[A-Fa-f0-9]+-\d+", snapshot):
                raise RuntimeError("Unable to export snapshot")
            with archive.open("xb") as out:
                pipeline(db("pg_dump", "-Fc", "--lock-wait-timeout=5s", "--snapshot", snapshot), encrypt, out)
            data, _ = tx.communicate(INVENTORY + b"\nROLLBACK;\n", timeout=120)
            if tx.returncode:
                raise RuntimeError("Inventory query failed")
        finally:
            if tx.poll() is None:
                tx.terminate()
    with archive.open("rb") as f:
        digest = hashlib.file_digest(f, "sha256").hexdigest()
    manifest = {"target": args.target, "sha256": digest, "inventory": inventory(data)}
    # Manifest written last. Partial attempts are never valid inputs to restore.
    with (directory / "manifest.json.age").open("xb") as out:
        sp.run(encrypt, input=json.dumps(manifest).encode(), stdout=out, check=True)
    print(f"{directory.name} encrypted, {archive.stat().st_size} bytes, SHA256 {digest}")


@contextmanager
def laboratory(with_mysql=False):
    ns = "carte-restore-" + secrets.token_hex(6)
    kube = KUBE + ["-n", ns]
    print(f"Temporary namespace {ns}", flush=True)
    sp.run(KUBE + ["create", "namespace", ns], check=True)
    try:
        # Apply the namespace-wide isolation before creating a single pod.
        sp.run(kube + ["create", "-f", "-"], input=json.dumps({
            "apiVersion": "networking.k8s.io/v1", "kind": "NetworkPolicy", "metadata": {"name": "deny-all"},
            "spec": {"podSelector": {}, "policyTypes": ["Ingress", "Egress"]},
        }).encode(), check=True)
        pod = (HERE / "restore-pod.yaml").read_bytes()
        if with_mysql:
            pod = sp.check_output(kube + ["patch", "--local", "-f", "-", "--type=strategic",
                                         "--patch-file", HERE / "with-mysql.yaml", "-o", "json"], input=pod)
        sp.run(kube + ["create", "-f", "-"], input=pod, check=True)
        sp.run(kube + ["wait", "pod/rehearsal", "--for=condition=Ready", "--timeout=120s"], check=True)
        yield kube + ["exec", "-i", "rehearsal"]
    finally:
        sp.run(KUBE + ["delete", "namespace", ns, "--timeout=120s"], check=True)


def validated(directory, identity):
    decrypt = ["age", "-d", "-i", identity]
    manifest = json.loads(sp.check_output(decrypt + [directory / "manifest.json.age"]))
    target = manifest["target"]
    if target not in DATABASES:
        raise ValueError("Unknown source")
    archive = directory / "database.dump.age"
    with archive.open("rb") as f:
        if manifest["sha256"] != hashlib.file_digest(f, "sha256").hexdigest():
            raise ValueError("Archive checksum mismatch")
    return target, decrypt + [archive], manifest["inventory"]


def load_postgres(pod, target, decrypt, expected=None):
    name = "test_" + target
    # Only the disposable cluster has a role named rehearsal, never reuse the source owner.
    create = ["createdb", "--template=template0", "--owner=rehearsal", "--encoding=UTF8"]
    if target != "authentik":
        create.extend(["--locale-provider=icu", "--icu-locale=en-US"])
    sp.run(pod + create + [name], check=True)
    pipeline(decrypt, pod + ["pg_restore", "--single-transaction", "--no-owner",
             "--no-privileges", "--no-tablespaces", "--role=rehearsal", "-d", name], sp.DEVNULL)
    data = sp.check_output(pod + PSQL + ["-d", name], input=INVENTORY, stderr=sp.DEVNULL)
    actual = inventory(data)
    if expected is not None and actual != expected:
        # Do not log checksums or rows.
        keys = {tuple(x.split("|")[:2]) for x in set(actual) ^ set(expected)}
        raise RuntimeError(f"Inventory differs for {len(keys)} objects")
    rows = [line.split("|") for line in actual if line.startswith("rows|")]
    print(f"{name} restored: {len(rows)} relations, {sum(int(row[2]) for row in rows)} rows", flush=True)
    return actual


def restore(args):
    source_dump = validated(args.directory.resolve(), args.identity)
    with laboratory() as pod:
        load_postgres(pod + ["-c", "postgres", "--"], *source_dump)
        print("Inventory identical", flush=True)


def main():
    os.umask(0o077)
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True)
    save = sub.add_parser("backup")
    save.add_argument("target", choices=DATABASES)
    save.add_argument("directory", type=Path)
    save.add_argument("--recipients", required=True, type=Path)
    save.set_defaults(run=backup)
    test = sub.add_parser("restore")
    test.add_argument("directory", type=Path)
    test.add_argument("--identity", required=True, type=Path)
    test.set_defaults(run=restore)
    args = parser.parse_args()
    if not os.environ.get("KUBECONFIG"):
        parser.error("Set the dedicated KUBECONFIG explicitly")
    args.run(args)


if __name__ == "__main__":
    try:
        main()
    except sp.SubprocessError as error:
        sys.exit(f"External command failed: {type(error).__name__}. Check access and pod state.")
