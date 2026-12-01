INSERT INTO dwh.dim_payer (payer_id, name, ownership)
SELECT s.payer_id, COALESCE(s.name, 'Unnamed payer'), s.ownership
FROM stg.clean_payers s
WHERE s.batch_id = %(batch_id)s
ON CONFLICT (payer_id) DO UPDATE SET name = EXCLUDED.name, ownership = EXCLUDED.ownership
 WHERE (dwh.dim_payer.name, dwh.dim_payer.ownership) IS DISTINCT FROM (EXCLUDED.name, EXCLUDED.ownership);
