"""Azure OpenAI through the v1 API: keyless login, tool use, retries, filters, embeddings.

NOT RUN against Azure. The real openai and azure SDKs run; only the network is faked with
an httpx2 MockTransport, so the fake replies show the shape, not real model behaviour.
"""
import json
import time

import httpx2
from azure.ai.projects import AIProjectClient
from azure.core.credentials import AccessToken
from azure.identity import get_bearer_token_provider
from openai import BadRequestError, OpenAI

from policies import DOCS

RESOURCE = "acme-foundry"
BASE_URL = f"https://{RESOURCE}.openai.azure.com/openai/v1/"
DEPLOYMENT = "policy-mini"          # Azure takes YOUR deployment name, not the model name
TOOL = {"type": "function", "name": "get_policy", "description": "Read one policy by id.",
        "parameters": {"type": "object", "additionalProperties": False,
                       "properties": {"doc_id": {"type": "string"}}, "required": ["doc_id"]},
        "strict": True}


def make_client(credential, **kwargs):
    # In Azure use DefaultAzureCredential(): no API key to store or leak.
    token = get_bearer_token_provider(credential, "https://ai.azure.com/.default")
    return OpenAI(base_url=BASE_URL, api_key=token, **kwargs)


def get_policy(doc_id, groups):
    for doc in DOCS:
        if doc["id"] == doc_id and set(doc["groups"]) & {"all", *groups}:
            return doc["text"]
    return "not found"               # same answer for "missing" and "not allowed"


def ask(client, question, groups, max_turns=4):
    items = [{"role": "user", "content": question}]
    for _ in range(max_turns):
        response = client.responses.create(
            model=DEPLOYMENT, input=items, tools=[TOOL], store=False,
            include=["reasoning.encrypted_content"])      # needed when store=False
        calls = [i for i in response.output if i.type == "function_call"]
        if not calls:
            return response.output_text
        items += [i.model_dump(exclude_none=True) for i in response.output]
        for call in calls:
            result = get_policy(json.loads(call.arguments)["doc_id"], groups)
            items.append({"type": "function_call_output", "call_id": call.call_id,
                          "output": result})
    raise RuntimeError("too many turns")


def safe_ask(client, question, groups):
    try:
        return ask(client, question, groups)
    except BadRequestError as error:
        if error.code == "content_filter":        # the guardrail rejected the prompt
            return "Blocked by policy."
        raise


# ---- offline stand-in for the service ----
class FakeCredential:
    def get_token(self, *scopes, **kwargs):
        return AccessToken("fake-token", int(time.time()) + 3600)


def response_json(output):
    return {"id": "resp_1", "object": "response", "created_at": 0, "model": DEPLOYMENT,
            "status": "completed", "output": output, "parallel_tool_calls": True,
            "tool_choice": "auto", "tools": []}


def fake_service(seen):
    script = [
        httpx2.Response(429, headers={"retry-after-ms": "10"}, json={"error": {"code": "429"}}),
        httpx2.Response(200, json=response_json([{"type": "function_call", "id": "fc_1",
            "call_id": "c1", "name": "get_policy", "arguments": '{"doc_id": "leave-2026"}'}])),
        httpx2.Response(200, json=response_json([{"type": "message", "id": "m1",
            "role": "assistant", "status": "completed", "content": [{"type": "output_text",
            "text": "24 days [leave-2026].", "annotations": []}]}])),
        httpx2.Response(400, json={"error": {"code": "content_filter", "message": "filtered"}}),
        httpx2.Response(200, json={"object": "list", "model": "emb", "data": [
            {"object": "embedding", "index": 0, "embedding": [0.1, 0.2]}],
            "usage": {"prompt_tokens": 2, "total_tokens": 2}}),
    ]

    def handle(request):
        seen.append(request)
        return script[len(seen) - 1]
    return httpx2.Client(transport=httpx2.MockTransport(handle))


def demo():
    seen = []
    client = make_client(FakeCredential(), http_client=fake_service(seen), max_retries=2)
    print("answer:", safe_ask(client, "Annual leave?", ["staff"]))
    print("requests (first one was a 429, retried by the SDK):", len(seen))
    print("url:", seen[0].url, "| auth:", seen[0].headers["authorization"][:17])
    print("filtered:", safe_ask(client, "bad prompt", ["staff"]))
    vectors = client.embeddings.create(model="embed-large", input=["hello"], encoding_format="float")
    print("embedding:", vectors.data[0].embedding)
    print("staff reads payroll:", get_policy("payroll", ["staff"]))

    # The Foundry project SDK returns an OpenAI client bound to one project.
    project = AIProjectClient(
        endpoint=f"https://{RESOURCE}.services.ai.azure.com/api/projects/policy",
        credential=FakeCredential())
    print("project client base url:", project.get_openai_client().base_url)


if __name__ == "__main__":
    demo()
