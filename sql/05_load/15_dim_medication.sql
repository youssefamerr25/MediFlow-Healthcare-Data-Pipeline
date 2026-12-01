-- Three RxNorm codes appear with different capitalisation in Synthea: keep the most frequent spelling.
INSERT INTO dwh.dim_medication (medication_code, medication_description)
SELECT DISTINCT ON (medication_code) medication_code, medication_description
FROM (
    SELECT medication_code, COALESCE(medication_description, medication_code) AS medication_description, count(*) AS n
    FROM stg.clean_medications
    WHERE batch_id = %(batch_id)s
    GROUP BY 1, 2
) t
ORDER BY medication_code, n DESC, medication_description
ON CONFLICT (medication_code) DO UPDATE SET medication_description = EXCLUDED.medication_description
 WHERE dwh.dim_medication.medication_description IS DISTINCT FROM EXCLUDED.medication_description;
