SELECT 'CREATE ROLE store_cdc LOGIN REPLICATION'
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'store_cdc')
\gexec

SELECT format(
    'ALTER ROLE store_cdc WITH LOGIN REPLICATION PASSWORD %L',
    :'cdc_password'
)
\gexec

GRANT CONNECT ON DATABASE store TO store_cdc;
GRANT USAGE ON SCHEMA public TO store_cdc;
GRANT SELECT ON public.orders, public.payments, public.shipments TO store_cdc;
