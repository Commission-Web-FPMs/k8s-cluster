-- Only against the isolated restore. The session ends with ROLLBACK and all
-- temporary tables disappear. Never change roles or provision identities here.
BEGIN;
SET LOCAL statement_timeout='30s';
CREATE TEMP TABLE candidates (
    source text, legacy_key text, local_role text, active boolean, mailbox text,
    PRIMARY KEY (source,legacy_key)
);
\copy candidates FROM '/check/cap'
\copy candidates FROM '/check/main'
\copy candidates FROM '/check/actif'
CREATE TEMP TABLE bindings (
    request_id text, state text, issuer text, subject text, user_id text, pending_id text, local_role text
);
\copy bindings FROM '/check/dev'

INSERT INTO candidates
SELECT 'auth',u.uuid::text,
       CASE WHEN EXISTS (SELECT 1 FROM authentik_core_user_groups ug
                         JOIN authentik_core_group g ON g.group_uuid=ug.group_id
                         WHERE ug.user_id=u.id AND g.is_superuser)
            THEN 'auth-superuser' ELSE u.type END,
       u.is_active, encode(convert_to(lower(trim(u.email)),'UTF8'),'hex')
FROM authentik_core_user u;
UPDATE candidates SET mailbox=NULL WHERE mailbox='';

-- An attribute can be edited. Keep it as a lead, never as a production OIDC proof.
CREATE TEMP VIEW historical AS
SELECT u.uuid::text AS identity, u.is_active, m.source, m.legacy_key
FROM authentik_core_user u
CROSS JOIN LATERAL (VALUES ('carte',u.attributes->>'carte_fede_uuid'),
                           ('carte-pending',u.attributes->>'carte_fede_pending_registration_uuid'))
                  m(source, legacy_key)
WHERE u.path='users/carte-fede' AND m.legacy_key IS NOT NULL;

CREATE TEMP VIEW dev AS
SELECT b.*, a.uuid::text AS identity, a.is_active,
       (a.uuid IS NOT NULL AND b.state='approved' AND a.is_active AND b.local_role IS NOT NULL
         AND b.user_id IS NOT NULL AND b.local_role<>'ATTENTE') AS verified
FROM bindings b LEFT JOIN authentik_core_user a ON a.uuid::text=b.subject
  AND b.issuer='https://auth.fede.fpms.ac.be/application/o/carte-fede-dev/'
  AND EXISTS (SELECT 1 FROM authentik_core_application app
              JOIN authentik_providers_oauth2_oauth2provider p ON p.provider_ptr_id=app.provider_id
              WHERE app.slug='carte-fede-dev' AND p.client_id='carte-fede-dev'
                AND p.sub_mode='user_uuid' AND p.issuer_mode='per_provider');

\if :private_report
-- Only opaque keys and classifications. No names, email, password or token.
SELECT jsonb_build_object(
    'source',c.source,'legacy_key',c.legacy_key,'role',c.local_role,'active',c.active,
    'historical_references',ARRAY(
        SELECT h.identity FROM historical h
        WHERE h.source=c.source AND h.legacy_key=c.legacy_key ORDER BY 1
    ),
    'same_email_review_only',ARRAY(
        SELECT jsonb_build_object('source',other.source,'legacy_key',other.legacy_key)
        FROM candidates other
        WHERE other.mailbox=c.mailbox AND (other.source,other.legacy_key)<>(c.source,c.legacy_key)
        ORDER BY other.source,other.legacy_key
    ),
    'decision','manual_review_no_changes'
) FROM candidates c ORDER BY c.source,c.legacy_key;
SELECT jsonb_build_object(
    'source','carte-dev','request_id',request_id,'legacy_key',coalesce(user_id,pending_id),
    'role',local_role,'state',state,'issuer',issuer,'subject',subject,
    'auth_uuid',identity,'verified_active_binding',verified,
    'decision','dev_only_no_production_use'
) FROM dev ORDER BY request_id;
\else
SELECT 'accounts',source,count(*),count(*) FILTER (WHERE NOT active),count(*)-count(mailbox),
       count(mailbox)-count(DISTINCT mailbox)
FROM candidates GROUP BY source ORDER BY source;
SELECT 'email_candidates',a.source,b.source,count(DISTINCT a.mailbox),
       count(DISTINCT a.mailbox) FILTER (WHERE a.local_role IN ('admin','ADMIN','VERIFIER','auth-superuser')
                                            OR b.local_role IN ('admin','ADMIN','VERIFIER','auth-superuser')),
       count(DISTINCT a.mailbox) FILTER (WHERE NOT a.active OR NOT b.active)
FROM candidates a JOIN candidates b ON a.source<b.source AND a.mailbox=b.mailbox
GROUP BY a.source,b.source ORDER BY a.source,b.source;
SELECT 'carte_attributes', h.source, count(*), count(c.legacy_key), count(DISTINCT h.legacy_key),
       count(*) FILTER (WHERE c.active=h.is_active)
FROM historical h LEFT JOIN candidates c USING (source,legacy_key) GROUP BY h.source ORDER BY h.source;
SELECT 'dev',state,count(*),count(identity),count(DISTINCT subject),count(*) FILTER (WHERE verified)
FROM dev GROUP BY state ORDER BY state;
SELECT 'dev_verified_with_main_uuid',count(DISTINCT d.identity)
FROM dev d JOIN historical h ON h.identity=d.identity AND h.source='carte' AND h.legacy_key=d.user_id
JOIN candidates c ON c.legacy_key=h.legacy_key AND c.source=h.source
WHERE d.verified;
\endif
ROLLBACK;
