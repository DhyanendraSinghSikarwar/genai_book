"""The same handoff or approval in five libraries, each driven by a scripted fake model (no API key).

python tool_frameworks.py openai pydantic adk supervisor swarm
This checks that the code runs against the installed versions. It says nothing about model quality.
"""
import asyncio
import json
import os
import sys

ORDERS = {"O-1001": "delivered", "O-1002": "shipped"}
REFUNDS = []


def order_status(order_id: str) -> str:
    """Return the status of one order."""
    return ORDERS.get(order_id, "no such order")


def refund(order_id: str, amount_inr: int) -> str:
    """Refund money for an order."""
    REFUNDS.append((order_id, amount_inr))
    return "refunded"


# ---------------------------------------------------------------- OpenAI Agents SDK
def openai_agents():
    from agents import Agent, Model, ModelResponse, Runner, Usage, function_tool, set_tracing_disabled
    from openai.types.responses import ResponseFunctionToolCall, ResponseOutputMessage, ResponseOutputText

    def fc(name, args, i):
        return ResponseFunctionToolCall(type="function_call", call_id=f"call_{i}", name=name,
                                        arguments=json.dumps(args))

    def say(text):
        return ResponseOutputMessage(id="m", type="message", role="assistant", status="completed",
                                     content=[ResponseOutputText(type="output_text", text=text, annotations=[])])

    class Fake(Model):
        def __init__(self, *items):
            self.items = list(items)

        async def get_response(self, *args, **kwargs):
            return ModelResponse(output=[self.items.pop(0)], usage=Usage(), response_id=None)

        def stream_response(self, *args, **kwargs):
            raise NotImplementedError

    set_tracing_disabled(True)                       # tracing would send data to OpenAI
    model = Fake(fc("transfer_to_billing", {}, 1),
                 fc("refund", {"order_id": "O-1001", "amount_inr": 1499}, 2), say("Done."))
    billing = Agent(name="billing", instructions="Handle refunds.", model=model,
                    tools=[function_tool(refund, needs_approval=True)])
    triage = Agent(name="triage", instructions="Route the customer.", model=model, handoffs=[billing])

    result = Runner.run_sync(triage, "Refund O-1001", max_turns=5)
    print("paused for:", [(i.name, i.arguments) for i in result.interruptions], "| refunds:", REFUNDS)
    state = result.to_state()                        # state.to_json() can be stored until a person decides
    state.approve(result.interruptions[0])
    result = Runner.run_sync(triage, state)
    print("answer:", result.final_output, "| last agent:", result.last_agent.name, "| refunds:", REFUNDS)


# ---------------------------------------------------------------- Pydantic AI
def pydantic_ai():
    os.environ.update(PYDANTIC_AI_NO_BANNER="1", PYDANTIC_AI_NO_VERSION_CHECK="1")
    from pydantic_ai import Agent, DeferredToolRequests, DeferredToolResults
    from pydantic_ai.messages import ModelResponse, TextPart, ToolCallPart
    from pydantic_ai.models.function import FunctionModel

    replies = [ToolCallPart("refund", {"order_id": "O-1001", "amount_inr": 1499}, "call_1"), TextPart("Done.")]
    agent = Agent(FunctionModel(lambda messages, info: ModelResponse(parts=[replies.pop(0)])),
                  output_type=[str, DeferredToolRequests])
    agent.tool_plain(requires_approval=True)(refund)

    first = agent.run_sync("Refund O-1001")
    waiting = first.output.approvals
    print("paused for:", [(c.tool_name, c.args) for c in waiting], "| refunds:", REFUNDS)
    second = agent.run_sync(message_history=first.all_messages(),
                            deferred_tool_results=DeferredToolResults(approvals={waiting[0].tool_call_id: True}))
    print("answer:", second.output, "| refunds:", REFUNDS)


