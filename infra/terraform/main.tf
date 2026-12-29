# Rain Check on AWS: S3 for data, EMR Serverless for Spark, Glue and Athena for queries, one small machine for the API, web, R and Airflow.
terraform {
  required_version = ">= 1.11" # the tests need override_during; the S3 state lock needs 1.10
  required_providers { aws = { source = "hashicorp/aws", version = "~> 6.0" } }
  backend "s3" {}
}
variable "region" {
  type    = string
  default = "us-east-1" # NOAA's public bucket is here, so reading it costs no transfer
}
variable "env" {
  type    = string
  default = "bench"
}
variable "alert_email" { type = string }
variable "admin_cidrs" {
  type        = list(string)
  default     = []
  description = "Addresses that may open the web page on the optional machine. It is reached through Session Manager, not SSH."
}
variable "enable_box" {
  type        = bool
  default     = false # the Spark benchmark does not need a machine
  description = "Make the one EC2 machine (API, web, R, Airflow, or the one-machine benchmark). It costs money while it exists."
}
variable "box_instance_type" {
  type    = string
  default = "t4g.large" # ARM. For timing use a c7g size: t4g is burstable
}
variable "max_vcpu" {
  type    = number
  default = 40 # the cost cap: a driver and 8 executors of 4 vCPU need 36
}
variable "max_memory_gb" {
  type    = number
  default = 80
}
variable "budget_usd" {
  type    = number
  default = 20
}
locals {
  name = "raincheck-${var.env}"
  tags = { project = local.name, env = var.env, managed_by = "terraform" }
}
provider "aws" {
  region = var.region
  default_tags { tags = local.tags }
}

# ---- storage
resource "aws_s3_bucket" "lake" {
  bucket_prefix = "${local.name}-"
  force_destroy = true # everything in it can be rebuilt from NOAA
}
resource "aws_s3_bucket_public_access_block" "lake" {
  bucket                  = aws_s3_bucket.lake.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_versioning" "lake" { # a corrected NOAA file must not erase the version a policy was settled with
  bucket = aws_s3_bucket.lake.id
  versioning_configuration { status = "Enabled" }
}
resource "aws_s3_bucket_lifecycle_configuration" "lake" {
  bucket = aws_s3_bucket.lake.id
  rule {
    id     = "scratch"
    status = "Enabled"
    filter { prefix = "athena/" }
    expiration { days = 7 }
  }
  rule {
    id     = "logs"
    status = "Enabled"
    filter { prefix = "logs/" }
    expiration { days = 30 }
  }
  rule {
    id     = "old-versions"
    status = "Enabled"
    filter {}
    noncurrent_version_expiration { noncurrent_days = 90 }
  }
}

# ---- who may do what. Written as plain JSON so that the tests can read every statement.
data "aws_caller_identity" "me" {}
locals {
  glue = "arn:aws:glue:${var.region}:${data.aws_caller_identity.me.account_id}"
  s3_statements = [
    { Effect = "Allow", Action = ["s3:ListBucket", "s3:GetBucketLocation"], Resource = [aws_s3_bucket.lake.arn, "arn:aws:s3:::noaa-ghcn-pds"] },
    { Effect = "Allow", Action = ["s3:GetObject"], Resource = ["${aws_s3_bucket.lake.arn}/*", "arn:aws:s3:::noaa-ghcn-pds/*"] },
    { Effect = "Allow", Action = ["s3:PutObject", "s3:DeleteObject", "s3:AbortMultipartUpload"], Resource = ["${aws_s3_bucket.lake.arn}/*"] },
  ]
  assume = { for s in ["emr-serverless", "ec2"] : s => jsonencode({
    Version   = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole", Principal = { Service = "${s}.amazonaws.com" } }]
  }) }
  # The Spark jobs only read and write files. They do not touch the Glue catalog.
  spark_policy = jsonencode({ Version = "2012-10-17", Statement = local.s3_statements })
}

# ---- Spark
resource "aws_iam_role" "spark" {
  name               = "${local.name}-spark"
  assume_role_policy = local.assume["emr-serverless"]
}
resource "aws_iam_role_policy" "spark" {
  role   = aws_iam_role.spark.id
  policy = local.spark_policy
}
resource "aws_emrserverless_application" "spark" {
  name          = local.name
  release_label = "emr-7.5.0"
  type          = "SPARK"
  architecture  = "ARM64"
  auto_stop_configuration { idle_timeout_minutes = 5 } # nothing is billed while no job runs
  maximum_capacity {
    cpu    = "${var.max_vcpu} vCPU"
    memory = "${var.max_memory_gb} GB"
    disk   = "200 GB"
  }
}

