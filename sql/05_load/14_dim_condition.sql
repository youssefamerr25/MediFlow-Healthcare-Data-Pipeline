-- The same code can appear with different spellings: keep the most frequent description of this batch.
INSERT INTO dwh.dim_condition (code_system, condition_code, condition_description, is_disorder)
SELECT DISTINCT ON (code_system, condition_code) code_system, condition_code, condition_description, is_disorder
FROM (
    SELECT COALESCE(code_system, 'UNKNOWN') AS code_system, condition_code,
           COALESCE(condition_description, condition_code) AS condition_description,
           COALESCE(is_disorder, false) AS is_disorder, count(*) AS n
    FROM stg.clean_conditions
    WHERE batch_id = %(batch_id)s
    GROUP BY 1, 2, 3, 4
) t
ORDER BY code_system, condition_code, n DESC, condition_description
ON CONFLICT (code_system, condition_code) DO UPDATE
   SET condition_description = EXCLUDED.condition_description, is_disorder = EXCLUDED.is_disorder
 WHERE (dwh.dim_condition.condition_description, dwh.dim_condition.is_disorder)
       IS DISTINCT FROM (EXCLUDED.condition_description, EXCLUDED.is_disorder);
