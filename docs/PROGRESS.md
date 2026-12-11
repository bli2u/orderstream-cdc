# Progress

| المرحلة | الحالة | دليل القبول |
|---|---|---|
| CP-00 Repo | ✅ | الريبو موجود، الخطة محفوظة، وفرع build/orderstream-v1 جاهز |
| CP-01 Infra | ✅ | 4 services running; PostgreSQL wal_level=logical; PostgresConnector 3.3.2.Final available; Python images built |
| CP-02 Source | ✅ | F01 after two runs: 3 orders, 4 payments, 70000 paid_minor, 1 shipment; batch 5/5/2; store_cdc replication enabled |
| CP-03 CDC | ✅ | Connector and task RUNNING; F01 snapshot op=r; LIVE01 insert op=c at orders offset 8 |
| CP-04 Consumer | ✅ | raw/stg loaded; LIVE01 pay and ship arrived; restart succeeded; replay and rollback test passed; update/delete/tombstone verified at offsets 11/12/13 |
| CP-05 Marts | ✅ | F01: 3 orders, 70000 paid_minor, backlog 1; full reconciliation: 10 orders, 1115200 paid_minor, backlog 3, differences 0 |
| CP-06 Dashboard | ✅ | Six cards and Order ID filter; LIVE02 before/after screenshots: revenue 11452 EGP unchanged, backlog 4 to 3; reconciliation differences 0 |
| CP-07 Reliability | ✅ | Outage lag 233 to 0; 100 orders recovered; replay 2597 unchanged; crash after SQL commit recovered; load01 2333 events, 95.58 events/s, p95 19607.2 ms; reconciliation 0 differences |
| CP-08 Portfolio | ☑ | README, bootstrap, tests, smoke test, and CI passed |
| CP-09 GitHub | ☑ | main published, CI passed, v1.0.0 tagged, repository public |








