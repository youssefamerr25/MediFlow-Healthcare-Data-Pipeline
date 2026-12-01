-- CLEAN staging: typed, trimmed, de-duplicated and enriched by the Python transform step.
CREATE TABLE IF NOT EXISTS stg.clean_patients (
    batch_id text NOT NULL, patient_id text NOT NULL, birth_date date, death_date date,
    gender text, race text, ethnicity text, marital_status text,
    city text, county text, state text, zip3 text,
    row_hash text NOT NULL,                  -- md5 of the SCD2-tracked attributes
    PRIMARY KEY (batch_id, patient_id)
);
CREATE TABLE IF NOT EXISTS stg.clean_organizations (
    batch_id text NOT NULL, organization_id text NOT NULL, name text, city text, state text, zip text,
    PRIMARY KEY (batch_id, organization_id)
);
CREATE TABLE IF NOT EXISTS stg.clean_providers (
    batch_id text NOT NULL, provider_id text NOT NULL, organization_id text, gender text, specialty text,
    PRIMARY KEY (batch_id, provider_id)
);
CREATE TABLE IF NOT EXISTS stg.clean_payers (
    batch_id text NOT NULL, payer_id text NOT NULL, name text, ownership text,
    PRIMARY KEY (batch_id, payer_id)
);
CREATE TABLE IF NOT EXISTS stg.clean_encounters (
    batch_id text NOT NULL, encounter_id text NOT NULL, patient_id text NOT NULL,
    organization_id text, provider_id text, payer_id text,
    encounter_class text, encounter_code text, encounter_description text,
    start_ts timestamptz NOT NULL, stop_ts timestamptz NOT NULL, duration_minutes numeric(12, 2),
    base_encounter_cost numeric(14, 2), total_claim_cost numeric(14, 2), payer_coverage numeric(14, 2),
    patient_cost numeric(14, 2), age_group text,
    PRIMARY KEY (batch_id, encounter_id)
);
CREATE TABLE IF NOT EXISTS stg.clean_conditions (
    batch_id text NOT NULL, row_key text NOT NULL, patient_id text NOT NULL, encounter_id text NOT NULL,
    condition_code text NOT NULL, condition_description text, code_system text,
    start_date date NOT NULL, stop_date date, duration_days integer, is_disorder boolean, age_group text,
    PRIMARY KEY (batch_id, row_key)
);
CREATE TABLE IF NOT EXISTS stg.clean_medications (
    batch_id text NOT NULL, row_key text NOT NULL, patient_id text NOT NULL, encounter_id text NOT NULL,
    payer_id text, medication_code text NOT NULL, medication_description text,
    start_ts timestamptz NOT NULL, stop_ts timestamptz, duration_days integer,
    base_cost numeric(14, 2), payer_coverage numeric(14, 2), dispenses integer, total_cost numeric(14, 2),
    age_group text,
    PRIMARY KEY (batch_id, row_key)
);
