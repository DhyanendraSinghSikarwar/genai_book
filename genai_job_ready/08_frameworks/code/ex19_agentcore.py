"""The Strands agent behind the Amazon Bedrock AgentCore runtime contract, run locally.

    python ex19_agentcore.py           # six HTTP requests in-process, no AWS account
    python ex19_agentcore.py serve     # listen on port 8080 (set DEMO_JWT_KEY first)

Who may do what (the server decides from a signed token, never from the payload):
  anyone signed in   send a prompt
  staff only         approve or deny, and never their own request

The demo signs tokens with a shared key so that it runs without an identity provider. On
AWS you would give the runtime a JWT authorizer, add `Authorization` to its request
header allowlist, and verify the provider's public key here, not a shared secret.
The approvals table and the session folder must also move to shared storage (for example
DynamoDB and S3): a runtime session's own disk is private and does not live for ever.

NOT covered: the shared tools do not check who owns an order. Add that in real code.

Deploying needs an AWS account and is NOT done here.
"""
import hashlib
import os
import secrets
import sqlite3
import sys
import time

import jwt
from bedrock_agentcore import BedrockAgentCoreApp
from starlette.testclient import TestClient

import shop
from ex17_strands import make_agent

KEY = os.environ.get("DEMO_JWT_KEY") or secrets.token_hex(32)
AUDIENCE = "shop-agent"
app = BedrockAgentCoreApp()


def make_token(user: str, role: str) -> str:
    """Stands in for your identity provider."""
    claims = {"sub": user, "role": role, "aud": AUDIENCE, "exp": int(time.time()) + 600}
    return jwt.encode(claims, KEY, algorithm="HS256")


def caller(context):
    """The verified claims of the caller, or None."""
    header = (context.request_headers or {}).get("Authorization", "")
    try:
        return jwt.decode(header.removeprefix("Bearer "), KEY, algorithms=["HS256"],
                          audience=AUDIENCE, options={"require": ["sub", "exp", "aud"]})
    except jwt.InvalidTokenError:
        return None


def db() -> sqlite3.Connection:
    con = sqlite3.connect(shop.WORKDIR / "approvals.db", timeout=10)
    con.execute("CREATE TABLE IF NOT EXISTS approvals (id TEXT PRIMARY KEY, requester TEXT, "
                "conversation TEXT, status TEXT, approver TEXT, interrupts TEXT)")
    return con


def agent_for(conversation: str):
    return make_agent(shop.WORKDIR / "agentcore" / conversation)


def finish(result, requester: str, conversation: str) -> dict:
    """Turn an agent result into a reply. A pause becomes a row that staff can decide."""
    if result.stop_reason != "interrupt":
        return {"status": "done", "answer": str(result).strip()}
    approval_id = secrets.token_urlsafe(16)
    with db() as con:
        con.execute("INSERT INTO approvals VALUES (?, ?, ?, 'waiting', NULL, ?)",
                    (approval_id, requester, conversation,
                     " ".join(i.id for i in result.interrupts)))
    return {"status": "waiting", "approval_id": approval_id,
            "actions": [i.reason for i in result.interrupts]}


def ask(user: dict, session_id: str, prompt: str) -> dict:
    # The folder name is a hash of user AND session: no path tricks, and knowing another
    # person's session id does not open their conversation.
    conversation = hashlib.sha256(f"{user['sub']}\n{session_id}".encode()).hexdigest()
    with db() as con:
        row = con.execute("SELECT id FROM approvals WHERE conversation = ? "
                          "AND status = 'waiting'", (conversation,)).fetchone()
    if row:                                        # a paused agent cannot take a new prompt
        return {"status": "waiting", "approval_id": row[0]}
    return finish(agent_for(conversation)(prompt), user["sub"], conversation)


def decide(user: dict, approval_id: str, decision: str) -> dict:
    if user.get("role") != "staff":
        return {"error": "only staff can decide"}
    if decision not in ("approve", "deny"):
        return {"error": "decision must be 'approve' or 'deny'"}
    with db() as con:
        row = con.execute("SELECT requester, conversation, interrupts FROM approvals "
                          "WHERE id = ? AND status = 'waiting'", (approval_id,)).fetchone()
        if row is None:
            return {"error": "nothing is waiting under this id"}
        requester, conversation, interrupts = row
        if requester == user["sub"]:
            return {"error": "you cannot decide your own request"}
        claimed = con.execute(                     # only one of two clicks can win
            "UPDATE approvals SET status = ?, approver = ? "
            "WHERE id = ? AND status = 'waiting'", (decision, user["sub"], approval_id))
        if claimed.rowcount != 1:
            return {"error": "already decided"}
    answers = [{"interruptResponse": {"interruptId": i, "response": decision}}
               for i in interrupts.split()]
    return finish(agent_for(conversation)(answers), requester, conversation)


@app.entrypoint
def handler(payload, context):
    user = caller(context)
    if user is None:
        return {"error": "not signed in"}
    if isinstance(payload, dict):
        if isinstance(payload.get("approval_id"), str):
            return decide(user, payload["approval_id"], payload.get("decision"))
        if isinstance(payload.get("prompt"), str):
            return ask(user, context.session_id or "", payload["prompt"])
    return {"error": "send 'prompt', or 'approval_id' with 'decision'"}


def demo():
    import shutil

    shop.reset()
    shutil.rmtree(shop.WORKDIR / "agentcore", ignore_errors=True)
    (shop.WORKDIR / "approvals.db").unlink(missing_ok=True)
    client = TestClient(app)

    def call(user, role, body):
        headers = {"X-Amzn-Bedrock-AgentCore-Runtime-Session-Id": f"{user}-session-" + "0" * 30}
        if role:
            headers["Authorization"] = "Bearer " + make_token(user, role)
        return client.post("/invocations", json=body, headers=headers).json()

    first = call("asha", "customer", {"prompt": shop.TASK})
    print("customer asks:      ", first["status"], first["actions"], "| refunds:", shop.refunds())
    approve = {"approval_id": first["approval_id"], "decision": "approve"}
    print("customer approves:  ", call("asha", "customer", approve))
    print("no token:           ", call("asha", None, approve))
    print("own request, staff: ", call("asha", "staff", approve), "| refunds:", shop.refunds())
    print("other staff member: ", call("ravi", "staff", approve))
    print("clicks again:       ", call("ravi", "staff", approve))
    print("health:", client.get("/ping").json()["status"], "| refunds:", shop.refunds())


if __name__ == "__main__":
    app.run() if sys.argv[1:] == ["serve"] else demo()
