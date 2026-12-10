# AWS integration changelog

## Local-first AWS integration increment

- Added an environment configuration model with safe SQLite/local/CPU/simulator
  defaults and independent backend selection.
- Added local and S3 object storage interfaces, bounded transfers, private
  bucket guidance, explicit image storage from the existing AI Product
  Detection page, and validated S3-hosted SKU-110K dataset import.
- Added a PostgreSQL SQL compatibility layer and generated schema, plus an
  isolated migration helper that reads SQLite without modifying it and refuses
  remote targets. No live PostgreSQL/RDS migration was run.
- Added EC2 systemd and health-check assets.
- Added explicit SageMaker job request/status/artifact and JSON inference
  adapters with CPU limits, validation, timeout settings, and local fallback.
- Added TLS MQTT validation, simulated telemetry, command UUID/freshness checks,
  acknowledgements, and an independent durable command ledger. No simulated
  message is reported as physical robot connectivity.
- Added security, architecture, deployment, migration, S3, SageMaker, IoT, cost,
  and cloud test documentation.
- Added mock/local tests; actual AWS resources were neither provisioned nor
  contacted. No commit, push, or deployment occurred.

## Known limitations

- No AWS credentials, PostgreSQL server, Terraform CLI, or cloud SDKs are
  installed in this local test environment.
- PostgreSQL compatibility has not been integration-tested against a server;
  do not switch production traffic.
- SageMaker training requires an operator-supplied compatible ECR container
  and an explicit start call. No training container or endpoint is included.
- IoT commands are published and acknowledged but are not applied to simulated
  or physical robot state. Device connectivity is unverified.
- Cloud health status is configuration-only unless an explicit S3 probe is
  invoked. Other services have no live health probe in this increment.
- Terraform definitions require review and validation/plan in an AWS
  environment before any apply. No paid resources were created.
