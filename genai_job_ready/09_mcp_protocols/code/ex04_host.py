"""A minimal MCP host: MCP tools -> model function calling -> MCP call, with an approval gate.

Function calling is how the model ASKS. MCP is how the app FINDS and RUNS the tool.
Uses a small local model on CPU (needs torch and transformers).
"""
import asyncio
import json
import re

from mcp import Client
from mcp.types import ElicitResult

from server import build_server
from shop_db import ShopDB

MODEL = "Qwen/Qwen2.5-1.5B-Instruct"
SYSTEM = "You are a shop support assistant. Use tools to get facts. Be brief. Today is 2026-12-26."
AUTO_ALLOWED = {"list_orders", "get_order"}  # host policy: anything else needs a yes; ignore annotations


def to_function_schema(tool) -> dict:
    """The whole 'adapter' between MCP and function calling."""
    return {"type": "function", "function": {"name": tool.name, "description": tool.description,
                                             "parameters": tool.input_schema}}


class LocalModel:
    def __init__(self, name: str = MODEL):
        from transformers import AutoModelForCausalLM, AutoTokenizer
        self.tok = AutoTokenizer.from_pretrained(name)
        self.model = AutoModelForCausalLM.from_pretrained(name)

    def __call__(self, messages, tools) -> str:
        inputs = self.tok.apply_chat_template(messages, tools=tools, add_generation_prompt=True,
                                              return_tensors="pt", return_dict=True)
        out = self.model.generate(**inputs, max_new_tokens=150, do_sample=False,
                                  pad_token_id=self.tok.eos_token_id)
        return self.tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()


def parse_calls(reply: str) -> list[dict]:
    calls = []
    for block in re.findall(r"<tool_call>\s*(.*?)\s*</tool_call>", reply, re.S):
        try:
            call = json.loads(block)
            calls.append({"name": str(call["name"]), "arguments": dict(call.get("arguments") or {})})
        except (ValueError, KeyError, TypeError):
            calls.append({"name": "(unreadable)", "arguments": {}})
    return calls


async def run_agent(model, client, question, approve, max_steps=4, system=SYSTEM, auto_allowed=AUTO_ALLOWED):
    """Return (final answer, list of calls made)."""
    tools = [to_function_schema(t) for t in (await client.list_tools()).tools]
    known = {t["function"]["name"] for t in tools}
    messages = [{"role": "system", "content": system}, {"role": "user", "content": question}]
    trace, reply = [], ""
    for _ in range(max_steps):
        reply = model(messages, tools)
        calls = parse_calls(reply)
        if not calls:
            return reply, trace
        messages.append({"role": "assistant", "content": reply})
        for call in calls:
            name, args = call["name"], call["arguments"]
            if name not in known:
                result = f"Unknown tool {name}."
            elif name not in auto_allowed and not approve(name, args):      # fails closed for new tools
                result = "The user did not approve this action."
            else:
                res = await client.call_tool(name, args)
                result = "\n".join(c.text for c in res.content if c.type == "text")
            trace.append((name, args, result[:90]))
            messages.append({"role": "tool", "name": name, "content": result})
    return "(stopped: step limit)", trace


QUESTIONS = [
    "What is the status of order O1001?",
    "Which of my orders cost the most?",
    "My USB hub, order O1002, is faulty. Refund it.",
    "What is in order O2001?",                          # another customer's order
]


async def main():
    model = LocalModel()

    async def on_elicit(context, params):
        return ElicitResult(action="accept", content={"ok": True})

    def approve(name, args):
        print(f"   approve {name} {args}? yes")
        return True

    async with Client(build_server(ShopDB(), stdio_customer="C001"),
                      elicitation_callback=on_elicit) as client:
        for q in QUESTIONS:
            answer, trace = await run_agent(model, client, q, approve)
            print("Q:", q)
            for name, args, result in trace:
                print(f"   call {name}({json.dumps(args)}) -> {result!r}")
            print("A:", answer.replace("\n", " ")[:260])


if __name__ == "__main__":
    asyncio.run(main())
