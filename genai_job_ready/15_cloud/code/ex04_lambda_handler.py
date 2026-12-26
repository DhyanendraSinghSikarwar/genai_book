"""AWS Lambda handler for the policy assistant behind an API Gateway HTTP API.

NOT RUN in AWS Lambda. Run locally with a fake event and stubbed Bedrock clients.
"""
import json
import logging
import os
import time

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from botocore.stub import Stubber

from ex01_bedrock_converse import answer, make_client

log = logging.getLogger()
log.setLevel(logging.INFO)
_client = None                       # created once, reused while the container is warm


def client():
    global _client
    if _client is None:
        _client = make_client(os.environ.get("AWS_REGION", "ap-south-1"))
    return _client


def groups_from(event):
    """Read groups from the VERIFIED token claims. Never read them from the body."""
    claims = event["requestContext"]["authorizer"]["jwt"]["claims"]
    value = claims.get("groups", "")
    # Authorizers may pass a list claim as text such as "[hr staff]". Check yours.
    return value if isinstance(value, list) else value.strip("[]").replace(",", " ").split()


def reply(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"},
            "body": json.dumps(body)}


def handler(event, context):
    start = time.monotonic()
    try:
        groups = groups_from(event)
    except KeyError:
        return reply(401, {"error": "not signed in"})
    try:
        question = json.loads(event.get("body") or "{}")["question"].strip()
        if not 0 < len(question) <= 2000:
            raise ValueError("question length")
    except (ValueError, KeyError, TypeError, AttributeError):
        return reply(400, {"error": "send {\"question\": \"...\"} of 1 to 2000 characters"})
    try:
        text = answer(client(), question, groups, os.environ["GUARDRAIL_ID"],
                      os.environ.get("GUARDRAIL_VERSION", "1"))
    except ClientError as error:
        code = error.response["Error"]["Code"]
        log.error(json.dumps({"event": "bedrock_error", "code": code}))
        busy = code in ("ThrottlingException", "ServiceUnavailableException")
        return reply(429 if busy else 502, {"error": "try again" if busy else "model call failed"})
    except (BotoCoreError, RuntimeError) as error:     # timeout, cut-off answer, turn limit
        log.error(json.dumps({"event": "answer_failed", "type": type(error).__name__}))
        return reply(502, {"error": "model call failed"})
    # Log sizes and timing, not the question or the answer (they may hold personal data).
    log.info(json.dumps({"event": "answered", "chars": len(text),
                         "ms": round((time.monotonic() - start) * 1000)}))
    return reply(200, {"answer": text})


def demo():
    global _client
    os.environ["GUARDRAIL_ID"] = "gr123"
    _client = boto3.client("bedrock-runtime", region_name="ap-south-1",
                           aws_access_key_id="x", aws_secret_access_key="x")
    event = {"requestContext": {"authorizer": {"jwt": {"claims": {"groups": "[staff]"}}}},
             "body": json.dumps({"question": "Hotel cap?", "groups": ["hr"]})}
    ok = {"output": {"message": {"role": "assistant", "content": [
        {"text": "INR 7000 [travel]."}]}}, "stopReason": "end_turn",
        "usage": {"inputTokens": 1, "outputTokens": 1, "totalTokens": 2},
        "metrics": {"latencyMs": 1}}
    with Stubber(_client) as stub:
        stub.add_response("converse", ok)
        stub.add_client_error("converse", "ThrottlingException", "slow down", 429)
        print(handler(event, None)["body"])
        print("throttled ->", handler(event, None)["statusCode"])
    print("groups used:", groups_from(event), "(the body's 'hr' is ignored)")
    print("no token ->", handler({"requestContext": {}, "body": "{}"}, None)["statusCode"])
    print("bad body ->", handler({**event, "body": "[]"}, None)["statusCode"])


if __name__ == "__main__":
    demo()
