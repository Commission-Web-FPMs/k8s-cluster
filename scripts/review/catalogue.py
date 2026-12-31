#!/usr/bin/env python3
"""Review and seed the public CAP catalogue, strictly in site-cap-dev.

Run with Python 3.11+ and the backend Pillow dependency. Only a reviewed
digest can authorize an import. A dry run stores normalized public material
in the operator's private directory, never in the repository or cluster.
"""
import argparse
import hashlib
from http.client import HTTPSConnection
import inspect
import io
import json
import os
from pathlib import Path
import re
import subprocess as sp
import sys
import tempfile
import warnings

from PIL import Image, ImageDraw, ImageOps

SOURCE = "cap.fede.fpms.ac.be"
DEV = "cap-dev.web.magellan.fpms.ac.be"
NS = "site-cap-dev"
CONFIG = Path.home() / ".kube/config.old"
KUBE = ["kubectl", "--kubeconfig", str(CONFIG), "--context", "comweb-k8s-dev"]
COUNT = 203
LIMIT = 10 * 1024**2
PUBLIC_IMAGE = re.compile(r"/uploads/[A-Za-z0-9_-][A-Za-z0-9_.-]*\.(?:png|jpe?g)", re.I)
CONTACT = re.compile(
    r"(?i)@|(?:\d[ ./()+-]*){8}|(?:https?:|www\.|mailto:)|[<>]|"
    r"\b[a-z0-9-]+\.(?:be|fr|com|net|org|eu)\b|[\x00-\x1f\x7f]"
)


def require(ok, message):
    if not ok:
        raise ValueError(message)


def encode(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False).encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def public_get(host, path):
    image = PUBLIC_IMAGE.fullmatch(path)
    require(host in (SOURCE, DEV) and (image or path in ("/api/pins/", "/api/categories/")), "URL refused")
    accepted = {"image/jpeg", "image/png"} if image else {"application/json"}
    connection = HTTPSConnection(host, timeout=20)
    try:
        # No cookies, proxy credentials, redirect handling or secondary hosts.
        connection.request("GET", path, headers={"Accept-Encoding": "identity"})
        response = connection.getresponse()
        require(response.status == 200 and response.headers.get_content_type() in accepted, "Unexpected HTTP response")
        raw = response.read(LIMIT + 1)
        require(0 < len(raw) <= LIMIT, "Unexpected size")
        return raw
    finally:
        connection.close()


def documents(host):
    pins = json.loads(public_get(host, "/api/pins/"))
    categories = json.loads(public_get(host, "/api/categories/"))
    require(isinstance(pins, list) and len(pins) == COUNT, "Unexpected catalogue size")
    require(isinstance(categories, list) and len(set(categories)) == len(categories) == 14, "Unexpected category set")
    require(len({pin["id"] for pin in pins}) == len({pin["imageUrl"] for pin in pins}) == COUNT,
            "Duplicate id or image")
    for value in categories:
        require(type(value) is str and 0 < len(value) < 80 and not CONTACT.search(value), "Check category text")
    for i, pin in enumerate(pins):
        require(set(pin) == {"id", "category", "title", "description", "imageUrl", "price", "stock"},
                "Unexpected field")
        require(type(pin["id"]) is int and 0 < pin["id"] <= 2147483647 and pin["category"] in categories,
                "Invalid identity or category")
        require(type(pin["stock"]) is int and 0 <= pin["stock"] <= 2147483647, "Invalid stock")
        # Preserve the single unknown source price. Never infer a zero price.
        require(isinstance(pin["price"], str) and
                (re.fullmatch(r"[0-9]{1,6}\.[0-9]{2}", pin["price"]) or
                 (pin["price"] == "" and pin["title"] == "Coq Carolo")), "Unknown price format")
        require(PUBLIC_IMAGE.fullmatch(pin["imageUrl"]), "Non-local image")
        for field in ("title", "description"):
            value = pin[field]
            require(type(value) is str and 0 < len(value) <= 200 and
                    (value == "Arobase (@)" or not CONTACT.search(value.replace("\r\n", " "))), f"Review text at index {i}")
    return {"pins": pins, "categories": categories}


