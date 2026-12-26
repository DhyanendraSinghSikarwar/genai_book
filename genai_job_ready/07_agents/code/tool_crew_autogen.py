"""CrewAI, AutoGen and Microsoft Agent Framework with scripted fake models.

Use a SEPARATE environment (requirements-multiagent.txt): these pin many packages of their own.
python tool_crew_autogen.py crew autogen maf
"""
import asyncio
import os
import sys

os.environ.update(CREWAI_DISABLE_TELEMETRY="true", CREWAI_TRACING_ENABLED="false", OTEL_SDK_DISABLED="true")

ORDERS = {"O-1002": "shipped"}


def order_status(order_id: str) -> str:
    """Return the status of one order."""
    return ORDERS.get(order_id, "no such order")


def crew():
    from crewai import Agent, BaseLLM, Crew, Process, Task

    class Fake(BaseLLM):
        def call(self, messages, *args, **kwargs):
            seen = str(messages)
            return ("Thought: I now know\nFinal Answer: Reply: your order has shipped."
                    if "Write a short reply" in seen else "Thought: I now know\nFinal Answer: O-1002 is shipped.")

    llm = Fake(model="fake")
    checker = Agent(role="Order checker", goal="Find order facts", backstory="Careful.", llm=llm)
    writer = Agent(role="Writer", goal="Write replies", backstory="Brief.", llm=llm)
    t1 = Task(description="Find the status of O-1002.", expected_output="One line.", agent=checker)
    t2 = Task(description="Write a short reply to the customer.", expected_output="One line.",
              agent=writer, context=[t1])
    result = Crew(agents=[checker, writer], tasks=[t1, t2], process=Process.sequential, verbose=False).kickoff()
    print("  task outputs:", [t.raw for t in result.tasks_output])


def autogen():
    from autogen_agentchat.agents import AssistantAgent
    from autogen_agentchat.conditions import MaxMessageTermination, TextMentionTermination
    from autogen_agentchat.teams import RoundRobinGroupChat
    from autogen_core.models import ModelInfo
    from autogen_core.models import ChatCompletionClient, CreateResult, RequestUsage

    info = ModelInfo(vision=False, function_calling=True, json_output=False, family="unknown",
                     structured_output=False)

    class Fake(ChatCompletionClient):
        def __init__(self, *replies):
            self.replies = list(replies)

        async def create(self, messages, **kwargs):
            return CreateResult(finish_reason="stop", content=self.replies.pop(0),
                                usage=RequestUsage(prompt_tokens=0, completion_tokens=0), cached=False)

        def create_stream(self, *args, **kwargs):
            raise NotImplementedError

        async def close(self):
            pass

        model_info = property(lambda self: info)
        capabilities = property(lambda self: info)

        def actual_usage(self):
            return RequestUsage(prompt_tokens=0, completion_tokens=0)

        total_usage = actual_usage

        def count_tokens(self, messages, **kwargs):
            return 0

        def remaining_tokens(self, messages, **kwargs):
            return 1000

    writer = AssistantAgent("writer", Fake("Draft: it shipped.", "Draft 2: O-1002 has shipped."))
    critic = AssistantAgent("critic", Fake("Add the order id.", "APPROVE"))
    team = RoundRobinGroupChat([writer, critic], termination_condition=(
        TextMentionTermination("APPROVE") | MaxMessageTermination(8)))
    result = asyncio.run(team.run(task="Reply to: where is O-1002?"))
    for m in result.messages:
        print(f"  {m.source}: {m.content}")
    print("  stopped because:", result.stop_reason)


def maf():
    from agent_framework import Agent, BaseChatClient, ChatResponse, Content, FunctionInvocationLayer, Message

    class Fake(FunctionInvocationLayer, BaseChatClient):
        def __init__(self, *replies):
            super().__init__()
            self.replies = list(replies)

        def _inner_get_response(self, *, messages, stream, options, **kwargs):
            async def respond():
                return ChatResponse(messages=[Message("assistant", [self.replies.pop(0)])])
            return respond()

    client = Fake(Content.from_function_call("c1", "order_status", arguments={"order_id": "O-1002"}),
                  Content.from_text("It has shipped."))
    agent = Agent(client, "You check orders.", tools=[order_status])
    result = asyncio.run(agent.run("Where is O-1002?"))
    for m in result.messages:
        for c in m.contents:
            print(f"  {m.role}: {c.type} {c.name or c.result or c.text or ''}")


if __name__ == "__main__":
    for name in sys.argv[1:] or ["crew", "autogen", "maf"]:
        print(f"== {name}")
        {"crew": crew, "autogen": autogen, "maf": maf}[name]()
