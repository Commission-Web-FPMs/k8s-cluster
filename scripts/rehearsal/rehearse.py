#!/usr/bin/env python3
"""Exercise the production schema transition on disposable, isolated copies."""
import argparse
import json
import os
from pathlib import Path
import subprocess as sp
import sys

from pod import HERE, laboratory
from archives import INVENTORY, PSQL, inventory, load_postgres, pipeline
from compare import MYSQL, TABLES, check_cap, check_file


def backend(app, cmd, data=None, counts=False):
    """Suppress all application logs. Only aggregate numeric results may leave."""
    result = sp.run(app + ["python", *cmd], input=data, capture_output=True)
    label = cmd[1] if cmd[0] == "-m" else "application controls"
    if result.returncode:
        # Never pass a database exception or a row from the archive to the log.
        details = [name for name in ("OperationalError", "ProgrammingError", "ValueError",
                   "IntegrityError", "RuntimeError", "PermissionError", "KeyError", "FileNotFoundError",
                   "Image absente", "Profil absent", "Identifiant dupliqué", "Colonnes absentes")
                   if name.encode() in result.stderr]
        raise RuntimeError(f"{label} failed, categories: {details}")
    if counts:
        obj = json.loads(result.stdout)
        if not all(type(v) in (int, bool) for v in obj.values()):
            raise ValueError("Non-numeric output suppressed")
        print(label, json.dumps(obj, sort_keys=True))
    else:
        print(label, "passed")


def cap(db, app, dump, files):
    before = load_postgres(db, "cap", dump)
    check_cap(db)
    sp.run(db + PSQL + ["-d", "test_cap"], input=b"ALTER ROLE rehearsal LOGIN;", check=True)
    pipeline(files, app + ["python", "-c", (HERE / "cap_files.py").read_text()], sp.DEVNULL)
    check = (HERE / "cap_check.py").read_bytes()
    backend(app, ["-", "before"], check, counts=True)

    def state():
        return inventory(sp.check_output(db + PSQL + ["-d", "test_cap"], input=INVENTORY, stderr=sp.DEVNULL))

    cmd = ["-m", "app.bootstrap", "--import-legacy"]
    backend(app, cmd + ["--dry-run"])
    if before != state():
        raise ValueError("CAP dry-run changed the database")
    backend(app, cmd)
    after = state()
    old = set(row for row in before if row.startswith("rows|"))
    names = {row.split("|")[1] for row in after if row.startswith("rows|") and row not in old}
    if not old.issubset(after) or names != {"cap_identity", "cap_document"}:
        raise ValueError("Historical CAP tables changed or unexpected schema added")
    backend(app, cmd)
    backend(app, ["-m", "app.identities"],
            b"user_id,issuer,subject,reviewed,privileged_reviewed\n", counts=True)
    backend(app, ["-", "after"], check, counts=True)
    check_cap(db)
    if state() != after:
        raise ValueError("CAP replay changed data")


def actif(db, app, dump):
    cli = db + [x.replace("/tmp/mysql.sock", "/socket/mysql.sock") for x in MYSQL]
    pipeline(dump, cli, sp.DEVNULL)
    cli.append("membres")
    sp.run(cli, check=True, input=b"""
      CREATE USER 'rehearsal'@'localhost';
      GRANT SELECT, CREATE, INDEX, REFERENCES ON membres.* TO 'rehearsal'@'localhost';
    """, stderr=sp.DEVNULL)

    def state():
        # Verify the original rows, including credentials, without exporting them.
        sql = ["SET time_zone='+00:00'", "SET SESSION group_concat_max_len=4194304", "START TRANSACTION READ ONLY"]
        for table, columns in TABLES.items():
            sql.append(f"""SELECT n,coalesce(length(fp),0),sha2(coalesce(fp,''),256)
                    FROM (SELECT count(*) AS n,
                    group_concat(sha2(json_array({columns}),256) ORDER BY id SEPARATOR '') AS fp
                    FROM {table}) AS hashes""")
        result = sp.check_output(cli, input=(";\n".join(sql)+";\nROLLBACK;\n").encode(),
                                 stderr=sp.DEVNULL).splitlines()
        for row in result:
            count, size, digest = row.split()
            if int(size) != 64 * int(count) or len(digest) != 64:
                raise ValueError("Partial Actif fingerprint")
        if len(result) != len(TABLES):
            raise ValueError("Missing Actif table")
        return result

    before = state()
    for _ in range(2):
        backend(app, ["-m", "identities", "--prepare-schema"])
        if state() != before:
            raise ValueError("Actif schema migration changed historical rows")
    backend(app, ["-m", "identities"], b"[]", counts=True)
    backend(app, ["-"], (HERE / "actif_check.py").read_bytes(), counts=True)
    if state() != before:
        raise ValueError("Actif checks changed data")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("target", choices=("cap", "actif"))
    parser.add_argument("--backend", required=True, help="Verified backend digest, sha256:...")
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--dump", type=Path, required=True)
    parser.add_argument("--files", type=Path)
    args = parser.parse_args()
    if not os.environ.get("KUBECONFIG"):
        parser.error("Select the Commission Web kubeconfig explicitly")
    if (args.target == "cap") != bool(args.files):
        parser.error("--files is required for CAP only")
    dump = check_file(args.dump, args.identity)
    files = check_file(args.files, args.identity) if args.files else None
    with laboratory(args.target, args.backend) as (db, app):
        if args.target == "cap":
            cap(db, app, dump, files)
        else:
            actif(db, app, dump)
    print(f"{args.target}: historical rows preserved, schema replay successful, no identity applied")


if __name__ == "__main__":
    try:
        main()
    except sp.SubprocessError as error:
        sys.exit(f"External command failed: {type(error).__name__}. Check access and pod state.")
