-- Least privilege + Row-Level Security. Executed by hospital_loader (owner of every object).
-- Roles are created by sql/00_init (superuser). Privileges are re-applied on every init-db (idempotent).

REVOKE ALL ON SCHEMA public FROM PUBLIC;

-- hospital_analyst: read-only on the star schema and marts; NO access to stg / audit.
GRANT USAGE ON SCHEMA dwh, mart TO hospital_analyst;
GRANT SELECT ON ALL TABLES IN SCHEMA dwh  TO hospital_analyst;
GRANT SELECT ON ALL TABLES IN SCHEMA mart TO hospital_analyst;
ALTER DEFAULT PRIVILEGES IN SCHEMA mart GRANT SELECT ON TABLES TO hospital_analyst;

-- grafana_ro: read-only on the marts only.
GRANT USAGE ON SCHEMA mart TO grafana_ro;
GRANT SELECT ON ALL TABLES IN SCHEMA mart TO grafana_ro;
ALTER DEFAULT PRIVILEGES IN SCHEMA mart GRANT SELECT ON TABLES TO grafana_ro;

-- ---------- Row-Level Security demo: an analyst only sees rows of "their" organizations ----------
CREATE TABLE IF NOT EXISTS dwh.analyst_org_access (
    role_name         name    NOT NULL,
    organization_key  integer NOT NULL REFERENCES dwh.dim_organization (organization_key),
    PRIMARY KEY (role_name, organization_key)
);
GRANT SELECT ON dwh.analyst_org_access TO hospital_analyst;

ALTER TABLE dwh.fact_encounter  ENABLE ROW LEVEL SECURITY;
ALTER TABLE dwh.fact_condition  ENABLE ROW LEVEL SECURITY;
ALTER TABLE dwh.fact_medication ENABLE ROW LEVEL SECURITY;
-- FORCE: the table owner (hospital_loader) is subject to RLS as well, so it needs an explicit policy.
-- (Superusers and roles with BYPASSRLS always bypass RLS - never run BI tools as a superuser.)
ALTER TABLE dwh.fact_encounter  FORCE ROW LEVEL SECURITY;
ALTER TABLE dwh.fact_condition  FORCE ROW LEVEL SECURITY;
ALTER TABLE dwh.fact_medication FORCE ROW LEVEL SECURITY;

DO $$
DECLARE t text;
BEGIN
    FOREACH t IN ARRAY ARRAY['fact_encounter', 'fact_condition', 'fact_medication'] LOOP
        EXECUTE format('DROP POLICY IF EXISTS loader_all ON dwh.%I', t);
        EXECUTE format('CREATE POLICY loader_all ON dwh.%I FOR ALL TO hospital_loader USING (true) WITH CHECK (true)', t);
        EXECUTE format('DROP POLICY IF EXISTS analyst_scope ON dwh.%I', t);
    END LOOP;
END
$$;

CREATE POLICY analyst_scope ON dwh.fact_encounter FOR SELECT TO hospital_analyst
    USING (organization_key IN (SELECT a.organization_key FROM dwh.analyst_org_access a
                                WHERE a.role_name = current_user));
-- Conditions and medications inherit the restriction through their encounter (which is itself RLS-filtered).
CREATE POLICY analyst_scope ON dwh.fact_condition FOR SELECT TO hospital_analyst
    USING (EXISTS (SELECT 1 FROM dwh.fact_encounter e WHERE e.encounter_key = fact_condition.encounter_key));
CREATE POLICY analyst_scope ON dwh.fact_medication FOR SELECT TO hospital_analyst
    USING (EXISTS (SELECT 1 FROM dwh.fact_encounter e WHERE e.encounter_key = fact_medication.encounter_key));
