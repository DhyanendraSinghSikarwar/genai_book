"""Deep Agents (LangChain's "harness"): files, sub-agents and context management on top of LangGraph.

    python ex18_deep_agents.py       # own virtual environment (requirements-deepagents.txt)
"""
from deepagents import create_deep_agent
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

import fake_llm
import shop


def main():
    model = ChatOpenAI(model=fake_llm.MODEL_NAME, base_url=fake_llm.openai_url(), api_key="x")
    agent = create_deep_agent(
        model=model, tools=[shop.get_order, shop.refund_order], system_prompt=shop.SYSTEM,
        interrupt_on={"refund_order": True},      # True: approve, edit, reject or respond
        checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "deep-1"}}
    shop.reset()
    fake_llm.LOG.clear()
    result = agent.invoke({"messages": [{"role": "user", "content": shop.TASK}]}, config,
                          version="v2")
    ask = result.interrupts[0].value["action_requests"][0]
    print("paused:", ask["name"], ask["args"], "| refunds now:", shop.refunds())
    result = agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config,
                          version="v2")
    print("answer:", result.value["messages"][-1].text)
    print("refunds:", shop.refunds())
    if fake_llm.LOG:                               # only when the server runs in this process
        first = fake_llm.LOG[0]
        print("tools the model was offered:", ", ".join(first["tools"]))
        print("system prompt:", len(first["system"]), "characters; yours:", len(shop.SYSTEM))


if __name__ == "__main__":
    main()
