"""Rate limit and idempotency shared by many server processes, using Redis.

Run:  redis-server --port 6390 --save '' &     then  python tool_redis.py
"""
import multiprocessing
import os
import time

import redis

URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6390/0")

# The whole read-refill-take step runs inside Redis, so two processes cannot interleave.
BUCKET = """
local rate, cap = tonumber(ARGV[1]), tonumber(ARGV[2])
local t = redis.call('TIME')
local now = t[1] + t[2] / 1000000
local v = redis.call('HMGET', KEYS[1], 'tokens', 'at')
local tokens = tonumber(v[1]) or cap
local at = tonumber(v[2]) or now
tokens = math.min(cap, tokens + (now - at) * rate)
local ok = 0
if tokens >= 1 then tokens = tokens - 1; ok = 1 end
redis.call('HSET', KEYS[1], 'tokens', tokens, 'at', now)
redis.call('EXPIRE', KEYS[1], math.ceil(cap / rate) + 1)
return ok
"""


def allow(r, client, rate=1.0, capacity=10):
    return r.eval(BUCKET, 1, f"bucket:{client}", rate, capacity) == 1


def claim(r, key, lease_s=120):
    """True only for the first caller: SET with NX (only if absent) and EX (expiry)."""
    return bool(r.set(f"idem:{key}", "running", nx=True, ex=lease_s))


def worker(_):
    r = redis.Redis.from_url(URL)
    return sum(allow(r, "acme", rate=0.001) for _ in range(20)), claim(r, "order-42")


if __name__ == "__main__":
    # Delete only our own keys. Never flush a database you may share.
    redis.Redis.from_url(URL).delete("bucket:acme", "idem:order-42")
    with multiprocessing.Pool(4) as pool:
        results = pool.map(worker, range(4))
    print("allowed across 4 processes (capacity 10, 80 tries):", sum(a for a, _ in results))
    print("processes that claimed the same idempotency key:", sum(c for _, c in results))
