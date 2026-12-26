"""Semantic Kernel: a plugin, an agent, and a filter that guards one function.
Microsoft now points new work to Agent Framework (ex12).

    python ex16_semantic_kernel.py   # own virtual environment (requirements-sk.txt)
"""
import asyncio

from openai import AsyncOpenAI
from semantic_kernel import Kernel
from semantic_kernel.agents import ChatCompletionAgent
from semantic_kernel.connectors.ai.open_ai import OpenAIChatCompletion
from semantic_kernel.filters import FilterTypes
from semantic_kernel.functions import FunctionResult, kernel_function

import fake_llm
import shop


class Shop:
    @kernel_function(description="Look up one order by its id.")
    def get_order(self, order_id: str) -> str:
        return shop.get_order(order_id)

    @kernel_function(description="Refund money for an order.")
    def refund_order(self, order_id: str, amount: float) -> str:
        return shop.refund_order(order_id, amount)


APPROVE = False                                   # a person says no this time


async def approval_filter(context, next):
    if context.function.name == "refund_order" and not APPROVE:
        context.function_result = FunctionResult(function=context.function.metadata,
                                        value="A person refused this.")
        return                                    # do not call next: the tool never runs
    await next(context)


async def main():
    kernel = Kernel()
    kernel.add_filter(FilterTypes.AUTO_FUNCTION_INVOCATION, approval_filter)
    service = OpenAIChatCompletion(ai_model_id=fake_llm.MODEL_NAME, async_client=AsyncOpenAI(
        base_url=fake_llm.openai_url(), api_key="x"))
    agent = ChatCompletionAgent(kernel=kernel, service=service, name="support",
                                instructions=shop.SYSTEM, plugins=[Shop()])
    shop.reset()
    response = await agent.get_response(messages=shop.TASK)
    print("answer:", response.message.content)
    print("refunds:", shop.refunds())


if __name__ == "__main__":
    asyncio.run(main())
