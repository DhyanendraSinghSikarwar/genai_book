"""What does each framework send to the model for the SAME job?

Same system prompt, same task, same two Python functions (get_order, refund_order), no
approval step, fake model. We count requests and the characters in them, as received by
the server. Characters are not tokens, but more characters mean more tokens.

    python measure.py                     # everything importable in this environment
    python measure.py crewai              # one name, e.g. inside another environment
"""
import asyncio
import importlib.util
import json
import os
import sys
import warnings

warnings.filterwarnings("ignore")
os.environ.update(PYDANTIC_AI_NO_BANNER="1", LITELLM_LOCAL_MODEL_COST_MAP="True",
                  HAYSTACK_TELEMETRY_ENABLED="False", CREWAI_DISABLE_TELEMETRY="true",
                  CREWAI_DISABLE_TRACKING="true", OTEL_SDK_DISABLED="true")

import fake_llm  # noqa: E402
import shop  # noqa: E402

URL, MODEL = fake_llm.openai_url(), fake_llm.MODEL_NAME
FUNCS = [shop.get_order, shop.refund_order]


def plain():
    import ex01_plain_agent as ex
    ex.shop.NEEDS_APPROVAL = set()
    ex.run("m", [{"role": "system", "content": shop.SYSTEM},
                 {"role": "user", "content": shop.TASK}])


def chat_openai():
    from langchain_openai import ChatOpenAI
    return ChatOpenAI(model=MODEL, base_url=URL, api_key="x")


def langgraph():
    from langgraph.graph import START, MessagesState, StateGraph
    from langgraph.prebuilt import ToolNode, tools_condition
    llm = chat_openai().bind_tools(FUNCS)
    g = StateGraph(MessagesState)
    g.add_node("agent", lambda s: {"messages": [llm.invoke(
        [("system", shop.SYSTEM), *s["messages"]])]})
    g.add_node("tools", ToolNode(FUNCS))
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", tools_condition)
    g.add_edge("tools", "agent")
    g.compile().invoke({"messages": [("user", shop.TASK)]})


def langchain():
    from langchain.agents import create_agent
    create_agent(chat_openai(), tools=FUNCS, system_prompt=shop.SYSTEM).invoke(
        {"messages": [{"role": "user", "content": shop.TASK}]})


def llamaindex():
    from llama_index.core.agent.workflow import FunctionAgent
    from llama_index.llms.openai_like import OpenAILike

    async def go():
        llm = OpenAILike(model=MODEL, api_base=URL, api_key="x", is_chat_model=True,
                         is_function_calling_model=True)
        await FunctionAgent(tools=FUNCS, llm=llm, system_prompt=shop.SYSTEM).run(
            user_msg=shop.TASK)
    asyncio.run(go())


def haystack():
    from haystack.components.agents import Agent
    from haystack.components.generators.chat import OpenAIChatGenerator
    from haystack.dataclasses import ChatMessage
    from haystack.tools import create_tool_from_function
    from haystack.utils import Secret
    Agent(chat_generator=OpenAIChatGenerator(api_key=Secret.from_token("x"), model=MODEL,
                                             api_base_url=URL),
          tools=[create_tool_from_function(f) for f in FUNCS],
          system_prompt=shop.SYSTEM).run(messages=[ChatMessage.from_user(shop.TASK)])


def openai_agents():
    from agents import (Agent, OpenAIChatCompletionsModel, Runner, function_tool,
                        set_tracing_disabled)
    from openai import AsyncOpenAI
    set_tracing_disabled(True)
    model = OpenAIChatCompletionsModel(model=MODEL,
                                       openai_client=AsyncOpenAI(base_url=URL, api_key="x"))
    agent = Agent(name="support", instructions=shop.SYSTEM, model=model,
                  tools=[function_tool(f) for f in FUNCS])
    asyncio.run(Runner.run(agent, shop.TASK))


def pydantic_ai():
    from pydantic_ai import Agent
    from pydantic_ai.models.openai import OpenAIChatModel
    from pydantic_ai.providers.openai import OpenAIProvider
    model = OpenAIChatModel(MODEL, provider=OpenAIProvider(base_url=URL, api_key="x"))
    Agent(model, instructions=shop.SYSTEM, tools=FUNCS).run_sync(shop.TASK)


def adk():
    from google.adk.agents import LlmAgent
    from google.adk.models.lite_llm import LiteLlm
    from google.adk.runners import InMemoryRunner
    agent = LlmAgent(name="support", instruction=shop.SYSTEM, tools=FUNCS,
                     model=LiteLlm(model="openai/" + MODEL, api_base=URL, api_key="x"))

    async def go():
        await InMemoryRunner(agent=agent).run_debug(shop.TASK, quiet=True)
    asyncio.run(go())


def agent_framework():
    from agent_framework import Agent
    from agent_framework.openai import OpenAIChatCompletionClient
    client = OpenAIChatCompletionClient(model=MODEL, api_key="x", base_url=URL)
    asyncio.run(Agent(client=client, instructions=shop.SYSTEM, tools=FUNCS).run(shop.TASK))


def autogen():
    from autogen_agentchat.agents import AssistantAgent
    from autogen_ext.models.openai import OpenAIChatCompletionClient
    client = OpenAIChatCompletionClient(
        model=MODEL, base_url=URL, api_key="x",
        model_info={"vision": False, "function_calling": True, "json_output": False,
                    "family": "unknown", "structured_output": False})
    agent = AssistantAgent("support", model_client=client, system_message=shop.SYSTEM,
                           tools=FUNCS, max_tool_iterations=5)
    asyncio.run(agent.run(task=shop.TASK))


