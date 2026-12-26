import asyncio
import random

import pytest

from core import AuthError, BadRequest, RateLimited, Timeout, Unavailable, Usage, cost_usd
from providers import FakeProvider
from resilience import CircuitBreaker, Router, TokenBucket, full_jitter, with_retries


class Clock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


run = asyncio.run


async def no_sleep(_):
    pass


def test_full_jitter_stays_in_window():
    rng = random.Random(0)
    for attempt, top in ((1, 0.5), (2, 1.0), (3, 2.0), (10, 8.0)):
        assert all(0 <= full_jitter(attempt, rng=rng) <= top for _ in range(200))


def test_retries_then_succeeds_and_honours_retry_after():
    slept = []

    async def sleep(s):
        slept.append(s)
    fake = FakeProvider([RateLimited("slow down", retry_after=7), Unavailable("x"), "fine"])
    reply = run(with_retries(lambda: fake.complete(None), sleep=sleep))
    assert reply.text == "fine" and fake.calls == 3 and slept[0] == 7


def test_bad_request_is_not_retried():
    fake = FakeProvider([BadRequest("bad schema")])
    with pytest.raises(BadRequest):
        run(with_retries(lambda: fake.complete(None), sleep=no_sleep))
    assert fake.calls == 1


def test_no_retry_when_the_wait_breaks_the_deadline():
    fake = FakeProvider([RateLimited("x", retry_after=60), "fine"])
    with pytest.raises(RateLimited):
        run(with_retries(lambda: fake.complete(None), deadline=10, clock=Clock(), sleep=no_sleep))
    assert fake.calls == 1


def test_per_try_timeout():
    fake = FakeProvider(delay=1)
    with pytest.raises(Timeout):
        run(with_retries(lambda: fake.complete(None), attempts=2, per_try_s=0.01, sleep=no_sleep))


def test_token_bucket():
    clock = Clock()
    b = TokenBucket(rate=2, capacity=4, clock=clock)
    assert [b.try_acquire() for _ in range(4)] == [0, 0, 0, 0]
    assert b.try_acquire() == 0.5
    clock.now = 0.5
    assert b.try_acquire() == 0
    clock.now = 100
    assert b.try_acquire(4) == 0 and b.try_acquire() > 0     # never holds more than capacity
    with pytest.raises(ValueError):
        b.try_acquire(5)


def test_token_bucket_settle():
    b = TokenBucket(rate=1, capacity=100, clock=Clock())
    assert b.try_acquire(80) == 0
    b.settle(estimated=80, actual=20)
    assert b.tokens == 80


def test_breaker_cycle():
    clock = Clock()
    b = CircuitBreaker(threshold=2, cooldown=10, clock=clock)
    b.failure(), b.failure()
    assert b.state == "open" and not b.allow()
    clock.now = 10
    assert b.state == "half-open" and b.allow() and not b.allow()   # one probe only
    b.failure()
    assert b.state == "open"
    clock.now = 20
    assert b.allow()
    b.success()
    assert b.state == "closed"


def test_router_fails_over_and_skips_open_provider():
    first = FakeProvider([Unavailable("down")], name="a")
    second = FakeProvider(["from b"], name="b")
    r = Router([first, second], {"a": CircuitBreaker(threshold=2), "b": CircuitBreaker()},
               attempts=2, sleep=no_sleep)
    for _ in range(4):
        assert run(r.complete(None)).provider == "b"
    assert first.calls == 4            # 2 requests x 2 attempts, then the breaker stops calls
    assert r.available() == ["b"]


def test_router_does_not_fail_over_a_bad_request_but_does_for_auth():
    second = FakeProvider(["b"], name="b")
    r = Router([FakeProvider([BadRequest("x")], name="a"), second], sleep=no_sleep)
    with pytest.raises(BadRequest):
        run(r.complete(None))
    assert second.calls == 0
    r = Router([FakeProvider([AuthError("x")], name="a"), second], sleep=no_sleep)
    assert run(r.complete(None)).text == "b"


def test_stream_fails_over_only_before_first_token():
    class Half(FakeProvider):
        async def stream(self, request):
            yield "partial "
            raise Unavailable("cut")

    async def collect(router):
        return [x async for x in router.stream(None)]
    early = Router([FakeProvider([Unavailable("x")], name="a"), FakeProvider(["ok"], name="b")])
    assert run(collect(early))[0] == "ok "
    backup = FakeProvider(["ok"], name="b")
    with pytest.raises(Unavailable):
        run(collect(Router([Half(name="a"), backup])))
    assert backup.calls == 0


def test_cost():
    u = Usage(input_tokens=1000, output_tokens=500, cache_read_tokens=10_000)
    assert cost_usd("claude-sonnet-5-6", u) == pytest.approx(0.008)
    assert cost_usd("claude-sonnet-5-6", u, batch=True) == pytest.approx(0.004)
    assert cost_usd("unknown-model", u) is None


def test_passed_deadline_does_not_open_breakers():
    fake = FakeProvider(["ok"], name="a")
    r = Router([fake], {"a": CircuitBreaker(threshold=1)}, clock=Clock())
    with pytest.raises(Timeout):
        run(r.complete(None, deadline=-1))
    assert fake.calls == 0 and r.available() == ["a"]
