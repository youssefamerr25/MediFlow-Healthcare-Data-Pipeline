-- Schemas and audit tables. Idempotent (IF NOT EXISTS everywhere).
CREATE SCHEMA IF NOT EXISTS stg;    -- staging: raw (text) and clean (typed) copies of one batch
CREATE SCHEMA IF NOT EXISTS dwh;    -- star schema: dimensions + facts
CREATE SCHEMA IF NOT EXISTS mart;   -- analytics marts (materialized views) for BI tools
CREATE SCHEMA IF NOT EXISTS audit;  -- pipeline bookkeeping: runs, batch state, data-quality results

CREATE TABLE IF NOT EXISTS audit.etl_run_log (
    log_id       bigserial PRIMARY KEY,
    run_id       text        NOT NULL,
    batch_id     text,
    step         text        NOT NULL,
    status       text        NOT NULL CHECK (status IN ('running', 'success', 'failed', 'skipped')),
    started_at   timestamptz NOT NULL DEFAULT now(),
    finished_at  timestamptz,
    rows_in      bigint,
    rows_out     bigint,
    message      text
);
CREATE INDEX IF NOT EXISTS ix_etl_run_log_batch ON audit.etl_run_log (batch_id, step);

CREATE TABLE IF NOT EXISTS audit.batch_state (
    batch_id     text PRIMARY KEY,
    status       text        NOT NULL CHECK (status IN ('started', 'files_ok', 'staged', 'validated', 'transformed',
                                                         'dims_loaded', 'facts_loaded', 'quality_ok', 'marts_refreshed',
                                                         'completed', 'failed')),
    last_step    text,
    source_rows  jsonb       NOT NULL DEFAULT '{}'::jsonb,   -- rows per file according to the batch manifest
    stats        jsonb       NOT NULL DEFAULT '{}'::jsonb,   -- transform statistics (dedup, clean rows, ...)
    attempts     integer     NOT NULL DEFAULT 0,
    started_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS audit.dq_results (
    result_id    bigserial PRIMARY KEY,
    run_id       text,
    batch_id     text        NOT NULL,
    stage        text        NOT NULL CHECK (stage IN ('raw', 'warehouse')),
    check_name   text        NOT NULL,
    entity       text        NOT NULL,
    severity     text        NOT NULL CHECK (severity IN ('error', 'warn')),
    status       text        NOT NULL CHECK (status IN ('pass', 'fail')),
    violations   bigint      NOT NULL DEFAULT 0,
    details      text,
    checked_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_dq_results_batch ON audit.dq_results (batch_id, stage);
