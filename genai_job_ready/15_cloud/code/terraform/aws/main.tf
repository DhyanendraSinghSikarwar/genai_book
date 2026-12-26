# AWS: private path to Bedrock, a guardrail, call logs, an S3 Vectors index. NOT APPLIED.
terraform {
  required_providers {
    aws = { source = "hashicorp/aws", version = "6.75.0" }
  }
}

variable "region" { default = "ap-south-1" }
provider "aws" { region = var.region }

data "aws_caller_identity" "current" {}

locals {
  account = data.aws_caller_identity.current.account_id
  model   = "anthropic.claude-sonnet-5-6"
}

resource "aws_vpc" "app" {
  cidr_block           = "10.0.0.0/16"
  enable_dns_support   = true
  enable_dns_hostnames = true # needed for private DNS on the endpoint
}

resource "aws_subnet" "private" {
  vpc_id     = aws_vpc.app.id
  cidr_block = "10.0.1.0/24"
}

resource "aws_security_group" "endpoint" {
  name   = "bedrock-endpoint"
  vpc_id = aws_vpc.app.id
  ingress {
    from_port   = 443
    to_port     = 443
    protocol    = "tcp"
    cidr_blocks = [aws_vpc.app.cidr_block]
  }
}

resource "aws_vpc_endpoint" "bedrock_runtime" {
  vpc_id              = aws_vpc.app.id
  service_name        = "com.amazonaws.${var.region}.bedrock-runtime"
  vpc_endpoint_type   = "Interface"
  subnet_ids          = [aws_subnet.private.id]
  security_group_ids  = [aws_security_group.endpoint.id]
  private_dns_enabled = true

  # The default endpoint policy allows everything. Allow only our account and only the
  # India profile, its two regions, the embedding model and the guardrail.
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Principal = "*"
      Action = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream",
      "bedrock:ApplyGuardrail"]
      Resource = [
        "arn:aws:bedrock:${var.region}:${local.account}:inference-profile/in.${local.model}",
        "arn:aws:bedrock:ap-south-1::foundation-model/${local.model}",
        "arn:aws:bedrock:ap-south-2::foundation-model/${local.model}",
        "arn:aws:bedrock:${var.region}::foundation-model/amazon.titan-embed-text-v2:0",
        aws_bedrock_guardrail.assistant.guardrail_arn,
      ]
      Condition = { StringEquals = { "aws:PrincipalAccount" = local.account } }
    }]
  })
}

resource "aws_bedrock_guardrail" "assistant" {
  name                      = "policy-assistant"
  blocked_input_messaging   = "I cannot help with that request."
  blocked_outputs_messaging = "I cannot show that answer."
  content_policy_config {
    filters_config {
      type            = "PROMPT_ATTACK"
      input_strength  = "HIGH"
      output_strength = "NONE"
    }
  }
}

resource "aws_cloudwatch_log_group" "bedrock" {
  name              = "/bedrock/invocations"
  retention_in_days = 90
}

resource "aws_iam_role" "logging" {
  name = "bedrock-invocation-logging"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = "sts:AssumeRole",
      Principal = { Service = "bedrock.amazonaws.com" }
      # Only Bedrock acting for THIS account may use the role (confused deputy).
      Condition = {
        StringEquals = { "aws:SourceAccount" = local.account }
        ArnLike      = { "aws:SourceArn" = "arn:aws:bedrock:${var.region}:${local.account}:*" }
      }
    }]
  })
}

resource "aws_iam_role_policy" "logging" {
  role = aws_iam_role.logging.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{ Effect = "Allow", Action = ["logs:CreateLogStream", "logs:PutLogEvents"],
    Resource = "${aws_cloudwatch_log_group.bedrock.arn}:*" }]
  })
}

# Off by default in Bedrock. The log holds prompts and answers: treat it as sensitive data.
resource "aws_bedrock_model_invocation_logging_configuration" "this" {
  logging_config {
    text_data_delivery_enabled      = true
    image_data_delivery_enabled     = false
    embedding_data_delivery_enabled = false
    cloudwatch_config {
      log_group_name = aws_cloudwatch_log_group.bedrock.name
      role_arn       = aws_iam_role.logging.arn
    }
  }
}

resource "aws_s3vectors_vector_bucket" "rag" {
  vector_bucket_name = "acme-rag-vectors"
}

resource "aws_s3vectors_index" "policies" {
  vector_bucket_name = aws_s3vectors_vector_bucket.rag.vector_bucket_name
  index_name         = "policies"
  data_type          = "float32"
  dimension          = 1024
  distance_metric    = "cosine"
}
