"""The same stack in AWS CDK (Python). Synthesises CloudFormation; nothing is deployed."""
import json

import aws_cdk as cdk
from aws_cdk import aws_iam as iam
from aws_cdk import aws_s3 as s3

MODEL = "amazon.titan-embed-text-v2:0"


class RagStack(cdk.Stack):
    def __init__(self, scope, name, **kwargs):
        super().__init__(scope, name, **kwargs)
        docs = s3.Bucket(self, "Docs", versioned=True, enforce_ssl=True,
                         block_public_access=s3.BlockPublicAccess.BLOCK_ALL,
                         encryption=s3.BucketEncryption.S3_MANAGED,
                         removal_policy=cdk.RemovalPolicy.RETAIN)
        role = iam.Role(self, "AppRole", assumed_by=iam.ServicePrincipal("lambda.amazonaws.com"))
        role.add_to_policy(iam.PolicyStatement(
            actions=["bedrock:InvokeModel"],
            resources=[f"arn:{self.partition}:bedrock:{self.region}::foundation-model/{MODEL}"]))
        docs.grant_read(role)          # one line writes the S3 policy for you


if __name__ == "__main__":
    app = cdk.App()
    RagStack(app, "rag")
    print(json.dumps(app.synth().get_stack_by_name("rag").template, indent=1))
