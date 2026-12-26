"""Claude Agent SDK: Claude Code's loop as a library. It starts the Claude Code program underneath.

NOT RUN: it needs Claude credentials. Only `python claude_sdk_agent.py` (no --live) was run, which
builds the options and checks the approval function.
"""
import asyncio
import sys

from claude_agent_sdk import (ClaudeAgentOptions, ClaudeSDKClient, PermissionResultAllow,
                              PermissionResultDeny, create_sdk_mcp_server, tool)

STATUS = {"O-1001": "delivered"}


def ask_person(name, tool_input):
    return input(f"Approve {name} {tool_input}? [y/N] ").strip().lower() == "y"


APPROVE = ask_person          # your approval queue goes here; anything but True means no


@tool("order_status", "Return the status of one order.", {"order_id": str})
async def order_status(args):
    return {"content": [{"type": "text", "text": STATUS.get(args["order_id"], "no such order")}]}


@tool("refund", "Refund money for an order. A person reviews it.", {"order_id": str, "amount_inr": int})
async def refund(args):
    return {"content": [{"type": "text", "text": f"refunded {args['amount_inr']}"}]}


async def can_use_tool(name, tool_input, context):
    """Called for tools that are NOT already allowed. This is the approval gate: deny by default."""
    if name == "mcp__shop__refund" and await asyncio.to_thread(APPROVE, name, tool_input) is True:
        return PermissionResultAllow()
    return PermissionResultDeny(message="Not approved.")


def options():
    return ClaudeAgentOptions(
        model="claude-opus-5-6",
        system_prompt="You are a support agent for a shop.",
        tools=[],                                            # no built-in shell or file tools
        mcp_servers={"shop": create_sdk_mcp_server(name="shop", tools=[order_status, refund])},
        allowed_tools=["mcp__shop__order_status"],           # listed tools skip can_use_tool
        can_use_tool=can_use_tool,
        setting_sources=[],                                  # ignore local settings files
        strict_mcp_config=True,
        max_turns=6,
        max_budget_usd=0.50,
    )


async def main():
    async with ClaudeSDKClient(options=options()) as client:
        await client.query("Refund order O-1001, 1499 rupees.")
        async for message in client.receive_response():
            print(message)


if __name__ == "__main__":
    if "--live" in sys.argv:
        asyncio.run(main())
    else:
        options()
        for label, answer in (("person says yes", True), ("person says no", False), ("no real answer", "yes")):
            APPROVE = lambda name, tool_input: answer
            result = asyncio.run(can_use_tool("mcp__shop__refund", {"amount_inr": 1499}, None))
            print(f"{label}: {result.behavior}")
