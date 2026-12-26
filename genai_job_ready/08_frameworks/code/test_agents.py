"""The same checks against both agents. Run:  pytest -q -p no:cacheprovider

They use the fake model, so they test OUR code (pause, resume, refusal, no double
refund), not the quality of any model.
"""
import pytest
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

import ex01_plain_agent as plain
import ex02_langgraph_agent as graph
import shop


@pytest.fixture(autouse=True)
def fresh_shop(tmp_path, monkeypatch):
    monkeypatch.setenv("SHOP_DB", str(tmp_path / "shop.db"))
    monkeypatch.delenv("LLM_MODE", raising=False)
    shop.reset()


class Plain:
    def start(self):
        history = [{"role": "system", "content": shop.SYSTEM},
                   {"role": "user", "content": shop.TASK}]
        return plain.run("t", history)

    def decide(self, decision):
        return plain.run("t", plain.load("t"), decision=decision)


class Graph:
    def __init__(self):
        self.app = graph.build(InMemorySaver())
        self.config = {"configurable": {"thread_id": "t"}}

    def start(self):
        state = {"messages": [graph.SystemMessage(shop.SYSTEM),
                              graph.HumanMessage(shop.TASK)], "steps": 0}
        return graph.show(self.app.invoke(state, self.config, version="v2"))

    def decide(self, decision):
        return graph.show(self.app.invoke(Command(resume=decision), self.config, version="v2"))


@pytest.fixture(params=[Plain, Graph], ids=["plain", "langgraph"])
def agent(request):
    return request.param()


def test_pauses_before_money_moves(agent):
    assert agent.start().startswith("PAUSED")
    assert shop.refunds() == []


def test_approve_refunds_once(agent):
    agent.start()
    assert agent.decide("approve").startswith("DONE")
    assert shop.refunds() == [("A-1001", 1299.0)]


def test_deny_refunds_nothing(agent):
    agent.start()
    assert "could not refund" in agent.decide("deny")
    assert shop.refunds() == []


def test_shop_rules_hold_without_any_agent():
    assert "amount must be between" in shop.refund_order("A-1001", 5000)
    shop.refund_order("A-1001", 1299)
    assert "already refunded" in shop.refund_order("A-1001", 1299)
    assert len(shop.refunds()) == 1
