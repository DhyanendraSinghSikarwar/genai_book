"""The services around a GenAI app on AWS: SQS ingest worker, chat history in DynamoDB,
a secret from Secrets Manager, and a Step Functions workflow with retries.

NOT RUN against AWS. botocore Stubber validates the request shapes; the workflow
definition is only checked as JSON. Queue, table and ARN names are placeholders.
"""
import json
import logging
import time

import boto3
from botocore.stub import ANY, Stubber

ACCOUNT, REGION = "111122223333", "ap-south-1"
LAMBDA = f"arn:aws:lambda:{REGION}:{ACCOUNT}:function:"
log = logging.getLogger()


def handle_batch(event, ingest):
    """Lambda reading an SQS queue of changed files. Return only the failures.

    Turn on "ReportBatchItemFailures" on the event source, or SQS ignores this reply.
    SQS can deliver a message twice, so `ingest` must be safe to repeat.
    """
    failed = []
    for record in event["Records"]:
        try:
            ingest(json.loads(record["body"])["key"])
        except Exception:                      # one bad file must not fail the batch
            log.warning("ingest failed for message %s", record["messageId"])
            failed.append({"itemIdentifier": record["messageId"]})
    return {"batchItemFailures": failed}


def session_key(user_id, session_id):
    # user_id comes from the verified login token, never from the request body.
    return {"S": f"{user_id}#{session_id}"}


def save_turn(ddb, user_id, session_id, role, text, keep_days=30):
    ddb.put_item(TableName="chat", Item={
        "pk": session_key(user_id, session_id), "sk": {"N": str(time.time_ns())},
        "role": {"S": role}, "text": {"S": text},
        "expires_at": {"N": str(int(time.time()) + keep_days * 86400)}})   # TTL attribute


def history(ddb, user_id, session_id, limit=10):
    """The last `limit` turns, oldest first."""
    reply = ddb.query(TableName="chat", KeyConditionExpression="pk = :pk",
                      ExpressionAttributeValues={":pk": session_key(user_id, session_id)},
                      ScanIndexForward=False, Limit=limit)
    return [(i["role"]["S"], i["text"]["S"]) for i in reversed(reply["Items"])]


def read_secret(secrets, name):
    """For a secret that a role cannot replace, such as a third-party API key."""
    return secrets.get_secret_value(SecretId=name)["SecretString"]


def step(function, next_state=None):
    state = {"Type": "Task", "Resource": LAMBDA + function,
             "Retry": [{"ErrorEquals": ["ThrottlingException",
                                        "Lambda.TooManyRequestsException"],
                        "IntervalSeconds": 2, "BackoffRate": 2.0, "MaxAttempts": 5}],
             "Catch": [{"ErrorEquals": ["States.ALL"], "Next": "Failed"}]}
    state.update({"Next": next_state} if next_state else {"End": True})
    return state


WORKFLOW = {"StartAt": "Parse", "States": {
    "Parse": step("parse", "Chunk"), "Chunk": step("chunk", "Embed"),
    "Embed": step("embed"), "Failed": {"Type": "Fail", "Error": "IngestFailed"}}}


def create_workflow(sfn):
    return sfn.create_state_machine(
        name="ingest", definition=json.dumps(WORKFLOW),
        roleArn=f"arn:aws:iam::{ACCOUNT}:role/ingest-workflow")["stateMachineArn"]


def demo():
    def ingest(key):
        if key.endswith(".exe"):
            raise ValueError("unsupported file")

    records = [{"messageId": "m1", "body": json.dumps({"key": "leave.pdf"})},
               {"messageId": "m2", "body": json.dumps({"key": "virus.exe"})}]
    print("sqs:", handle_batch({"Records": records}, ingest))

    fake = dict(region_name=REGION, aws_access_key_id="x", aws_secret_access_key="x")
    ddb = boto3.client("dynamodb", **fake)
    with Stubber(ddb) as stub:
        stub.add_response("put_item", {}, {"TableName": "chat", "Item": ANY})
        stub.add_response("query", {"Items": [
            {"role": {"S": "assistant"}, "text": {"S": "24 days"}},
            {"role": {"S": "user"}, "text": {"S": "Leave days?"}}]})
        save_turn(ddb, "u42", "s1", "user", "Leave days?")
        print("history:", history(ddb, "u42", "s1"))

    secrets = boto3.client("secretsmanager", **fake)
    with Stubber(secrets) as stub:
        stub.add_response("get_secret_value", {"SecretString": "example-value"})
        print("secret length:", len(read_secret(secrets, "vendor-api-key")))  # never print it

    sfn = boto3.client("stepfunctions", **fake)
    with Stubber(sfn) as stub:
        stub.add_response("create_state_machine", {
            "stateMachineArn": f"arn:aws:states:{REGION}:{ACCOUNT}:stateMachine:ingest",
            "creationDate": 0})
        print("workflow:", create_workflow(sfn).split(":")[-1], list(WORKFLOW["States"]))


if __name__ == "__main__":
    demo()
