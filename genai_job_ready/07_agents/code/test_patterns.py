import pytest

from llm import Scripted, call
from patterns import (SWARM, TRIAGE, check_plan, fan_out, handoff_run, plan_execute, react, read_only,
                      reflect, route, supervisor)
from shop import TOOLS, Ctx, make_db


@pytest.fixture
def ctx():
    return Ctx(make_db(), "C1", "k")


def test_react_runs_the_action_and_ignores_an_invented_answer(ctx):
    script = Scripted('Thought: look\nAction: get_order\nAction Input: {"order_id": "O-1002"}\n'
                      "Observation: delivered\nFinal Answer: it was delivered",
                      "Thought: done\nFinal Answer: it is shipped")
    out = react(lambda p: script.complete([{"role": "user", "content": p}]).text, ctx, "Where is O-1002?")
    assert out["answer"] == "it is shipped" and out["steps"] == [("get_order", {"order_id": "O-1002"})]


def test_react_stops(ctx):
    out = react(lambda p: "I will think about it", ctx, "?", max_steps=3)
    assert out["stop"] == "max_steps"


def test_bad_plan_is_rejected_before_running(ctx):
    plans = iter(['[{"tool": "request_refund", "args": {}}]',
                  '[{"tool": "get_order", "args": {"order_id": "O-1001"}}]'])
    out = plan_execute(lambda p: next(plans), ctx, "check O-1001")
    assert out["ok"] and out["plans"] == 2
    assert check_plan([{"tool": "get_order", "args": {"order_id": "x"}}], read_only())


def test_replan_after_a_failed_step(ctx):
    plans = iter(['[{"tool": "get_order", "args": {"order_id": "O-9999"}}]',
                  '[{"tool": "list_orders", "args": {}}]'])
    assert plan_execute(lambda p: next(plans), ctx, "find my order")["plans"] == 2


def test_reflect_until_the_check_passes():
    drafts = iter(["It costs 100.", "It costs 100 INR."])
    out = reflect(lambda t: next(drafts), lambda d: [] if "INR" in d else ["add the currency"], "price?")
    assert out == ("It costs 100 INR.", 1, True)


def test_route_unknown_label_goes_to_fallback():
    handlers = {"orders": lambda t: "o", "human": lambda t: "h"}
    assert route(lambda t: "Weather", "hi", handlers, "human") == ("human", "h")


def test_supervisor():
    steps = iter(['{"next": "orders", "input": "status of O-1002"}', '{"next": "finish", "input": "shipped"}'])
    out = supervisor(lambda p: next(steps), "where?", {"orders": lambda x: f"did: {x}"})
    assert out["ok"] and out["answer"] == "shipped" and len(out["results"]) == 1
    assert supervisor(lambda p: '{"next": "ghost"}', "t", {})["why"] == "unknown worker"


def test_fan_out_keeps_order():
    assert fan_out(lambda x: x * 2, [1, 2, 3]) == [2, 4, 6]


def test_handoff(ctx):
    model = Scripted(call("transfer_to_orders"), call("get_order", order_id="O-1002"), "Shipped.")
    out = handoff_run(model, ctx, TRIAGE, "triage", [{"role": "user", "content": "where is O-1002"}])
    assert out["path"] == ["triage", "orders"] and out["answer"] == "Shipped."


def test_swarm_ping_pong_is_stopped(ctx):
    model = Scripted(*[call(f"transfer_to_{t}") for t in ["billing", "orders"] * 4])
    out = handoff_run(model, ctx, SWARM, "orders", [{"role": "user", "content": "help"}])
    assert out["stop"] == "max_handoffs"


def test_patterns_never_run_an_approval_tool(ctx):
    plan = '[{"tool": "request_refund", "args": {"order_id": "O-1001", "amount_inr": 1499, "reason": "x"}}]'
    out = plan_execute(lambda p: plan, ctx, "refund", tools=TOOLS)
    assert not out["ok"] and ctx.db.execute("SELECT COUNT(*) FROM refunds").fetchone()[0] == 0
