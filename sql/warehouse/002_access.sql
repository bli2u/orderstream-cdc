SELECT 'CREATE DATABASE metabase_app'
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'metabase_app')
\gexec

SELECT 'CREATE ROLE warehouse_reader LOGIN'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'warehouse_reader')
\gexec

GRANT CONNECT ON DATABASE analytics TO warehouse_reader;
GRANT USAGE ON SCHEMA mart TO warehouse_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA mart TO warehouse_reader;
ALTER DEFAULT PRIVILEGES IN SCHEMA mart
    GRANT SELECT ON TABLES TO warehouse_reader;

SELECT format(
    'ALTER ROLE warehouse_reader WITH LOGIN PASSWORD %L',
    :'reader_password'
)
\gexec