def semantic_kernel():
    from openai import AsyncOpenAI
    from semantic_kernel.agents import ChatCompletionAgent
    from semantic_kernel.connectors.ai.open_ai import OpenAIChatCompletion

    import ex16_semantic_kernel as ex
    service = OpenAIChatCompletion(ai_model_id=MODEL,
                                   async_client=AsyncOpenAI(base_url=URL, api_key="x"))
    agent = ChatCompletionAgent(service=service, name="support", instructions=shop.SYSTEM,
                                plugins=[ex.Shop()])
    asyncio.run(agent.get_response(messages=shop.TASK))


def crewai():
    from crewai import LLM, Agent, Crew, Task
    from crewai.tools import tool
    tools = [tool(f.__name__)(f) for f in FUNCS]
    agent = Agent(role="support agent", goal="Help the customer", backstory=shop.SYSTEM,
                  tools=tools, llm=LLM(model="openai/" + MODEL, base_url=URL, api_key="x"))
    task = Task(description=shop.TASK, expected_output="A short reply", agent=agent)
    Crew(agents=[agent], tasks=[task]).kickoff()


def anthropic_tool_runner():
    import anthropic
    from anthropic import beta_tool
    client = anthropic.Anthropic(base_url=fake_llm.ensure(), api_key="x")
    client.beta.messages.tool_runner(
        model="claude-opus-5-6", max_tokens=16000, system=shop.SYSTEM, thread=False,
        tools=[beta_tool(f) for f in FUNCS],
        messages=[{"role": "user", "content": shop.TASK}]).until_done()


def claude_agent_sdk():
    # Same isolation as ex09: no real key or settings can be used.
    for key in [k for k in os.environ if k.startswith(("ANTHROPIC", "CLAUDE"))]:
        del os.environ[key]
    os.environ.update(ANTHROPIC_BASE_URL=fake_llm.ensure(), ANTHROPIC_API_KEY="x",
                      CLAUDE_CONFIG_DIR=str(shop.WORKDIR / "claude_config"),
                      CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC="1")
    from claude_agent_sdk import ClaudeAgentOptions, create_sdk_mcp_server, query, tool

    def wrap(fn, schema):
        async def run(args):
            return {"content": [{"type": "text", "text": fn(**args)}]}
        return tool(fn.__name__, fn.__doc__.split("\n")[0], schema)(run)

    server = create_sdk_mcp_server("shop", tools=[
        wrap(shop.get_order, {"order_id": str}),
        wrap(shop.refund_order, {"order_id": str, "amount": float})])

    async def go():
        options = ClaudeAgentOptions(
            model="claude-opus-5-6", system_prompt=shop.SYSTEM, mcp_servers={"shop": server},
            tools=[], allowed_tools=["mcp__shop__get_order", "mcp__shop__refund_order"],
            setting_sources=[], max_turns=6)
        async for _ in query(prompt=shop.TASK, options=options):
            pass
    asyncio.run(go())


def strands():
    from strands import Agent, tool
    from strands.models.openai import OpenAIModel
    model = OpenAIModel(client_args={"base_url": URL, "api_key": "x"}, model_id=MODEL)
    Agent(model=model, system_prompt=shop.SYSTEM, callback_handler=None,
          tools=[tool(f) for f in FUNCS])(shop.TASK)


def deep_agents():
    from deepagents import create_deep_agent
    create_deep_agent(model=chat_openai(), tools=FUNCS, system_prompt=shop.SYSTEM).invoke(
        {"messages": [{"role": "user", "content": shop.TASK}]})


NEEDS = {"plain": "openai", "langgraph": "langgraph", "langchain": "langchain",
         "llamaindex": "llama_index", "haystack": "haystack", "openai_agents": "agents",
         "pydantic_ai": "pydantic_ai", "adk": "google.adk",
         "agent_framework": "agent_framework", "autogen": "autogen_agentchat",
         "anthropic_tool_runner": "anthropic", "semantic_kernel": "semantic_kernel",
         "crewai": "crewai", "claude_agent_sdk": "claude_agent_sdk",
         "strands": "strands", "deep_agents": "deepagents"}


def available(module):
    try:
        return importlib.util.find_spec(module) is not None
    except ModuleNotFoundError:
        return False


if __name__ == "__main__":
    import contextlib
    import io
    names = sys.argv[1:] or [n for n, m in NEEDS.items() if available(m)]
    print(f"{'framework':22} {'requests':>8} {'chars, all':>10} {'system':>7} {'refunded':>9}")
    for name in names:
        shop.reset()
        fake_llm.LOG.clear()
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                globals()[name]()
        except Exception as exc:
            print(f"{name:22} failed: {type(exc).__name__}: {str(exc)[:80]}")
            continue
        total = sum(e["chars"] for e in fake_llm.LOG)
        print(f"{name:22} {len(fake_llm.LOG):>8} {total:>10} "
              f"{len(fake_llm.LOG[0]['system']):>7} {str(bool(shop.refunds())):>9}")
        if os.environ.get("MEASURE_DUMP"):
            with open(os.environ["MEASURE_DUMP"], "a") as f:
                f.write(json.dumps({"name": name, "first": fake_llm.LOG[0]}) + "\n")
