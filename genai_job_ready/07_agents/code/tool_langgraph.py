"""The approval step in LangGraph: state, checkpoints, interrupt, resume. Chapter 8 goes further.

python tool_langgraph.py ask   runs.db    # stops and waits
python tool_langgraph.py approve runs.db  # a NEW process continues it
"""
import sys
from typing import TypedDict

from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt

from shop import Ctx, RefundArgs, ToolError, check_refund, make_db, request_refund


class State(TypedDict, total=False):
    customer_id: str
    order_id: str
    amount_inr: int
    approved: bool
    outcome: str


def build(db, checkpointer):
    def args_and_ctx(state, config):
        args = RefundArgs(order_id=state["order_id"], amount_inr=state["amount_inr"], reason="damaged")
        return Ctx(db, state["customer_id"], config["configurable"]["thread_id"]), args

    def check(state, config):
        try:
            check_refund(*args_and_ctx(state, config))
            return {}
        except ToolError as err:
            return {"outcome": f"refused: {err}"}

    def approval(state):
        # The node runs again from its first line on resume: no side effects before interrupt().
        answer = interrupt({"action": "refund", "order": state["order_id"], "inr": state["amount_inr"]})
        return {"approved": answer.get("approve") is True}       # "false" (a string) is not a yes

    def pay(state, config):
        if not state["approved"]:
            return {"outcome": "rejected by reviewer"}
        try:
            return {"outcome": str(request_refund(*args_and_ctx(state, config)))}
        except ToolError as err:                          # the order changed while we waited
            return {"outcome": f"refused: {err}"}

    graph = StateGraph(State)
    graph.add_node("check", check)
    graph.add_node("approval", approval)
    graph.add_node("pay", pay)
    graph.add_edge(START, "check")
    graph.add_conditional_edges("check", lambda s: END if s.get("outcome") else "approval")
    graph.add_edge("approval", "pay")
    graph.add_edge("pay", END)
    return graph.compile(checkpointer=checkpointer)


if __name__ == "__main__":
    step, path = sys.argv[1], sys.argv[2]
    db = make_db(path + ".shop", extra_orders=0)
    with SqliteSaver.from_conn_string(path) as saver:
        app = build(db, saver)
        config = {"configurable": {"thread_id": "case-42"}, "recursion_limit": 10}
        if step == "ask":
            result = app.invoke({"customer_id": "C1", "order_id": "O-1001", "amount_inr": 1499}, config)
            print("waiting for:", result["__interrupt__"][0].value)
        else:
            result = app.invoke(Command(resume={"approve": True}), config)
            print("outcome:", result["outcome"])
        print("next node:", app.get_state(config).next, "| checkpoints:", len(list(app.get_state_history(config))))
        print("refund rows:", db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0])
