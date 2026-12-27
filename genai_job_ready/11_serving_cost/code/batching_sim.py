"""SIMULATION (not a benchmark) of static and continuous batching, and of KV memory reservation.

Assumed cost of one engine step: 20 ms fixed + 1 ms per running sequence + 0.05 ms per
prompt token prefilled in that step. Change these and the numbers change; the shape stays.
"""
import random

FIXED, PER_SEQ, PER_PROMPT_TOKEN = 0.020, 0.001, 0.00005


def workload(n=200, rate=8.0, seed=7):
    rng, t, reqs = random.Random(seed), 0.0, []
    for _ in range(n):
        t += rng.expovariate(rate)  # random (Poisson) arrivals
        out = rng.randint(400, 800) if rng.random() < 0.1 else rng.randint(20, 120)
        reqs.append({"arrive": t, "prompt": rng.randint(100, 1000), "out": out})
    return reqs


def simulate(reqs, max_batch, continuous):
    queue, running, now, done = [dict(r) for r in reqs], [], 0.0, []
    while queue or running:
        new = []
        if continuous or not running:  # static: admit only when the whole batch is finished
            while queue and queue[0]["arrive"] <= now and len(running) < max_batch:
                r = queue.pop(0)
                r["left"] = r["out"]
                running.append(r)
                new.append(r)
        if not running:
            now = queue[0]["arrive"]
            continue
        now += FIXED + PER_SEQ * len(running) + PER_PROMPT_TOKEN * sum(r["prompt"] for r in new)
        for r in list(running):
            r.setdefault("first", now)
            r["left"] -= 1
            if r["left"] <= 0:
                r["end"] = now
                running.remove(r)
                done.append(r)
    return done, now


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(p / 100 * len(xs)))]


def slots_that_fit(capacity, reqs, block=16, max_len=4096):
    """How many requests fit at once: reserve max_len each, or only the blocks used."""
    used, paged = 0, 0
    for r in reqs:
        need = -(-(r["prompt"] + r["out"]) // block) * block
        if used + need > capacity:
            break
        used, paged = used + need, paged + 1
    return capacity // max_len, paged


if __name__ == "__main__":
    reqs = workload()
    tokens = sum(r["out"] for r in reqs)
    print(f"{len(reqs)} requests, {tokens:,} output tokens, batch limit 16")
    print(f"{'policy':<12} {'finish s':>9} {'out tok/s':>10} {'TTFT p50':>9} {'TTFT p95':>9} {'latency p95':>12}")
    for name, continuous in (("static", False), ("continuous", True)):
        done, end = simulate(reqs, 16, continuous)
        ttft = [r["first"] - r["arrive"] for r in done]
        lat = [r["end"] - r["arrive"] for r in done]
        print(f"{name:<12} {end:>9.1f} {tokens / end:>10.0f} {pct(ttft, 50):>9.2f} {pct(ttft, 95):>9.2f} {pct(lat, 95):>12.2f}")
    contiguous, paged = slots_that_fit(131_072, reqs)
    print(f"\nKV pool of 131,072 tokens: reserve 4,096 per request -> {contiguous} requests;"
          f" 16-token blocks, final lengths -> {paged} requests")
