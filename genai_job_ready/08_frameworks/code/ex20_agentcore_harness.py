"""Amazon Bedrock AgentCore harness: the agent is configuration, AWS runs the loop.

NOT RUN: it needs an AWS account and a harness you have already created. Only the request
parameters were checked, against the service model in boto3 1.45.8.

    python ex20_agentcore_harness.py <harness ARN>
"""
import sys
import uuid


def ask(harness_arn: str, text: str, region: str = "us-west-2") -> None:
    import boto3

    client = boto3.client("bedrock-agentcore", region_name=region)
    response = client.invoke_harness(
        harnessArn=harness_arn,
        runtimeSessionId=str(uuid.uuid4()),     # 36 characters; at least 33 are required
        messages=[{"role": "user", "content": [{"text": text}]}],
        maxIterations=6,                        # your own limits
        timeoutSeconds=120,
    )
    for event in response["stream"]:
        if "contentBlockDelta" in event:
            print(event["contentBlockDelta"].get("delta", {}).get("text", ""), end="")


if __name__ == "__main__":
    ask(sys.argv[1], "My order A-1001 arrived damaged. Please refund it.")
