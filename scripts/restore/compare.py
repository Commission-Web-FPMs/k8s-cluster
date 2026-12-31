#!/usr/bin/env python3
"""Compare encrypted CAP / Actif / Carte Fédé / Authentik archives in an isolated pod."""

import argparse
import hashlib
import os
from pathlib import Path, PurePosixPath
import shlex
import subprocess as sp
import sys
import tarfile

from archives import HERE, INVENTORY, PSQL, inventory, laboratory, load_postgres, pipeline, validated


def check_file(path, identity):
    expected = Path(str(path) + ".sha256").read_text().split()[0]
    decrypt = ["age", "-d", "-i", identity, path]
    with sp.Popen(decrypt, stdout=sp.PIPE) as stream:
        actual = hashlib.file_digest(stream.stdout, "sha256").hexdigest()
        if stream.wait() or expected != actual:
            raise ValueError(f"{path.name}: plaintext checksum mismatch")
    return decrypt


def verify_tree(pg, target, decrypt, runner):
    # Reject symlinks, links, special files, duplicate names and parent traversal
    # before extracting a byte. Never execute the checkout or display filenames.
    files = {}
    total = 0
    with sp.Popen(decrypt, stdout=sp.PIPE) as stream:
        with tarfile.open(fileobj=stream.stdout, mode="r|gz") as tgz:
            for entry in tgz:
                path = PurePosixPath(entry.name)
                if path.is_absolute() or ".." in path.parts or not (entry.isfile() or entry.isdir()):
                    raise ValueError("Unsupported tar entry")
                if entry.isdir():
                    continue
                total += entry.size
                if total > 300 * 1024**2 or path in files:
                    raise ValueError("Oversized or ambiguous archive")
                with tgz.extractfile(entry) as src:
                    files[path] = hashlib.file_digest(src, "sha256").hexdigest()
        while stream.stdout.read(65536):
            pass
        if stream.wait() or not files:
            raise ValueError("Empty or invalid archive")
    expected = hashlib.sha256()
    business = hashlib.sha256()
    for path in sorted(files, key=os.fsencode):
        item = files[path].encode() + b"  ./" + os.fsencode(path) + b"\0"
        expected.update(item)
        if ".git" not in path.parts:
            business.update(item)
    dest = f"/tmp/{target}"
    sp.run(pg + ["mkdir", "-m", "700", dest], check=True)
    pipeline(decrypt, pg + ["tar", "--no-same-owner", "-C", dest, "-xzf", "-"], sp.DEVNULL)
    checksum = sp.check_output(pg + ["bash", "-ec",
        'set -o pipefail; cd "$1"; find . -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum --zero | sha256sum',
        "verify-tree", dest], stderr=sp.DEVNULL).split()[0].decode()
    if checksum != expected.hexdigest():
        raise ValueError(f"{target}: file list or content differs")
    # Compare content and names, excluding repository metadata and build caches.
    folder = {"cap": "site-cap", "actif": "dashboard-magellan"}[target]
    query = r"""set -eo pipefail; cd "$1"; find . \( -name .git -o -name __pycache__ -o -name node_modules -o -name .npm -o -name .cache \) -prune -o -type f -print0 | LC_ALL=C sort -z | xargs -0 sha256sum --zero | sha256sum"""
    command = shlex.join(["bash", "-ec", query, "check-live", folder])
    live = sp.check_output([runner, target, command], stderr=sp.DEVNULL).split()[0].decode()
    uploads = sum("uploads" in p.parts for p in files)
    print(f"{target}: {len(files)} files restored, {total} bytes, including {uploads} uploads, hashes identical")
    print(f"{target}: files identical to live excluding caches and Git metadata: {live == business.hexdigest()}")
    return live == business.hexdigest()


def live_cap(runner):
    command = shlex.join(["sudo", "-n", "docker", "exec", "-i", "site-cap-db-1", "sh", "-ec",
                          'psql -XAtq -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"'])
    return inventory(sp.check_output([runner, "cap", command],
                     input=b"BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;\n" + INVENTORY + b"ROLLBACK;\n",
                     stderr=sp.DEVNULL))


def check_cap(pg):
    counters = sp.check_output(pg + PSQL + ["-d", "test_cap"], input=b"""
      SELECT count(*) FROM public."order" o LEFT JOIN users u ON u.id=o.user_id WHERE u.id IS NULL;
      SELECT count(*) FROM order_item i LEFT JOIN public."order" o ON o.id=i.order_id WHERE o.id IS NULL;
      SELECT count(*) FROM membership m LEFT JOIN users u ON u.id=m.user_id WHERE u.id IS NULL;
    """).splitlines()
    if counters != [b"0", b"0", b"0"]:
        raise ValueError("CAP relationship mismatch")


