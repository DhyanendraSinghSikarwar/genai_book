"""Google Cloud (Vertex AI, now Gemini Enterprise Agent Platform) with the google-genai SDK.

NOT RUN against Google Cloud. The real SDK builds the requests; a mock transport answers.
"""
import json
import os
import time

import httpx2
from google import genai
from google.genai import types
from google.oauth2.credentials import Credentials

from policies import DOCS

MODEL = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash")   # check the model page
EMBED = os.environ.get("GEMINI_EMBED_MODEL", "gemini-embedding-2")
LOCATION = "asia-south1"             # Mumbai. Check that your model is served there.


def make_client(**kwargs):
    # In Google Cloud, leave out `credentials`: the SDK uses the service account.
    return genai.Client(enterprise=True, project="acme-project", location=LOCATION, **kwargs)


def get_policy(doc_id: str) -> dict:
    """Read one public policy by id."""
    for doc in DOCS:
        if doc["id"] == doc_id and "all" in doc["groups"]:
            return {"text": doc["text"]}
    return {"text": "not found"}


def ask(client, question, max_turns=4):
    contents = [types.Content(role="user", parts=[types.Part(text=question)])]
    config = types.GenerateContentConfig(
        system_instruction="Use the tool. Cite the document id.",
        tools=[types.Tool(function_declarations=[types.FunctionDeclaration(
            name="get_policy", description="Read one policy by id.",
            parameters_json_schema={"type": "object", "required": ["doc_id"],
                                    "properties": {"doc_id": {"type": "string"}}})])])
    for _ in range(max_turns):
        response = client.models.generate_content(model=MODEL, contents=contents, config=config)
        if not response.function_calls:
            return response.text
        contents.append(response.candidates[0].content)     # keep thought signatures
        contents.append(types.Content(role="user", parts=[
            types.Part.from_function_response(name=c.name, response=get_policy(**c.args))
            for c in response.function_calls]))
    raise RuntimeError("too many turns")


def fake_service(seen):
    def turn(part):
        return {"candidates": [{"content": {"role": "model", "parts": [part]},
                                "finishReason": "STOP"}]}
    script = [turn({"functionCall": {"name": "get_policy", "args": {"doc_id": "travel"}}}),
              turn({"text": "INR 7000 per night [travel]."}),
              {"predictions": [{"embeddings": {"values": [0.1, 0.2]}}]}]

    def handle(request):
        seen.append(request)
        return httpx2.Response(200, json=script[len(seen) - 1])
    return httpx2.Client(transport=httpx2.MockTransport(handle))


def demo():
    seen = []
    client = make_client(credentials=Credentials(token="fake"),
                         http_options=types.HttpOptions(httpx_client=fake_service(seen)))
    print("answer:", ask(client, "Hotel cap?"))
    print("url:", seen[0].url)
    print("tool result sent back:",
          json.loads(seen[1].content)["contents"][-1]["parts"][0]["functionResponse"]["name"])
    reply = client.models.embed_content(model=EMBED, contents="hotel cap")
    print("embedding:", reply.embeddings[0].values, "from", str(seen[-1].url).split("/")[-1])


if __name__ == "__main__":
    demo()
