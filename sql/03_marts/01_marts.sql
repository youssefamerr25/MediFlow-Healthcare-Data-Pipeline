-- Analytics marts as materialized views (refreshed by the pipeline after every batch).
-- Only (SNOMED) disorders are used for condition statistics: Synthea also records "findings"
-- (e.g. "Educated to high school level") in conditions.csv, which are not diseases.

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_top_conditions AS
SELECT c.condition_code, c.condition_description,
       count(*)                       AS occurrences,
       count(DISTINCT f.patient_key)  AS patients,
       rank() OVER (ORDER BY count(*) DESC) AS rank_by_occurrences
FROM dwh.fact_condition f
JOIN dwh.dim_condition c USING (condition_key)
WHERE c.is_disorder
GROUP BY c.condition_code, c.condition_description;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_avg_cost_by_class_org AS
SELECT o.organization_id, o.name AS organization_name, k.class_name AS encounter_class,
       count(*)                          AS encounters,
       round(avg(e.total_claim_cost), 2) AS avg_total_claim_cost,
       round(avg(e.base_encounter_cost), 2) AS avg_base_cost,
       round(sum(e.total_claim_cost), 2) AS total_claim_cost
FROM dwh.fact_encounter e
JOIN dwh.dim_organization o USING (organization_key)
JOIN dwh.dim_encounter_class k USING (encounter_class_key)
GROUP BY o.organization_id, o.name, k.class_name;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_payer_vs_patient_cost AS
SELECT p.name AS payer_name, count(*) AS encounters,
       round(sum(e.total_claim_cost), 2) AS total_claim_cost,
       round(sum(e.payer_coverage), 2)   AS payer_paid,
       round(sum(e.patient_cost), 2)     AS patient_paid,
       round(100.0 * sum(e.payer_coverage) / NULLIF(sum(e.total_claim_cost), 0), 1) AS payer_share_pct,
       round(100.0 * sum(e.patient_cost)   / NULLIF(sum(e.total_claim_cost), 0), 1) AS patient_share_pct
FROM dwh.fact_encounter e
JOIN dwh.dim_payer p USING (payer_key)
GROUP BY p.name;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_condition_by_age_gender AS
SELECT f.age_group_at_onset AS age_group, COALESCE(p.gender, 'unknown') AS gender,
       c.condition_description, count(*) AS occurrences, count(DISTINCT f.patient_key) AS patients
FROM dwh.fact_condition f
JOIN dwh.dim_condition c USING (condition_key)
JOIN dwh.dim_patient p USING (patient_key)
WHERE c.is_disorder
GROUP BY f.age_group_at_onset, COALESCE(p.gender, 'unknown'), c.condition_description;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_medications_per_patient AS
SELECT p.patient_id, p.gender, count(*) AS prescriptions,
       count(DISTINCT f.medication_key) AS distinct_medications,
       round(sum(f.total_cost), 2) AS total_medication_cost
FROM dwh.fact_medication f
JOIN dwh.dim_patient p USING (patient_key)
GROUP BY p.patient_id, p.gender;

CREATE MATERIALIZED VIEW IF NOT EXISTS mart.mv_encounters_per_day AS
SELECT d.full_date AS encounter_date, d.year_month, count(*) AS encounters,
       round(sum(e.total_claim_cost), 2) AS total_claim_cost
FROM dwh.fact_encounter e
JOIN dwh.dim_date d ON d.date_key = e.start_date_key
GROUP BY d.full_date, d.year_month;

-- Pipeline health views for dashboards (so BI users never need access to the audit schema).
CREATE OR REPLACE VIEW mart.v_dq_summary AS
SELECT batch_id, stage, count(*) AS checks,
       count(*) FILTER (WHERE status = 'pass') AS passed,
       count(*) FILTER (WHERE status = 'fail' AND severity = 'error') AS failed_errors,
       count(*) FILTER (WHERE status = 'fail' AND severity = 'warn')  AS failed_warnings,
       max(checked_at) AS last_checked_at
FROM audit.dq_results
GROUP BY batch_id, stage;

CREATE OR REPLACE VIEW mart.v_batch_status AS
SELECT batch_id, status, last_step, attempts, updated_at FROM audit.batch_state;

CREATE OR REPLACE VIEW mart.v_kpis AS
SELECT (SELECT count(*) FROM dwh.dim_patient WHERE is_current AND patient_key <> -1) AS patients,
       (SELECT count(*) FROM dwh.fact_encounter)  AS encounters,
       (SELECT count(*) FROM dwh.fact_condition)  AS conditions,
       (SELECT count(*) FROM dwh.fact_medication) AS medications,
       (SELECT round(sum(total_claim_cost), 2) FROM dwh.fact_encounter) AS total_claim_cost;
