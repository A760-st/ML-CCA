# AWS cost and deployment guide

No AWS resources were created for this change. Prices vary by region, instance
type, storage, request volume, data transfer, backup retention, and current
pricing. Check the AWS Pricing Calculator and region-specific AWS pricing
before deployment; no exact price or Free Tier eligibility is claimed.

## Resource cost drivers

- S3: stored GB-months, PUT/GET/list requests, lifecycle transitions,
  replication, and internet/AZ data transfer.
- EC2: instance uptime, EBS volumes and snapshots, data transfer, load
  balancer/TLS services, NAT gateway, and public IPv4 where applicable.
- RDS PostgreSQL: database instance uptime, provisioned storage/IOPS,
  snapshots, backups retained beyond included allowance, and cross-AZ traffic.
- SageMaker: training instance seconds/volume, processing jobs, endpoint
  instance uptime, data transfer, and model artifact storage. Real-time
  endpoints continue to incur charges while running; do not create them
  automatically.
- AWS IoT Core: message count/size, connectivity, rules/actions, and data
  transfer. Device certificates and MQTT traffic do not imply a free service.
- Observability/network: CloudWatch ingestion/retention, load balancing,
  NAT, VPC endpoints, backups, and outbound data transfer can add charges.

## Minimal pilot

1. Keep SageMaker and IoT disabled initially.
2. Measure a CPU EC2 instance using the actual app, YOLOv8n load, concurrent
   sessions, and peak memory. Pick the smallest type that meets measured
   requirements; the project does not assume a GPU.
3. Use one private S3 bucket with Block Public Access and a lifecycle policy
   reviewed against data retention needs.
4. Provision private RDS only after the local migration rehearsal and explicit
   database cutover approval.
5. Add AWS Budgets and billing alerts before enabling services. Alerts do not
   cap or stop charges.
6. Configure an operational owner to stop/terminate EC2, stop/delete RDS (after
   preserving required backups), empty/delete S3 only under a retention policy,
   and delete SageMaker endpoints/configurations/models when appropriate.

Terraform definitions are provisioning files only. Do not run terraform apply
until a resource inventory, selected region, security/network review, IAM
permissions, estimated cost drivers, backup/rollback plan, and explicit
approval are recorded. terraform destroy can delete data and must not be used
as a cost-control shortcut.
