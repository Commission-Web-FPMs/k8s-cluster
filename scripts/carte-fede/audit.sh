#!/usr/bin/env bash
# Compare the active PG clusters without exposing identities. No writes or imports.
set -euo pipefail
: "${KUBECONFIG:?Select the Commission Web kubeconfig}"
kube=(kubectl --context comweb-k8s-dev -n comweb-db)
pod=$("${kube[@]}" get clusters.postgresql.cnpg.io comweb-db -o jsonpath='{.status.currentPrimary}')
[[ "$pod" =~ ^comweb-db-[0-9]+$ ]]
"${kube[@]}" exec -i "$pod" -c postgres -- bash -se <<'POD'
set -euo pipefail
export PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=10s'
query() { psql -XAtq -v ON_ERROR_STOP=1 -d "$1"; }
for db in carte_fede_main carte_fede_dev; do
    echo "$db"
    query "$db" <<'SQL'
BEGIN ISOLATION LEVEL REPEATABLE READ READ ONLY;
SELECT format('SELECT %L, count(*) FROM public.%I', tablename, tablename)
FROM pg_tables WHERE schemaname='public' ORDER BY tablename \gexec
SELECT 'users_by_role',role,count(*) FROM public."user" GROUP BY role ORDER BY role;
SELECT 'missing_membership_owner',count(*) FROM membership m LEFT JOIN public."user" u ON u.id=m.user_id WHERE u.id IS NULL;
SELECT 'missing_request_owner',count(*) FROM pending_card_request p LEFT JOIN public."user" u ON u.id=p.user_id WHERE u.id IS NULL;
SELECT 'scrypt_users',count(*) FROM public."user" WHERE password_hash LIKE 'scrypt:%';
SELECT 'duplicate_email_groups', count(*) FROM (SELECT lower(trim(email)) FROM public."user" WHERE trim(email)<>'' GROUP BY 1 HAVING count(*)>1) d;
ROLLBACK;
SQL
done
# Neither the business UUIDs nor the OIDC subjects cross the pod boundary.
{
    query authentik <<'SQL'
SELECT 'auth', kind, CASE WHEN ref ~ '^[0-9a-f-]{36}$' THEN ref ELSE 'invalid' END, is_active, uuid
FROM authentik_core_user
CROSS JOIN LATERAL (VALUES ('user',attributes->>'carte_fede_uuid'),
  ('pending',attributes->>'carte_fede_pending_registration_uuid')) refs(kind,ref)
WHERE path='users/carte-fede' AND ref IS NOT NULL;
SQL
    query carte_fede_main <<'SQL'
SELECT 'main', 'user', id,role::text FROM public."user"
UNION ALL SELECT 'main','pending',id,'ATTENTE' FROM pending_registration;
SQL
    query carte_fede_dev <<'SQL'
SELECT 'dev', 'user', user_id, subject FROM dev_identity_binding
WHERE issuer='https://auth.fede.fpms.ac.be/application/o/carte-fede-dev/' AND state='approved';
SQL
} | awk -F'|' '
{
    k=$2 ":" $3
    if ($1=="auth") { auth[k]++; active[k]=$4; subject[k]=$5 }
    if ($1=="main") { main[k]=$4; kind[k]=$2 }
    if ($1=="dev")  { dev[k]=$4 }
}
END {
    for (k in main) {
        if (!(k in auth)) { missing++; if (main[k]=="ADMIN" || main[k]=="VERIFIER") privileged_missing++; continue }
        if (auth[k]!=1 || (kind[k]=="user" && active[k]!="t") || (kind[k]=="pending" && active[k]!="f")) { conflict++; continue }
        if (kind[k]=="pending") { pending++; continue }
        matched++
        if (dev[k]!=subject[k]) dev_mismatch++
        if (main[k]=="ADMIN" || main[k]=="VERIFIER") privileged++
    }
    for (k in auth) if (!(k in main)) unmatched++
    print "main_active_uuid_matches",matched+0
    print "of_which_privileged_review",privileged+0
    print "main_inactive_pending_uuid_matches",pending+0
    print "main_without_legacy_binding",missing+0
    print "of_which_privileged_missing",privileged_missing+0
    print "auth_without_source",unmatched+0
    print "ambiguous_or_status_mismatch",conflict+0
    print "dev_subject_mismatch_for_matched_users",dev_mismatch+0
    if (!matched || unmatched || conflict || dev_mismatch || privileged_missing) exit 2
}'
POD
