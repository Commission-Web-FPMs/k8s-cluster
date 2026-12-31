#!/usr/bin/env python3
"""Offline review of identities.sql output. No API access, provisioning or login."""

import argparse
from collections import Counter
from copy import deepcopy
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import uuid

# A partial export must not silently become the complete review population.
# Reconcile these controls independently before using a new campaign.
EXPECTED = {"auth": 311, "carte": 292, "carte-pending": 4, "cap": 272, "actif": 21, "carte-dev": 304}
ROLES = {
    "auth": {"internal", "auth-superuser", "service_account", "internal_service_account"},
    "carte": {"MEMBER", "ADMIN", "VERIFIER"},
    "carte-pending": {"ATTENTE"},
    "cap": {"MEMBER", "ADMIN", "VERIFIER"},
    "actif": {"admin", "user"},
}
PROTECTED = {"admin", "ADMIN", "VERIFIER", "auth-superuser", "service_account", "internal_service_account"}
DEV_ISSUER = "https://auth.fede.fpms.ac.be/application/o/carte-fede-dev/"
BASE = {"source", "legacy_key", "role", "decision"}
ACCOUNT = BASE | {"active", "historical_references", "same_email_review_only"}
BINDING = BASE | {"state", "issuer", "subject", "request_id", "auth_uuid", "verified_active_binding"}
ROOT = Path(__file__).resolve().parents[2]


class ReviewError(Exception):
    """Only fixed, non-identifying messages may reach the console."""


def require(condition, reason):
    if not condition:
        raise ReviewError(reason)


def object_only(pairs):
    record = dict(pairs)
    require(len(pairs) == len(record), "Repeated JSON property")
    return record


