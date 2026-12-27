"""Zep and Letta client calls against a fake server. It checks request shapes only; NOT RUN live."""
import json

import httpx
from letta_client import Letta
from zep_cloud import AddMessage
from zep_cloud.client import Zep

sent = []
T = "2026-12-27T00:00:00Z"


def fake(request):
    path = request.url.path
    sent.append((request.method, path))
    if "/messages" in path and "agents" in path:
        body = {"messages": [], "stop_reason": {"stop_reason": "end_turn"},
                "usage": {"total_tokens": 0}}
    elif "agents" in path:
        body = {"id": "agent-1", "name": "helper"}
    elif path.endswith("/context"):
        body = {"context": "Customer lives in Mysuru."}
    elif "messages" in path:
        body = {}
    elif "thread" in path:
        body = {"uuid": "t-1"}
    else:
        body = {"uuid": "u-1", "user_id": "C1"}
    return httpx.Response(200, content=json.dumps(body), headers={"content-type": "application/json"})


def zep_demo(client):
    user = client.user.create(user_id="C1")                 # your own id for the person
    thread = client.thread.create(user_uuid=user.uuid_)     # one conversation
    client.thread.add_messages(thread.uuid_, messages=[
        AddMessage(role="user", content="I moved from Pune to Mysuru.")])
    return client.thread.get_context(thread.uuid_).context  # put this text into your prompt


def letta_demo(client):
    agent = client.agents.create(model="anthropic/claude-sonnet-5-6", memory_blocks=[
        {"label": "human", "value": "Name: Asha. Prefers email."}])   # memory the agent can edit
    client.agents.messages.create(agent.id, input="I moved to Mysuru.")
    return agent.id


if __name__ == "__main__":
    http = httpx.Client(transport=httpx.MockTransport(fake))
    print(zep_demo(Zep(api_key="test", httpx_client=http)))
    print(letta_demo(Letta(api_key="test", base_url="http://fake", http_client=http)))
    for line in sent:
        print(*line)
