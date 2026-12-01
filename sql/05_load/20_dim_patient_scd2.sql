-- SCD Type 2 in two set-based steps. Parameters: %(batch_id)s, %(effective_date)s (= the batch date)
-- Step 1: close the current version of every patient whose tracked attributes changed.
UPDATE dwh.dim_patient d
   SET valid_to = %(effective_date)s::date, is_current = false
  FROM stg.clean_patients s
 WHERE s.batch_id = %(batch_id)s
   AND d.patient_id = s.patient_id
   AND d.is_current
   AND d.row_hash <> s.row_hash
   AND d.valid_from < %(effective_date)s::date;
-- ###
-- Step 2: insert a version for every new patient (valid since 1900-01-01) and a new version for every
-- changed patient (valid from the batch date). Unchanged patients have a current row -> nothing happens,
-- which is what makes re-running a batch idempotent.
INSERT INTO dwh.dim_patient (patient_id, birth_date, gender, race, ethnicity, marital_status, city, county, state,
                             zip3, death_date, row_hash, valid_from, valid_to, is_current, batch_id)
SELECT s.patient_id, s.birth_date, s.gender, s.race, s.ethnicity, s.marital_status, s.city, s.county, s.state,
       s.zip3, s.death_date, s.row_hash,
       CASE WHEN EXISTS (SELECT 1 FROM dwh.dim_patient x WHERE x.patient_id = s.patient_id)
            THEN %(effective_date)s::date ELSE DATE '1900-01-01' END,
       DATE '9999-12-31', true, s.batch_id
FROM stg.clean_patients s
WHERE s.batch_id = %(batch_id)s
  AND NOT EXISTS (SELECT 1 FROM dwh.dim_patient c WHERE c.patient_id = s.patient_id AND c.is_current);
