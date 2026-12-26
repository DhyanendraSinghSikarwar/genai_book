# Plans against a mocked provider: no account and no network. Checks our own choices.
mock_provider "aws" {
  mock_data "aws_caller_identity" {
    defaults = { account_id = "111122223333" }
  }
  mock_resource "aws_bedrock_guardrail" {
    defaults = { guardrail_arn = "arn:aws:bedrock:ap-south-1:111122223333:guardrail/x" }
  }
  mock_resource "aws_cloudwatch_log_group" {
    defaults = { arn = "arn:aws:logs:ap-south-1:111122223333:log-group:x" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::111122223333:role/x" }
  }
}

run "private_and_logged" {
  command = apply # "apply" against mocks creates nothing

  assert {
    condition     = aws_vpc_endpoint.bedrock_runtime.private_dns_enabled
    error_message = "Bedrock calls must resolve to the private endpoint."
  }
  assert {
    condition = (aws_cloudwatch_log_group.bedrock.retention_in_days > 0
    && aws_cloudwatch_log_group.bedrock.retention_in_days <= 90) # 0 means "keep for ever"
    error_message = "Prompt logs must expire within 90 days."
  }
  assert {
    condition = alltrue([for r in jsondecode(aws_vpc_endpoint.bedrock_runtime.policy).Statement[0].Resource :
    r != "*" && !strcontains(r, "/global.")])
    error_message = "The endpoint must not allow every resource or a global profile."
  }
  assert {
    condition     = strcontains(aws_iam_role.logging.assume_role_policy, "aws:SourceAccount")
    error_message = "The logging role must be limited to this account."
  }
  assert {
    condition     = aws_s3vectors_index.policies.dimension == 1024
    error_message = "Index dimension must match the embedding model."
  }
}
