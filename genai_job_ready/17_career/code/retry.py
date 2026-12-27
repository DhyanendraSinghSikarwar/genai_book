"""Retry with exponential backoff, full jitter, Retry-After and a total deadline."""
import random
import time


class Retryable(Exception):
    """Raise for 429, 5xx and timeouts. Do not raise it for 400 or 401."""
    def __init__(self, message: str = "", retry_after: float | None = None):
        super().__init__(message)
        self.retry_after = retry_after


def call_with_retry(fn, *, attempts=5, base=0.5, cap=20.0, deadline=60.0,
                    sleep=time.sleep, clock=time.monotonic, rand=random.random):
    if attempts < 1:
        raise ValueError("attempts must be at least 1")
    start = clock()
    for attempt in range(attempts):
        try:
            return fn()
        except Retryable as err:
            if attempt == attempts - 1:
                raise
            delay = rand() * min(cap, base * 2 ** attempt)  # full jitter
            if err.retry_after is not None:
                delay = max(delay, err.retry_after)         # the server knows better
            if clock() - start + delay > deadline:
                raise
            sleep(delay)
