#!/usr/bin/env python3
"""Stage a trusted CAP export on the separately provisioned MAIN review DB and PVC."""
import argparse
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess as sp
import sys
import tarfile

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent / "restore"))
from archives import INVENTORY, KUBE, PSQL, inventory, pipeline
from compare import check_file

DB = "site_cap_review_20261231"
DIR = "/data/review-20261231"
OWNER = "site_cap_archive"
NAMESPACE = "site-cap-main"
BACKEND = KUBE + ["-n", NAMESPACE, "exec", "-i", "deploy/backend", "-c", "backend", "--"]
SCRIPTS = HERE.parent / "rehearsal"
# Override only the database name in the child process, never extract the connection secret.
SETTINGS = """
import os, sys
from sqlalchemy.engine import make_url
url = make_url(os.environ["DATABASE_URL"])
if (url.username, url.host, url.database) != ("site_cap_main", "comweb-db-rw.comweb-db.svc.cluster.local", "site_cap_main"):
    raise ValueError("Unexpected server or database")
os.environ["DATABASE_URL"] = url.set(database="site_cap_review_20261231").render_as_string(hide_password=False)
os.environ["DATA_DIR"] = "/data/review-20261231"
os.environ["CAP_VALIDATION"] = "false"
os.environ.pop("CAP_REVIEW_DATABASE", None)
"""
DOCS = {"pins.json", "categories.json", "committee.json", "pins_requests.json", "penne_requests.json"}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def output(cmd, data=b""):
    result = sp.run(cmd, input=data, capture_output=True)
    require(not result.returncode, "Command failed. Raw database and application logs withheld.")
    return result.stdout


def app(code, data=b"", *args):
    return output(BACKEND + ["python", "-B", "-c", SETTINGS + code, *args], data)


def filter_files(command):
    """Only business documents and uploads leave this workstation. Never relay VM secrets."""
    result = io.BytesIO()
    names, total = set(), 0
    with sp.Popen(command, stdout=sp.PIPE, stderr=sp.DEVNULL) as decryption:
        with tarfile.open(fileobj=decryption.stdout, mode="r|gz") as src, tarfile.open(
            fileobj=result, mode="w:gz", compresslevel=1
        ) as dst:
            for entry in src:
                name = PurePosixPath(entry.name)
                require(not name.is_absolute() and ".." not in name.parts, "Invalid archive path")
                if entry.isdir():
                    continue
                require(entry.isfile(), "Special file or link")
                if not ((name.parent == PurePosixPath("backend") and name.name in DOCS)
                        or name.parent == PurePosixPath("frontend/public/uploads")):
                    continue
                total += entry.size
                require(name not in names and total <= 160 * 1024**2, "Duplicate or oversized export")
                names.add(name)
                clean = tarfile.TarInfo(str(name))
                clean.size = entry.size
                with src.extractfile(entry) as content:
                    dst.addfile(clean, content)
        while decryption.stdout.read(65536):
            pass
        require(decryption.wait() == 0, "Age decryption failed")
    require({n.name for n in names if n.parent == PurePosixPath("backend")} == DOCS, "Incomplete JSON")
    print("Selected files", len(names), flush=True)
    return result.getvalue()


