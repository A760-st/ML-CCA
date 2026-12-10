# SmartFulfill AI AWS Architecture

## Status

This is the Stage 1 read-only architecture audit and target design. No AWS
resources were provisioned or contacted, no cloud credentials were read, and no
production database was migrated. The local regression baseline on 2026-12-08
was **49 passed**. The working tree already contained local, uncommitted
multi-robot and warehouse-intelligence changes; those are preserved.

## Existing application (verified)

- `app.py` is a single Streamlit entry point containing all eight existing
  navigation pages. It directly invokes service modules; there is no separate
  HTTP API or backend process.
- `config.py` defines fixed local paths. `backend/database.py` uses Python
  `sqlite3`, a shared `DB_PATH`, SQLite schema DDL, and SQLite-specific
  initialization/recovery (`executescript`, PRAGMAs, `INSERT OR IGNORE`, and
  `BEGIN IMMEDIATE`). Backend services issue SQLite SQL directly with `?`
  placeholders and consume `sqlite3.Row` values. There is no ORM or database
  interface yet.
- The local database schema is declared in `backend/database.py`; it covers
  products, inventory, orders, order items, robots, picking tasks, simulation
  runs, detections, fulfilment metrics, runtime state, jobs, obstacles,
  activity, order runtime, and experiments. The configured database is
  `data/smartfulfill.db`. Existing records must be preserved.
- Detection uploads and camera captures are validated in `ai/image_processor.py`
  and passed to `ai/detector.py`; the current pipeline loads Ultralytics YOLO
  through `ai/model_manager.py` and runs CPU inference. No image/object storage
  service abstraction exists.
- The labelled SKU-110K sample and evaluation artifacts are local under
  `data/sku110k/`. `ai/sku110k_dataset.py` bounds downloads, validates original
  annotations, and `ai/evaluation_jobs.py` runs work on a background executor.
- The digital twin, robot state, battery logic, dynamic obstacles, and
  simulation persistence are in `robotics/simulation_service.py`,
  `robotics/warehouse_map.py`, and `backend/database.py`. Robots are simulated;
  no MQTT/IoT client or physical-device protocol exists.
- Dependencies are in `requirements.txt`; no boto3, PostgreSQL driver, or MQTT
  library is currently present. GitHub Actions runs the pytest suite.
- The existing app is deployed to Streamlit Community Cloud. An EC2 deployment
  would run the same Streamlit entry point; adding an API server is not required
  for the first deployment.

## Integration points and constraints

| Capability | Existing integration point | Main constraint |
|---|---|---|
| Configuration | `config.py` | Currently fixed paths, no environment-backed service selection |
| Database | `backend/database.py`; service modules under `backend/` | SQLite calls and SQL are widespread; PostgreSQL needs an explicit compatibility layer and isolated migration verification |
| Images/datasets | `ai/image_processor.py`, `ai/sku110k_dataset.py`, `ai/evaluation.py` | Current paths are local; dataset licensing remains academic/non-commercial |
| Model inference | `ai/model_manager.py`, `ai/detector.py` | CPU YOLO is the fallback; managed inference must be optional and schema-validated |
| Training/evaluation | `ai/evaluation.py`, `ai/evaluation_jobs.py`, `scripts/` | Training must require a deliberate action; never auto-create billable endpoints/jobs |
| Robot events | `robotics/simulation_service.py` | Existing simulator must continue if IoT is not configured; cloud messages cannot be described as physical robot connectivity |
| UI | `app.py` | Keep the eight existing pages and place optional cloud status/configuration in existing pages or settings without new navigation |
| Operations | Streamlit process and `.github/workflows/tests.yml` | No health endpoint, process manager, production logging setup, or deployment scripts currently exist |

The main architectural risk is direct SQLite coupling. Replacing the database
implementation in-place before a tested adapter exists could change transaction
and inventory-deduction behavior. PostgreSQL support must therefore be added
behind an explicit connection/configuration boundary, tested in isolated
temporary databases, and must not switch traffic automatically. No production
migration should run without an approved migration plan and verified backup.

## Target hybrid architecture

```text
Browser
  |
  v
Streamlit on EC2 (or existing local/Streamlit Community Cloud deployment)
  |
  +-- existing application services
  |     +-- local mode: SQLite, local files, CPU YOLO, simulated robots
  |     +-- AWS mode: PostgreSQL adapter, S3 adapter, optional ML/IoT adapters
  |
  +-- private S3 bucket: images, datasets, model artifacts, reports
  +-- private RDS PostgreSQL: transactional application records
  +-- optional SageMaker job/endpoint APIs: explicit, controlled ML operations
  +-- optional AWS IoT Core MQTT: simulated telemetry or authorised devices
```

