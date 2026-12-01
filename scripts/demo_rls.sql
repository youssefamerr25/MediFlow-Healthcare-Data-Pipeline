-- Row-Level Security demo. Run as the Postgres superuser inside the warehouse database:
--     python tasks.py rls-demo
-- (A superuser can `SET ROLE` to another role; from then on RLS applies exactly as for that role.)
\set ON_ERROR_STOP off
\pset pager off

\echo
\echo '== 1. Everything, as superuser (bypasses RLS)'
SELECT count(*) AS all_encounters, count(DISTINCT organization_key) AS organizations FROM dwh.fact_encounter;

\echo
\echo '== 2. analyst_demo has NO row in dwh.analyst_org_access yet -> sees nothing (secure by default)'
SET ROLE analyst_demo;
SELECT current_user, count(*) AS visible_encounters FROM dwh.fact_encounter;
RESET ROLE;

\echo
\echo '== 3. Give analyst_demo access to ONE organization (the busiest one)'
INSERT INTO dwh.analyst_org_access (role_name, organization_key)
SELECT 'analyst_demo', organization_key FROM dwh.fact_encounter GROUP BY organization_key
ORDER BY count(*) DESC LIMIT 1
ON CONFLICT DO NOTHING;

SET ROLE analyst_demo;
SELECT current_user, count(*) AS visible_encounters, count(DISTINCT organization_key) AS organizations FROM dwh.fact_encounter;
\echo 'Conditions and medications follow their encounter:'
SELECT (SELECT count(*) FROM dwh.fact_condition)  AS visible_conditions,
       (SELECT count(*) FROM dwh.fact_medication) AS visible_medications;

\echo
\echo '== 4. Least privilege: these statements must FAIL with "permission denied"'
SELECT * FROM stg.raw_patients LIMIT 1;
SELECT * FROM audit.dq_results LIMIT 1;
DELETE FROM dwh.fact_encounter;
RESET ROLE;

\echo
\echo '== 5. Clean up: remove the mapping again (back to deny-by-default)'
DELETE FROM dwh.analyst_org_access WHERE role_name = 'analyst_demo';
