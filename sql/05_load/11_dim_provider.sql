INSERT INTO dwh.dim_provider (provider_id, organization_key, gender, specialty)
SELECT s.provider_id, COALESCE(o.organization_key, -1), s.gender, s.specialty
FROM stg.clean_providers s
LEFT JOIN dwh.dim_organization o ON o.organization_id = s.organization_id
WHERE s.batch_id = %(batch_id)s
ON CONFLICT (provider_id) DO UPDATE
   SET organization_key = EXCLUDED.organization_key, gender = EXCLUDED.gender, specialty = EXCLUDED.specialty
 WHERE (dwh.dim_provider.organization_key, dwh.dim_provider.gender, dwh.dim_provider.specialty)
       IS DISTINCT FROM (EXCLUDED.organization_key, EXCLUDED.gender, EXCLUDED.specialty);