def run(args):
    require(os.getenv("KUBECONFIG") and output(["kubectl", "config", "current-context"]).strip() ==
            b"comweb-k8s-dev", "Select the Commission Web kubeconfig explicitly")
    dbpod = output(KUBE + ["-n", "comweb-db", "get", "clusters.postgresql.cnpg.io", "comweb-db",
                           "-o", "jsonpath={.status.currentPrimary}"]).decode()
    require(re.fullmatch(r"comweb-db-\d+", dbpod), "No primary")
    pod = KUBE + ["-n", "comweb-db", "exec", "-i", dbpod, "-c", "postgres", "--"]
    def sql(text):
        return output(pod + PSQL + ["-d", DB], text.encode() if isinstance(text, str) else text)

    require(sql("""SELECT current_database(),pg_get_userbyid(datdba),pg_is_in_recovery(),
       rolcanlogin,rolsuper,rolcreatedb,rolcreaterole,rolbypassrls,rolreplication
       FROM pg_database JOIN pg_roles ON datdba=pg_roles.oid WHERE datname=current_database();""").strip()
            == f"{DB}|{OWNER}|f|f|f|f|f|f|f".encode(), "Unsafe database owner or target")
    count = int(sql("SELECT count(*) FROM pg_class WHERE relnamespace='public'::regnamespace;"))
    if args.check:
        return verify(sql)
    require(count == 0, "Target is not empty. Refusing to overwrite any object.")
    require(app('from pathlib import Path; print(Path(os.environ["DATA_DIR"]).exists())').strip() == b"False",
            "Review folder already present")
    require(args.dump and args.files and args.identity, "Provide two checked archives and the age identity")
    dump = check_file(args.dump, args.identity)
    toc = output(["pg_restore", "--list"], output(dump)).decode().splitlines()
    items = [line.split(" ", 3)[-1] for line in toc if line and not line.startswith(";")]
    require(items and all(re.match(r"^(TYPE|TABLE|TABLE DATA|CONSTRAINT|FK CONSTRAINT) public ", row)
                          for row in items), "Unexpected archive member")
    require({row.split()[2] for row in items if row.startswith("TABLE public ")} ==
            {"users", "membership", "order", "order_item", "alembic_version"}, "Unexpected schema")
    files = filter_files(check_file(args.files, args.identity))
    print("Empty isolated target, trusted archive shapes and hashes checked", flush=True)
    if not args.apply:
        return

    sql(f"""BEGIN;
      REVOKE ALL ON DATABASE {DB} FROM PUBLIC;
      REVOKE ALL ON SCHEMA public FROM PUBLIC;
      GRANT USAGE, CREATE ON SCHEMA public TO {OWNER};
      COMMIT;""")
    pipeline(dump, pod + ["pg_restore", "--single-transaction", "--no-owner", "--no-privileges",
                          "--no-tablespaces", "--role=" + OWNER, "-d", DB], sp.DEVNULL)
    old = set(row for row in inventory(sql(INVENTORY)) if row.startswith("rows|"))
    require(len(old) == 5, "Incorrect schema after restore")
    print("Restored historical tables", len(old), flush=True)
    app((SCRIPTS / "cap_files.py").read_text(), files)
    print("Selected documents and uploads verified on disk", flush=True)
    # DDL from the reviewed SQLAlchemy models. The runtime cannot change any historical row.
    sql(f"""BEGIN;
        SET LOCAL ROLE {OWNER};
        CREATE TABLE cap_identity (
          id varchar PRIMARY KEY, issuer varchar(512) NOT NULL, subject varchar(255) NOT NULL,
          user_id varchar UNIQUE REFERENCES users(id), requested_at timestamp NOT NULL,
          display_name varchar(255), contact varchar(320), CONSTRAINT uq_cap_issuer_sub UNIQUE (issuer,subject));
        CREATE TABLE cap_document (name varchar(32) PRIMARY KEY, data json NOT NULL);
        GRANT CONNECT ON DATABASE {DB} TO site_cap_main;
        GRANT USAGE ON SCHEMA public TO site_cap_main;
        GRANT SELECT ON ALL TABLES IN SCHEMA public TO site_cap_main;
        GRANT INSERT ON cap_document TO site_cap_main;
        COMMIT;""")
    try:
        app('from app import create_app\nfrom app.bootstrap import bootstrap\n'
            'with create_app().app_context():\n    bootstrap(True, True)\n    bootstrap(True)\n    bootstrap(True)')
    finally:
        sql("REVOKE INSERT ON cap_document FROM site_cap_main;")
    require(old.issubset(inventory(sql(INVENTORY))), "Historical row fingerprints changed")
    verify(sql)


def verify(sql):
    require(sql("""SELECT count(*),bool_and(has_table_privilege('site_cap_main',oid,'SELECT')),
      bool_or(has_table_privilege('site_cap_main',oid,'INSERT,UPDATE,DELETE,TRUNCATE')),
      has_database_privilege('site_cap_dev',current_database(),'CONNECT'),
      has_schema_privilege('site_cap_main','public','CREATE')
      FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind='r';""").strip() ==
            b"7|t|f|f|f", "Unexpected access or table inventory")
    require(sql("""SELECT count(*) FROM public."order" o LEFT JOIN users u ON u.id=o.user_id WHERE u.id IS NULL;
      SELECT count(*) FROM order_item i LEFT JOIN public."order" o ON o.id=i.order_id WHERE o.id IS NULL;
      SELECT count(*) FROM membership m LEFT JOIN users u ON u.id=m.user_id WHERE u.id IS NULL;""").splitlines()
            == [b"0"] * 3, "Orphaned business records")
    report = json.loads(app((SCRIPTS / "cap_check.py").read_text(), b"", "after"))
    require(all(type(value) is int for value in report.values()), "Non-numeric report")
    print("SELECT only, DEV denied, no orphans", json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dump", type=Path)
    parser.add_argument("--files", type=Path)
    parser.add_argument("--identity", type=Path)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true")
    mode.add_argument("--check", action="store_true")
    run(parser.parse_args())
