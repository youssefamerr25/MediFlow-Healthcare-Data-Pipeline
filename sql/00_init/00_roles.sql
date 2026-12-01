-- LOCAL-DEV-ONLY bootstrap of roles. Run as the Postgres superuser.
-- Passwords are passed via session settings (app.*_password) so that no password is hard-coded here.
-- Idempotent: safe to run more than once.
DO $$
DECLARE
    r record;
BEGIN
    FOR r IN
        SELECT * FROM (VALUES
            ('hospital_loader',  current_setting('app.loader_password',  true), true),
            ('airflow',          current_setting('app.airflow_password', true), true),
            ('grafana_ro',       current_setting('app.grafana_password', true), true),
            ('analyst_demo',     current_setting('app.analyst_password', true), true)
        ) AS t(rolname, pw, can_login)
    LOOP
        IF r.pw IS NULL OR r.pw = '' THEN
            RAISE EXCEPTION 'Password setting for role % is missing', r.rolname;
        END IF;
        IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = r.rolname) THEN
            EXECUTE format('CREATE ROLE %I LOGIN PASSWORD %L NOSUPERUSER NOCREATEDB NOCREATEROLE NOBYPASSRLS', r.rolname, r.pw);
        ELSE
            EXECUTE format('ALTER ROLE %I LOGIN PASSWORD %L', r.rolname, r.pw);
        END IF;
    END LOOP;

    -- Group role: members inherit its privileges and its row-level-security policies.
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'hospital_analyst') THEN
        CREATE ROLE hospital_analyst NOLOGIN;
    END IF;
END
$$;

GRANT hospital_analyst TO analyst_demo;
