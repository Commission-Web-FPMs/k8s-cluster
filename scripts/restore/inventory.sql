-- Only counts and per-table fingerprints leave the server. Keep this inventory
-- encrypted alongside the dump, especially for tables containing very few rows.
SET TIME ZONE 'UTC';
SET DateStyle TO 'ISO, YMD';
SET extra_float_digits=3;
SET bytea_output=hex;
SELECT format($fmt$
SELECT 'rows', %L, count(*),
       encode(sha256(convert_to(coalesce(string_agg(h, '' ORDER BY h COLLATE "C"), ''), 'UTF8')), 'hex')
FROM (
  SELECT encode(sha256(convert_to(to_jsonb(t)::text, 'UTF8')), 'hex') AS h FROM public.%I t
) AS fingerprints
$fmt$, relname, relname)
FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind IN ('r','m')
ORDER BY relname COLLATE "C" \gexec

SELECT format('SELECT ''sequence'', %L, last_value, is_called FROM public.%I', relname, relname)
FROM pg_class WHERE relnamespace='public'::regnamespace AND relkind='S'
ORDER BY relname COLLATE "C" \gexec

-- PostgreSQL 18 adds a distinct constraint representation for NOT NULL.
SELECT 'constraints', contype, count(*), count(*) FILTER (WHERE NOT convalidated)
FROM pg_constraint WHERE connamespace='public'::regnamespace AND contype <> 'n'
GROUP BY contype ORDER BY contype;

SELECT 'indexes', count(*), count(*) FILTER (WHERE NOT indisvalid)
FROM pg_index JOIN pg_class c ON c.oid=indrelid WHERE relnamespace='public'::regnamespace;
SELECT 'large_objects', count(*) FROM pg_largeobject_metadata;
