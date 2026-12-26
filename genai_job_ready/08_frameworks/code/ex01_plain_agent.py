"""The support agent with no framework: a loop, a checkpoint table and a pause.

    python ex01_plain_agent.py start           # runs until it needs approval
    python ex01_plain_agent.py approve         # a NEW process resumes and finishes
    python ex01_plain_agent.py deny
"""
import json
import sys

from openai import OpenAI

import fake_llm
import shop

MAX_STEPS = 6
SPECS = [
    {"type": "function", "function": {"name": name, "description": desc, "parameters": {
        "type": "object", "properties": props, "required": list(props)}}}
    for name, desc, props in [
        ("get_order", "Look up one order by its id.", {"order_id": {"type": "string"}}),
        ("refund_order", "Refund money for an order.",
         {"order_id": {"type": "string"}, "amount": {"type": "number"}}),
    ]
]


# --- checkpoint: the whole state of a run is its message list ---
def save(thread: str, messages: list) -> None:
    with shop._db() as con:
        con.execute("CREATE TABLE IF NOT EXISTS runs (thread TEXT PRIMARY KEY, messages TEXT)")
        con.execute("INSERT OR REPLACE INTO runs VALUES (?, ?)", (thread, json.dumps(messages)))


def load(thread: str) -> list:
    with shop._db() as con:
        row = con.execute("SELECT messages FROM runs WHERE thread = ?", (thread,)).fetchone()
    return json.loads(row[0])


def waiting(messages: list) -> list:
    """Tool calls that have no result yet."""
    answered = {m["tool_call_id"] for m in messages if m["role"] == "tool"}
    return [c for m in messages for c in m.get("tool_calls") or [] if c["id"] not in answered]


def run(thread: str, messages: list, decision: str | None = None) -> str:
    client = OpenAI(base_url=fake_llm.openai_url(), api_key="not-needed")
    for step in range(MAX_STEPS):
        for call in waiting(messages):
            name = call["function"]["name"]
            args = json.loads(call["function"]["arguments"])
            if name in shop.NEEDS_APPROVAL:
                if decision is None:                       # pause: save and stop
                    save(thread, messages)
                    return f"PAUSED: approve {name}({args})?"
                approved, decision = decision == "approve", None   # one decision, one call
                result = shop.TOOLS[name](**args) if approved else "A person refused this."
            else:
                result = shop.TOOLS[name](**args) if name in shop.TOOLS else f"no tool {name}"
            print(f"  tool {name} -> {result}")
            messages.append({"role": "tool", "tool_call_id": call["id"], "content": result})
            save(thread, messages)
        reply = client.chat.completions.create(
            model=fake_llm.MODEL_NAME, messages=messages, tools=SPECS).choices[0].message
        messages.append(reply.model_dump(exclude_none=True))
        save(thread, messages)
        if not reply.tool_calls:
            return "DONE: " + (reply.content or "")
    return "STOPPED: step limit"


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "start"
    if command == "start":
        shop.reset()
        history = [{"role": "system", "content": shop.SYSTEM},
                   {"role": "user", "content": shop.TASK}]
        print(run("t1", history))
    else:
        history = load("t1")
        if not waiting(history):
            sys.exit("nothing is waiting")
        print(run("t1", history, decision=command))
    print("refunds:", shop.refunds())