# ---------------------------------------------------------------- Google ADK
def google_adk():
    from google.adk.agents import LlmAgent
    from google.adk.models import BaseLlm, LlmResponse
    from google.adk.runners import InMemoryRunner
    from google.genai import types

    parts = [types.Part.from_function_call(name="transfer_to_agent", args={"agent_name": "orders"}),
             types.Part.from_function_call(name="order_status", args={"order_id": "O-1002"}),
             types.Part.from_text(text="It has shipped.")]

    class Fake(BaseLlm):
        async def generate_content_async(self, llm_request, stream=False):
            yield LlmResponse(content=types.Content(role="model", parts=[parts.pop(0)]))

    model = Fake(model="fake")
    orders = LlmAgent(name="orders", model=model, description="Order status.", tools=[order_status])
    root = LlmAgent(name="triage", model=model, instruction="Route the customer.", sub_agents=[orders])

    async def main():
        runner = InMemoryRunner(agent=root, app_name="shop")
        session = await runner.session_service.create_session(app_name="shop", user_id="C1")
        message = types.Content(role="user", parts=[types.Part.from_text(text="Where is O-1002?")])
        async for event in runner.run_async(user_id="C1", session_id=session.id, new_message=message):
            for p in event.content.parts if event.content else []:
                what = p.function_call.name if p.function_call else p.text or f"result of {p.function_response.name}"
                print(f"  {event.author}: {what}")

    asyncio.run(main())


# ---------------------------------------------------------------- LangGraph supervisor and swarm libraries
def _fake_chat(*turns):
    from langchain_core.language_models.fake_chat_models import GenericFakeChatModel
    from langchain_core.messages import AIMessage

    class Fake(GenericFakeChatModel):
        def bind_tools(self, tools, **kwargs):
            return self

    return Fake(messages=iter([
        AIMessage(content="", tool_calls=[{"name": t[0], "args": t[1], "id": f"c{i}"}])
        if isinstance(t, tuple) else AIMessage(content=t) for i, t in enumerate(turns)]))


def supervisor_lib():
    import warnings
    warnings.filterwarnings("ignore")                # create_react_agent is deprecated in LangGraph 1.x
    from langgraph.prebuilt import create_react_agent
    from langgraph_supervisor import create_supervisor

    orders = create_react_agent(_fake_chat(("order_status", {"order_id": "O-1002"}), "O-1002 is shipped."),
                                [order_status], name="orders")
    app = create_supervisor([orders], model=_fake_chat(("transfer_to_orders", {}),
                                                       "Your order has shipped.")).compile()
    out = app.invoke({"messages": [{"role": "user", "content": "Where is O-1002?"}]}, {"recursion_limit": 15})
    print("  authors:", [m.name or m.type for m in out["messages"]])
    print("  answer:", out["messages"][-1].content)


def swarm_lib():
    import warnings
    warnings.filterwarnings("ignore")
    from langgraph.checkpoint.memory import InMemorySaver
    from langgraph.prebuilt import create_react_agent
    from langgraph_swarm import create_handoff_tool, create_swarm

    model = _fake_chat(("transfer_to_billing", {}), "Billing here.", "Still billing.")
    orders = create_react_agent(model, [create_handoff_tool(agent_name="billing")], name="orders")
    billing = create_react_agent(model, [create_handoff_tool(agent_name="orders")], name="billing")
    app = create_swarm([orders, billing], default_active_agent="orders").compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "1"}}
    for text in ("I was charged twice", "Any news?"):
        out = app.invoke({"messages": [{"role": "user", "content": text}]}, config)
        print(f"  {text!r} -> {out['messages'][-1].content!r} (active: {out['active_agent']})")


DEMOS = {"openai": openai_agents, "pydantic": pydantic_ai, "adk": google_adk,
         "supervisor": supervisor_lib, "swarm": swarm_lib}

if __name__ == "__main__":
    for name in sys.argv[1:] or DEMOS:
        print(f"== {name}")
        REFUNDS.clear()
        DEMOS[name]()
