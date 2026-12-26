"""Tests for the CODE around the model. A scripted model lets us force every bad behaviour."""
import json
import threading
from dataclasses import replace

import pytest

import agent
from agent import decide, load, new_run, run, unsupported_claim
from llm import Reply, Scripted, call, parse_tool_calls
from shop import TOOLS, Ctx, RefundArgs, Tool, ToolError, TransientError, make_db

REFUND = dict(order_id="O-1001", amount_inr=1499, reason="broken")


def count(db, table):
    return db.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0]


def start(*replies, question="help", customer="C1"):
    db = make_db()
    return db, new_run(db, question, customer, "r1"), Scripted(*replies)


def paused():
    db, state, model = start(call("request_refund", **REFUND), "Done.")
    return db, run(db, state, model), model


def test_read_then_answer():
    db, state, model = start(call("get_order", order_id="O-1002"), "It has shipped.")
    state = run(db, state, model)
    assert state["status"] == "done" and state["trace"][0]["result"]["status"] == "shipped"
    assert model.seen[1][-1]["role"] == "tool"            # the model saw the result


def test_another_customers_order_is_invisible():
    db, state, model = start(call("get_order", order_id="O-2001"), "I cannot find it.")
    state = run(db, state, model)
    assert not state["trace"][0]["ok"] and "monitor" not in json.dumps(state["messages"])


def test_bad_arguments_and_unknown_tool_are_reported_not_raised():
    db, state, model = start(call("get_order", order_id="1001"), call("delete_everything"), "Sorry.")
    state = run(db, state, model)
    assert state["status"] == "done"
    assert "Bad arguments" in state["trace"][0]["result"]["error"]
    assert "Unknown tool" in state["trace"][1]["result"]["error"]


def test_unparseable_call():
    text, calls = parse_tool_calls('<tool_call>\n{"name": "get_order", "arguments": {\n</tool_call>')
    db, state, model = start(Reply(text, calls), "Sorry.")
    assert "Unknown tool 'unparsed'" in run(db, state, model)["trace"][0]["result"]["error"]


def test_step_limit():
    db, state, model = start(*[call("search_policy", text=str(i)) for i in range(20)])
    state = run(db, state, model)
    assert (state["status"], state["stop"], state["steps"]) == ("failed", "max_steps", agent.MAX_STEPS)


def test_token_budget():
    big = Reply(calls=call("list_orders").calls, tokens=agent.MAX_TOKENS)
    db, state, model = start(big)
    assert run(db, state, model)["stop"] == "max_tokens"


def test_repeated_call_is_stopped():
    db, state, model = start(*[call("list_orders") for _ in range(5)])
    state = run(db, state, model)
    assert state["stop"] == "repeated_tool_call" and len(state["trace"]) == 2


def test_transient_error_is_retried(monkeypatch):
    monkeypatch.setattr(agent.time, "sleep", lambda s: None)
    fails = [1, 1]

    def flaky(ctx, args):
        if fails:
            fails.pop()
            raise TransientError
        return "ok"

    db, state, _ = start()
    tools = {"flaky": Tool(flaky, TOOLS["list_orders"].args, "test")}
    ok, result = agent.execute(db, state, {"name": "flaky", "args": {}, "key": "k"}, tools, sleep=lambda s: None)
    assert ok and result == "ok"


def test_refund_waits_and_nothing_is_written():
    db, state, _ = paused()
    assert state["status"] == "waiting_approval" and count(db, "refunds") == 0


def test_approve_writes_once():
    db, state, model = paused()
    digest = state["pending"]["digest"]
    state = decide(db, "r1", "lead", True, digest, model)
    assert state["status"] == "done" and count(db, "refunds") == 1
    with pytest.raises((ValueError, TypeError)):
        decide(db, "r1", "lead", True, digest, model)
    assert count(db, "refunds") == 1


def test_reject_writes_nothing():
    db, state, model = paused()
    state = decide(db, "r1", "lead", False, state["pending"]["digest"], model)
    assert count(db, "refunds") == 0 and "rejected" in state["trace"][-1]["result"]["error"]


def test_approval_is_bound_to_the_exact_action():
    db, _, model = paused()
    with pytest.raises(ValueError):
        decide(db, "r1", "lead", True, "0" * 16, model)


def test_requester_cannot_approve():
    db, state, model = paused()
    with pytest.raises(PermissionError):
        decide(db, "r1", "C1", True, state["pending"]["digest"], model)


def test_rules_are_checked_again_after_approval():
    db, state, model = paused()
    db.execute("UPDATE orders SET status='cancelled' WHERE id='O-1001'")     # world changed
    state = decide(db, "r1", "lead", True, state["pending"]["digest"], model)
    assert count(db, "refunds") == 0 and not state["trace"][-1]["ok"]


def test_impossible_refund_is_not_sent_to_a_human():
    db, state, model = start(call("request_refund", order_id="O-1003", amount_inr=10, reason="x"), "No.")
    state = run(db, state, model)
    assert state["status"] == "done" and "window" in state["trace"][0]["result"]["error"]


