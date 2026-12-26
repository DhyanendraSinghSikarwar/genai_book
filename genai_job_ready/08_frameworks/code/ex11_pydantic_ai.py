"""Pydantic AI: typed agent, structured output, approval as a result you must handle.

    python ex11_pydantic_ai.py
"""
import os

os.environ["PYDANTIC_AI_NO_BANNER"] = "1"         # no advert, no version check

from pydantic import BaseModel
from pydantic_ai import (Agent, DeferredToolRequests, DeferredToolResults,
                         ModelMessagesTypeAdapter, UsageLimits)
from pydantic_ai.models.openai import OpenAIChatModel
from pydantic_ai.models.test import TestModel
from pydantic_ai.providers.openai import OpenAIProvider

import fake_llm
import shop

model = OpenAIChatModel(fake_llm.MODEL_NAME, provider=OpenAIProvider(
    base_url=fake_llm.openai_url(), api_key="x"))
agent = Agent(model, instructions=shop.SYSTEM, output_type=[str, DeferredToolRequests])
agent.tool_plain(shop.get_order)
agent.tool_plain(shop.refund_order, requires_approval=True)

shop.reset()
limits = UsageLimits(request_limit=6)
result = agent.run_sync(shop.TASK, usage_limits=limits)
call = result.output.approvals[0]
print("paused:", call.tool_name, call.args, "| refunds now:", shop.refunds())
saved = result.all_messages_json()                       # store this in your database
result = agent.run_sync(
    message_history=ModelMessagesTypeAdapter.validate_json(saved),
    deferred_tool_results=DeferredToolResults(approvals={call.tool_call_id: True}),
    usage_limits=limits)
print("answer:", result.output)
print("refunds:", shop.refunds())


# Structured output: the reply must fit a type, or Pydantic AI asks the model again.
class Triage(BaseModel):
    order_id: str
    wants_refund: bool


# TestModel is Pydantic AI's built-in fake: it fills the schema with valid dummy values.
typed = Agent(TestModel(), output_type=Triage)
print("typed output:", repr(typed.run_sync("anything").output))

# The same trick tests tool wiring with no model at all.
shop.reset()
with agent.override(model=TestModel(call_tools=["get_order"])):
    print("test run:", agent.run_sync("test", usage_limits=limits).output[:60])
