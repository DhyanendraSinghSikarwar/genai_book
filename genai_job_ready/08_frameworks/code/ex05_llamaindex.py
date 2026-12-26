"""LlamaIndex: an index used as a tool, and a FunctionAgent that waits for a person.
The paused run is saved as JSON and restored, as a web server would do.

Trap (llama-index-core 0.14.26): the agent's chat memory is NOT in that JSON. The library
prints a warning, and you must save the chat history yourself and put it back.

    python ex05_llamaindex.py
"""
import asyncio
import json
import warnings

from llama_index.core import Document, Settings, SimpleKeywordTableIndex
from llama_index.core.agent.workflow import FunctionAgent
from llama_index.core.llms import ChatMessage
from llama_index.core.memory import ChatMemoryBuffer
from llama_index.core.workflow import (Context, HumanResponseEvent, InputRequiredEvent,
                                       JsonSerializer)
from llama_index.llms.openai_like import OpenAILike

import fake_llm
import shop

# LlamaIndex falls back to OpenAI wherever you give no model. Set it once, globally.
Settings.llm = OpenAILike(model=fake_llm.MODEL_NAME, api_base=fake_llm.openai_url(), api_key="x",
                          is_chat_model=True, is_function_calling_model=True)
index = SimpleKeywordTableIndex.from_documents([Document(text=t) for t in shop.POLICIES.values()])
retriever = index.as_retriever(retriever_mode="simple")     # plain keywords, no model call


def search_policy(question: str) -> str:
    """Find shop policy text."""
    return " ".join(n.get_content() for n in retriever.retrieve(question)) or "nothing found"


async def refund_order(ctx: Context, order_id: str, amount: float) -> str:
    """Refund money for an order. A person approves first."""
    reply = await ctx.wait_for_event(
        HumanResponseEvent,
        waiter_id=f"approve-{order_id}",
        waiter_event=InputRequiredEvent(prefix=f"approve refund {order_id} {amount}?"),
    )
    if reply.response != "approve":
        return "A person refused this."
    return shop.refund_order(order_id, amount)


def make_agent():
    return FunctionAgent(tools=[shop.get_order, search_policy, refund_order],
                         system_prompt=shop.SYSTEM)


async def main():
    shop.reset()
    print("retriever:", search_policy("How long does shipping take?"))

    handler = make_agent().run(user_msg=shop.TASK)
    async for event in handler.stream_events():
        if isinstance(event, InputRequiredEvent):
            print("paused:", event.prefix, "| refunds now:", shop.refunds())
            break
    memory = await handler.ctx.store.get("memory")
    history = json.dumps([m.model_dump(mode="json") for m in await memory.aget_all()])
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")        # "Skipping serialization of ... key: memory"
        saved = json.dumps(handler.ctx.to_dict(serializer=JsonSerializer()))
    await handler.cancel_run()
    print("saved state:", len(saved), "characters of JSON, chat history:", len(history))

    agent = make_agent()                       # pretend this is another server
    ctx = Context.from_dict(agent, json.loads(saved), serializer=JsonSerializer())
    memory = ChatMemoryBuffer.from_defaults(
        chat_history=[ChatMessage.model_validate(m) for m in json.loads(history)])
    handler = agent.run(ctx=ctx)
    await handler.ctx.store.set("memory", memory)      # after run(), before the reply
    handler.ctx.send_event(HumanResponseEvent(response="approve"))
    print("answer:", await handler)
    print("refunds:", shop.refunds())


asyncio.run(main())
