"""Offline checks of the three templates. They prove shape and our rules, not a real deployment."""
from aws_cdk.assertions import Match, Template
import aws_cdk as cdk

from cdk_app import RagStack


def test_cdk_bucket_is_private():
    stack = RagStack(cdk.App(), "rag")
    Template.from_stack(stack).has_resource_properties("AWS::S3::Bucket", {
        "PublicAccessBlockConfiguration": Match.object_like({"BlockPublicAcls": True})})


def test_cdk_role_has_no_wildcard_bedrock_action():
    template = Template.from_stack(RagStack(cdk.App(), "rag")).to_json()
    for res in template["Resources"].values():
        if res["Type"] == "AWS::IAM::Policy":
            for s in res["Properties"]["PolicyDocument"]["Statement"]:
                actions = [s["Action"]] if isinstance(s["Action"], str) else s["Action"]
                assert "bedrock:*" not in actions and "*" not in actions
