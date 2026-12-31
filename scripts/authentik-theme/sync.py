#!/usr/bin/env python3
"""Verify the reviewed theme ZIP and synchronize only its allowlisted static assets."""
import argparse
from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile

REVISION = "1feb7cf4bd92ce4cbbbaf07356630b24c7d5513c"
DIGEST = "a0d67b709a5017dd3317f57563e025bb77c4dd381c21e555b3294c919b5574f8"
ASSETS = {"logo-light.svg", "logo-dark.svg", "favicon.svg", "theme.css", "OFL.txt",
          "email/fpms_account_confirmation.html", "email/fpms_password_reset.html"}
ROOT = Path(__file__).resolve().parents[2] / "manifests/authentik/theme/files"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--write", action="store_true", help="Update the reviewed resources")
    args = parser.parse_args()
    if sha256(args.archive.read_bytes()).hexdigest() != DIGEST:
        raise SystemExit("Different or unreviewed archive")
    with ZipFile(args.archive) as z:
        if set(z.namelist()) != ASSETS or len(z.namelist()) != len(ASSETS):
            raise SystemExit("Unexpected archive members")
        for name in sorted(ASSETS):
            data = z.read(name)
            destination = ROOT / name
            if args.write:
                destination.parent.mkdir(exist_ok=True, parents=True)
                destination.write_bytes(data)
            if not destination.is_file() or data != destination.read_bytes():
                raise SystemExit("Theme drift in " + name)
    print(f"Verified {len(ASSETS)} resources from Commission-Web-FPMs/authentik-theme@{REVISION}")


if __name__ == "__main__":
    main()
