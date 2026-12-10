variable "project_name" {
  type = string
  default = "smartfulfill"
}
variable "aws_region" { type = string }
variable "vpc_id" { type = string }
variable "private_subnet_ids" { type = list(string) }
variable "ec2_ami_id" { type = string }
variable "ec2_instance_type" {
  type = string
  description = "Choose after measuring application CPU and RAM."
}
variable "rds_instance_class" {
  type = string
  description = "Choose after current regional cost and availability review."
}
variable "db_name" {
  type = string
  default = "smartfulfill"
}
variable "db_username" {
  type = string
  default = "smartfulfill_app"
}
variable "db_storage_gb" {
  type = number
  default = 20
}
variable "sagemaker_endpoint_name" {
  type = string
  default = ""
  description = "Optional existing endpoint allowlisted for invocation only. No endpoint is created."
}
variable "training_image_repository_arn" {
  type = string
  default = ""
  description = "Optional exact ECR repository ARN needed by the SageMaker execution role for private training images."
}
variable "iot_robot_id" {
  type = string
  default = "R-01"
  description = "Single identity for simulation; create distinct policies for each physical robot."
}