def normalize(data):
    # Rebuild only the displayed pixels. EXIF, comments, filenames, thumbnails,
    # color profiles, text chunks and payloads after the image are discarded.
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as source:
        require(source.width * source.height <= 32_000_000 and getattr(source, "n_frames", 1) == 1, "Unsupported image")
        source.verify()
    with Image.open(io.BytesIO(data), formats=["JPEG", "PNG"]) as source:
        had_metadata = bool(source.getexif() or set(source.info) - {"jfif", "jfif_version", "jfif_unit", "jfif_density"})
        image = ImageOps.exif_transpose(source)
        mode = "RGBA" if "A" in image.getbands() or "transparency" in image.info else "RGB"
        pixels = Image.frombytes(mode, image.size, image.convert(mode).tobytes())
    buffer = io.BytesIO()
    pixels.save(buffer, format="PNG", compress_level=4)
    require(buffer.tell() <= LIMIT, "Normalized image too large")
    return buffer.getvalue(), had_metadata


def prepare(directory, source):
    batch = {"pins": [], "categories": source["categories"], "files": [], "metadata": 0}
    for i, pin in enumerate(source["pins"]):
        try:
            image, tags = normalize(public_get(SOURCE, pin["imageUrl"]))
        except Exception as exc:
            raise ValueError(f"Image at index {i} requires review ({type(exc).__name__})") from None
        name = f"catalogue-{pin['id']}-{digest(image)[:20]}.png"
        with (directory / name).open("xb") as output:
            output.write(image)
        batch["metadata"] += int(tags)
        batch["pins"].append({**pin, "imageUrl": "/uploads/" + name})
        batch["files"].append({"size": len(image), "sha256": digest(image)})
        if (i + 1) % 50 == 0:
            print("Normalized", i + 1, flush=True)
    require(source == documents(SOURCE), "Source changed during preparation")
    with (directory / "index.json").open("xb") as output:
        output.write(encode(batch))
    return batch


def check_bundle(directory, batch, source):
    require(set(batch) == {"pins", "categories", "files", "metadata"}, "Invalid review bundle")
    require(batch["categories"] == source["categories"], "Categories changed")
    size = 0
    for original, pin, image in zip(source["pins"], batch["pins"], batch["files"], strict=True):
        name = f"catalogue-{original['id']}-{image['sha256'][:20]}.png"
        require(pin == {**original, "imageUrl": "/uploads/" + name}, "Article changed")
        path = directory / name
        require(not path.is_symlink() and path.is_file() and 0 < path.stat().st_size <= LIMIT, "Missing image")
        raw = path.read_bytes()
        require(image == {"size": len(raw), "sha256": digest(raw)}, "Image digest mismatch")
        with Image.open(io.BytesIO(raw), formats=["PNG"]) as clean:
            clean.load()
            require(not clean.info and not clean.getexif() and clean.n_frames == 1, "Metadata detected")
        size += len(raw)
    require(size < 512 * 1024**2, "Insufficient review space")
    return size


