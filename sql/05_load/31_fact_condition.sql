INSERT INTO dwh.fact_condition (
    row_key, patient_key, encounter_key, condition_key, start_date_key, stop_date_key, start_date, stop_date,
    duration_days, is_active, age_group_at_onset, batch_id)
SELECT c.row_key, COALESCE(p.patient_key, -1), e.encounter_key, COALESCE(d.condition_key, -1),
       to_char(c.start_date, 'YYYYMMDD')::int,
       CASE WHEN c.stop_date IS NULL THEN NULL ELSE to_char(c.stop_date, 'YYYYMMDD')::int END,
       c.start_date, c.stop_date, c.duration_days, c.stop_date IS NULL, COALESCE(c.age_group, 'unknown'), c.batch_id
FROM stg.clean_conditions c
JOIN dwh.fact_encounter e ON e.encounter_id = c.encounter_id
LEFT JOIN dwh.dim_patient p ON p.patient_id = c.patient_id AND c.start_date >= p.valid_from AND c.start_date < p.valid_to
LEFT JOIN dwh.dim_condition d ON d.code_system = COALESCE(c.code_system, 'UNKNOWN') AND d.condition_code = c.condition_code
WHERE c.batch_id = %(batch_id)s
ON CONFLICT (row_key) DO UPDATE SET
    patient_key = EXCLUDED.patient_key, encounter_key = EXCLUDED.encounter_key, condition_key = EXCLUDED.condition_key,
    start_date_key = EXCLUDED.start_date_key, stop_date_key = EXCLUDED.stop_date_key,
    start_date = EXCLUDED.start_date, stop_date = EXCLUDED.stop_date, duration_days = EXCLUDED.duration_days,
    is_active = EXCLUDED.is_active, age_group_at_onset = EXCLUDED.age_group_at_onset,
    batch_id = EXCLUDED.batch_id, loaded_at = now();
