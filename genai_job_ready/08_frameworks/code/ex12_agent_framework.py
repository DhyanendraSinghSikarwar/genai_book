"""Microsoft Agent Framework (successor to AutoGen and Semantic Kernel).

    python ex12_agent_framework.py
"""
import asyncio

from agent_framework import Agent, AgentSession, Message, tool
from agent_framework.openai import OpenAIChatCompletionClient

import fake_llm
import shop


async def main():
    client = OpenAIChatCompletionClient(model=fake_llm.MODEL_NAME, api_key="x",
                                        base_url=fake_llm.openai_url())
    agent = Agent(client=client, instructions=shop.SYSTEM, tools=[
        shop.get_order, tool(shop.refund_order, approval_mode="always_require")])
    shop.reset()
    session = agent.create_session()
    result = await agent.run(shop.TASK, session=session)
    ask = result.user_input_requests[0]
    print("paused:", ask.function_call.name, ask.function_call.arguments,
          "| refunds now:", shop.refunds())

    saved = session.to_dict()                                  # store this
    session = AgentSession.from_dict(saved)
    reply = Message("user", [ask.to_function_approval_response(approved=True)])
    result = await agent.run(reply, session=session)
    print("answer:", result.text)
    print("refunds:", shop.refunds())


asyncio.run(main())
