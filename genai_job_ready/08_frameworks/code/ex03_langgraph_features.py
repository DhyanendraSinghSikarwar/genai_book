"""LangGraph features that interviews ask about, one short demo each. No model needed
except in demo 1 (the fake).

    python ex03_langgraph_features.py
"""
import operator
from typing import Annotated, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.config import get_stream_writer
from langgraph.func import entrypoint, task
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, RetryPolicy, Send, interrupt

import shop
from ex02_langgraph_agent import HumanMessage, SystemMessage, build


def title(text):
    print(f"\n--- {text}")


# 1. Streaming: several modes at once from the agent of ex02
def streaming():
    title("1. streaming (updates, messages)")
    shop.reset()
    app = build(InMemorySaver())
    config = {"configurable": {"thread_id": "s"}}
    start = {"messages": [SystemMessage(shop.SYSTEM), HumanMessage(shop.TASK)], "steps": 0}
    for payload in (start, Command(resume="approve")):
        tokens = []
        for part in app.stream(payload, config, stream_mode=["updates", "messages"],
                               version="v2"):
            if part["type"] == "messages":
                chunk, meta = part["data"]
                if meta["langgraph_node"] == "agent" and chunk.content:
                    tokens.append(chunk.content)
            elif "__interrupt__" in part["data"]:
                print("update: __interrupt__")
            else:
                print("update:", ", ".join(part["data"]))
        if tokens:
            print("tokens:", tokens)


# 2. A subgraph: a whole graph used as one node, with a custom progress stream
class Lookup(TypedDict):
    order_id: str
    facts: Annotated[list, operator.add]


def lookup_graph():
    def order(state: Lookup):
        get_stream_writer()({"progress": "reading the order"})
        return {"facts": [shop.get_order(state["order_id"])]}

    def policy(state: Lookup):
        get_stream_writer()({"progress": "reading the policy"})
        return {"facts": [shop.search_policy("damaged items")]}

    g = StateGraph(Lookup)
    g.add_node("order", order)
    g.add_node("policy", policy)
    g.add_edge(START, "order")
    g.add_edge("order", "policy")
    g.add_edge("policy", END)
    return g.compile()


def subgraph():
    title("2. subgraph + custom stream")
    parent = StateGraph(Lookup)
    parent.add_node("research", lookup_graph())     # shares the keys order_id and facts
    parent.add_edge(START, "research")
    parent.add_edge("research", END)
    for part in parent.compile().stream({"order_id": "A-1001", "facts": []},
                                        stream_mode=["custom", "updates"],
                                        subgraphs=True, version="v2"):
        where = part["ns"][0].split(":")[0] if part["ns"] else "parent"
        data = part["data"] if part["type"] == "custom" else list(part["data"])
        print(f"{where:8} {part['type']:7} {data}")


# 3. Send: run one node many times in parallel, then join with a reducer
def fan_out():
    title("3. parallel fan-out with Send")

    class S(TypedDict):
        ids: list
        found: Annotated[list, operator.add]

    g = StateGraph(S)
    g.add_node("one", lambda s: {"found": [shop.get_order(s["id"])[:24]]})
    g.add_conditional_edges(START, lambda s: [Send("one", {"id": i}) for i in s["ids"]], ["one"])
    g.add_edge("one", END)
    print(g.compile().invoke({"ids": ["A-1001", "A-1002"], "found": []})["found"])


# 4. The trap: the whole node runs again when you resume
def rerun_trap():
    title("4. code before interrupt() runs again")
    emails = []

    class S(TypedDict):
        answer: str

    def bad(state: S):
        emails.append("sent")                      # side effect BEFORE the pause
        return {"answer": interrupt("ok?")}

    g = StateGraph(S)
    g.add_node("bad", bad)
    g.add_edge(START, "bad")
    app = g.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "r"}}
    app.invoke({"answer": ""}, config)
    app.invoke(Command(resume="yes"), config)
    print("emails sent:", len(emails))


# 5. Crash after the side effect: the step runs again, so the tool must be idempotent
def crash_recovery():
    title("5. crash after a refund, then resume")
    shop.reset()
    crashes = [True]

    class S(TypedDict):
        result: str

    def refund(state: S):
        result = shop.refund_order("A-1001", 1299)
        print("refund call returned:", result)
        if crashes.pop() if crashes else False:
            raise RuntimeError("process died before the checkpoint was written")
        return {"result": result}

    g = StateGraph(S)
    g.add_node("refund", refund)
    g.add_edge(START, "refund")
    app = g.compile(checkpointer=InMemorySaver())
    config = {"configurable": {"thread_id": "c"}}
    try:
        app.invoke({"result": ""}, config)
    except RuntimeError as exc:
        print("error:", exc)
    app.invoke(None, config)                       # None means: continue from the checkpoint
    print("refund rows:", shop.refunds())


# 6. Retries on one node
def retries():
    title("6. retry policy")
    attempts = []

    class S(TypedDict):
        x: int

    def flaky(state: S):
        attempts.append(1)
        if len(attempts) < 3:
            raise ConnectionError("temporary")
        return {"x": len(attempts)}

    g = StateGraph(S)
    g.add_node("flaky", flaky, retry_policy=RetryPolicy(max_attempts=3, initial_interval=0.1))
    g.add_edge(START, "flaky")
    print("succeeded on attempt", g.compile().invoke({"x": 0})["x"])


# 7. Functional API: the same durability with ordinary Python control flow
@task
def lookup_task(order_id: str) -> str:
    return shop.get_order(order_id)


@entrypoint(checkpointer=InMemorySaver())
def refund_flow(order_id: str) -> str:
    order = lookup_task(order_id).result()          # saved; not repeated on resume
    decision = interrupt({"order": order})
    return shop.refund_order(order_id, 1299) if decision == "approve" else "refused"


def functional():
    title("7. functional API (@entrypoint, @task)")
    shop.reset()
    config = {"configurable": {"thread_id": "f"}}
    first = refund_flow.invoke("A-1001", config, version="v2")
    print("paused:", bool(first.interrupts))
    print(refund_flow.invoke(Command(resume="approve"), config))


if __name__ == "__main__":
    for demo in (streaming, subgraph, fan_out, rerun_trap, crash_recovery, retries, functional):
        demo()
