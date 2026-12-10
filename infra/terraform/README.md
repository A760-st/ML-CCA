# Terraform infrastructure (review only)

This is the repository's single IaC system. It describes a private S3 bucket,
private PostgreSQL RDS, a private EC2 host with IMDSv2 and SSM role, a
least-privilege S3/SageMaker invocation policy, a SageMaker execution role, and
a single-robot IoT topic policy. It creates no SageMaker job, endpoint, IoT
certificate, public database, or public EC2 ingress.

The EC2 host has no inbound application rule: provide a separately reviewed
TLS load balancer/reverse proxy and add its security group as the only app
ingress before deployment. Private subnet routing must include NAT or required
VPC endpoints for SSM, package downloads, and AWS APIs. RDS needs at least two
subnets in different AZs for its subnet group. Instance/database classes, AMI,
region, networking, and cost require deployment-time review.

RDS managed master-password storage creates a Secrets Manager secret. The app
role does not receive database credentials automatically; configure a separate
least-privilege DB user and secret retrieval policy after reviewing the
migration plan. RDS deletion protection is enabled, backups are enabled,
storage is encrypted, and the database is not publicly accessible.

Before any plan/apply, provide a resource inventory, AWS region, current
region-specific cost estimate, VPC/subnet/security-group design, IAM review,
backup/rollback approach, and explicit user approval. No plan/apply was run.
The Terraform CLI is not available in the current environment; review syntax
and run terraform fmt/validate/plan in an approved AWS workstation first.
