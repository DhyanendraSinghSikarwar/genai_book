"""Simulation: 100 clients fail together; the server then accepts 10 calls per 0.1 s slot."""
import random
from collections import Counter

from resilience import full_jitter


def simulate(delay, clients=100, per_slot=10, slot=0.1, seed=0):
    rng = random.Random(seed)
    waiting = [(delay(1, rng), 1) for _ in range(clients)]       # (time of next try, attempt)
    used, calls, finished = Counter(), 0, 0.0
    while waiting:
        waiting.sort()
        now, attempt = waiting.pop(0)
        calls += 1
        key = int(now / slot)
        if used[key] < per_slot:
            used[key] += 1
            finished = max(finished, now)
        else:
            waiting.append((now + delay(attempt + 1, rng), attempt + 1))
    return calls, finished


def no_jitter(attempt, rng):
    return min(8.0, 0.5 * 2 ** (attempt - 1))


def jitter(attempt, rng):
    return full_jitter(attempt, rng=rng)


if __name__ == "__main__":
    for name, fn in (("no jitter", no_jitter), ("full jitter", jitter)):
        calls, done = simulate(fn)
        print(f"{name:12} calls {calls:4d}   last success after {done:5.1f} s")