def canonical(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def is_uuid(value):
    return isinstance(value, str) and str(uuid.UUID(value)) == value


def private(path, *, new=False):
    resolved = path.resolve()
    require(not resolved.is_relative_to(ROOT) and not any((p / ".git").exists() for p in resolved.parents),
            "Use private storage outside any Git repository")
    require(path.suffix == ".age" and not path.is_symlink(), "Expected an encrypted .age file")
    target = resolved.parent if new else resolved
    details = target.stat()
    require(details.st_uid == os.getuid() and not (details.st_mode & 0o077), "Require private owner-only access")
    if new:
        require(stat.S_ISDIR(details.st_mode) and not resolved.exists(), "Use a fresh output filename")
    else:
        require(stat.S_ISREG(details.st_mode) and 0 < details.st_size <= 8 * 1024**2, "Invalid archive size")


def age(args, data=b""):
    result = subprocess.run(["age", *args], input=data, capture_output=True)
    require(result.returncode == 0, "age failed, check the selected key, recipient and archive")
    return result.stdout


def read_private(path, identity):
    private(path)
    return age(["-d", "-i", identity, path])


def write_private(path, batch, identity, recipients):
    private(path, new=True)
    encoded = canonical(batch)
    encrypted = age(["-R", recipients], encoded)
    require(age(["-d", "-i", identity], encrypted) == encoded, "In-memory encrypted readback failed")
    with path.open("xb") as target:
        target.write(encrypted)
        target.flush()
        os.fsync(target.fileno())
    require(read_private(path, identity) == encoded, "Encrypted file readback failed")


def validate(rows):
    require(Counter(row["source"] for row in rows) == EXPECTED, "Missing, excess or unknown source rows")
    accounts, dev, subjects, requests = {}, {}, set(), set()
    for row in rows:
        source, key = row["source"], row["legacy_key"]
        if source == "carte-dev":
            require(row.keys() == BINDING and row["decision"] == "dev_only_no_production_use",
                    "Unexpected DEV fields or decision")
            state, request = row["state"], row["request_id"]
            pair = row["issuer"], row["subject"]
            require(state in {"approved", "pending", "historical", "rejected"}
                    and is_uuid(request) and request not in requests and pair not in subjects,
                    "Invalid or duplicate DEV request or issuer/subject")
            require(row["issuer"] == DEV_ISSUER and is_uuid(row["auth_uuid"])
                    and row["subject"] == row["auth_uuid"], "Unexpected DEV identity, issuer or subject")
            require(is_uuid(key) if state != "rejected" else key is None, "Unexpected DEV legacy key")
            require(row["role"] in ROLES["carte"] if state == "approved" else row["role"] is None,
                    "Unexpected DEV role")
            require(row["verified_active_binding"] is (state == "approved"), "Unverified DEV approval")
            subjects.add(pair)
            requests.add(request)
            if state == "approved":
                require(key not in dev, "More than one approved binding for a DEV account")
                dev[key] = row
            continue
        require(row.keys() == ACCOUNT and row["decision"] == "manual_review_no_changes"
                and type(row["active"]) is bool and row["role"] in ROLES[source], "Unexpected account fields")
        require(bool(re.fullmatch(r"[1-9][0-9]{0,9}", key)) if source == "actif" else is_uuid(key),
                "Malformed historical key")
        require((source, key) not in accounts, "Duplicate historical key within one source")
        if source == "carte-pending":
            require(not row["active"], "Pending record must stay inactive")
        refs = row["historical_references"]
        require(isinstance(refs, list) and (not refs or source in {"carte", "carte-pending"})
                and all(is_uuid(ref) for ref in refs) and len(refs) == len(set(refs)),
                "Malformed historical references")
        accounts[source, key] = row
    for row in rows:
        if row["source"] == "carte-dev":
            auth = accounts["auth", row["auth_uuid"]]
            require(not row["verified_active_binding"] or auth["active"] and auth["role"] == "internal",
                    "DEV approval points to a disabled or protected identity")
    return accounts, dev


def links(accounts):
    owners = Counter()
    groups = {}
    for key, row in accounts.items():
        for ref in row["historical_references"]:
            require(("auth", ref) in accounts, "Historical reference missing from Authentik")
            owners[ref] += 1
        peers = row["same_email_review_only"]
        require(isinstance(peers, list) and all(peer.keys() == {"source", "legacy_key"} for peer in peers),
                "Unexpected mailbox evidence")
        group = frozenset((peer["source"], peer["legacy_key"]) for peer in peers) | {key}
        require(len(group) == len(peers) + 1 and group <= accounts.keys(), "Repeated, missing or self reference")
        groups[key] = group
    for group in groups.values():
        require(all(groups[k] == group for k in group), "Mailbox evidence is incomplete or asymmetric")
    return owners, groups


def classify(accounts, dev, owners, key, group):
    source, legacy = key
    row = accounts[key]
    refs = row["historical_references"]
    peers = {uid for origin, uid in group if origin == "auth"}
    flags = []
    if len({s for s, _ in group}) < len(group):
        flags.append("duplicate_within_source")
    if len(refs) > 1 or any(owners[ref] != 1 for ref in refs):
        flags.append("ambiguous_history")
    if refs and peers and set(refs) != peers:
        flags.append("contradictory_references")
    if any(accounts["auth", ref]["active"] != row["active"] for ref in refs):
        flags.append("status_conflict")
    if any(accounts["auth", ref]["role"] != "internal" for ref in set(refs) | peers):
        flags.append("protected_identity")
    binding = dev.get(legacy) if source == "carte" else None
    if binding and (refs != [binding["auth_uuid"]] or binding["role"] != row["role"]):
        flags.append("dev_disagrees")
    conflict = bool(flags)
    if row["role"] in PROTECTED:
        flags.append("privileged")
    if not row["active"]:
        flags.append("inactive")
    if any(k != key and accounts[k]["role"] in PROTECTED for k in group):
        flags.append("privileged_peer")
    if len({s for s, _ in group if s != "auth"}) > 1:
        flags.append("cross_application_email")
    if source == "carte-pending":
        queue = "pending_registration"
    elif conflict:
        queue = "conflict"
    elif not row["active"]:
        queue = "inactive"
    elif row["role"] in PROTECTED:
        queue = "privileged"
    elif flags or peers and not refs:
        queue = "ambiguous"
    elif binding and refs:
        queue = "history_to_check"
    else:
        queue = "ownership_required"
    return {
        "original": row,
        "queue": queue,
        "flags": flags,
        "conflict": conflict,
        "dev_evidence_request_only": binding["request_id"] if binding else None,
        "historical_auth_candidate_only": refs[0] if binding and refs and not conflict else None,
        "production_binding": None,
        "review": {"outcome": "pending", "ticket": None},
    }


def build(raw):
    rows = [json.loads(line, object_pairs_hook=object_only) for line in raw.splitlines()]
    accounts, dev = validate(rows)
    owners, groups = links(accounts)
    cases = [classify(accounts, dev, owners, key, groups[key]) for key in sorted(accounts) if key[0] != "auth"]
    for number, case in enumerate(cases, start=1):
        case["case_number"] = number
    matches = {group for group in groups.values() if len(group) > 1}
    across = {group for group in matches if len({s for s, _ in group if s != "auth"}) > 1}
    counts = {
        "sources": dict(Counter(row["source"] for row in rows)),
        "queues": dict(Counter(case["queue"] for case in cases)),
        "by_source": {s: dict(Counter(c["queue"] for c in cases if c["original"]["source"] == s))
                      for s in ROLES if s != "auth"},
        "dev_verified": len(dev),
        "repeated_email_groups": len(matches),
        "cross_application_groups": len(across),
        "protected_groups": sum(any(accounts[k]["role"] in PROTECTED for k in group) for group in across),
        "history_and_dev_agree": sum(c["historical_auth_candidate_only"] is not None for c in cases),
        "conflicting_records": sum(c["conflict"] for c in cases),
        "manual_cases": len(cases),
    }
    return {
        "format": "commission-web.identity-review.v1",
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "counts": counts,
        "cases": cases,
        "authentik_inventory": [accounts[k] for k in sorted(accounts) if k[0] == "auth"],
        "dev_only": sorted((r for r in rows if r["source"] == "carte-dev"), key=lambda r: r["request_id"]),
    }


def check(batch, reviewed):
    # The only mutable values are review annotations. They can never authorize
    # a production binding, a new account or a permission change.
    reviewed = deepcopy(reviewed)
    require(len(reviewed["cases"]) == len(batch["cases"]), "Incomplete review batch")
    decisions = Counter()
    for current, expected in zip(reviewed["cases"], batch["cases"], strict=True):
        review = current["review"]
        require(review.keys() == {"outcome", "ticket"}, "Unexpected review fields")
        outcome, ticket = review["outcome"], review["ticket"]
        require(outcome in {"pending", "request_proof", "keep_separate", "history_checked"},
                "Unknown or forbidden decision")
        require(ticket is None if outcome == "pending" else
                isinstance(ticket, str) and re.fullmatch(r"REV-[1-9][0-9]{0,11}", ticket),
                "Incorrect or missing external review reference")
        require(outcome != "history_checked" or expected["queue"] == "history_to_check",
                "Protected, ambiguous or unevidenced review cannot be marked checked")
        decisions[outcome] += 1
        current["review"] = expected["review"]
    require(canonical(reviewed) == canonical(batch), "Evidence, structure or source has changed")
    return dict(decisions)


def annotate(batch, reviewed, changes):
    """Validate all annotations against the untouched evidence before saving a new file."""
    check(batch, reviewed)
    require(isinstance(changes, list) and changes, "Expected a non-empty list of review annotations")
    seen = set()
    for item in changes:
        require(item.keys() == {"case_number", "outcome", "ticket"}, "Unexpected annotation fields")
        n = item["case_number"]
        require(type(n) is int and 1 <= n <= len(reviewed["cases"]) and n not in seen,
                "Unknown or repeated case number")
        seen.add(n)
        case = reviewed["cases"][n - 1]
        require(case["review"]["outcome"] in {"pending", "request_proof"} and item["outcome"] != "pending",
                "Cannot clear or replace a completed annotation")
        case["review"] = {"outcome": item["outcome"], "ticket": item["ticket"]}
    return check(batch, reviewed)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--report", type=Path, required=True, help="Encrypted identities.sql JSONL report")
    parser.add_argument("--identity", type=Path, required=True)
    parser.add_argument("--recipients", type=Path)
    parser.add_argument("--annotate-from", type=Path, help="Extend a verified review using annotations on stdin")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--create", type=Path, help="New encrypted local review file outside Git")
    mode.add_argument("--check", type=Path, help="Verify an encrypted review against the original report")
    args = parser.parse_args()
    require(bool(args.create) == bool(args.recipients), "Specify recipients only with --create")
    require(not args.annotate_from or args.create, "Annotations require a fresh --create output")
    os.umask(0o077)
    batch = build(read_private(args.report, args.identity))
    if args.create:
        output = batch
        if args.annotate_from:
            output = json.loads(read_private(args.annotate_from, args.identity), object_pairs_hook=object_only)
            changes = json.load(sys.stdin, object_pairs_hook=object_only)
            print("Reviewed outcomes", json.dumps(annotate(batch, output, changes), sort_keys=True))
        write_private(args.create, output, args.identity, args.recipients)
        print("Encrypted review created and verified.")
    if args.check:
        reviewed = json.loads(read_private(args.check, args.identity), object_pairs_hook=object_only)
        print("Reviewed outcomes", json.dumps(check(batch, reviewed), sort_keys=True))
    print("Aggregates", json.dumps(batch["counts"], sort_keys=True))
    print("No changes to identities. All production decisions remain subject to independent review.")


if __name__ == "__main__":
    try:
        main()
    except ReviewError as error:
        sys.exit(str(error))
    except (AttributeError, OSError, TypeError, KeyError, ValueError, RecursionError):
        sys.exit("Invalid or inaccessible input. Verify the encrypted files and review format privately.")