def contact_sheets(directory, batch):
    for start in range(0, COUNT, 40):
        sheet = Image.new("RGB", (1200, 960), "white")
        draw = ImageDraw.Draw(sheet)
        for pos, entry in enumerate(batch["pins"][start:start + 40]):
            origin = (pos % 8 * 150, pos // 8 * 192)
            with Image.open(directory / Path(entry["imageUrl"]).name) as visual:
                visual.thumbnail((148, 166))
                sheet.paste(visual, (origin[0] + (150 - visual.width) // 2, origin[1]))
            draw.text((origin[0] + 4, origin[1] + 168), str(start + pos), fill="black", font_size=16)
        with (directory / f"sheet-{start:03d}.png").open("xb") as output:
            sheet.save(output, "PNG")


def target_pod():
    def resource(namespace, *args):
        data = sp.check_output(KUBE + ["-n", namespace, "get", *args, "-o", "json"], stderr=sp.PIPE)
        return json.loads(data)

    application = resource("argocd", "application.argoproj.io", NS)
    status = application["status"]
    require(status["sync"]["status"] == "Synced" and status["health"]["status"] == "Healthy" and
            application["spec"]["destination"]["namespace"] == NS, "DEV not synchronized")
    deployment = resource(NS, "deployment", "backend")
    status = deployment["status"]
    require(status["observedGeneration"] == deployment["metadata"]["generation"] and
            all(status.get(key) == 1 for key in ("availableReplicas", "readyReplicas", "updatedReplicas", "replicas")),
            "Backend not stable")
    pods = resource(NS, "pods", "-l", "app=backend")["items"]
    require(len(pods) == 1 and not pods[0]["metadata"].get("deletionTimestamp"), "Rolling backend")
    pod = pods[0]
    require(pod["status"]["phase"] == "Running" and pod["status"]["containerStatuses"][0]["ready"],
            "Pod not ready")
    image = pod["spec"]["containers"][0]["image"]
    require(re.fullmatch(r"ghcr\.io/commission-web-fpms/site-cap:[0-9a-f]{40}-dev@sha256:[0-9a-f]{64}", image)
            and image == deployment["spec"]["template"]["spec"]["containers"][0]["image"],
            "Unexpected DEV image")
    require(any(volume.get("persistentVolumeClaim", {}).get("claimName") == "uploads"
                for volume in pod["spec"]["volumes"]), "Missing uploads PVC")
    return pod["metadata"]["name"]


def in_backend(apply, fingerprint):
    """Runs only in the inspected DEV pod. No raw fields or credentials in logs."""
    import hashlib
    import json
    import os
    from pathlib import Path
    import re
    import shutil
    import sys
    import tempfile

    from sqlalchemy import text
    from app import create_app
    from app.models import db, Document, Identity, Membership, Order, OrderItem, User
    from app.storage import uploads

    stream = sys.stdin.buffer
    header = stream.readline(512 * 1024)
    require(header.endswith(b"\n") and digest(header[:-1]) == fingerprint, "Bundle integrity")
    batch = json.loads(header)
    require(len(batch["pins"]) == len(batch["files"]) == 203 and len(batch["categories"]) == 14, "Counts")
    records = {key: batch[key] for key in ("pins", "categories")}
    app = create_app()
    require(app.config["CAP_VALIDATION"] is True and
            app.config["PUBLIC_BASE_URL"] == "https://cap-dev.web.magellan.fpms.ac.be" and
            app.config["OIDC_CLIENT_ID"] == "site-cap-dev" and app.config["DATA_DIR"] == Path("/data"),
            "Wrong environment")
    folder = Path("/data/uploads")
    backup = Path("/data/catalogue-archive/demo.json")
    demo_file = folder / "catalogue-test.png"
    require(folder.resolve() == folder and folder.is_dir() and demo_file.is_file() and not demo_file.is_symlink(),
            "Invalid upload directory")
    require(not backup.parent.is_symlink() and not backup.is_symlink(), "Invalid archive directory")

    def publish_new(path, data):
        # Only link complete, closed files. No old file is ever overwritten.
        with tempfile.NamedTemporaryFile(dir=path.parent) as tmp:
            tmp.write(data)
            tmp.flush()
            os.fsync(tmp.fileno())
            os.link(tmp.name, path)
        require(path.read_bytes() == data, "Write verification")

    def matches(path, info):
        if not path.exists():
            return False
        require(not path.is_symlink() and path.is_file() and path.stat().st_size == info["size"], "File collision")
        with path.open("rb") as source:
            require(hashlib.file_digest(source, "sha256").hexdigest() == info["sha256"], "File differs")
        return True

    def inspect_state(write):
        if write:
            db.session.execute(text("SET LOCAL lock_timeout = '2s'"))
        else:
            db.session.execute(text("SET TRANSACTION READ ONLY"))
        role = db.session.execute(text("SELECT current_database(), current_user")).one()
        require(tuple(role) == ("site_cap_dev", "site_cap_dev"), "Unexpected database or role")
        if write:
            db.session.execute(text(
                'LOCK TABLE cap_document, "order", order_item, membership, users, cap_identity '
                'IN SHARE ROW EXCLUSIVE MODE NOWAIT'))
        require(all(db.session.scalar(db.select(db.func.count()).select_from(model)) == 0
                    for model in (Order, OrderItem, User, Identity, Membership)), "Existing business data")
        rows = {row.name: row for row in db.session.scalars(db.select(Document))}
        current = {name: row.data for name, row in rows.items()}
        if current == {**initial, **records}:
            return rows, True
        require(current == initial, "Not the unmodified bootstrap catalogue")
        return rows, False

    with app.app_context():
        require(uploads() == folder, "Wrong mount")
        # Do not call demo_documents(): even on a dry run it can write a file.
        initial = {
            "pins": [{
                "id": 1, "title": "Pin de démonstration", "price": "1.00", "stock": 10,
                "description": "Exemple pour les essais de commande.",
                "category": "Autre", "imageUrl": "/uploads/catalogue-test.png",
            }],
            "categories": ["Autre"], "committee": {"committee": [], "helpers": []},
            "penne_requests": [], "pins_requests": [],
        }
        archive = encode({key: initial[key] for key in records})
        _, imported = inspect_state(False)
        db.session.rollback()
        if imported or backup.exists():
            require(backup.is_file() and backup.read_bytes() == archive, "Missing or unexpected archive")
        files = []
        for pin, info in zip(batch["pins"], batch["files"], strict=True):
            require(re.fullmatch(r"[a-f0-9]{64}", info["sha256"]) and
                    type(pin["id"]) is int and 0 < info["size"] <= 10 * 1024**2, "Invalid file metadata")
            name = f"catalogue-{pin['id']}-{info['sha256'][:20]}.png"
            require(pin["imageUrl"] == "/uploads/" + name, "Upload path")
            files.append((folder / name, info))
        require(len({p for p, _ in files}) == 203, "Duplicate file")
        require(set(folder.iterdir()) <= {demo_file, *(path for path, _ in files)}, "Unrecognized uploads")
        needed = sum(info["size"] for path, info in files if not matches(path, info))
        require(not imported or not needed, "Incomplete published catalogue")
        require(shutil.disk_usage(folder).free > needed + 16 * 1024**2, "Insufficient disk space")
        changes = 0
        if apply and not imported:
            if not backup.exists():
                backup.parent.mkdir(mode=0o700, exist_ok=True)
                publish_new(backup, archive)
            for path, info in files:
                data = stream.read(info["size"])
                require(len(data) == info["size"] and digest(data) == info["sha256"], "Short or damaged upload")
                if not matches(path, info):
                    publish_new(path, data)
            require(not stream.read(1), "Unexpected trailing bytes")
            require(all(matches(path, info) for path, info in files), "Upload incomplete")
            rows, already = inspect_state(True)
            if not already:
                for key, value in records.items():
                    rows[key].data = value
                changes = len(records)
            db.session.commit()
            _, imported = inspect_state(False)
            require(imported, "Post-import readback")
            db.session.rollback()
        print(json.dumps({"imported": imported, "documents_updated": changes, "files_verified": 203 if imported else 0,
                          "members": 0, "orders": 0, "requests": 0, "demo_archived": backup.is_file()}))


def backend(pod, directory, batch, apply=False):
    script = "import hashlib, json, sys\n" + "\n".join(
        inspect.getsource(fn) for fn in (require, digest, encode, in_backend)
    )
    script += """
try:
    in_backend(sys.argv[1] == "apply", sys.argv[2])
except Exception as error:
    print(json.dumps({"failure": type(error).__name__}))
    sys.exit(1)
"""
    header = encode(batch)
    command = KUBE + ["-n", NS, "exec", "-i", pod, "-c", "backend", "--",
                      "python", "-B", "-c", script, "apply" if apply else "inspect", digest(header)]
    with tempfile.TemporaryFile() as data:
        data.write(header + b"\n")
        if apply:
            for pin in batch["pins"]:
                data.write((directory / Path(pin["imageUrl"]).name).read_bytes())
        data.seek(0)
        result = sp.run(command, stdin=data, capture_output=True, timeout=220)
    if result.returncode:
        # Never relay backend exceptions, SQL or kubectl diagnostic payloads.
        raise RuntimeError("DEV check or transfer failed, retry a dry run before any intervention")
    info = json.loads(result.stdout)
    require(all(type(value) in (int, bool) for value in info.values()), "Invalid aggregate")
    print(json.dumps(info, sort_keys=True), flush=True)
    return info["imported"]


def verify_public(batch):
    require(documents(DEV) == {key: batch[key] for key in ("pins", "categories")}, "Public catalogue differs")
    for pin, info in zip(batch["pins"], batch["files"], strict=True):
        require(digest(public_get(DEV, pin["imageUrl"])) == info["sha256"], "Public image differs")
    print("HTTPS readback: 203 images, 203 articles, 14 categories")


def main(args):
    directory = args.directory
    require(directory.is_absolute() and not directory.is_symlink(), "Use a private absolute path")
    directory = directory.resolve()
    require(not directory.is_relative_to(Path(__file__).resolve().parents[2]), "No review data in Git")
    if not directory.exists() and not args.apply:
        directory.mkdir(mode=0o700)
    require(directory.is_dir() and directory.stat().st_uid == os.getuid() and not directory.stat().st_mode & 0o077,
            "Directory must be private")
    index = directory / "index.json"
    if args.apply:
        require(index.is_file() and args.approved_sha256, "A reviewed bundle and explicit approval are required")
    pod = target_pod()
    source = documents(SOURCE)
    if not index.exists():
        require(not any(directory.iterdir()), "Use a new empty review directory")
        batch = prepare(directory, source)
        contact_sheets(directory, batch)
    require(not index.is_symlink() and index.is_file(), "Invalid index")
    batch = json.loads(index.read_bytes())
    size = check_bundle(directory, batch, source)
    fingerprint = digest(encode(batch))
    print(json.dumps({"review_sha256": fingerprint, "articles": len(batch["pins"]), "images": len(batch["files"]),
                      "categories": len(batch["categories"]), "bytes": size, "images_with_metadata": batch["metadata"],
                      "unknown_prices": sum(not p["price"] for p in batch["pins"])}), flush=True)
    require(target_pod() == pod, "Backend changed during review")
    imported = backend(pod, directory, batch)
    if args.apply:
        require(args.approved_sha256 == fingerprint, "Review digest mismatch")
        if not imported:
            require(target_pod() == pod, "Backend changed before update")
            require(backend(pod, directory, batch, apply=True), "Import not confirmed")
            require(backend(pod, directory, batch), "Readback failed")
        else:
            print("Already applied. No writes.")
    if args.verify_public:
        verify_public(batch)


if __name__ == "__main__":
    os.umask(0o077)
    warnings.simplefilter("error", Image.DecompressionBombWarning)
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--directory", type=Path, required=True, help="Private review directory outside Git")
    parser.add_argument("--apply", action="store_true", help="Publish the approved bundle to DEV")
    parser.add_argument("--approved-sha256", help="SHA-256 of the manually reviewed index")
    parser.add_argument("--verify-public", action="store_true", help="Compare DEV HTTPS responses to the reviewed bundle")
    args = parser.parse_args()
    try:
        main(args)
    except (ValueError, RuntimeError) as error:
        sys.exit(f"Stopped: {error}")
    except Exception as error:
        sys.exit(f"Stopped: {type(error).__name__}")
