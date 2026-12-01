-- Type 1 dimension: new rows are inserted, changed attributes are overwritten. Parameter: %(batch_id)s
INSERT INTO dwh.dim_organization (organization_id, name, city, state, zip)
SELECT s.organization_id, COALESCE(s.name, 'Unnamed organization'), s.city, s.state, s.zip
FROM stg.clean_organizations s
WHERE s.batch_id = %(batch_id)s
ON CONFLICT (organization_id) DO UPDATE
   SET name = EXCLUDED.name, city = EXCLUDED.city, state = EXCLUDED.state, zip = EXCLUDED.zip
 WHERE (dwh.dim_organization.name, dwh.dim_organization.city, dwh.dim_organization.state, dwh.dim_organization.zip)
       IS DISTINCT FROM (EXCLUDED.name, EXCLUDED.city, EXCLUDED.state, EXCLUDED.zip);
