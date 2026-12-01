-- RAW staging: columns mirror the Synthea CSV header (lower-cased), everything is text.
-- Privacy: direct identifiers (SSN, driver's licence, passport, names, street address, phone,
-- coordinates) are removed in the extract step and therefore never exist in these tables.
CREATE TABLE IF NOT EXISTS stg.raw_patients (
    batch_id text NOT NULL, id text, birthdate text, deathdate text, marital text, race text,
    ethnicity text, gender text, city text, county text, state text, zip text,
    loaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS stg.raw_organizations (
    batch_id text NOT NULL, id text, name text, city text, state text, zip text,
    loaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS stg.raw_providers (
    batch_id text NOT NULL, id text, organization text, gender text, speciality text,
    loaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS stg.raw_payers (
    batch_id text NOT NULL, id text, name text, ownership text,
    loaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS stg.raw_encounters (
    batch_id text NOT NULL, id text, start text, stop text, patient text, organization text, provider text,
    payer text, encounterclass text, code text, description text, base_encounter_cost text,
    total_claim_cost text, payer_coverage text,
    loaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS stg.raw_conditions (
    batch_id text NOT NULL, start text, stop text, patient text, encounter text, system text, code text,
    description text,
    loaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE TABLE IF NOT EXISTS stg.raw_medications (
    batch_id text NOT NULL, start text, stop text, patient text, payer text, encounter text, code text,
    description text, base_cost text, payer_coverage text, dispenses text, totalcost text,
    loaded_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_raw_patients_batch      ON stg.raw_patients (batch_id);
CREATE INDEX IF NOT EXISTS ix_raw_organizations_batch ON stg.raw_organizations (batch_id);
CREATE INDEX IF NOT EXISTS ix_raw_providers_batch     ON stg.raw_providers (batch_id);
CREATE INDEX IF NOT EXISTS ix_raw_payers_batch        ON stg.raw_payers (batch_id);
CREATE INDEX IF NOT EXISTS ix_raw_encounters_batch    ON stg.raw_encounters (batch_id);
CREATE INDEX IF NOT EXISTS ix_raw_conditions_batch    ON stg.raw_conditions (batch_id);
CREATE INDEX IF NOT EXISTS ix_raw_medications_batch   ON stg.raw_medications (batch_id);
