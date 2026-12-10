output "s3_bucket_name" { value = aws_s3_bucket.objects.bucket }
output "ec2_instance_id" { value = aws_instance.application.id }
output "rds_endpoint" { value = aws_db_instance.warehouse.address }
output "rds_secret_arn" {
  value = aws_db_instance.warehouse.master_user_secret[0].secret_arn
  sensitive = true
}
