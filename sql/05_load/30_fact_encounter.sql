-- Idempotent upsert by natural key (encounter_id). The patient version is chosen POINT-IN-TIME:
-- the version whose validity interval contains the encounter date.
INSERT INTO dwh.fact_encounter (
    encounter_id, patient_key, organization_key, provider_key, payer_key, encounter_class_key,
    start_date_key, end_date_key, start_ts, stop_ts, duration_minutes, age_group_at_encounter,
    encounter_code, encounter_description, base_encounter_cost, total_claim_cost, payer_coverage, patient_cost,
    batch_id)
SELECT c.encounter_id,
       COALESCE(p.patient_key, -1), COALESCE(o.organization_key, -1), COALESCE(pr.provider_key, -1),
       COALESCE(py.payer_key, -1), COALESCE(k.encounter_class_key, -1),
       to_char(c.start_ts AT TIME ZONE 'UTC', 'YYYYMMDD')::int, to_char(c.stop_ts AT TIME ZONE 'UTC', 'YYYYMMDD')::int,
       c.start_ts, c.stop_ts, COALESCE(c.duration_minutes, 0), COALESCE(c.age_group, 'unknown'),
       c.encounter_code, c.encounter_description,
       COALESCE(c.base_encounter_cost, 0), COALESCE(c.total_claim_cost, 0), COALESCE(c.payer_coverage, 0),
       COALESCE(c.patient_cost, 0), c.batch_id
FROM stg.clean_encounters c
LEFT JOIN dwh.dim_patient p ON p.patient_id = c.patient_id
     AND (c.start_ts AT TIME ZONE 'UTC')::date >= p.valid_from AND (c.start_ts AT TIME ZONE 'UTC')::date < p.valid_to
LEFT JOIN dwh.dim_organization o ON o.organization_id = c.organization_id
LEFT JOIN dwh.dim_provider pr ON pr.provider_id = c.provider_id
LEFT JOIN dwh.dim_payer py ON py.payer_id = c.payer_id
LEFT JOIN dwh.dim_encounter_class k ON k.class_code = c.encounter_class
WHERE c.batch_id = %(batch_id)s
ON CONFLICT (encounter_id) DO UPDATE SET
    patient_key = EXCLUDED.patient_key, organization_key = EXCLUDED.organization_key,
    provider_key = EXCLUDED.provider_key, payer_key = EXCLUDED.payer_key,
    encounter_class_key = EXCLUDED.encounter_class_key, start_date_key = EXCLUDED.start_date_key,
    end_date_key = EXCLUDED.end_date_key, start_ts = EXCLUDED.start_ts, stop_ts = EXCLUDED.stop_ts,
    duration_minutes = EXCLUDED.duration_minutes, age_group_at_encounter = EXCLUDED.age_group_at_encounter,
    encounter_code = EXCLUDED.encounter_code, encounter_description = EXCLUDED.encounter_description,
    base_encounter_cost = EXCLUDED.base_encounter_cost, total_claim_cost = EXCLUDED.total_claim_cost,
    payer_coverage = EXCLUDED.payer_coverage, patient_cost = EXCLUDED.patient_cost,
    batch_id = EXCLUDED.batch_id, loaded_at = now();
