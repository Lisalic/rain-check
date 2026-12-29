# The bucket that holds the state of ../main.tf. Made once, with its own local state, and removed last.
terraform {
  required_version = ">= 1.11"
  required_providers { aws = { source = "hashicorp/aws", version = "~> 6.0" } }
}
variable "region" {
  type    = string
  default = "us-east-1"
}
provider "aws" {
  region = var.region
  default_tags { tags = { project = "raincheck", managed_by = "terraform" } }
}
resource "aws_s3_bucket" "state" {
  bucket_prefix = "raincheck-state-"
  force_destroy = true # destroy only after the main stack is gone
}
resource "aws_s3_bucket_public_access_block" "state" {
  bucket                  = aws_s3_bucket.state.id
  block_public_acls       = true
  block_public_policy     = true
  ignore_public_acls      = true
  restrict_public_buckets = true
}
resource "aws_s3_bucket_versioning" "state" {
  bucket = aws_s3_bucket.state.id
  versioning_configuration { status = "Enabled" }
}
output "state_bucket" { value = aws_s3_bucket.state.bucket }