For EC2, attach an instance profile. Keep RDS and the S3 bucket private; expose
only HTTPS through an appropriate load balancer or TLS-terminating reverse
proxy. Place EC2 and RDS in a VPC, permit database ingress only from the app
security group, require encrypted PostgreSQL transport, and use Secrets Manager
or SSM Parameter Store for database secrets if static credentials are needed.
Never send AWS secrets to browser code or log them.

Each backend is configured independently. Local mode remains the default and
does not import or require cloud SDKs to start. A cloud adapter reports
`not_configured`, `connected`, `disconnected`, `configuration_error`, or
`unavailable`; failure of one optional service must not disable unrelated
local capabilities.

## Data flow and service responsibilities

- **S3:** private object storage for validated uploads, dataset objects and
  manifests, model artifacts, evaluation outputs, experiments, and reports.
  Store keys and metadata, not binary blobs, in the relational database. Use
  streaming transfers, size/type limits, retry only transient failures, and
  avoid public ACLs. Local disk remains the fallback.
- **RDS PostgreSQL:** structured business and simulator records after an
  explicit migration. Keep order validation, stock reservation/deduction, and
  fulfilment in database transactions. Preserve unique constraints and IDs.
- **EC2:** host the existing Streamlit process with a non-root service account,
  systemd restart policy, health-check command, bounded logs, and least-privilege
  instance profile. The existing local startup command remains supported.
- **SageMaker:** optional explicit training-job and inference adapters. Training
  consumes a validated, versioned dataset in S3; model promotion is an explicit
  approval step. The default remains local CPU inference. Endpoint creation is
  never automatic.
- **IoT Core:** optional MQTT boundary for versioned telemetry, commands, and
  acknowledgements. Simulated telemetry is explicitly marked as simulation.
  Validate topic/device identity, schema, timestamps, robot IDs, command IDs,
  and duplicate commands. Local simulation remains authoritative when IoT is
  unavailable.

## Deployment options

1. **Local development:** current Streamlit app + SQLite + local assets and
   model. No AWS credentials or network connectivity required for core flows.
2. **Existing Streamlit Community Cloud:** keep using the current deployed app;
   do not assume an EC2 instance profile or persistent local disk there.
3. **AWS pilot:** one modest CPU EC2 instance, private S3 bucket, and private
   PostgreSQL RDS instance. SageMaker and IoT remain disabled until separately
   configured and explicitly requested. Resource sizing must be measured before
   selection; no instance class or price is asserted in this audit.

## Security, cost, and fallback principles

- Use IAM roles on AWS compute, least privilege, private networking, TLS,
  encryption at rest, bucket public-access blocks, and secret stores. Do not
  include credentials, device certificates, or private keys in the repository,
  images, examples, or logs.
- Do not provision resources from app startup or CI. Terraform/CloudFormation
  may be selected after reviewing current repository conventions; no IaC system
  is present today. Present an inventory, region, network/security design,
  permissions, creation commands, and cost drivers before provisioning.
- EC2, RDS, S3 storage/requests/transfer, backups, CloudWatch, IoT messaging,
  and SageMaker jobs/endpoints can incur charges. SageMaker endpoints can
  continue billing while idle. Recommend budgets and alerts and document exact
  shutdown/deletion steps before enabling paid services. Check region-specific
  pricing at deployment time.
- A cloud adapter must fail independently and return the application to local
  storage/database/inference/simulation when the configured fallback policy
  allows it. Never silently imply cloud data was saved when the operation failed.

## Staged implementation plan

1. Complete this audit and architecture design.
2. Add environment-backed configuration and small service interfaces while
   retaining local defaults.
3. Add an independently optional S3 adapter, local adapter, and mocked tests.
4. Add PostgreSQL connection compatibility and isolated schema/migration
   validation. Do not point it at production or switch the deployed app.
5. Add EC2 deployment assets and operational checks without deploying.
6. Add optional, mocked SageMaker request/status/inference adapters.
7. Add optional IoT message validation and adapter tests; no device claims.
8. Add low-cost observability and security documentation.
9. Add one reviewed IaC system, but do not apply it.
10. Run the complete local regression suite, page checks, mocked integration
    tests, and isolated migration tests; report real AWS verification separately.

## Audit acceptance status

- Eight existing pages: confirmed in the current `app.py` navigation.
- Pre-change local test baseline: **49 passed** using `.venv`.
- Actual AWS connectivity/resources: **not checked and not claimed**.
- Database migration: **not performed**.
- Cloud features: **not implemented yet** at this audit stage.

## Current local implementation status

The later implementation stages now add optional configuration, local/S3
storage, validated S3 dataset import and explicit image/report uploads,
PostgreSQL compatibility and a localhost-only migration rehearsal helper,
EC2 service/health assets, optional SageMaker inference/training, TLS MQTT
validation, configuration status, Terraform definitions, and isolated/mock
tests. These changes remain local. AWS connectivity, PostgreSQL-server
compatibility, Terraform validation, EC2 deployment, and cloud security have
not been verified against live services. The SQLite default remains active.
