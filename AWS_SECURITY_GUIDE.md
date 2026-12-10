# AWS security guide

- Keep local defaults (SQLite, local objects, CPU inference, simulated robots)
  and do not require credentials for basic operation.
- On EC2 use an instance profile with only the S3 prefixes, SageMaker calls,
  and IoT topics required. Avoid long-lived access keys.
- Keep S3 Block Public Access enabled, use bucket-owner-enforced object
  ownership, encryption at rest, private prefixes, and TLS. Validate content,
  size, object key, dataset manifest, and annotation/image correspondence.
- Keep RDS private, encrypted, backed up, TLS-only, and accessible only from
  the application security group. Use sslmode=verify-full and a least
  privilege application database role.
- Store database URLs, SageMaker execution role references, and any external
  service secrets in an approved secret provider or protected environment
  file. Never expose values to Streamlit widgets, logs, Git, or container
  layers. .env, certificates, keys, and Streamlit secrets are ignored.
- For IoT use per-device certificates, least-privilege topic policies, TLS,
  replay/freshness checks, schema validation, durable command IDs, and
  acknowledgements. Test on simulated messages before connecting equipment.
- SageMaker training and endpoint calls are explicit. Review container image,
  training data, IAM role, resource type, maximum runtime, output prefix, and
  cost before each training action. Promotion remains a human decision.
- Cloud configuration status is not a health check. S3 probing makes an
  explicit API request; no service is probed at app startup. Logs should report
  error class/status without credentials or request bodies.
- Infrastructure deployment is not part of application startup. Review the
  resource inventory, security group paths, IAM policy, region, cost drivers,
  and rollback before applying any IaC.

This repository has not been subjected to a formal penetration test or AWS
security review. Cloud IAM policies and network controls require deployment
review.
