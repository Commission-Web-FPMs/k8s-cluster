#!/usr/bin/env python3
"""Verify two independent attestations of history review, entirely offline."""

import argparse
import base64
from collections import Counter
from contextlib import ExitStack
import hashlib
import json
import os
from pathlib import Path
import subprocess
import sys

import review
from review import ReviewError, require

ROLES = ("identity", "business")
FORMAT = "commission-web.history-review.v1"


def public_key(path):
    # A single, pre-trusted Ed25519 public key. Discard its optional comment.
    raw = path.read_bytes()
    require(len(raw.splitlines()) == 1, "Expected one public key per reviewer")
    fields = raw.split()
    require(len(fields) >= 2 and fields[0] == b"ssh-ed25519", "Expected an Ed25519 public key")
    blob = base64.b64decode(fields[1], validate=True)
    require(len(blob) <= 256 and base64.b64encode(blob) == fields[1], "Invalid reviewer key")
    return blob


def verify_signature(role, key, signature, ciphertext):
    # OpenSSH expects two filenames. Supply both through anonymous pipes so
    # neither the decrypted signature nor the signer list needs a temp file.
    signers = role.encode() + b" ssh-ed25519 " + base64.b64encode(key) + b"\n"
    require(0 < len(signature) <= 1024, "Invalid signature size")
    with ExitStack() as cleanup:
        descriptors = []
        for data in (signers, signature):
            read_fd, write_fd = os.pipe()
            cleanup.callback(os.close, read_fd)
            with os.fdopen(write_fd, "wb") as stream:
                stream.write(data)
            descriptors.append(read_fd)
        result = subprocess.run(
            ["ssh-keygen", "-Y", "verify", "-I", role, "-n", f"{FORMAT}.{role}",
             "-f", f"/dev/fd/{descriptors[0]}", "-s", f"/dev/fd/{descriptors[1]}"],
            input=ciphertext, pass_fds=descriptors, capture_output=True,
        )
    require(result.returncode == 0, "Invalid signature, reviewer, domain or encrypted review")


def evidence(batch, annotated):
    review.check(batch, annotated)
    tickets = Counter(c["review"]["ticket"] for c in annotated["cases"])
    selected = []
    for case in annotated["cases"]:
        note = case["review"]
        if note["outcome"] != "history_checked":
            continue
        require(case["queue"] == "history_to_check" and not case["flags"] and not case["conflict"]
                and case["original"]["active"] and case["original"]["role"] not in review.PROTECTED
                and case["production_binding"] is None and case["historical_auth_candidate_only"]
                and case["dev_evidence_request_only"], "Ineligible or ambiguous historical review")
        require(tickets[note["ticket"]] == 1, "A reviewed ticket must refer to exactly one case")
        selected.append({"case_number": case["case_number"], "ticket": note["ticket"]})
    require(selected, "No eligible reviewed history to attest")
    return selected


def attest(batch, ciphertext, identity, keys, signatures):
    require(keys.keys() == signatures.keys() == set(ROLES), "Both review roles are required")
    require(keys["identity"] != keys["business"], "One key cannot attest both reviews")
    for role in ROLES:
        verify_signature(role, keys[role], signatures[role], ciphertext)
    # Verify and decrypt the exact same bytes. A new encryption needs new
    # signatures, even if it is derived from the same source snapshot.
    annotated = json.loads(review.age(["-d", "-i", identity], ciphertext), object_pairs_hook=review.object_only)
    return {
        "format": FORMAT,
        "review_sha256": hashlib.sha256(ciphertext).hexdigest(),
        "source_sha256": batch["source_sha256"],
        "history_only": evidence(batch, annotated),
        "signatures": {role: signatures[role].decode("ascii") for role in ROLES},
    }


def run(args):
    require(bool(args.create) == bool(args.recipients), "Specify recipients only for a new receipt")
    if args.check:
        require(not (args.identity_proof or args.business_proof or args.create),
                "A receipt must be verified without replacement signatures or output")
    else:
        require(args.identity_proof and args.business_proof, "Both encrypted signature files are required")
    os.umask(0o077)
    keys = {"identity": public_key(args.identity_key), "business": public_key(args.business_key)}
    batch = review.build(review.read_private(args.report, args.identity))
    review.private(args.review)
    ciphertext = args.review.read_bytes()
    if args.check:
        saved = json.loads(review.read_private(args.check, args.identity), object_pairs_hook=review.object_only)
        signatures = {role: saved["signatures"][role].encode("ascii") for role in ROLES}
    else:
        signatures = {"identity": review.read_private(args.identity_proof, args.identity),
                      "business": review.read_private(args.business_proof, args.identity)}
    result = attest(batch, ciphertext, args.identity, keys, signatures)
    if args.check:
        require(review.canonical(saved) == review.canonical(result), "Receipt differs from attested evidence")
    if args.create:
        review.write_private(args.create, result, args.identity, args.recipients)
    print("Attested history reviews:", len(result["history_only"]))
    print("No account, permission, import or production binding authorized.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    for name in ("identity", "report", "review", "identity-key", "business-key"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--identity-proof", type=Path, help="Encrypted identity review signature")
    parser.add_argument("--business-proof", type=Path, help="Encrypted application review signature")
    parser.add_argument("--create", type=Path, help="New encrypted receipt, never overwritten")
    parser.add_argument("--recipients", type=Path)
    parser.add_argument("--check", type=Path, help="Reverify a saved receipt using independent trusted keys")
    run(parser.parse_args())


if __name__ == "__main__":
    try:
        main()
    except ReviewError as error:
        sys.exit(str(error))
    except (AttributeError, OSError, TypeError, KeyError, ValueError, RecursionError):
        sys.exit("Invalid or inaccessible input. Check encrypted files and trusted reviewer keys privately.")
