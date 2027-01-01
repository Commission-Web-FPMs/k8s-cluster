#!/usr/bin/env python3
"""Compare two encrypted, trusted VM captures. Never query a live database."""
import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import re
import subprocess as sp
import sys
import tarfile

from archives import laboratory, load_postgres, pipeline
from compare import MYSQL, check_cap, check_file, mysql_summary


def files(source):
    """Keep only digests in memory, ignoring timestamps, permissions and Git objects."""
    inventory = {}
    total = 0
    with sp.Popen(source, stdout=sp.PIPE) as stream:
        with tarfile.open(fileobj=stream.stdout, mode="r|gz") as archive:
            for entry in archive:
                path = PurePosixPath(entry.name)
                if path.is_absolute() or ".." in path.parts or not (entry.isfile() or entry.isdir()):
                    raise ValueError("Unexpected archive entry")
                if entry.isdir() or ".git" in path.parts:
                    continue
                total += entry.size
                if total > 300 * 1024**2 or path in inventory:
                    raise ValueError("Oversized or ambiguous archive")
                with archive.extractfile(entry) as item:
                    inventory[path] = hashlib.file_digest(item, "sha256").digest()
        while stream.stdout.read(65536):
            pass
        if stream.wait() or not inventory:
            raise ValueError("Invalid archive")
    return inventory


def capture(directory, identity):
    inputs = {}
    stamps = set()
    for kind in ("cap-pg", "actif-mysql", "cap-files", "actif-files"):
        matches = list(directory.glob(kind + "-*.age"))
        if len(matches) != 1:
            raise ValueError(f"Expected exactly one {kind} input")
        path = matches[0]
        stamps.add(path.stem.removeprefix(kind + "-"))
        inputs[kind] = check_file(path, identity)
    if len(stamps) != 1 or not re.fullmatch(r"[0-9]{8}T[0-9]{6}Z", next(iter(stamps))):
        raise ValueError("Missing or mixed capture dates")
    trees = {site: files(inputs[site + "-files"]) for site in ("cap", "actif")}
    with laboratory(with_mysql=True) as pod:
        pg = pod + ["-c", "postgres", "--"]
        mysql = pod + ["-c", "mysql", "--", *MYSQL]
        cap = load_postgres(pg, "cap", inputs["cap-pg"])
        check_cap(pg)
        pipeline(inputs["actif-mysql"], mysql, sp.DEVNULL)
        actif = mysql_summary(mysql + ["membres"])
    return cap, actif, trees


def compare(first, last):
    before, initial, old_files = first
    after, current, new_files = last
    equal = before == after
    print(f"CAP: full inventory identical={equal}")
    for prefix in ("rows", "sequence", "constraints", "indexes", "large_objects"):
        old = {row for row in before if row.startswith(prefix + "|")}
        new = {row for row in after if row.startswith(prefix + "|")}
        print(f"CAP {prefix}: unchanged={len(old & new)} previous={len(old)} current={len(new)}")
    for table in sorted(initial):
        old, new = initial[table], current[table]
        equal &= old == new
        print(f"Actif {table}: previous={old[0]} current={new[0]} identical={old == new}")
    for site, old in old_files.items():
        new = new_files[site]
        equal &= old == new
        changed = sum(old[k] != new[k] for k in old.keys() & new.keys())
        print(f"{site} files: added={len(new.keys() - old.keys())} "
              f"removed={len(old.keys() - new.keys())} modified={changed}")
    return equal


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("previous", type=Path)
    parser.add_argument("current", type=Path)
    args = parser.parse_args()
    if not os.environ.get("KUBECONFIG") or args.previous.samefile(args.current):
        parser.error("Choose the Commission kubeconfig and two distinct private source directories")
    os.umask(0o077)
    return 0 if compare(capture(args.previous, args.identity), capture(args.current, args.identity)) else 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (OSError, ValueError, RuntimeError, EOFError, IndexError, sp.SubprocessError, tarfile.TarError):
        print("Comparison incomplete. Check the encrypted inputs and the temporary environment.", file=sys.stderr)
        sys.exit(2)
