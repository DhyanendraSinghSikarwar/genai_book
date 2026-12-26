"""Claude Agent SDK: the Claude Code harness as a library. It starts a `claude` process.

    python ex09_claude_agent_sdk.py          # talks to the local fake server only

This script removes any ANTHROPIC_* and CLAUDE* variables and uses an empty config
folder, so the test cannot reach a real account. For real use, delete that block and set
ANTHROPIC_API_KEY.
"""
import asyncio
import os

import fake_llm
import shop

for key in [k for k in os.environ if k.startswith(("ANTHROPIC", "CLAUDE"))]:
    del os.environ[key]
os.environ.update(ANTHROPIC_BASE_URL=fake_llm.ensure(), ANTHROPIC_API_KEY="not-needed",
                  CLAUDE_CONFIG_DIR=str(shop.WORKDIR / "claude_config"),
                  CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")

from claude_agent_sdk import (AssistantMessage, ClaudeAgentOptions, ClaudeSDKClient,  # noqa: E402
                              PermissionResultAllow, PermissionResultDeny, ResultMessage,
                              TextBlock, ToolUseBlock, create_sdk_mcp_server, tool)


def reply(text):
    return {"content": [{"type": "text", "text": text}]}


@tool("get_order", "Look up one order by its id.", {"order_id": str})
async def get_order(args):
    return reply(shop.get_order(args["order_id"]))


@tool("refund_order", "Refund money for an order.", {"order_id": str, "amount": float})
async def refund_order(args):
    return reply(shop.refund_order(args["order_id"], args["amount"]))


async def can_use_tool(name, args, context):
    """Called for tools that no rule has already allowed."""
    print("asked:", name, args, "| refunds now:", shop.refunds())
    if name == "mcp__shop__refund_order":
        return PermissionResultAllow()           # a person would click here
    return PermissionResultDeny(message="not allowed")


async def main():
    shop.reset()
    options = ClaudeAgentOptions(
        model="claude-opus-5-6",
        system_prompt=shop.SYSTEM,
        mcp_servers={"shop": create_sdk_mcp_server("shop", tools=[get_order, refund_order])},
        tools=[],                                # no built-in file or shell tools
        allowed_tools=["mcp__shop__get_order"],  # read-only: no question asked
        can_use_tool=can_use_tool,
        setting_sources=[],                      # ignore settings files on this machine
        max_turns=6,
    )
    async with ClaudeSDKClient(options=options) as client:
        await client.query(shop.TASK)
        async for message in client.receive_response():
            if isinstance(message, AssistantMessage):
                for block in message.content:
                    if isinstance(block, ToolUseBlock):
                        print("tool call:", block.name, block.input)
                    elif isinstance(block, TextBlock):
                        print("text:", block.text)
            elif isinstance(message, ResultMessage):
                print("result:", message.subtype, "| turns:", message.num_turns)
    print("refunds:", shop.refunds())


asyncio.run(main())
