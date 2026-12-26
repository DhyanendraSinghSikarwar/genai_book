"""Retries, rate limiting, circuit breaker, router. Clocks and sleeps are injectable for tests."""
import asyncio
import random
import time

from core import LLMError, Timeout, Unavailable


def full_jitter(attempt, base=0.5, cap=8.0, rng=random):
    """Delay before retry number `attempt` (1, 2, ...): uniform from 0 to the capped exponential."""
    return rng.uniform(0, min(cap, base * 2 ** (attempt - 1)))


async def with_retries(call, *, attempts=3, per_try_s=30.0, deadline=None,
                       sleep=asyncio.sleep, clock=time.monotonic, base=0.5, cap=8.0):
    """Run `await call()`. Retry only errors marked retry, and never past the deadline."""
    for attempt in range(1, attempts + 1):
        left = per_try_s if deadline is None else min(per_try_s, deadline - clock())
        if left <= 0:
            raise Timeout("deadline passed")
        try:
            try:
                async with asyncio.timeout(left):
                    return await call()
            except TimeoutError:
                raise Timeout(f"no reply in {left:.1f}s") from None
        except LLMError as err:
            if not err.retry or attempt == attempts:
                raise
            delay = err.retry_after if err.retry_after is not None else full_jitter(attempt, base, cap)
            if deadline is not None and clock() + delay >= deadline:
                raise             # waiting would break the caller's deadline
            await sleep(delay)


class TokenBucket:
    """Holds up to `capacity` tokens and refills at `rate` tokens per second."""

    def __init__(self, rate, capacity, clock=time.monotonic):
        self.rate, self.capacity, self.clock = rate, capacity, clock
        self.tokens, self.updated = float(capacity), clock()

    def _refill(self):
        now = self.clock()
        self.tokens = min(self.capacity, self.tokens + (now - self.updated) * self.rate)
        self.updated = now

    def try_acquire(self, n=1):
        """Return 0.0 if allowed, else seconds to wait. No await inside, so safe in one event loop."""
        if n > self.capacity:
            raise ValueError("request is larger than the bucket")
        self._refill()
        if self.tokens >= n:
            self.tokens -= n
            return 0.0
        return (n - self.tokens) / self.rate

    def settle(self, estimated, actual):
        """After the call: give back unused tokens, or charge the extra (may go negative)."""
        self._refill()
        self.tokens = min(self.capacity, self.tokens + estimated - actual)


class CircuitBreaker:
    """closed -> open after `threshold` failures in a row -> half-open: one probe after `cooldown`."""

    def __init__(self, threshold=5, cooldown=30.0, clock=time.monotonic):
        self.threshold, self.cooldown, self.clock = threshold, cooldown, clock
        self.failures, self.opened_at, self.probing = 0, None, False

    @property
    def state(self):
        if self.opened_at is None:
            return "closed"
        return "half-open" if self.clock() - self.opened_at >= self.cooldown else "open"

    def allow(self):
        state = self.state
        if state == "closed":
            return True
        if state == "half-open" and not self.probing:
            self.probing = True
            return True
        return False

    def success(self):
        self.failures, self.opened_at, self.probing = 0, None, False

    def failure(self):
        self.failures += 1
        if self.probing or self.failures >= self.threshold:
            self.opened_at = self.clock()
        self.probing = False

    def release(self):
        """The call was cancelled: we learned nothing, so let another call probe."""
        self.probing = False


class Router:
    """Try providers in order, one breaker each."""

    def __init__(self, providers, breakers=None, **retry):
        self.providers = providers
        self.breakers = breakers or {p.name: CircuitBreaker() for p in providers}
        self.retry = retry
        self.log = []             # (provider, outcome) pairs for monitoring and tests

    async def complete(self, request, deadline=None):
        problems = []
        clock = self.retry.get("clock", time.monotonic)
        for p in self.providers:
            if deadline is not None and clock() >= deadline:
                raise Timeout("deadline passed")     # do not blame providers we never called
            breaker = self.breakers[p.name]
            if not breaker.allow():
                problems.append(f"{p.name}: circuit open")
                continue
            try:
                reply = await with_retries(lambda: p.complete(request), deadline=deadline, **self.retry)
            except LLMError as err:
                self.log.append((p.name, type(err).__name__))
                if not err.failover:
                    breaker.success()      # it answered; the request was wrong
                    raise
                breaker.failure()
                problems.append(f"{p.name}: {type(err).__name__}")
                continue
            except BaseException:
                breaker.release()
                raise
            breaker.success()
            self.log.append((p.name, "ok"))
            return reply
        raise Unavailable("all providers failed: " + "; ".join(problems))

    async def stream(self, request):
        """Fail over only before the first item. After that the user has already seen text."""
        problems = []
        for p in self.providers:
            breaker = self.breakers[p.name]
            if not breaker.allow():
                problems.append(f"{p.name}: circuit open")
                continue
            started = False
            try:
                async for item in p.stream(request):
                    started = True
                    yield item
            except LLMError as err:
                breaker.failure() if err.failover else breaker.success()
                if started or not err.failover:
                    raise
                problems.append(f"{p.name}: {type(err).__name__}")
                continue
            except BaseException:
                breaker.release()
                raise
            breaker.success()
            return
        raise Unavailable("all providers failed: " + "; ".join(problems))

    def available(self):
        return [n for n, b in self.breakers.items() if b.state != "open"]
