# AWS integration test report

## Executed locally

- Pre-change regression baseline: 49 passed.
- Added configuration, local storage, fake S3, dataset import, SageMaker mock,
  IoT MQTT fake-client, PostgreSQL SQL translation, and remote migration guard
  tests.
- Complete local regression suite after the AWS increment: 75 passed.
- Cloud adapter/configuration focused tests: 26 passed.
- No AWS credentials were used; no AWS API, endpoint, database, MQTT broker,
  training job, or cloud resource was contacted or created.
- Local default configuration works without AWS SDKs.
- The local S3 substitute uses a temp directory in tests; fake S3 verifies API
  calls and error behavior but not IAM, bucket policy, encryption, or network.
- SageMaker tests use mocked clients and synthetic payloads, not model quality
  or real inference.
- IoT tests use fake MQTT and temporary dummy certificate files; no TLS
  handshake with AWS was attempted.
- PostgreSQL tests verify SQL translation, schema generation, TLS selection,
  and remote target refusal. A PostgreSQL server/driver is unavailable here,
  so migration, rollback, row counts, locks, and transaction behavior against
  PostgreSQL are not verified.
- EC2 health endpoint is verified only when the local app health check is run;
  no EC2 process, systemd behavior, VPC, IAM profile, or RDS networking was
  tested.

## Not run / not claimed

Actual S3 integration, RDS connection/migration, SageMaker training/inference,
IoT Core MQTT, EC2 deployment, Terraform plan/apply, and cloud cost verification
were not run. No integration is represented as connected based solely on
configuration.
