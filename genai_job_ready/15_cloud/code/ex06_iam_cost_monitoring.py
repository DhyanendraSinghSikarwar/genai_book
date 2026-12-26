"""Least-privilege IAM for an India inference profile, a cost model, and alarms.

Runs offline. The policy is NOT tested against AWS. ALL PRICES ARE EXAMPLES chosen for
easy arithmetic: look up the current price page before using the calculator.
"""
import json

import boto3
from botocore.stub import Stubber

ACCOUNT, MODEL = "111122223333", "anthropic.claude-sonnet-5-6"
PROFILE = f"arn:aws:bedrock:ap-south-1:{ACCOUNT}:inference-profile/in.{MODEL}"
INDIA = ["ap-south-1", "ap-south-2"]          # destinations of the "in." profile
INVOKE = ["bedrock:InvokeModel", "bedrock:InvokeModelWithResponseStream"]


def app_policy(guardrail_id):
    return {"Version": "2012-10-17", "Statement": [
        {"Sid": "Profile", "Effect": "Allow", "Action": INVOKE, "Resource": PROFILE},
        {"Sid": "ModelOnlyThroughProfile", "Effect": "Allow", "Action": INVOKE,
         "Resource": [f"arn:aws:bedrock:{r}::foundation-model/{MODEL}" for r in INDIA],
         "Condition": {"StringEquals": {"bedrock:InferenceProfileArn": PROFILE}}},
        {"Sid": "Guardrail", "Effect": "Allow", "Action": "bedrock:ApplyGuardrail",
         "Resource": f"arn:aws:bedrock:ap-south-1:{ACCOUNT}:guardrail/{guardrail_id}"}]}


EXAMPLE_PRICE = {"input": 2.00, "cached": 0.20, "output": 10.00}   # USD per million tokens


def monthly_cost(requests, input_tokens, output_tokens, cached_share=0.0, price=EXAMPLE_PRICE):
    """Token cost in USD. Cache WRITE surcharges are left out; add them from the price page."""
    cached = input_tokens * cached_share
    one = ((input_tokens - cached) * price["input"] + cached * price["cached"]
           + output_tokens * price["output"]) / 1_000_000
    return requests * one


def self_host_cost(hourly_usd=1.50, instances=2, hours=730):     # EXAMPLE GPU price
    return hourly_usd * instances * hours


def alarms(cloudwatch, model_id=f"in.{MODEL}"):
    common = dict(Namespace="AWS/Bedrock", Period=300, EvaluationPeriods=2,
                  Dimensions=[{"Name": "ModelId", "Value": model_id}],
                  ComparisonOperator="GreaterThanThreshold", TreatMissingData="notBreaching")
    cloudwatch.put_metric_alarm(AlarmName="bedrock-throttles", Threshold=10,
                                MetricName="InvocationThrottles", Statistic="Sum", **common)
    cloudwatch.put_metric_alarm(AlarmName="bedrock-p95-latency", Threshold=20_000,
                                MetricName="InvocationLatency", ExtendedStatistic="p95",
                                **common)


def tagged_profile(bedrock, team):
    """An application inference profile: same model, but the bill is tagged by team."""
    return bedrock.create_inference_profile(
        inferenceProfileName=f"policy-{team}", modelSource={"copyFrom": PROFILE},
        tags=[{"key": "team", "value": team}])["inferenceProfileArn"]


def night_batch(bedrock, s3_in, s3_out):
    """Batch inference for work nobody is waiting for: cheaper, asynchronous."""
    return bedrock.create_model_invocation_job(
        jobName="eval-night-1", modelId=PROFILE,
        roleArn=f"arn:aws:iam::{ACCOUNT}:role/bedrock-batch",
        inputDataConfig={"s3InputDataConfig": {"s3Uri": s3_in}},
        outputDataConfig={"s3OutputDataConfig": {"s3Uri": s3_out}})["jobArn"]


def demo():
    print(json.dumps(app_policy("gr123")["Statement"][1]["Condition"]))
    n = 2000 * 10 * 22                       # 2,000 users, 10 questions a day, 22 days
    base = monthly_cost(n, 6000, 500)
    print(f"requests/month: {n:,}")
    print(f"no caching:       ${base:,.0f}")
    print(f"60% input cached: ${monthly_cost(n, 6000, 500, 0.6):,.0f}")
    print(f"half the context: ${monthly_cost(n, 3000, 500):,.0f}")
    print(f"2 GPUs always on: ${self_host_cost():,.0f} (before staff time and idle capacity)")

    cloudwatch = boto3.client("cloudwatch", region_name="ap-south-1",
                              aws_access_key_id="x", aws_secret_access_key="x")
    with Stubber(cloudwatch) as stub:
        stub.add_response("put_metric_alarm", {})
        stub.add_response("put_metric_alarm", {})
        alarms(cloudwatch)
        stub.assert_no_pending_responses()
    print("2 alarm definitions validated")

    bedrock = boto3.client("bedrock", region_name="ap-south-1",
                           aws_access_key_id="x", aws_secret_access_key="x")
    arn = f"arn:aws:bedrock:ap-south-1:{ACCOUNT}:"
    with Stubber(bedrock) as stub:
        stub.add_response("create_inference_profile",
                          {"inferenceProfileArn": arn + "application-inference-profile/ab12"})
        stub.add_response("create_model_invocation_job",
                          {"jobArn": arn + "model-invocation-job/abcdefghij12"})
        print("tagged profile:", tagged_profile(bedrock, "hr").split(":")[-1])
        print("batch job:", night_batch(bedrock, "s3://acme/in.jsonl",
                                        "s3://acme/out/").split(":")[-1])


if __name__ == "__main__":
    demo()
