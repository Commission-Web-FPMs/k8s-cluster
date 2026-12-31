#!/usr/bin/env bash
# Run only in the PostgreSQL rehearsal container. All intermediate files use tmpfs.
set -euo pipefail
umask 077
export PGOPTIONS='-c default_transaction_read_only=on -c statement_timeout=20s'
test -r /check/actif
psql -XAtq -v ON_ERROR_STOP=1 -d test_cap > /check/cap <<'SQL'
COPY (
  SELECT 'cap',id,role::text,is_active,encode(convert_to(lower(trim(email)),'UTF8'),'hex')
  FROM public.users
) TO STDOUT;
SQL
psql -XAtq -v ON_ERROR_STOP=1 -d test_main > /check/main <<'SQL'
COPY (
  SELECT 'carte',id,role::text,role<>'ATTENTE',encode(convert_to(lower(trim(email)),'UTF8'),'hex')
  FROM public."user"
  UNION ALL
  SELECT 'carte-pending',id,'ATTENTE',false,encode(convert_to(lower(trim(email)),'UTF8'),'hex')
  FROM pending_registration
) TO STDOUT;
SQL
psql -XAtq -v ON_ERROR_STOP=1 -d test_dev > /check/dev <<'SQL'
COPY (
  SELECT b.request_id,b.state,b.issuer,b.subject,b.user_id,b.pending_id,u.role::text
  FROM dev_identity_binding b LEFT JOIN public."user" u ON u.id=b.user_id
) TO STDOUT;
SQL
