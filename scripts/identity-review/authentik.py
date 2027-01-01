#!/usr/bin/env python3
"""Aggregate selected Authentik configuration fields from a pg_restore COPY stream."""

import json
import re
import sys


# The dump stays on stdin. Keep only the fields needed for aggregate checks.
FIELDS = {
    "authentik_core_user": "id username is_active type",
    "authentik_core_group": "group_uuid is_superuser",
    "authentik_core_user_groups": "user_id group_id",
    "authentik_core_user_roles": "user_id role_id",
    "authentik_core_group_roles": "group_id role_id",
    "authentik_core_token": "user_id intent expiring",
    "auth_permission": "id codename",
    "guardian_rolemodelpermission": "role_id permission_id",
    "guardian_roleobjectpermission": "role_id permission_id",
    "authentik_flows_flow": "slug flow_uuid policybindingmodel_ptr_id",
    "authentik_flows_flowstagebinding": "target_id stage_id",
    "authentik_stages_identification_identificationstage": "stage_ptr_id webauthn_stage_id passwordless_flow_id",
    "authentik_stages_authenticator_validate_authenticatorvalida499c": "stage_ptr_id not_configured_action",
    "authentik_stages_authenticator_webauthn_webauthndevice": "user_id confirmed",
    "authentik_stages_authenticator_totp_totpdevice": "user_id confirmed",
    "authentik_stages_email_emailstage": "use_tls use_ssl activate_user_on_success",
}
SERVICES = ("svc-carte-fede-main", "carte-fede-dev-identity-service")


def read_tables(stream):
    tables = {}
    table = None
    for line in stream:
        line = line.rstrip("\n")
        if table is None:
            match = re.fullmatch(r"COPY public\.(\w+) \(([^)]+)\) FROM stdin;", line)
            if not match or match[1] not in FIELDS:
                continue
            table = match[1]
            if table in tables:
                raise ValueError("Duplicate table")
            columns = match[2].replace('"', "").split(", ")
            indexes = {field: columns.index(field) for field in FIELDS[table].split()}
            tables[table] = []
        elif line == r"\.":
            table = None
        else:
            values = line.split("\t")
            if len(values) != len(columns):
                raise ValueError("Incomplete record")
            record = {key: values[pos] for key, pos in indexes.items()}
            if "username" in record and record["username"] not in SERVICES:
                record["username"] = None
            tables[table].append(record)
    if table is not None or set(tables) != set(FIELDS):
        raise ValueError("Incomplete input or unsupported Authentik schema")
    return tables


def report(tables):
    users = tables["authentik_core_user"]
    active = {u["id"] for u in users if u["is_active"] == "t"}
    admin_groups = {g["group_uuid"] for g in tables["authentik_core_group"] if g["is_superuser"] == "t"}
    membership = tables["authentik_core_user_groups"]
    admins = active & {m["user_id"] for m in membership if m["group_id"] in admin_groups}
    devices = {}
    for method in ("webauthn", "totp"):
        records = tables[f"authentik_stages_authenticator_{method}_{method}device"]
        devices[method] = active & {d["user_id"] for d in records if d["confirmed"] == "t"}
    known = {"view_user", "view_group", "add_user", "change_user", "delete_user",
             "add_group", "change_group", "change_role", "reset_password"}
    perms = {p["id"]: p["codename"] if p["codename"] in known else "other" for p in tables["auth_permission"]}
    service_summary = {}
    for name in SERVICES:
        ids = {u["id"] for u in users if u["username"] == name}
        groups = {m["group_id"] for m in membership if m["user_id"] in ids}
        roles = {a["role_id"] for a in tables["authentik_core_user_roles"] if a["user_id"] in ids}
        roles.update(a["role_id"] for a in tables["authentik_core_group_roles"] if a["group_id"] in groups)
        tokens = [t for t in tables["authentik_core_token"] if t["user_id"] in ids and t["intent"] == "api"]
        entry = {"found": len(ids), "active": len(active & ids), "superuser_group": bool(admin_groups & groups),
                 "api_tokens": len(tokens), "non_expiring": sum(t["expiring"] != "t" for t in tokens)}
        for scope in ("model", "object"):
            grants = tables[f"guardian_role{scope}permission"]
            entry[scope] = sorted({perms[g["permission_id"]] for g in grants if g["role_id"] in roles})
        service_summary[name] = entry
    default = {f["flow_uuid"] for f in tables["authentik_flows_flow"] if f["slug"] == "default-authentication-flow"}
    stages = {b["stage_id"] for b in tables["authentik_flows_flowstagebinding"] if b["target_id"] in default}
    identification = [s for s in tables["authentik_stages_identification_identificationstage"]
                      if s["stage_ptr_id"] in stages]
    validation = [s for s in tables["authentik_stages_authenticator_validate_authenticatorvalida499c"]
                  if s["stage_ptr_id"] in stages]
    if len(default) != 1 or not identification:
        raise ValueError("Authentication flow requires manual inspection")
    email = tables["authentik_stages_email_emailstage"]
    return {
        "active_direct_admin_group_members": len(admins),
        "admin_members_without_confirmed_totp_or_webauthn": len(admins - devices["totp"] - devices["webauthn"]),
        "active_with_confirmed_device": {key: len(value) for key, value in devices.items()},
        "direct_and_group_roles": service_summary,
        "default_login": {
            "stages": len(stages), "identification": len(identification), "validation": len(validation),
            "webauthn": any(s["webauthn_stage_id"] != r"\N" for s in identification),
            "passwordless_flow": any(s["passwordless_flow_id"] != r"\N" for s in identification),
            "skip_without_device": any(s["not_configured_action"] == "skip" for s in validation),
        },
        "email_stages": len(email),
        "email_using_tls": sum(s["use_tls"] == "t" or s["use_ssl"] == "t" for s in email),
        "email_auto_activation": sum(s["activate_user_on_success"] == "t" for s in email),
    }


if __name__ == "__main__":
    try:
        print(json.dumps(report(read_tables(sys.stdin)), sort_keys=True))
    except (ValueError, KeyError, IndexError, UnicodeError):
        sys.exit("Audit unavailable. Check the encrypted export and the expected 2026.8.2 schema.")
