"""Read-only, in-container controls. Only numeric totals are reported."""
import hashlib
import json
import os
from pathlib import Path
import sys

from app import create_app
from app.bootstrap import DOCUMENTS, verify_legacy_schema
from app.models import Document, Identity, User, db
from sqlalchemy import inspect


def check(condition):
    if not condition:
        raise ValueError("CAP rehearsal mismatch")


app = create_app()
with app.app_context():
    root = Path(os.environ["DATA_DIR"])
    files = sorted((root / "uploads").iterdir())
    docs = {name: json.loads((root / f"{name}.json").read_bytes()) for name in DOCUMENTS}
    files_hash = hashlib.sha256()
    for path in files:
        files_hash.update(path.name.encode() + b"\0")
        with path.open("rb") as data:
            files_hash.update(hashlib.file_digest(data, "sha256").digest())
    marker = Path("/tmp/files-hash")
    if marker.exists():
        check(files_hash.digest() == marker.read_bytes())
    else:
        marker.write_bytes(files_hash.digest())

    users = set(db.session.scalars(db.select(User.id)))
    report = {"files": len(files), "users": len(users)}
    referenced = set()
    for name in ("pins", "categories", "penne_requests", "pins_requests"):
        report[name] = len(docs[name])
    for key in ("committee", "helpers"):
        report[key] = len(docs["committee"][key])
    for name in ("pins", "pins_requests", "penne_requests"):
        entries = docs[name]
        ids = [row["id"] for row in entries]
        report[name + "_duplicate_ids"] = len(ids) - len(set(ids))
        if name != "pins":
            report[name + "_missing_users"] = sum(row["user_id"] not in users for row in entries)
        for row in entries:
            url = row.get("imageUrl" if name == "pins" else "logoUrl")
            if url:
                referenced.add(url)
    report["referenced_files"] = len(referenced)
    report["missing_or_external_files"] = len(referenced - {"/uploads/" + f.name for f in files})
    report["legacy_schema"] = int(verify_legacy_schema())
    if sys.argv[1] == "after":
        check(inspect(db.engine).has_table(Identity.__tablename__))
        check(db.session.query(Identity).count() == 0)
        check({row.name: row.data for row in db.session.scalars(db.select(Document))} == docs)
        client = app.test_client()
        check(client.get("/api/ready").status_code == 200)
        check(client.get("/api/admin/users").status_code == 401)
        pins = client.get("/api/pins/")
        check(pins.status_code == 200 and pins.get_json() == docs["pins"])
        public = {row["imageUrl"] for row in docs["pins"] if row.get("imageUrl")}
        for path in files:
            url = "/uploads/" + path.name
            with client.get(url) as response:
                if url in public:
                    check(response.status_code == 200)
                    response.direct_passthrough = False
                    check(response.get_data() == path.read_bytes())
                else:
                    check(response.status_code == 404)
        report["public_files"] = len(public)
        report["private_or_unused_files"] = len(files) - len(public)
    print(json.dumps(report, sort_keys=True))