MYSQL = ["mysql", "--no-defaults", "--batch", "--skip-column-names", "--binary-mode", "--local-infile=0",
         "--default-character-set=utf8mb4", "--socket=/tmp/mysql.sock", "-uroot"]
# Explicit projections make a schema change visible. No individual row is returned.
TABLES = {
    "users": "id,email,password_hash,role,is_confirmed,confirmation_sent_at,confirmed_at,created_at,updated_at",
    "observed_users": "id,normalized_username,display_username,first_seen_at,last_seen_at,last_pc_id,last_status,created_at,updated_at",
    "pc_activity_events": "id,pc_id,previous_username,username,previous_status,status,occurred_at",
    "pc_sessions": "id,pc_id,username,started_at,ended_at,created_at",
    "pc_states": "id,pc_id,current_user,status,last_seen,last_event_at,created_at,updated_at",
    "user_activity_alerts": "id,owner_user_id,monitored_username,created_at,updated_at",
}


def mysql_summary(cmd):
    sql = ["SET time_zone='+00:00'", "SET SESSION group_concat_max_len=4194304", "START TRANSACTION READ ONLY",
           "SELECT table_name,group_concat(column_name ORDER BY ordinal_position) "
           "FROM information_schema.columns WHERE table_schema='membres' GROUP BY table_name"]
    for name, cols in TABLES.items():
        sql.append(f"""SELECT n, last_id, coalesce(length(fp),0), sha2(coalesce(fp,''),256)
                    FROM (SELECT count(*) AS n,coalesce(max(id),0) AS last_id,
                    group_concat(sha2(json_array({cols}),256) ORDER BY id SEPARATOR '') AS fp
                    FROM {name}) AS hashes""")
    sql += ["SELECT count(*) FROM user_activity_alerts a LEFT JOIN users u ON u.id=a.owner_user_id WHERE u.id IS NULL",
            "SELECT count(*) FROM pc_sessions s LEFT JOIN pc_states p ON p.pc_id=s.pc_id WHERE p.id IS NULL",
            "SELECT count(*) FROM pc_activity_events a LEFT JOIN pc_states p ON p.pc_id=a.pc_id WHERE p.id IS NULL",
            "ROLLBACK"]
    output = sp.check_output(cmd, input=(";\n".join(sql)+";\n").encode(), stderr=sp.DEVNULL).decode().splitlines()
    if len(output) != 2 * len(TABLES) + 3 or dict(row.split("\t") for row in output[:len(TABLES)]) != TABLES:
        raise ValueError("Unexpected Actif schema")
    if output[-3:] != ["0", "0", "0"]:
        raise ValueError("Actif orphan records")
    result = {}
    for table, row in zip(TABLES, output[len(TABLES):-3], strict=True):
        count, highest, length, digest = row.split("\t")
        if int(length) != int(count) * 64 or len(digest) != 64:
            raise ValueError("Incomplete Actif table fingerprint")
        result[table] = int(count), highest, digest
    return result


def compare_actif(mysql, runner):
    sandbox = mysql + MYSQL + ["membres"]
    checked = sp.check_output(sandbox, input=("CHECK TABLE "+",".join(TABLES)+";").encode(),
                              stderr=sp.DEVNULL).splitlines()
    if len(checked) != len(TABLES) or any(not row.endswith(b"\tstatus\tOK") for row in checked):
        raise ValueError("MySQL table consistency check failed")
    result = mysql_summary(sandbox)
    command = shlex.join(["sudo", "-n", "docker", "exec", "-i", "dashboard-magellan-db-1", "sh", "-ec",
                          'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" exec mysql -uroot --batch --skip-column-names '
                          '--default-character-set=utf8mb4 membres'])
    source = [runner, "actif", command]
    live = mysql_summary(source)
    for name, row in result.items():
        print(f"Actif {name}: restored {row[0]}, live {live[name][0]}, identical {row == live[name]}")
    # Actif continues receiving telemetry. Compare the archived prefix and
    # stable columns separately, without treating this as a cutover pass.
    projections = {
        "pc_activity_events": TABLES["pc_activity_events"],
        "observed_users": "id,normalized_username,display_username,first_seen_at,created_at",
        "pc_sessions": "id,pc_id,username,started_at,created_at",
        "pc_states": "id,pc_id,created_at",
    }
    sql = ["SET time_zone='+00:00'", "SET SESSION group_concat_max_len=4194304", "START TRANSACTION READ ONLY"]
    for table, columns in projections.items():
        where = f" WHERE id <= {int(result[table][1])}"
        sql.append(f"""SELECT count(*),sha2(group_concat(sha2(json_array({columns}),256)
                       ORDER BY id SEPARATOR ''),256) FROM {table}{where}""")
    query = (";\n".join(sql)+";\nROLLBACK;\n").encode()
    saved = sp.check_output(sandbox, input=query, stderr=sp.DEVNULL)
    current = sp.check_output(source, input=query, stderr=sp.DEVNULL)
    if saved != current:
        raise ValueError("Actif stable fields or archived events have changed")
    print("Actif: archived events and stable activity fields identical")
    return result == live


