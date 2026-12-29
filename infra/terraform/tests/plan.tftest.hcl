# Everything is mocked: no AWS account or credentials, and only plans.
mock_provider "aws" {
  override_during = plan
  mock_resource "aws_s3_bucket" { defaults = { arn = "arn:aws:s3:::mock-lake", bucket = "mock-lake", id = "mock-lake" } }
  mock_resource "aws_iam_role" { defaults = { arn = "arn:aws:iam::111111111111:role/mock", id = "mock" } }
  mock_resource "aws_emrserverless_application" { defaults = { arn = "arn:aws:emr-serverless:us-east-1:111111111111:/applications/mock", id = "mock" } }
  mock_resource "aws_athena_workgroup" { defaults = { arn = "arn:aws:athena:us-east-1:111111111111:workgroup/mock" } }
  mock_data "aws_caller_identity" { defaults = { account_id = "111111111111" } }
}
variables {
  alert_email = "owner@example.com"
}
run "spark_stops_by_itself" {
  command = plan
  assert {
    condition     = aws_emrserverless_application.spark.auto_stop_configuration[0].idle_timeout_minutes <= 15
    error_message = "Spark must stop when idle"
  }
}
run "spark_cannot_grow_without_limit" {
  command = plan
  assert {
    condition     = aws_emrserverless_application.spark.maximum_capacity[0].cpu == "40 vCPU" && aws_emrserverless_application.spark.maximum_capacity[0].memory == "80 GB"
    error_message = "the capacity cap is missing or larger than planned"
  }
}
run "a_budget_warns_on_actual_and_forecast" {
  command = plan
  assert {
    condition     = aws_budgets_budget.main.limit_amount == "20" && toset([for n in aws_budgets_budget.main.notification : n.notification_type]) == toset(["ACTUAL", "FORECASTED"])
    error_message = "budget of 20 USD with both warnings expected"
  }
}
run "no_public_access" {
  command = plan
  assert {
    condition = alltrue([aws_s3_bucket_public_access_block.lake.block_public_acls, aws_s3_bucket_public_access_block.lake.block_public_policy,
    aws_s3_bucket_public_access_block.lake.ignore_public_acls, aws_s3_bucket_public_access_block.lake.restrict_public_buckets])
    error_message = "the bucket must block all public access"
  }
}
run "no_machine_by_default" {
  command = plan
  assert {
    condition     = length(aws_instance.box) == 0 && length(aws_security_group.web) == 0 && length(aws_iam_role.box) == 0
    error_message = "the benchmark needs no EC2 machine"
  }
}
run "no_star_resource" {
  command = plan
  variables {
    enable_box  = true
    admin_cidrs = ["203.0.113.7/32"]
  }
  assert {
    condition = alltrue([for st in concat(jsondecode(local.spark_policy).Statement, jsondecode(local.box_policy).Statement) :
    !contains(flatten([st.Resource]), "*")])
    error_message = "name the resources instead of \"*\""
  }
  assert {
    condition     = length(aws_instance.box) == 1
    error_message = "enable_box should make the machine"
  }
}
run "every_table_dbt_reads" {
  command = plan
  assert {
    condition = toset(concat(keys(aws_glue_catalog_table.lake), keys(aws_glue_catalog_table.files))) == toset([
    "settlement_daily", "station_year", "model_bins", "stations", "app_policies", "app_settlements", "app_ledger"])
    error_message = "a lake table is missing"
  }
}
