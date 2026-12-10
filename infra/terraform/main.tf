resource "aws_s3_bucket" "objects" {
  bucket        = format("%s-objects-%s", var.project_name, random_id.suffix.hex)
  force_destroy = false
}
resource "aws_s3_bucket_public_access_block" "objects" {
  bucket                  = aws_s3_bucket.objects.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_ownership_controls" "objects" {
  bucket = aws_s3_bucket.objects.id
  rule { object_ownership = "BucketOwnerEnforced" }
}
resource "aws_s3_bucket_server_side_encryption_configuration" "objects" {
  bucket = aws_s3_bucket.objects.id
  rule {
    apply_server_side_encryption_by_default { sse_algorithm = "AES256" }
    bucket_key_enabled = true
  }
}
resource "aws_s3_bucket_versioning" "objects" {
  bucket = aws_s3_bucket.objects.id
  versioning_configuration { status = "Enabled" }
}

resource "aws_security_group" "application" {
  name        = format("%s-application", var.project_name)
  description = "No direct ingress; add only a reviewed TLS proxy security group."
  vpc_id      = var.vpc_id
  egress {
    from_port = 0
    to_port = 0
    protocol = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_security_group" "database" {
  name = format("%s-database", var.project_name)
  description = "PostgreSQL ingress only from the application security group."
  vpc_id = var.vpc_id
  ingress {
    from_port = 5432
    to_port = 5432
    protocol = "tcp"
    security_groups = [aws_security_group.application.id]
  }
  egress {
    from_port = 0
    to_port = 0
    protocol = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_db_subnet_group" "private" {
  name = format("%s-private", var.project_name)
  subnet_ids = var.private_subnet_ids
}
resource "aws_db_instance" "warehouse" {
  identifier = format("%s-postgres", var.project_name)
  engine = "postgres"
  instance_class = var.rds_instance_class
  allocated_storage = var.db_storage_gb
  max_allocated_storage = max(var.db_storage_gb, 100)
  db_name = var.db_name
  username = var.db_username
  manage_master_user_password = true
  db_subnet_group_name = aws_db_subnet_group.private.name
  vpc_security_group_ids = [aws_security_group.database.id]
  publicly_accessible = false
  storage_encrypted = true
  backup_retention_period = 7
  multi_az = false
  deletion_protection = true
  skip_final_snapshot = false
  final_snapshot_identifier = format("%s-final", var.project_name)
  auto_minor_version_upgrade = true
}

data "aws_iam_policy_document" "ec2_trust" {
  statement {
    effect = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type = "Service"
      identifiers = ["ec2.amazonaws.com"]
    }
  }
}
resource "aws_iam_role" "application" {
  name = format("%s-application", var.project_name)
  assume_role_policy = data.aws_iam_policy_document.ec2_trust.json
}
resource "aws_iam_role_policy_attachment" "ssm" {
  role = aws_iam_role.application.name
  policy_arn = format("arn:%s:iam::aws:policy/AmazonSSMManagedInstanceCore", data.aws_partition.current.partition)
}
data "aws_iam_policy_document" "application" {
  statement {
    sid = "ListSmartFulfillObjects"
    effect = "Allow"
    actions = ["s3:ListBucket"]
    resources = [aws_s3_bucket.objects.arn]
    condition {
      test = "StringLike"
      variable = "s3:prefix"
      values = ["smartfulfill/*"]
    }
  }
  statement {
    sid = "ManageSmartFulfillObjects"
    effect = "Allow"
    actions = ["s3:GetObject", "s3:PutObject", "s3:AbortMultipartUpload"]
    resources = [format("%s/smartfulfill/*", aws_s3_bucket.objects.arn)]
  }
  dynamic "statement" {
    for_each = var.sagemaker_endpoint_name == "" ? [] : [var.sagemaker_endpoint_name]
    content {
      sid = "InvokeConfiguredEndpoint"
      effect = "Allow"
      actions = ["sagemaker:InvokeEndpoint"]
      resources = [format("arn:%s:sagemaker:%s:%s:endpoint/%s", data.aws_partition.current.partition, var.aws_region, data.aws_caller_identity.current.account_id, statement.value)]
    }
  }
  statement {
    sid = "ManageBoundedTrainingJobs"
    effect = "Allow"
    actions = ["sagemaker:CreateTrainingJob", "sagemaker:DescribeTrainingJob", "sagemaker:StopTrainingJob"]
    resources = [format("arn:%s:sagemaker:%s:%s:training-job/smartfulfill-*", data.aws_partition.current.partition, var.aws_region, data.aws_caller_identity.current.account_id)]
  }
  statement {
    sid = "PassOnlyTrainingExecutionRole"
    effect = "Allow"
    actions = ["iam:PassRole"]
    resources = [aws_iam_role.sagemaker.arn]
    condition {
      test = "StringEquals"
      variable = "iam:PassedToService"
      values = ["sagemaker.amazonaws.com"]
    }
  }
}
resource "aws_iam_role_policy" "application" {
  name = format("%s-least-privilege", var.project_name)
  role = aws_iam_role.application.id
  policy = data.aws_iam_policy_document.application.json
}
resource "aws_iam_instance_profile" "application" {
  name = format("%s-application", var.project_name)
  role = aws_iam_role.application.name
}
resource "aws_instance" "application" {
  ami = var.ec2_ami_id
  instance_type = var.ec2_instance_type
  subnet_id = var.private_subnet_ids[0]
  vpc_security_group_ids = [aws_security_group.application.id]
  iam_instance_profile = aws_iam_instance_profile.application.name
  associate_public_ip_address = false
  monitoring = true
  metadata_options {
    http_endpoint = "enabled"
    http_tokens = "required"
  }
  root_block_device {
    encrypted = true
    volume_type = "gp3"
    volume_size = 30
  }
  lifecycle { prevent_destroy = true }
}

data "aws_iam_policy_document" "sagemaker_trust" {
  statement {
    effect = "Allow"
    actions = ["sts:AssumeRole"]
    principals {
      type = "Service"
      identifiers = ["sagemaker.amazonaws.com"]
    }
  }
}
resource "aws_iam_role" "sagemaker" {
  name = format("%s-sagemaker-training", var.project_name)
  assume_role_policy = data.aws_iam_policy_document.sagemaker_trust.json
}
resource "aws_iam_role_policy" "sagemaker_data" {
  name = format("%s-sagemaker-data", var.project_name)
  role = aws_iam_role.sagemaker.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = concat([
      {
        Effect = "Allow"
        Action = ["s3:GetObject", "s3:PutObject", "s3:AbortMultipartUpload"]
        Resource = [format("%s/smartfulfill/*", aws_s3_bucket.objects.arn)]
      },
      {
        Effect = "Allow"
        Action = ["s3:ListBucket"]
        Resource = [aws_s3_bucket.objects.arn]
      },
      {
        Effect = "Allow"
        Action = ["ecr:GetAuthorizationToken"]
        Resource = ["*"]
      },
      {
        Effect = "Allow"
        Action = ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents", "logs:DescribeLogStreams"]
        Resource = [format("arn:%s:logs:%s:%s:log-group:/aws/sagemaker/*", data.aws_partition.current.partition, var.aws_region, data.aws_caller_identity.current.account_id)]
      }
    ], var.training_image_repository_arn == "" ? [] : [{
      Effect = "Allow"
      Action = ["ecr:BatchGetImage", "ecr:GetDownloadUrlForLayer"]
      Resource = [var.training_image_repository_arn]
    }])
  })
}
resource "aws_iot_policy" "robot" {
  name = format("%s-%s", var.project_name, var.iot_robot_id)
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect = "Allow"
        Action = ["iot:Connect"]
        Resource = [format("arn:%s:iot:%s:%s:client/smartfulfill-%s", data.aws_partition.current.partition, var.aws_region, data.aws_caller_identity.current.account_id, var.iot_robot_id)]
      },
      {
        Effect = "Allow"
        Action = ["iot:Publish"]
        Resource = [
          format("arn:%s:iot:%s:%s:topic/smartfulfill/robots/%s/telemetry", data.aws_partition.current.partition, var.aws_region, data.aws_caller_identity.current.account_id, var.iot_robot_id),
          format("arn:%s:iot:%s:%s:topic/smartfulfill/robots/%s/commands", data.aws_partition.current.partition, var.aws_region, data.aws_caller_identity.current.account_id, var.iot_robot_id)
        ]
      },
      {
        Effect = "Allow"
        Action = ["iot:Subscribe"]
        Resource = [format("arn:%s:iot:%s:%s:topicfilter/smartfulfill/robots/%s/acknowledgements", data.aws_partition.current.partition, var.aws_region, data.aws_caller_identity.current.account_id, var.iot_robot_id)]
      },
      {
        Effect = "Allow"
        Action = ["iot:Receive"]
        Resource = [format("arn:%s:iot:%s:%s:topic/smartfulfill/robots/%s/acknowledgements", data.aws_partition.current.partition, var.aws_region, data.aws_caller_identity.current.account_id, var.iot_robot_id)]
      }
    ]
  })
}
