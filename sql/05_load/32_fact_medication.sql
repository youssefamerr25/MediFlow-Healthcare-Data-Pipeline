INSERT INTO dwh.fact_medication (
    row_key, patient_key, encounter_key, medication_key, payer_key, start_date_key, start_ts, stop_ts, duration_days,
    base_cost, payer_coverage, dispenses, total_cost, age_group_at_start, batch_id)
SELECT m.row_key, COALESCE(p.patient_key, -1), e.encounter_key, COALESCE(d.medication_key, -1), COALESCE(py.payer_key, -1),
       to_char(m.start_ts AT TIME ZONE 'UTC', 'YYYYMMDD')::int, m.start_ts, m.stop_ts, m.duration_days,
       COALESCE(m.base_cost, 0), COALESCE(m.payer_coverage, 0), COALESCE(m.dispenses, 0), COALESCE(m.total_cost, 0),
       COALESCE(m.age_group, 'unknown'), m.batch_id
FROM stg.clean_medications m
JOIN dwh.fact_encounter e ON e.encounter_id = m.encounter_id
LEFT JOIN dwh.dim_patient p ON p.patient_id = m.patient_id
     AND (m.start_ts AT TIME ZONE 'UTC')::date >= p.valid_from AND (m.start_ts AT TIME ZONE 'UTC')::date < p.valid_to
LEFT JOIN dwh.dim_medication d ON d.medication_code = m.medication_code
LEFT JOIN dwh.dim_payer py ON py.payer_id = m.payer_id
WHERE m.batch_id = %(batch_id)s
ON CONFLICT (row_key) DO UPDATE SET
    patient_key = EXCLUDED.patient_key, encounter_key = EXCLUDED.encounter_key, medication_key = EXCLUDED.medication_key,
    payer_key = EXCLUDED.payer_key, start_date_key = EXCLUDED.start_date_key, start_ts = EXCLUDED.start_ts,
    stop_ts = EXCLUDED.stop_ts, duration_days = EXCLUDED.duration_days, base_cost = EXCLUDED.base_cost,
    payer_coverage = EXCLUDED.payer_coverage, dispenses = EXCLUDED.dispenses, total_cost = EXCLUDED.total_cost,
    age_group_at_start = EXCLUDED.age_group_at_start, batch_id = EXCLUDED.batch_id, loaded_at = now();
