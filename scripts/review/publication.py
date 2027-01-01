#!/usr/bin/env python3
"""Check staged Git content, or every tree in a local revision range, before publication."""

import argparse
import re
import subprocess
import sys


SQL_SCRIPTS = {"scripts/restore/inventory.sql", "scripts/restore/identities.sql"}
PRIVATE = re.compile(
    r"(^|/)(backups?|dumps?|sauvegardes?)(/|$)|(^|/)(kubeconfig|\.env)(\.|$)|"
    r"\.(age|agekey|bak|backup|dump|pgdump|sql|tar|tgz|gz|bz2|xz|zst|zip|7z|sqlite\d*|db3?|"
    r"csv|tsv|jsonl|xlsx?|pem|p12|pfx|key|kubeconfig)(\.|$)", re.I)
HEADERS = (b"PGDMP", b"SQLite format 3\0", b"age-encryption.org/v1", b"-----BEGIN AGE ENCRYPTED FILE",
           b"PK\x03\x04", b"\x1f\x8b\x08", b"\xfd7zXZ\0", b"BZh", b"\x28\xb5\x2f\xfd", b"7z\xbc\xaf\x27\x1c")
MARKERS = re.compile(rb"^-- (PostgreSQL database|MySQL|MariaDB) dump|^COPY .+ FROM stdin;|"
                     rb"-----BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-----|AGE-SECRET-KEY-1[A-Z0-9]{40,}|"
                     rb"^\s*(client-key-data|client-certificate-data):\s+\S+", re.M)


def git(*args):
    return subprocess.check_output(["git", *args])


def private_name(name):
    if name in SQL_SCRIPTS or name == ".env.example":
        return False
    return bool(PRIVATE.search(name))


def private_content(data):
    return data.startswith(HEADERS) or data[257:262] == b"ustar" or bool(MARKERS.search(data))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--since", help="Check all commits from this local ancestor (exclusive) to HEAD")
    args = parser.parse_args()
    trees = [None]
    if args.since:
        base = git("rev-parse", "--verify", "--end-of-options", args.since + "^{commit}").decode().strip()
        git("merge-base", "--is-ancestor", base, "HEAD")
        trees = git("rev-list", base + "..HEAD").decode().splitlines() or ["HEAD"]
    checked = set()
    for tree in trees:
        records = git("ls-tree", "-rz", tree) if tree else git("ls-files", "--stage", "-z")
        for entry in records.rstrip(b"\0").split(b"\0"):
            metadata, raw_name = entry.split(b"\t", 1)
            mode, kind, oid = metadata.split()
            name = raw_name.decode(errors="replace")
            if not tree:
                oid, stage = kind, oid
                if stage != b"0":
                    sys.exit("Unresolved index entries")
            if mode not in (b"100644", b"100755") or private_name(name):
                sys.exit(f"Review file type or private path before publishing: {name!r}")
            if oid in checked:
                continue
            if private_content(git("cat-file", "blob", oid.decode())):
                sys.exit(f"Potential archive, key or database export in {name!r}")
            checked.add(oid)
    print(f"Checked {len(checked)} distinct Git blobs in {len(trees)} tree(s)")


if __name__ == "__main__":
    main()