# ---- queries
resource "aws_glue_catalog_database" "lake" { name = "raincheck_lake" }
resource "aws_glue_catalog_database" "marts" { name = "raincheck" }
locals {
  # Partitioned by year, as Spark writes them: lake/<name>/year=YYYY/.
  tables = { settlement_daily = [["station", "string"], ["date", "date"], ["prcp_tenths_mm", "int"], ["obs_time", "int"]]
    station_year = [["station", "string"], ["days", "bigint"], ["wet_days", "bigint"], ["max_tenths_mm", "int"], ["morning_days", "bigint"], ["days_with_obs_time", "bigint"]]
    model_bins   = [["station", "string"], ["bin", "int"], ["n", "bigint"], ["wet10", "bigint"], ["wet25", "bigint"], ["wet50", "bigint"]]
  }
}
# Single files, each copied into its own folder by scripts/spark-aws.sh upload-lake. Columns as in the local Parquet.
locals {
  files = {
    stations = [["station", "string"], ["lat", "double"], ["lon", "double"], ["elev", "double"], ["state", "string"], ["name", "string"], ["region", "string"],
    ["first_year", "int"], ["last_year", "int"], ["full_years", "int"], ["morning_share", "double"]]
    app_policies = [["id", "string"], ["quote_id", "string"], ["bought", "string"], ["event_date", "string"], ["station", "string"], ["backup", "string"], ["region", "string"],
    ["threshold_tenths", "bigint"], ["payout_cents", "bigint"], ["premium_cents", "bigint"], ["p", "double"], ["model", "string"], ["assumptions", "string"], ["demo", "bigint"]]
    app_settlements = [["policy_id", "string"], ["settled", "string"], ["outcome", "string"], ["station_used", "string"], ["rain_tenths", "bigint"], ["source_version", "string"], ["amount_cents", "bigint"]]
    app_ledger      = [["policy_id", "string"], ["kind", "string"], ["at", "string"], ["cents", "bigint"]]
  }
}
resource "aws_glue_catalog_table" "files" {
  for_each      = local.files
  name          = each.key
  database_name = aws_glue_catalog_database.lake.name
  table_type    = "EXTERNAL_TABLE"
  parameters    = { classification = "parquet" }
  storage_descriptor {
    location      = "s3://${aws_s3_bucket.lake.bucket}/lake/tables/${each.key}/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"
    ser_de_info { serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe" }
    dynamic "columns" {
      for_each = each.value
      content {
        name = columns.value[0]
        type = columns.value[1]
      }
    }
  }
}
resource "aws_glue_catalog_table" "lake" {
  for_each      = local.tables
  name          = each.key
  database_name = aws_glue_catalog_database.lake.name
  table_type    = "EXTERNAL_TABLE"
  parameters = {
    classification              = "parquet"
    "projection.enabled"        = "true" # years are computed, so no crawler is needed
    "projection.year.type"      = "integer"
    "projection.year.range"     = "1970,2100"
    "storage.location.template" = "s3://${aws_s3_bucket.lake.bucket}/lake/${each.key}/year=$${year}"
  }
  partition_keys {
    name = "year"
    type = "int"
  }
  storage_descriptor {
    location      = "s3://${aws_s3_bucket.lake.bucket}/lake/${each.key}/"
    input_format  = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetInputFormat"
    output_format = "org.apache.hadoop.hive.ql.io.parquet.MapredParquetOutputFormat"
    ser_de_info { serialization_library = "org.apache.hadoop.hive.ql.io.parquet.serde.ParquetHiveSerDe" }
    dynamic "columns" {
      for_each = each.value
      content {
        name = columns.value[0]
        type = columns.value[1]
      }
    }
  }
}
resource "aws_athena_workgroup" "main" {
  name          = "raincheck"
  force_destroy = true
  configuration {
    enforce_workgroup_configuration = false                   # so dbt can keep its tables under marts/, not under athena/, which expires
    bytes_scanned_cutoff_per_query  = 20 * 1024 * 1024 * 1024 # stops an expensive mistake
    result_configuration { output_location = "s3://${aws_s3_bucket.lake.bucket}/athena/" }
  }
}

# ---- one machine for the rest, only with enable_box=true
data "aws_vpc" "default" {
  count   = var.enable_box ? 1 : 0
  default = true
}
data "aws_ssm_parameter" "image" {
  count = var.enable_box ? 1 : 0
  name  = "/aws/service/ami-amazon-linux-latest/al2023-ami-kernel-default-arm64"
}
resource "aws_security_group" "web" {
  count  = var.enable_box ? 1 : 0
  name   = local.name
  vpc_id = data.aws_vpc.default[0].id
  dynamic "ingress" {
    for_each = length(var.admin_cidrs) > 0 ? [1] : []
    content {
      from_port   = 443
      to_port     = 443
      protocol    = "tcp"
      cidr_blocks = var.admin_cidrs
    }
  }
  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}
resource "aws_iam_role" "box" {
  count              = var.enable_box ? 1 : 0
  name               = "${local.name}-box"
  assume_role_policy = local.assume["ec2"]
}
locals {
  # What the machine needs: the files, the Spark jobs, and dbt on Athena. Not yet tried against AWS.
  box_policy = jsonencode({ Version = "2012-10-17", Statement = concat(local.s3_statements, [
    { Effect = "Allow", Action = ["emr-serverless:StartJobRun", "emr-serverless:GetJobRun", "emr-serverless:CancelJobRun", "emr-serverless:StartApplication", "emr-serverless:GetApplication"],
    Resource = [aws_emrserverless_application.spark.arn, "${aws_emrserverless_application.spark.arn}/*"] },
    { Effect = "Allow", Action = ["iam:PassRole"], Resource = [aws_iam_role.spark.arn] },
    { Effect = "Allow", Action = ["athena:StartQueryExecution", "athena:GetQueryExecution", "athena:BatchGetQueryExecution", "athena:GetQueryResults", "athena:StopQueryExecution", "athena:GetWorkGroup"],
    Resource = [aws_athena_workgroup.main.arn] },
    { Effect = "Allow", Action = ["athena:GetDataCatalog", "athena:ListDatabases", "athena:GetTableMetadata", "athena:ListTableMetadata"],
    Resource = ["arn:aws:athena:${var.region}:${data.aws_caller_identity.me.account_id}:datacatalog/AwsDataCatalog"] },
    { Effect = "Allow", Action = ["glue:GetDatabase", "glue:GetDatabases", "glue:GetTable", "glue:GetTables", "glue:GetTableVersions", "glue:GetPartitions", "glue:GetPartition", "glue:CreateTable", "glue:UpdateTable", "glue:DeleteTable", "glue:DeleteTableVersion", "glue:BatchCreatePartition", "glue:BatchDeletePartition"],
    Resource = concat(["${local.glue}:catalog"], flatten([for d in [aws_glue_catalog_database.lake.name, aws_glue_catalog_database.marts.name] : ["${local.glue}:database/${d}", "${local.glue}:table/${d}/*"]])) },
  ]) })
}
resource "aws_iam_role_policy" "box" {
  count  = var.enable_box ? 1 : 0
  role   = aws_iam_role.box[0].id
  policy = local.box_policy
}
resource "aws_iam_role_policy_attachment" "ssm" {
  count      = var.enable_box ? 1 : 0
  role       = aws_iam_role.box[0].name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}
resource "aws_iam_instance_profile" "box" {
  count = var.enable_box ? 1 : 0
  name  = local.name
  role  = aws_iam_role.box[0].name
}
resource "aws_instance" "box" {
  count                  = var.enable_box ? 1 : 0
  ami                    = data.aws_ssm_parameter.image[0].value
  instance_type          = var.box_instance_type
  iam_instance_profile   = aws_iam_instance_profile.box[0].name
  vpc_security_group_ids = [aws_security_group.web[0].id]
  metadata_options { http_tokens = "required" }
  root_block_device {
    volume_size = 40
    volume_type = "gp3"
    encrypted   = true
  }
  user_data = "#!/bin/bash\ndnf install -y docker git && systemctl enable --now docker\n"
  tags      = { Name = local.name }
}

# ---- budget: one mail when 80% is spent, one as soon as AWS expects the month to pass the limit
resource "aws_budgets_budget" "main" {
  name         = local.name
  budget_type  = "COST"
  limit_amount = tostring(var.budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.alert_email]
  }
  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.alert_email]
  }
}
output "bucket" { value = aws_s3_bucket.lake.bucket }
output "spark_application" { value = aws_emrserverless_application.spark.id }
output "spark_role" { value = aws_iam_role.spark.arn }
output "machine" { value = one(aws_instance.box[*].id) }