def identities(pg, mysql, report, recipients):
    # Only IDs, roles, status and normalized addresses cross the in-pod tmpfs.
    sql = b"""SELECT 'actif',id,role,IF(is_confirmed,'t','f'),LOWER(HEX(LOWER(TRIM(email)))) FROM users;"""
    sp.run(mysql + ["bash", "-ec", 'umask 027; "$@" > /check/actif', "extract", *MYSQL, "membres"],
           input=sql, check=True, stderr=sp.DEVNULL)
    sp.run(pg + ["bash", "-se"], input=(HERE / "identities.sh").read_bytes(), check=True, stderr=sp.DEVNULL)
    sp.run(pg + ["bash", "-ec", "umask 077; cat > /check/identity.sql"],
           input=(HERE / "identities.sql").read_bytes(), check=True)
    query = pg + PSQL + ["-d", "test_authentik", "-f", "/check/identity.sql", "-v"]
    sp.run(query + ["private_report=false"], check=True, stderr=sp.DEVNULL)
    if report:
        with report.open("xb") as output:
            pipeline(query + ["private_report=true"], ["age", "-R", recipients], output)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("identity", "main", "dev", "authentik", "cap-pg", "actif-mysql", "cap-files", "actif-files"):
        parser.add_argument("--"+name, type=Path, required=True)
    parser.add_argument("--vm-runner", type=Path, default=HERE / "vm-ssh.sh")
    parser.add_argument("--report", type=Path, help="Optional encrypted dry-run JSONL report")
    parser.add_argument("--recipients", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    if args.report and (not args.recipients or args.report.exists() or
                        args.report.resolve().is_relative_to(HERE.parents[1])):
        parser.error("Choose a fresh report path outside the repo and provide --recipients")
    if not os.environ.get("KUBECONFIG"):
        parser.error("Select the Commission Web kubeconfig explicitly")
    carte = validated(args.main, args.identity)
    dev = validated(args.dev, args.identity)
    auth = validated(args.authentik, args.identity)
    if carte[0] != "main" or dev[0] != "dev" or auth[0] != "authentik":
        parser.error("Wrong archive selection")
    cap_pg, actif_mysql, cap_files, actif_files = [check_file(path, args.identity)
        for path in (args.cap_pg, args.actif_mysql, args.cap_files, args.actif_files)]
    with laboratory(with_mysql=True) as pod:
        pg = pod + ["-c", "postgres", "--"]
        mysql = pod + ["-c", "mysql", "--"]
        cap = load_postgres(pg, "cap", cap_pg)
        check_cap(pg)
        cap_ok = cap == live_cap(args.vm_runner)
        print(f"CAP inventory identical to live: {cap_ok}")
        pipeline(actif_mysql, mysql + MYSQL, sp.DEVNULL)
        actif_ok = compare_actif(mysql, args.vm_runner)
        cap_tree_ok = verify_tree(pg, "cap", cap_files, args.vm_runner)
        actif_tree_ok = verify_tree(pg, "actif", actif_files, args.vm_runner)
        load_postgres(pg, *carte)
        load_postgres(pg, *dev)
        load_postgres(pg, *auth)
        identities(pg, mysql, args.report, args.recipients)
    if not all((cap_ok, actif_ok, cap_tree_ok, actif_tree_ok)):
        print("Snapshot differs from live data. Identify changes and resync before cutover.", file=sys.stderr)
        sys.exit(3)


if __name__ == "__main__":
    try:
        main()
    except sp.SubprocessError as error:
        sys.exit(f"External command failed: {type(error).__name__}. Check access and pod state.")
