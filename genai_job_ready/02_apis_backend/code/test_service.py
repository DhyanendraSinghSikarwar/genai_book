import asyncio
import json
import logging
import time

import httpx
import pytest

from app import create_app
from core import Reply, ToolCall, Unavailable
from extract import ExtractionFailed, extract
from providers import FakeProvider
from resilience import Router
from store import Idempotency
from tools import agent

GOOD = json.dumps({"company": "Green Cafe", "date": "2026-03-14", "total": 12.5})
TEXT = "GREEN CAFE\n14/03/2026\nTOTAL 12.50"
KEY = {"X-API-Key": "k"}
run = asyncio.run


def client_for(app):
    return httpx.AsyncClient(transport=httpx.ASGITransport(app=app), base_url="http://test", headers=KEY)


def make(fake, **kw):
    kw.setdefault("burst", 100)
    return create_app(Router([fake], attempts=1), keys={"k": "me", "k2": "you"}, **kw)


def test_repair_loop_fixes_bad_reply():
    fake = FakeProvider(['Sure! here: {"company": "Green Cafe"}', GOOD])
    out = run(extract(fake, TEXT))
    assert out["attempts"] == 2 and out["warnings"] == []
    repair = fake.requests[1].messages
    assert len(repair) == 3 and "total: Field required" in repair[2]["content"]


def test_repair_gives_up_and_refusal_is_not_retried():
    fake = FakeProvider(["no json"])
    with pytest.raises(ExtractionFailed):
        run(extract(fake, TEXT, repairs=2))
    assert fake.calls == 3
    fake = FakeProvider([Reply("", "refusal", "fake-1")])
    with pytest.raises(ExtractionFailed):
        run(extract(fake, TEXT))
    assert fake.calls == 1


def test_valid_but_wrong_value_is_flagged():
    fake = FakeProvider([json.dumps({"company": "Acme", "date": None, "total": 99})])
    assert len(run(extract(fake, TEXT))["warnings"]) == 2


def test_auth_rate_limit_and_bad_input():
    async def go():
        async with client_for(make(FakeProvider([GOOD]), burst=2, rate=0.01)) as c:
            no = await c.post("/extract", json={"text": TEXT}, headers={"X-API-Key": "no"})
            assert no.status_code == 401
            codes = [(await c.post("/extract", json={"text": TEXT})) for _ in range(3)]
            assert [r.status_code for r in codes] == [200, 200, 429]
            assert int(codes[2].headers["retry-after"]) >= 1
            other = await c.post("/extract", json={"text": ""}, headers={"X-API-Key": "k2"})
            assert other.status_code == 422
    run(go())


def test_idempotency_replay_mismatch_and_concurrency():
    fake = FakeProvider([GOOD], delay=0.05)

    async def go():
        async with client_for(make(fake)) as c:
            h = {"Idempotency-Key": "abc"}
            a, b = await asyncio.gather(c.post("/extract", json={"text": TEXT}, headers=h),
                                        c.post("/extract", json={"text": TEXT}, headers=h))
            assert sorted([a.status_code, b.status_code]) == [200, 409]
            again = await c.post("/extract", json={"text": TEXT}, headers=h)
            assert again.headers["idempotent-replay"] == "true" and fake.calls == 1
            assert (await c.post("/extract", json={"text": "other"}, headers=h)).status_code == 422
    run(go())


def test_failed_request_can_be_retried_with_same_key():
    fake = FakeProvider([Unavailable("down"), GOOD])

    async def go():
        async with client_for(make(fake)) as c:
            h = {"Idempotency-Key": "abc"}
            assert (await c.post("/extract", json={"text": TEXT}, headers=h)).status_code == 503
            assert (await c.post("/extract", json={"text": TEXT}, headers=h)).status_code == 200
    run(go())


def test_stale_lease_is_taken_over():
    now = [0.0]
    s = Idempotency(lease_s=10, clock=lambda: now[0])
    assert s.begin("c", "k", "x")[0] == "new"
    assert s.begin("c", "k", "x")[0] == "busy"
    now[0] = 11
    assert s.begin("c", "k", "x")[0] == "new"
    assert s.begin("c", "k", "x")[0] == "busy"


def test_queue_full_returns_503():
    async def go():
        async with client_for(make(FakeProvider([GOOD], delay=0.1), slots=1, max_waiting=1)) as c:
            rs = await asyncio.gather(*(c.post("/extract", json={"text": TEXT}) for _ in range(4)))
            assert sorted(r.status_code for r in rs) == [200, 200, 503, 503]
    run(go())


