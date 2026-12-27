"""A very small model gateway: exact response cache, routing and fallback.

Run two llama.cpp servers (ports 8081 small, 8082 larger), then: python gateway.py

A teaching sketch, not a secure gateway: it has no authentication or quotas. `tenant` must be
taken from the caller's verified identity, never from a field the caller can set.
"""
import hashlib
import json
import time

import httpx

BACKENDS = {"small": "http://127.0.0.1:8081", "large": "http://127.0.0.1:8082"}


class Gateway:
    def __init__(self, backends, ttl_s=300, version="v1", max_entries=1000):
        self.backends, self.ttl, self.cache, self.log = backends, ttl_s, {}, []
        self.version, self.max_entries = version, max_entries  # bump version on a new model or prompt
        self.client = httpx.Client(timeout=120, trust_env=False)

    def route(self, task):
        """A rule router: the cheapest kind. Order = preference, the rest are fallbacks."""
        return ["small", "large"] if task in {"classify", "extract"} else ["large", "small"]

    def key(self, tenant, task, body):
        # tenant, model/prompt version and every setting that changes the answer go in the key
        parts = [tenant, self.version, task, body]
        return hashlib.sha256(json.dumps(parts, sort_keys=True).encode()).hexdigest()

    def chat(self, tenant, task, text, max_tokens=24):
        if not tenant:
            raise ValueError("no tenant: refuse rather than share a cache entry")
        body = {"messages": [{"role": "user", "content": text}], "max_tokens": max_tokens,
                "temperature": 0}
        key, start = self.key(tenant, task, body), time.perf_counter()
        hit = self.cache.get(key)
        if hit and time.time() - hit[0] < self.ttl:
            return self._done(tenant, task, "cache", hit[1], start)
        for name in self.route(task):
            try:
                r = self.client.post(self.backends[name] + "/v1/chat/completions", json=body)
                r.raise_for_status()
            except httpx.HTTPStatusError as error:
                if error.response.status_code == 429 or error.response.status_code >= 500:
                    continue  # busy or broken: try the next backend
                raise  # a bad request or a refused key fails everywhere: do not retry it
            except httpx.TransportError:
                continue  # unreachable or timed out: fallback
            answer = r.json()["choices"][0]["message"]["content"]
            self.cache[key] = (time.time(), answer)
            if len(self.cache) > self.max_entries:
                self.cache.pop(next(iter(self.cache)))  # drop the oldest: memory stays bounded
            return self._done(tenant, task, name, answer, start)
        raise RuntimeError("no backend available")

    def _done(self, tenant, task, served_by, answer, start):
        entry = {"tenant": tenant, "task": task, "served_by": served_by,
                 "ms": round((time.perf_counter() - start) * 1000, 1)}
        self.log.append(entry)
        return answer, entry


if __name__ == "__main__":
    gw = Gateway(BACKENDS)
    question = "Is this a billing or a login problem? I was charged twice."
    for tenant in ("acme", "acme", "globex"):
        answer, entry = gw.chat(tenant, "classify", question)
        print(entry, "->", answer.splitlines()[0][:60])
    print(gw.chat("acme", "write", "Write one line welcoming a new employee.")[1])
    dead = Gateway({"small": "http://127.0.0.1:1", "large": BACKENDS["large"]})
    print("small backend down:", dead.chat("acme", "classify", question)[1])