def test_resume_after_restart(tmp_path):
    path = str(tmp_path / "shop.db")
    db = make_db(path)
    run(db, new_run(db, "refund", "C1", "r1"), Scripted(call("request_refund", **REFUND)))
    db.close()                                              # the process ends here
    db = make_db(path)
    state = load(db, "r1")
    state = decide(db, "r1", "lead", True, state["pending"]["digest"], Scripted("Done."))
    assert state["status"] == "done" and count(db, "refunds") == 1


def test_crash_after_write_does_not_refund_twice():
    db, state, _ = paused()
    call_ = state["pending"]["call"]
    ok1, _ = agent.execute(db, state, call_, TOOLS)         # written, then the process "crashes"
    ok2, again = agent.execute(db, state, call_, TOOLS)     # the same step runs again
    assert ok1 and ok2 and again["note"] == "already done" and count(db, "refunds") == 1


def test_crash_right_after_approval_is_recoverable(monkeypatch):
    db, state, model = paused()

    def die(*args, **kwargs):
        raise SystemExit("process killed")

    with monkeypatch.context() as m:
        m.setattr(agent, "run", die)
        with pytest.raises(SystemExit):
            decide(db, "r1", "lead", True, state["pending"]["digest"], model)
    state = run(db, load(db, "r1"), model)                  # a new worker picks it up
    assert state["status"] == "done" and count(db, "refunds") == 1


def test_unsupported_claim_is_caught():
    db, state, model = start("Your order has been cancelled.")
    assert unsupported_claim(run(db, state, model)) == ["cancel_order"]


def test_approval_tool_never_runs_when_the_precheck_fails():
    """The check can fail now and pass a moment later: the tool must still not run without a yes."""
    calls = []

    def fails_once(ctx, args):
        calls.append(1)
        if len(calls) == 1:
            raise ToolError("not delivered yet")

    db, state, model = start(call("request_refund", **REFUND), "No.")
    tools = dict(TOOLS, request_refund=replace(TOOLS["request_refund"], precheck=fails_once))
    state = run(db, state, model, tools)
    assert count(db, "refunds") == 0 and state["trace"][0]["result"] == {"error": "not delivered yet"}


@pytest.mark.parametrize("answer", ["false", "no", 1, None])
def test_only_a_real_boolean_is_a_decision(answer):
    db, state, model = paused()
    with pytest.raises(TypeError):
        decide(db, "r1", "lead", answer, state["pending"]["digest"], model)
    assert count(db, "refunds") == 0


def test_a_slow_second_reviewer_cannot_overwrite_the_run():
    """Reviewer 2 read the run before reviewer 1 decided. By now it waits for a SECOND approval."""
    db, state, model = start(call("request_refund", **REFUND | {"amount_inr": 100}),
                             call("request_refund", **REFUND | {"amount_inr": 200}), "Done.")
    state = run(db, state, model)
    digest, stale = state["pending"]["digest"], json.dumps(state)
    second = decide(db, "r1", "lead", True, digest, model)["pending"]["digest"]

    class Stale:                                             # reviewer 2 sees the old row
        def execute(self, sql, params=()):
            if sql.startswith("SELECT state"):
                return db.execute("SELECT ?", (stale,))
            return db.execute(sql, params)

    with pytest.raises(ValueError):
        decide(Stale(), "r1", "lead2", False, digest, model)
    assert load(db, "r1")["pending"]["digest"] == second and count(db, "refunds") == 1


def test_a_reused_key_never_reports_a_refund_that_was_not_paid():
    db = make_db()
    args = RefundArgs(order_id="O-1001", amount_inr=100, reason="x")
    TOOLS["request_refund"].fn(Ctx(db, "C1", "k1"), args)
    for ctx, wanted in [(Ctx(db, "C2", "k1"), args),                       # another customer
                        (Ctx(db, "C1", "k1"), args.model_copy(update={"amount_inr": 200}))]:
        with pytest.raises(ToolError):
            TOOLS["request_refund"].fn(ctx, wanted)
    assert count(db, "refunds") == 1


def test_two_workers_cannot_refund_more_than_the_total(tmp_path):
    path = str(tmp_path / "shop.db")
    make_db(path).close()
    gate, outcomes = threading.Barrier(8), []

    def worker(i):
        db = make_db(path)                                   # its own connection, like a real worker
        gate.wait()
        try:
            TOOLS["request_refund"].fn(Ctx(db, "C1", f"k{i}"), RefundArgs(order_id="O-1001", amount_inr=1000,
                                                                          reason="x"))
            outcomes.append("paid")
        except ToolError:
            outcomes.append("refused")

    threads = [threading.Thread(target=worker, args=(i,)) for i in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()
    assert sorted(outcomes) == ["paid"] + ["refused"] * 7 and count(make_db(path), "refunds") == 1