def test_total_budget_returns_503():
    async def go():
        async with client_for(make(FakeProvider([GOOD], delay=1), budget_s=0.05)) as c:
            assert (await c.post("/extract", json={"text": TEXT})).status_code == 503
    run(go())


def test_logs_contain_no_receipt_text_or_key(caplog):
    caplog.set_level(logging.INFO, logger="service")

    async def go():
        async with client_for(make(FakeProvider([GOOD]))) as c:
            await c.post("/extract", json={"text": TEXT})
    run(go())
    assert "extract id=" in caplog.text and "client=me" in caplog.text
    assert "GREEN CAFE" not in caplog.text


def test_sse_and_error_inside_stream(serve):
    ok = serve(make(FakeProvider(["a b"])))
    r = httpx.post(ok + "/stream", json={"text": "hi"}, headers=KEY)
    assert r.headers["content-type"].startswith("text/event-stream")
    assert r.text.count("event: token") == 2 and "event: done" in r.text
    bad = serve(make(FakeProvider([Unavailable("x")])))
    r = httpx.post(bad + "/stream", json={"text": "hi"}, headers=KEY)
    assert r.status_code == 200 and "event: error" in r.text


def test_client_disconnect_cancels_the_provider(serve):
    fake = FakeProvider(["word " * 500], delay=0.02)
    url = serve(make(fake))
    with httpx.stream("POST", url + "/stream", json={"text": "hi"}, headers=KEY) as r:
        next(r.iter_lines())
    for _ in range(100):
        if fake.cancelled:
            break
        time.sleep(0.02)
    assert fake.cancelled == 1


def test_tool_loop_and_errors():
    def call(name, args):
        return Reply("", "tool_use", "fake-1", tool_calls=[ToolCall("t1", name, args)])
    fake = FakeProvider([call("order_status", {"order_id": "A-1"}), "It shipped."])
    out = run(agent(fake, "Where is A-1?"))
    assert out["answer"] == "It shipped." and out["turns"] == 2
    fake = FakeProvider([call("delete_all", {}), "cannot"])
    run(agent(fake, "x"))
    assert fake.requests[1].messages[-1]["results"][0]["is_error"]
    fake = FakeProvider([call("order_status", {"order_id": "A-1"})])
    assert run(agent(fake, "x"))["stop"] == "repeating"


def test_timeout_returns_at_once_but_keeps_the_model_lock():
    from core import Request
    from providers import LocalProvider

    class Slow(LocalProvider):
        def __init__(self):               # no model: only the locking behaviour is under test
            self.lock = asyncio.Lock()

        def _generate(self, request):
            time.sleep(0.3)
            return "done"

    async def go():
        p, start = Slow(), time.perf_counter()
        with pytest.raises(TimeoutError):
            await asyncio.wait_for(p.complete(Request([])), 0.05)
        assert time.perf_counter() - start < 0.2 and p.lock.locked()
        assert await p.complete(Request([])) == "done"      # waits for the first thread to end
    run(go())


def test_stream_is_refused_when_the_queue_is_full(serve):
    url = serve(make(FakeProvider(["a b"], delay=0.3), slots=1, max_waiting=0))

    with httpx.stream("POST", url + "/stream", json={"text": "hi"}, headers=KEY) as first:
        lines = first.iter_lines()                       # keep it: closing it disconnects
        next(lines)                                      # the first stream now holds the slot
        second = httpx.post(url + "/stream", json={"text": "hi"}, headers=KEY)
        assert first.status_code == 200 and second.status_code == 503


def test_no_configured_keys_means_no_access(monkeypatch):
    monkeypatch.delenv("APP_KEYS", raising=False)

    async def go():
        async with client_for(create_app(Router([FakeProvider([GOOD])]))) as c:
            r = await c.post("/extract", json={"text": TEXT}, headers={"X-API-Key": "dev-key"})
            assert r.status_code == 401
    run(go())


def test_substring_of_a_number_is_not_grounded():
    fake = FakeProvider([json.dumps({"company": "Green Cafe", "date": None, "total": 2.5})])
    assert run(extract(fake, TEXT))["warnings"] == ["total is not printed on the receipt"]


def test_tool_crash_becomes_a_safe_error_result():
    async def boom(args):
        raise RuntimeError("password=hunter2")
    fake = FakeProvider([Reply("", "tool_use", "fake-1", tool_calls=[ToolCall("t1", "boom", {"order_id": "A-1"})]),
                         "sorry"])
    from tools import OrderArgs
    run(agent(fake, "x", tools={"boom": (boom, OrderArgs, "fails")}))
    result = fake.requests[1].messages[-1]["results"][0]
    assert result["is_error"] and "hunter2" not in result["output"]
