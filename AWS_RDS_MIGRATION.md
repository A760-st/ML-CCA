# RDS PostgreSQL compatibility and migration

## Current state

DATABASE_BACKEND=sqlite remains the default. The optional postgres selector
uses psycopg 3 through backend/postgres_support.py, which adapts the SQLite
placeholder, INSERT OR IGNORE, row indexing, generated IDs, date arithmetic,
and scalar MAX patterns found in the current services. The PostgreSQL schema
is derived from the existing SQLite schema and maps generated IDs and timestamp
columns to PostgreSQL types. No ORM was added.

The migration helper in backend/db_migration.py opens SQLite read-only,
preserves the source IDs and relationships, refuses non-local/remote targets,
requires an empty target, copies all 16 application tables in dependency order
in one transaction, adjusts serial sequences, checks row counts, and verifies
foreign-key constraints. It is intended for a disposable localhost PostgreSQL
rehearsal only. It deliberately refuses an RDS URL. No migration has been
performed because this machine has no PostgreSQL server and production
migration is prohibited.

## Rehearsal checklist

1. Back up the SQLite database outside the project.
2. Create a disposable localhost PostgreSQL database. Do not use an RDS or
   production URL.
3. Install the optional psycopg[binary] dependency from requirements-cloud.txt.
4. Run migrate_sqlite_to_postgres(source_path, localhost_database_url) from a
   reviewed local script. The helper refuses any host other than localhost.
5. Compare table row counts and inspect unique SKU constraints, foreign keys,
   indexes, primary keys, and timestamp values.
6. Run the full regression suite with DATABASE_BACKEND=postgres against that
   disposable database, then repeat transaction rollback, order fulfilment,
   insufficient-stock, duplicate-order, and exactly-once deduction scenarios.
7. Keep DATABASE_BACKEND=sqlite until a separate reviewed migration and
   cutover plan is explicitly approved. Only after verification, explicitly set
   POSTGRES_CUTOVER_VALIDATED=true to enable the PostgreSQL application adapter.

## Schema and consistency notes

The source schema comprises products, inventory, orders, order items, robots,
picking tasks, simulation runs, detection history, fulfilment metrics,
simulation state, robot runtime, simulation jobs, dynamic obstacles, activity
log, order runtime, and experiment results. The SKU unique constraint and
foreign keys are declared in the generated schema. SQLite 64-bit integers and
double-precision REAL values are retained as PostgreSQL BIGINT/DOUBLE
PRECISION; generated IDs use BIGSERIAL. SQLite UTC timestamp strings are
converted to timezone-aware UTC values. The migration helper checks table
counts and relies on PostgreSQL constraints during the transaction.

The application uses BEGIN IMMEDIATE in SQLite to serialize writers. The
PostgreSQL adapter maps this to a transaction, but concurrency semantics are
not identical. Order stock reservation and fulfilment locking need real
PostgreSQL concurrency tests before production use. The compatibility tests in
this repository verify SQL translation and local safety guards only. No
PostgreSQL integration test has run here. Timestamp type conversion and every
query path remain to be verified against an actual supported PostgreSQL
version.

## RDS security

Keep RDS in private subnets, disable public access, enforce encrypted transport
with sslmode=verify-full (or a deliberately reviewed CA configuration),
restrict port 5432 ingress to the EC2 application security group, enable storage
encryption and managed backups, and use a least-privilege application user.
Use Secrets Manager/SSM for the URL or credentials; never commit them. The
adapter rejects sslmode=disable.

Production cutover, RDS provisioning, remote migration, and production traffic
switching were not performed.
