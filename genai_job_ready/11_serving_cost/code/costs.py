"""Cost per request, and self-host against API break-even.

API prices: Claude Sonnet 5.6 list price (USD per million tokens), read on 2026-12-27.
Everything about the workload and the GPU is an EXAMPLE. Replace it with your own numbers.
"""
from dataclasses import dataclass

PRICE = {"input": 2.00, "output": 10.00, "cache_write": 2.50, "cache_read": 0.10}
BATCH_FACTOR = 0.5
DAYS = 30


def api_cost(input_tokens, output_tokens, cached_tokens=0, hit_rate=0.0, batch=False):
    """Average USD per request. cached_tokens = the stable prefix; hit_rate = share of
    requests that read it; a miss pays the 5-minute cache write price."""
    fresh = input_tokens - cached_tokens
    prefix = cached_tokens * (hit_rate * PRICE["cache_read"] + (1 - hit_rate) * PRICE["cache_write"])
    total = (fresh * PRICE["input"] + prefix + output_tokens * PRICE["output"]) / 1e6
    return total * (BATCH_FACTOR if batch else 1)


@dataclass
class SelfHost:
    gpu_usd_per_hour: float = 2.00        # example
    replicas: int = 2                     # example: the minimum for availability
    output_tokens_per_s: float = 2_000.0  # example: MEASURE this by load test, per replica
    ops_usd_per_month: float = 4_000.0    # example: share of an engineer, logs, storage

    def monthly_fixed(self, replicas=None):
        return (replicas or self.replicas) * self.gpu_usd_per_hour * 24 * DAYS + self.ops_usd_per_month

    def capacity_per_day(self, output_tokens, utilisation=0.5):
        return int(self.replicas * self.output_tokens_per_s * utilisation * 86_400 / output_tokens)

    def cost_per_request(self, requests_per_day):
        return self.monthly_fixed() / (requests_per_day * DAYS)


def break_even_requests_per_day(host: SelfHost, api_usd_per_request: float):
    """Fixed monthly cost divided by what one request a day costs on the API per month."""
    return host.monthly_fixed() / (api_usd_per_request * DAYS)


if __name__ == "__main__":
    inp, out, prefix = 3_500, 350, 2_000  # example request
    plain = api_cost(inp, out)
    cached = api_cost(inp, out, prefix, hit_rate=0.9)
    print("API cost per request (example request: 3,500 in, 350 out)")
    for name, c in (("no caching", plain), ("2,000-token prefix cached, 90% hits", cached),
                    ("same, never hits", api_cost(inp, out, prefix, hit_rate=0.0)),
                    ("batch API, no caching", api_cost(inp, out, batch=True))):
        print(f"  {name:<38} USD {c:.5f}   USD {c * 10_000 * DAYS:>8,.0f} a month at 10,000 a day")

    host = SelfHost()
    cap = host.capacity_per_day(out)
    print(f"\nSelf-host fixed cost USD {host.monthly_fixed():,.0f} a month;"
          f" capacity at 50% average utilisation {cap:,} requests a day")
    for name, c in (("plain API", plain), ("cached API", cached)):
        be = break_even_requests_per_day(host, c)
        fits = "inside" if be <= cap else "OUTSIDE"
        print(f"  break-even against {name}: {be:,.0f} requests a day ({fits} capacity)")
    print("\nrequests/day  cached API USD/month  self-host USD/month")
    for n in (1_000, 10_000, 50_000, 200_000):
        need = max(host.replicas, -(-n * out // int(host.output_tokens_per_s * 0.5 * 86_400)))
        print(f"{n:>12,} {cached * n * DAYS:>21,.0f} {host.monthly_fixed(need):>20,.0f}")
