"""Bedrock Knowledge Bases (Retrieve) and Guardrails (create, apply).

NOT RUN against AWS. Offline: botocore Stubber checks shapes against the service model.
"""
import json

import boto3
from botocore.stub import Stubber

from policies import DOCS, allowed_groups


def metadata_sidecar(doc):
    """Content of <file>.metadata.json, stored next to the file in S3."""
    return {"metadataAttributes": {"doc_id": doc["id"], "groups": doc["groups"],
                                   "current": doc["current"]}}


def permission_filter(groups):
    """Metadata filter: document is current AND shares a group with the user."""
    clauses = [{"listContains": {"key": "groups", "value": g}} for g in allowed_groups(groups)]
    by_group = clauses[0] if len(clauses) == 1 else {"orAll": clauses}   # orAll needs 2+
    return {"andAll": [{"equals": {"key": "current", "value": True}}, by_group]}


def retrieve(client, kb_id, question, groups, managed=False, k=5):
    # Managed and customer-managed knowledge bases use different config keys.
    key = "managedSearchConfiguration" if managed else "vectorSearchConfiguration"
    reply = client.retrieve(
        knowledgeBaseId=kb_id,
        retrievalQuery={"text": question},
        retrievalConfiguration={key: {"numberOfResults": k,
                                      "filter": permission_filter(groups)}})
    return [(r["content"]["text"], r.get("score")) for r in reply["retrievalResults"]]


GUARDRAIL = dict(
    name="policy-assistant",
    blockedInputMessaging="I cannot help with that request.",
    blockedOutputsMessaging="I cannot show that answer.",
    contentPolicyConfig={"filtersConfig": [
        {"type": "PROMPT_ATTACK", "inputStrength": "HIGH", "outputStrength": "NONE"},
        {"type": "HATE", "inputStrength": "HIGH", "outputStrength": "HIGH"}]},
    sensitiveInformationPolicyConfig={"piiEntitiesConfig": [
        {"type": "EMAIL", "action": "ANONYMIZE"},
        {"type": "PHONE", "action": "ANONYMIZE"}],
        "regexesConfig": [{"name": "pan", "action": "BLOCK",
                           "pattern": r"[A-Z]{5}[0-9]{4}[A-Z]"}]},   # Indian PAN format
    contextualGroundingPolicyConfig={"filtersConfig": [
        {"type": "GROUNDING", "threshold": 0.7},
        {"type": "RELEVANCE", "threshold": 0.5}]},
)


def check_answer(client, guardrail_id, version, context, question, answer):
    """ApplyGuardrail works with any model, also one that is not on Bedrock."""
    reply = client.apply_guardrail(
        guardrailIdentifier=guardrail_id, guardrailVersion=version, source="OUTPUT",
        content=[{"text": {"text": context, "qualifiers": ["grounding_source"]}},
                 {"text": {"text": question, "qualifiers": ["query"]}},
                 {"text": {"text": answer, "qualifiers": ["guard_content"]}}])
    return reply["action"] == "GUARDRAIL_INTERVENED"


def stubbed(service):
    client = boto3.client(service, region_name="ap-south-1",
                          aws_access_key_id="x", aws_secret_access_key="x")
    return client, Stubber(client)


def demo():
    print("sidecar:", json.dumps(metadata_sidecar(DOCS[3])))

    runtime, stub = stubbed("bedrock-agent-runtime")
    stub.add_response("retrieve", {"retrievalResults": [
        {"content": {"text": DOCS[1]["text"]}, "score": 0.8}]})
    with stub:
        print("retrieved:", len(retrieve(runtime, "KB12345678", "annual leave", ["staff"])))
    print("filter for hr:", json.dumps(permission_filter(["hr"])))

    control, stub = stubbed("bedrock")
    stub.add_response("create_guardrail", {
        "guardrailId": "gr123", "guardrailArn":
        "arn:aws:bedrock:ap-south-1:111122223333:guardrail/gr123",
        "version": "DRAFT", "createdAt": "2026-12-26T00:00:00Z"}, GUARDRAIL)
    with stub:
        print("guardrail:", control.create_guardrail(**GUARDRAIL)["version"])

    runtime, stub = stubbed("bedrock-runtime")
    zero = dict.fromkeys(["topicPolicyUnits", "contentPolicyUnits", "wordPolicyUnits",
                          "sensitiveInformationPolicyUnits",
                          "sensitiveInformationPolicyFreeUnits",
                          "contextualGroundingPolicyUnits"], 0)
    stub.add_response("apply_guardrail", {"action": "GUARDRAIL_INTERVENED", "outputs": [],
                                          "assessments": [], "usage": zero})
    with stub:
        print("blocked:", check_answer(runtime, "gr123", "1", DOCS[1]["text"],
                                       "Leave days?", "You get 90 days."))


if __name__ == "__main__":
    demo()
