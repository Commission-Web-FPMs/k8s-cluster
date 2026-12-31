"""In the isolated CAP backend container. Ignore legacy code and credentials."""
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import sys
import tarfile

root = Path(os.environ["DATA_DIR"])
docs = {f"{name}.json" for name in ("categories", "committee", "penne_requests", "pins", "pins_requests")}
uploads = PurePosixPath("frontend/public/uploads")
root.mkdir(mode=0o700)
(root / "uploads").mkdir(mode=0o700)
hashes = {}
with tarfile.open(fileobj=sys.stdin.buffer, mode="r|gz") as tgz:
    total = 0
    for member in tgz:
        src = PurePosixPath(member.name)
        if src.is_absolute() or ".." in src.parts or not (member.isfile() or member.isdir()):
            raise ValueError("Unsafe member")
        if not member.isfile():
            continue
        if src.parent == PurePosixPath("backend") and src.name in docs:
            path = root / src.name
        elif src.parent == uploads:
            path = root / "uploads" / src.name
        elif uploads in src.parents:
            raise ValueError("Nested upload requires manual review")
        else:
            continue
        total += member.size
        if total > 160 * 1024**2:
            raise ValueError("App data exceeds scratch budget")
        digest = hashlib.sha256()
        with tgz.extractfile(member) as f, path.open("xb") as out:
            while chunk := f.read(65536):
                digest.update(chunk)
                out.write(chunk)
        hashes[path] = digest.digest()

# Consume the entire authenticated age stream even after the tar terminator.
while sys.stdin.buffer.read(65536):
    pass
for path, digest in hashes.items():
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").digest() != digest:
            raise ValueError("Restored file differs")
if not all((root / name).is_file() for name in docs):
    raise ValueError("Missing document")
