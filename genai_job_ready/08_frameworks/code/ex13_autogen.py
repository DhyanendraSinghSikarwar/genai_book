"""AutoGen: ARCHIVED by Microsoft. Learn to read it (old code, old job posts); do not
start new work with it. A two-agent team that stops on a keyword.

    python ex13_autogen.py
"""
import asyncio

from autogen_agentchat.agents import AssistantAgent
from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination
from autogen_agentchat.teams import RoundRobinGroupChat
from autogen_ext.models.openai import OpenAIChatCompletionClient

import fake_llm
import shop


async def main():
    client = OpenAIChatCompletionClient(
        model=fake_llm.MODEL_NAME, base_url=fake_llm.openai_url(), api_key="x",
        model_info={"vision": False, "function_calling": True, "json_output": False,
                    "family": "unknown", "structured_output": False})
    shop.reset()
    # There is no built-in approval here: a risky tool must check inside itself.
    support = AssistantAgent("support", model_client=client, system_message=shop.SYSTEM,
                             tools=[shop.get_order], reflect_on_tool_use=True)
    checker = AssistantAgent("checker", model_client=client,
                             system_message="Check the answer. Say APPROVED if it is fine.")
    team = RoundRobinGroupChat([support, checker], termination_condition=(
        TextMentionTermination("APPROVED") | MaxMessageTermination(5)))
    result = await team.run(task="What is the status of order A-1001?")
    for message in result.messages:
        print(f"{message.source:8} {type(message).__name__:26} {str(message.content)[:60]}")
    print("stopped because:", result.stop_reason)
    await client.close()


asyncio.run(main())
