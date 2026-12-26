"""The same support agent in LangGraph: state, nodes, edges, checkpoint, interrupt.

    python ex02_langgraph_agent.py start
    python ex02_langgraph_agent.py approve     # a NEW process resumes and finishes
    python ex02_langgraph_agent.py deny
    python ex02_langgraph_agent.py history     # every checkpoint of the run
"""
import sys
from typing import Annotated, TypedDict

from langchain_core.messages import HumanMessage, SystemMessage, ToolMessage
from langchain_openai import ChatOpenAI
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.graph.message import add_messages
from langgraph.types import Command, interrupt

import fake_llm
import shop


class State(TypedDict):
    messages: Annotated[list, add_messages]   # reducer: append, do not overwrite
    steps: int                                # no reducer: the new value wins


def build(checkpointer):
    llm = ChatOpenAI(model=fake_llm.MODEL_NAME, base_url=fake_llm.openai_url(),
                     api_key="not-needed").bind_tools([shop.get_order, shop.refund_order])

    def agent(state: State):
        return {"messages": [llm.invoke(state["messages"])], "steps": state["steps"] + 1}

    def approval(state: State):
        """Ask before any risky tool. Nothing with a side effect happens in this node."""
        refused = []
        for call in state["messages"][-1].tool_calls:
            if call["name"] in shop.NEEDS_APPROVAL:
                decision = interrupt({"tool": call["name"], "args": call["args"]})
                if decision != "approve":
                    refused.append(ToolMessage("A person refused this.",
                                               tool_call_id=call["id"]))
        return {"messages": refused}

    def tools(state: State):
        answered = {m.tool_call_id for m in state["messages"] if isinstance(m, ToolMessage)}
        last_ai = next(m for m in reversed(state["messages"]) if m.type == "ai")
        out = []
        for call in last_ai.tool_calls:
            if call["id"] not in answered:
                fn = shop.TOOLS.get(call["name"])
                result = fn(**call["args"]) if fn else f"no tool {call['name']}"
                print(f"  tool {call['name']} -> {result}")
                out.append(ToolMessage(result, tool_call_id=call["id"]))
        return {"messages": out}

    def after_agent(state: State):
        if not state["messages"][-1].tool_calls or state["steps"] >= 6:
            return END
        return "approval"

    g = StateGraph(State)
    g.add_node("agent", agent)
    g.add_node("approval", approval)
    g.add_node("tools", tools)
    g.add_edge(START, "agent")
    g.add_conditional_edges("agent", after_agent, ["approval", END])
    g.add_edge("approval", "tools")
    g.add_edge("tools", "agent")               # the cycle is the agent loop
    return g.compile(checkpointer=checkpointer)


def show(result) -> str:
    if result.interrupts:
        ask = result.interrupts[0].value
        return f"PAUSED: approve {ask['tool']}({ask['args']})?"
    last = result.value["messages"][-1]
    if last.tool_calls:                        # the model still wanted a tool: we cut it off
        return "STOPPED: step limit"
    return "DONE: " + last.content


if __name__ == "__main__":
    command = sys.argv[1] if len(sys.argv) > 1 else "start"
    config = {"configurable": {"thread_id": "t1"}}
    db = shop.WORKDIR / "graph.db"
    if command == "start":
        shop.reset()
        db.unlink(missing_ok=True)
    with SqliteSaver.from_conn_string(str(db)) as saver:
        app = build(saver)
        if command == "start":
            start = {"messages": [SystemMessage(shop.SYSTEM), HumanMessage(shop.TASK)], "steps": 0}
            print(show(app.invoke(start, config, version="v2", durability="sync")))
        elif command == "history":
            for snap in reversed(list(app.get_state_history(config))):
                print(f"step {snap.metadata['step']:>2}  next={snap.next}  "
                      f"messages={len(snap.values.get('messages', []))}")
        else:
            if not app.get_state(config).interrupts:
                sys.exit("nothing is waiting")
            print(show(app.invoke(Command(resume=command), config, version="v2")))
    print("refunds:", shop.refunds())
