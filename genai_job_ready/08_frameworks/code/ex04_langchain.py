"""LangChain 1.x: a chain (LCEL) and an agent with an approval middleware.

    python ex04_langchain.py
"""
from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, ModelCallLimitMiddleware
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

import fake_llm
import shop

model = ChatOpenAI(model=fake_llm.MODEL_NAME, base_url=fake_llm.openai_url(), api_key="x")

# 1. A chain: fixed steps, no decisions by the model
prompt = ChatPromptTemplate.from_template("Answer from the context.\nContext: {context}\n"
                                          "Question: {question}")
chain = prompt | model | StrOutputParser()
question = "How long does shipping take?"
print("chain:", chain.invoke({"context": shop.search_policy(question), "question": question}))

# 2. An agent: create_agent builds a LangGraph graph for you
shop.reset()
agent = create_agent(
    model,
    tools=[shop.get_order, shop.refund_order],
    system_prompt=shop.SYSTEM,
    middleware=[
        HumanInTheLoopMiddleware(
            interrupt_on={"refund_order": {"allowed_decisions": ["approve", "reject"]}}),
        ModelCallLimitMiddleware(run_limit=6, exit_behavior="end"),
    ],
    checkpointer=InMemorySaver(),
)
config = {"configurable": {"thread_id": "lc-1"}}
result = agent.invoke({"messages": [{"role": "user", "content": shop.TASK}]}, config, version="v2")
ask = result.interrupts[0].value["action_requests"][0]
print("paused:", ask["name"], ask["args"], "| refunds now:", shop.refunds())
result = agent.invoke(Command(resume={"decisions": [{"type": "approve"}]}), config, version="v2")
print("answer:", result.value["messages"][-1].content)
print("graph nodes:", [n for n in agent.get_graph().nodes if not n.startswith("__")])
print("refunds:", shop.refunds())
