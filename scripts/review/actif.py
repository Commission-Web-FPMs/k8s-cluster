#!/usr/bin/env python3
"""Stage the audited Actif archive once, in the protected MAIN review database."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import sys

KUBE = ["kubectl", "--context", "comweb-k8s-dev", "--namespace", "site-actif-main"]
DB = "actif_review_20261231"
# MySQL interprets "_" as a wildcard in database grants when partial_revokes=OFF.
SCOPE = DB.replace("_", r"\_")
LOADER = "'actif_loader_20261231'@'localhost'"
APP = "'actif'@'%'"
TABLES = {
    # Insert users before alerts to keep all foreign-key checks enabled.
    "users": (21, 23),
    "user_activity_alerts": (4, 18),
    "observed_users": (94, 95),
    "pc_states": (9, 19),
    "pc_sessions": (2830, 6315),
    "pc_activity_events": (5976, 6005),
}
# Digest of the audited *structure only*, including all mysqldump directives
# but excluding comments starting with -- and INSERT lines. No source SQL
# statement is replayed. A different schema or set of directives needs review.
STRUCTURE = "37e702089b71d5c319cbb68b340f7885abc229ca1f6311d62025fd673f12bba7"
SCHEMA = """
CREATE TABLE `users` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `email` varchar(255) NOT NULL,
  `password_hash` varchar(255) NOT NULL,
  `role` enum('user','admin') NOT NULL DEFAULT 'user',
  `is_confirmed` tinyint(1) NOT NULL DEFAULT '0',
  `confirmation_sent_at` datetime DEFAULT NULL,
  `confirmed_at` datetime DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `email` (`email`)
) ENGINE=InnoDB AUTO_INCREMENT=23 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE `user_activity_alerts` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `owner_user_id` int unsigned NOT NULL,
  `monitored_username` varchar(255) NOT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uq_user_activity_alerts_owner_target` (`owner_user_id`,`monitored_username`),
  KEY `idx_user_activity_alerts_monitored_username` (`monitored_username`),
  CONSTRAINT `fk_user_activity_alerts_owner` FOREIGN KEY (`owner_user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB AUTO_INCREMENT=18 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE `observed_users` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `normalized_username` varchar(255) NOT NULL,
  `display_username` varchar(255) NOT NULL,
  `first_seen_at` datetime NOT NULL,
  `last_seen_at` datetime NOT NULL,
  `last_pc_id` varchar(64) DEFAULT NULL,
  `last_status` varchar(64) DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `normalized_username` (`normalized_username`),
  KEY `idx_observed_users_last_seen_at` (`last_seen_at`)
) ENGINE=InnoDB AUTO_INCREMENT=95 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE `pc_states` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `pc_id` varchar(64) NOT NULL,
  `current_user` varchar(255) DEFAULT NULL,
  `status` varchar(64) NOT NULL DEFAULT 'unknown',
  `last_seen` datetime NOT NULL,
  `last_event_at` datetime NOT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  `updated_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `pc_id` (`pc_id`),
  KEY `idx_pc_states_last_seen` (`last_seen`)
) ENGINE=InnoDB AUTO_INCREMENT=19 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE `pc_sessions` (
  `id` int unsigned NOT NULL AUTO_INCREMENT,
  `pc_id` varchar(64) NOT NULL,
  `username` varchar(255) NOT NULL,
  `started_at` datetime NOT NULL,
  `ended_at` datetime DEFAULT NULL,
  `created_at` timestamp NULL DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_pc_sessions_pc_id` (`pc_id`),
  KEY `idx_pc_sessions_username` (`username`),
  KEY `idx_pc_sessions_started_at` (`started_at`),
  KEY `idx_pc_sessions_ended_at` (`ended_at`)
) ENGINE=InnoDB AUTO_INCREMENT=6315 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE `pc_activity_events` (
  `id` int NOT NULL AUTO_INCREMENT,
  `pc_id` varchar(64) NOT NULL,
  `previous_username` varchar(255) DEFAULT NULL,
  `username` varchar(255) DEFAULT NULL,
  `previous_status` varchar(64) DEFAULT NULL,
  `status` varchar(64) NOT NULL,
  `occurred_at` datetime NOT NULL,
  PRIMARY KEY (`id`),
  KEY `ix_pc_activity_events_occurred_at` (`occurred_at`)
) ENGINE=InnoDB AUTO_INCREMENT=6005 DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
CREATE TABLE `oidc_identities` (
  `id` varchar(32) NOT NULL,
  `user_id` int unsigned NOT NULL,
  `issuer` varbinary(512) NOT NULL,
  `subject` varbinary(255) NOT NULL,
  PRIMARY KEY (`id`),
  UNIQUE KEY `user_id` (`user_id`),
  UNIQUE KEY `uq_oidc_identity` (`issuer`,`subject`),
  FOREIGN KEY (`user_id`) REFERENCES `users` (`id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_0900_ai_ci;
"""
MYSQL = ("mysql --no-defaults --protocol=SOCKET --batch --skip-column-names "
         "--binary-mode --local-infile=0 --default-character-set=utf8mb4")
ROOT = 'MYSQL_PWD="$MYSQL_ROOT_PASSWORD" ' + MYSQL + " -uroot"
CLIENT = 'MYSQL_PWD="$MYSQL_PASSWORD" ' + MYSQL + " -uactif"
TOKEN = re.compile(rb"NULL|[0-9]+|'[^'\\\x00\r\n]*'")
INSERT = re.compile(rb"INSERT INTO `([a-z_]+)` VALUES (.+);")


class ReviewError(Exception):
    """A fixed diagnostic that never includes an input row or credentials."""


def require(ok, message):
    if not ok:
        raise ReviewError(message)


def run(cmd, label, data=b""):
    result = subprocess.run(cmd, input=data, capture_output=True)
    if result.returncode:
        # MySQL often includes data in diagnostics. Report numeric codes only.
        code = re.search(rb"\bERROR ([0-9]{4})\b", result.stderr)
        detail = " (MySQL " + code[1].decode() + ")" if code else ""
        raise ReviewError(label + detail)
    return result.stdout


def parse_values(values, width):
    """Only unescaped literals occur in this capture. Re-encode as hex."""
    rows, previous = [], 0
    fingerprint = hashlib.sha256()
    pos = 0
    while pos < len(values):
        fields, encoded = [], []
        for i in range(width):
            require(values[pos:pos + 1] == (b"," if i else b"("), "Invalid row boundary")
            token = TOKEN.match(values, pos + 1)
            require(token, "Unrecognized SQL value")
            value, pos = token[0], token.end()
            if value == b"NULL":
                fields.append("-")
                encoded.append("NULL")
            elif value.startswith(b"'"):
                literal = value[1:-1]
                literal.decode("utf-8")
                fields.append(literal.hex().upper())
                encoded.append("CONVERT(X'" + fields[-1] + "' USING utf8mb4)")
            else:
                fields.append(value.hex().upper())
                encoded.append(str(int(value)))
        require(values[pos:pos + 1] == b")", "Unexpected expression or column")
        require(encoded[0].isdigit() and int(encoded[0]) > previous, "Non-increasing row key")
        previous = int(encoded[0])
        pos += 1
        if pos < len(values):
            require(values[pos:pos + 2] == b",(", "Unexpected SQL suffix")
            pos += 1
        fingerprint.update(hashlib.sha256(":".join(fields).encode()).hexdigest().encode())
        rows.append("(" + ",".join(encoded) + ")")
    return rows, fingerprint.hexdigest()


def prepare(source, identity):
    require(source.stat().st_size <= 2 * 1024**2, "Unexpected archive size")
    expected = Path(str(source) + ".sha256").read_text().split()[0]
    raw = run(["age", "-d", "-i", identity, source], "Cannot decrypt archive")
    require(hashlib.sha256(raw).hexdigest() == expected, "Plaintext checksum mismatch")
    lines, inserts = [], {}
    for line in raw.split(b"\n"):
        if not line or line.startswith(b"--"):
            continue
        if not line.startswith(b"INSERT INTO "):
            lines.append(line)
            continue
        match = INSERT.fullmatch(line)
        require(match, "Unknown INSERT format")
        name = match[1].decode()
        require(name in TABLES and name not in inserts, "Unrecognized or repeated dataset")
        inserts[name] = match[2]
    frame = b"\n".join(lines)
    require(hashlib.sha256(frame).hexdigest() == STRUCTURE, "Unreviewed structure")
    require(inserts.keys() == TABLES.keys(), "Incomplete table set")
    payload = ["SET time_zone='+00:00';", "SET sql_mode='STRICT_ALL_TABLES,NO_ENGINE_SUBSTITUTION';",
               "START TRANSACTION;"]
    checks, fingerprints = [], []
    for name, (count, _) in TABLES.items():
        # Column names come exclusively from the embedded, reviewed schema.
        definition = SCHEMA.split(f"CREATE TABLE `{name}` (", 1)[1].split(";", 1)[0]
        columns = re.findall(r"^  `([a-z_]+)` ", definition, re.M)
        rows, digest = parse_values(inserts[name], len(columns))
        require(len(rows) == count, "Unexpected number of rows in " + name)
        payload.append(f"INSERT INTO `{DB}`.`{name}` VALUES " + ",".join(rows) + ";")
        fields = ",".join(f"IFNULL(HEX(CAST(`{c}` AS BINARY)),'-')" for c in columns)
        checks.append(f"""SELECT COUNT(*), SHA2(GROUP_CONCAT(SHA2(CONCAT_WS(':',{fields}),256)
                       ORDER BY id SEPARATOR ''),256) FROM `{DB}`.`{name}`;""")
        fingerprints.append(f"{count}\t{digest}")
    payload.append("COMMIT;")
    print("Archive verified. Six audited table definitions, 8,934 rows. No source directives replayed.")
    return ("\n".join(payload) + "\n").encode(), "\n".join(checks), fingerprints


def cluster():
    require(os.environ.get("KUBECONFIG") == str(Path.home() / ".kube/config.old"), "Wrong kubeconfig")
    require(run(["kubectl", "config", "current-context"], "No current context").strip()
            == b"comweb-k8s-dev", "Wrong context")
    pods = json.loads(run(KUBE + ["get", "pod", "-l", "app=mysql", "-o", "json"], "Inspect MySQL"))["items"]
    require(len(pods) == 1, "Expected exactly one MySQL pod")
    pod = pods[0]
    require(not pod["metadata"].get("deletionTimestamp") and pod["status"]["phase"] == "Running"
            and len(pod["spec"]["containers"]) == 1
            and pod["spec"]["containers"][0]["image"] == "mysql:8.0.44"
            and pod["status"]["containerStatuses"][0]["ready"]
            and any(v.get("persistentVolumeClaim", {}).get("claimName") == "mysql"
                    for v in pod["spec"]["volumes"]), "Unexpected MySQL pod, volume or state")
    return KUBE + ["exec", "-i", pod["metadata"]["name"], "-c", "mysql", "--", "sh", "-ec"]


def sql(pod, query, label, client=ROOT):
    return run(pod + [client], label, (query + "\n").encode()).decode().splitlines()


def preflight(pod):
    available = int(run(pod + ["df -Pk /var/lib/mysql | awk 'END{print $4}'"], "Inspect disk"))
    require(available > 128 * 1024, "Insufficient disk space")
    checks = sql(pod, f"""
        SELECT VERSION()='8.0.44' AND @@partial_revokes=0 AND @@log_bin=0
               AND @@global.general_log=0 AND @@global.slow_query_log=0 AND @@max_allowed_packet>=4194304;
        SELECT COUNT(*) FROM information_schema.schemata WHERE schema_name='{DB}';
        SELECT COUNT(*) FROM mysql.user WHERE user='actif_loader_20261231';
        SELECT COUNT(*) FROM mysql.db WHERE '{DB}' LIKE db;
        SELECT COUNT(*) FROM mysql.tables_priv WHERE db='{DB}';
        SELECT COUNT(*) FROM mysql.columns_priv WHERE db='{DB}';
        SELECT COUNT(*) FROM mysql.role_edges WHERE to_user='actif';
        SELECT COUNT(*) FROM mysql.user WHERE user='actif';
        SHOW GRANTS FOR {APP};
    """, "Database preflight")
    require(checks[:8] == ["1", "0", "0", "0", "0", "0", "0", "1"],
            "Unexpected server settings, existing target, loader or previous grants. Stop, preserve and inspect.")
    require(set(checks[8:]) == {"GRANT USAGE ON *.* TO `actif`@`%`",
                              "GRANT ALL PRIVILEGES ON `membres`.* TO `actif`@`%`"},
            "Unexpected application grants")
    require(sql(pod, "SELECT CURRENT_USER()='actif@%';", "Check local application credentials", CLIENT)
            == ["1"], "Wrong MySQL application account")
    print("Preflight passed. MAIN, MySQL 8.0.44, target absent and existing grants verified.")


def create(pod, payload):
    # No IF NOT EXISTS. MySQL aborts in batch mode at the first failure.
    sql(pod, f"CREATE DATABASE `{DB}` CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_ai_ci;", "Create empty target")
    require(sql(pod, f"SELECT COUNT(*) FROM information_schema.tables WHERE table_schema='{DB}';",
                "Verify empty target") == ["0"], "Target is not empty")
    sql(pod, SCHEMA, "Create fixed schema", ROOT + " --database=" + DB)
    grants = "\n".join(f"GRANT INSERT ON `{DB}`.`{t}` TO {LOADER};" for t in TABLES)
    # The loader is localhost-only. Its password travels in stdin, never argv.
    # A pod-side trap locks it and removes its privileges even on SQL errors.
    # All identifiers and SQL outside the loader session are constants.
    script = f"""
        IFS= read -r pw
        printf "CREATE USER 'actif_loader_20261231'@'localhost' IDENTIFIED BY '%s' ACCOUNT LOCK;\\n" "$pw" | {ROOT}
        cleanup() {{
            {ROOT} <<'LOCK_LOADER'
ALTER USER {LOADER} ACCOUNT LOCK;
REVOKE ALL PRIVILEGES, GRANT OPTION FROM {LOADER};
LOCK_LOADER
        }}
        trap cleanup EXIT
        {ROOT} <<'PREPARE_LOADER'
{grants}
ALTER USER {LOADER} ACCOUNT UNLOCK;
PREPARE_LOADER
        MYSQL_PWD="$pw" {MYSQL} --user=actif_loader_20261231 --database={DB}
    """
    run(pod + [script], "Import transaction or loader cleanup", secrets.token_hex(32).encode() + b"\n" + payload)
    print("Import committed. Checking before granting access.")


def verify(pod, checks, fingerprints, *, check_storage):
    if check_storage:
        tables = ",".join(f"`{DB}`.`{table}`" for table in [*TABLES, "oidc_identities"])
        status = sql(pod, f"CHECK TABLE {tables};", "MySQL CHECK TABLE")
        require(len(status) == 7 and all(row.endswith("\tstatus\tOK") for row in status), "Table integrity error")
    inventory = sql(pod, f"""
        SET SESSION information_schema_stats_expiry=0;
        SELECT table_name,IFNULL(auto_increment,0) FROM information_schema.tables
          WHERE table_schema='{DB}' AND engine='InnoDB' AND table_collation='utf8mb4_0900_ai_ci';
    """, "Inspect storage and sequences")
    require(set(inventory) == {f"{t}\t{n}" for t, (_, n) in TABLES.items()} | {"oidc_identities\t0"},
            "Unexpected table metadata or next IDs")
    result = sql(pod, f"""
        SET time_zone='+00:00';
        SET SESSION group_concat_max_len=4194304;
        START TRANSACTION READ ONLY;
        {checks}
        SELECT COUNT(*),SUM(is_confirmed),SUM(role='admin') FROM users;
        SELECT COUNT(*) FROM oidc_identities;
        SELECT COUNT(*) FROM user_activity_alerts a LEFT JOIN users u ON a.owner_user_id=u.id WHERE u.id IS NULL;
        SELECT COUNT(*) FROM pc_sessions s LEFT JOIN pc_states p ON p.pc_id=s.pc_id WHERE p.id IS NULL;
        SELECT COUNT(*) FROM pc_activity_events e LEFT JOIN pc_states p ON p.pc_id=e.pc_id WHERE p.id IS NULL;
        SELECT COUNT(*) FROM information_schema.key_column_usage WHERE table_schema='{DB}'
          AND referenced_table_schema='{DB}' AND referenced_table_name='users' AND referenced_column_name='id';
        SELECT COUNT(DISTINCT index_name) FROM information_schema.statistics
          WHERE table_schema='{DB}' AND table_name='oidc_identities' AND non_unique=0;
        SELECT COUNT(*) FROM mysql.user WHERE user='actif_loader_20261231' AND host='localhost' AND account_locked='Y';
        SELECT COUNT(*) FROM mysql.tables_priv WHERE user='actif_loader_20261231';
        COMMIT;
    """, "Verify restored records", ROOT + " --database=" + DB)
    require(result[:6] == fingerprints, "Restored aggregate row fingerprints do not match")
    require(result[6:] == ["21\t21\t4", "0", "0", "0", "0", "2", "3", "1", "0"],
            "Unexpected users, relationships, unique indexes or loader grants")
    print("Seven tables OK. All row fingerprints and next IDs match. 21 confirmed, 4 admins, no bindings.")
    print("Loader locked with no table privileges.")


def verify_access(pod):
    grants = sql(pod, f"SHOW GRANTS FOR {APP};", "Verify application grants", ROOT + " --raw")
    require(set(grants) == {"GRANT USAGE ON *.* TO `actif`@`%`",
                            "GRANT ALL PRIVILEGES ON `membres`.* TO `actif`@`%`",
                            f"GRANT SELECT ON `{SCOPE}`.* TO `actif`@`%`"},
            "Review grants manually. Expected only an additional SELECT for this database.")
    counts = sql(pod, "\n".join(f"SELECT COUNT(*) FROM `{DB}`.`{t}`;" for t in [*TABLES, "oidc_identities"]),
                 "Read as application", CLIENT)
    require(counts == [str(n) for n, _ in TABLES.values()] + ["0"], "Unexpected application readback")
    print("Application readback passed. SELECT only on review, membres grants unchanged.")


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--dump", type=Path, required=True)
    parser.add_argument("--identity", type=Path, required=True)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--apply", action="store_true", help="Create and load the absent review database")
    mode.add_argument("--verify-only", action="store_true", help="Read back an existing import without writes")
    args = parser.parse_args()
    payload, checks, fingerprints = prepare(args.dump, args.identity)
    pod = cluster()
    if args.verify_only:
        verify(pod, checks, fingerprints, check_storage=False)
        verify_access(pod)
        return
    preflight(pod)
    if not args.apply:
        print("Dry run. No changes.")
        return
    print("Starting one-time creation. Preserve any partial state on failure.", flush=True)
    create(pod, payload)
    verify(pod, checks, fingerprints, check_storage=True)
    sql(pod, f"GRANT SELECT ON `{SCOPE}`.* TO {APP};", "Grant SELECT on review database")
    verify_access(pod)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, IndexError):
        sys.exit("Review failed. Inspect inputs, pod and loader state privately.")
    except ReviewError as error:
        sys.exit(str(error))
