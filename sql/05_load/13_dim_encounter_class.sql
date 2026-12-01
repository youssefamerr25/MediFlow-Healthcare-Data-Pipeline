INSERT INTO dwh.dim_encounter_class (class_code, class_name)
SELECT DISTINCT s.encounter_class, initcap(s.encounter_class)
FROM stg.clean_encounters s
WHERE s.batch_id = %(batch_id)s AND s.encounter_class IS NOT NULL
ON CONFLICT (class_code) DO NOTHING;
