"""Haystack 3: a retrieval pipeline, and an Agent with a confirmation hook.

    python ex06_haystack.py
"""
import os

# Haystack sends anonymous usage statistics by default. Turn it off BEFORE the import.
os.environ.setdefault("HAYSTACK_TELEMETRY_ENABLED", "False")

from haystack import Document, Pipeline
from haystack.components.agents import Agent
from haystack.components.builders import ChatPromptBuilder
from haystack.components.generators.chat import OpenAIChatGenerator
from haystack.components.retrievers.in_memory import InMemoryBM25Retriever
from haystack.dataclasses import ChatMessage
from haystack.document_stores.in_memory import InMemoryDocumentStore
from haystack.hooks.human_in_the_loop import (AlwaysAskPolicy, BlockingConfirmationStrategy,
                                              ConfirmationHook, ConfirmationUIResult)
from haystack.tools import create_tool_from_function
from haystack.utils import Secret

import fake_llm
import shop


def generator():
    return OpenAIChatGenerator(api_key=Secret.from_token("x"), model=fake_llm.MODEL_NAME,
                               api_base_url=fake_llm.openai_url())


# 1. A pipeline: components with typed inputs and outputs, wired by name
store = InMemoryDocumentStore()
store.write_documents([Document(content=t) for t in shop.POLICIES.values()])
pipe = Pipeline()
pipe.add_component("retriever", InMemoryBM25Retriever(store, top_k=1))
pipe.add_component("prompt", ChatPromptBuilder(
    template=[ChatMessage.from_user(
        "Context: {% for d in documents %}{{ d.content }}{% endfor %}\nQuestion: {{ question }}")],
    required_variables=["documents", "question"]))
pipe.add_component("llm", generator())
pipe.connect("retriever.documents", "prompt.documents")
pipe.connect("prompt.prompt", "llm.messages")
question = "How long does shipping take?"
out = pipe.run({"retriever": {"query": question}, "prompt": {"question": question}})
print("pipeline:", out["llm"]["replies"][0].text)


# 2. An agent. The confirmation here BLOCKS inside the process until it gets an answer.
class Desk:
    """Stands in for a screen where a person clicks a button."""

    def get_user_confirmation(self, tool_name, tool_description, tool_params):
        print("asked:", tool_name, tool_params, "| refunds now:", shop.refunds())
        return ConfirmationUIResult(action="confirm")


shop.reset()
ask = BlockingConfirmationStrategy(confirmation_policy=AlwaysAskPolicy(), confirmation_ui=Desk())
agent = Agent(
    chat_generator=generator(),
    tools=[create_tool_from_function(f) for f in (shop.get_order, shop.refund_order)],
    system_prompt=shop.SYSTEM,
    max_agent_steps=6,
    hooks={"before_tool": [ConfirmationHook({"refund_order": ask})]},
)
result = agent.run(messages=[ChatMessage.from_user(shop.TASK)])
print("answer:", result["messages"][-1].text)
print("refunds:", shop.refunds())
