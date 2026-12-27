"""Small load generator for any OpenAI-compatible streaming endpoint
(llama.cpp server, vLLM, SGLang, Ollama). Measures TTFT, TPOT, latency and throughput.

  python loadtest.py --url http://127.0.0.1:8080 --requests 16 --concurrency 4
  python loadtest.py --url http://127.0.0.1:8080 --requests 40 --rate 2     # open loop
"""
import argparse
import asyncio
import json
import random
import time

import httpx

TOPICS = ["refunds", "leave policy", "password reset", "travel claims", "laptop loss", "payroll dates",
          "gym benefit", "data retention", "remote work", "health cover", "expense cards", "onboarding"]


def prompt_for(i, prefix=""):
    return f"{prefix}Request {i}: write a short note about {TOPICS[i % len(TOPICS)]}."


async def one(client, args, i):
    body = {"model": args.model, "stream": True, "stream_options": {"include_usage": True},
            "messages": [{"role": "user", "content": prompt_for(i, args.prefix)}],
            "max_tokens": args.max_tokens, "temperature": 0, "ignore_eos": True}
    headers = {"Authorization": f"Bearer {args.api_key}"} if args.api_key else {}
    start, first, last, tokens, prompt_tokens = time.perf_counter(), None, None, 0, 0
    try:
        async with client.stream("POST", "/v1/chat/completions", json=body, headers=headers) as r:
            r.raise_for_status()
            async for line in r.aiter_lines():
                if not line.startswith("data: ") or line == "data: [DONE]":
                    continue
                event = json.loads(line[6:])
                if event.get("usage"):
                    tokens = event["usage"]["completion_tokens"]
                    prompt_tokens = event["usage"]["prompt_tokens"]
                for choice in event.get("choices", []):
                    delta = choice.get("delta", {})
                    if delta.get("content") or delta.get("reasoning_content"):
                        last = time.perf_counter()
                        first = first or last
    except httpx.HTTPError as error:
        return {"error": type(error).__name__}
    if first is None or tokens < 2:
        return {"error": "no output"}
    return {"ttft": first - start, "tpot": (last - first) / (tokens - 1), "latency": last - start,
            "tokens": tokens, "prompt_tokens": prompt_tokens}


def pct(values, p):
    """Nearest-rank percentile."""
    values = sorted(values)
    return values[max(0, -(-p * len(values) // 100) - 1)]


async def run(args):
    async with httpx.AsyncClient(base_url=args.url, timeout=args.timeout, trust_env=False) as client:
        start = time.perf_counter()
        if args.rate:  # open loop: requests arrive whether or not earlier ones have finished
            rng, tasks = random.Random(0), []
            for i in range(args.requests):
                tasks.append(asyncio.create_task(one(client, args, i)))
                await asyncio.sleep(rng.expovariate(args.rate))
            results = await asyncio.gather(*tasks)
        else:  # closed loop: a fixed number of users, each waits for its answer
            gate = asyncio.Semaphore(args.concurrency)

            async def limited(i):
                async with gate:
                    return await one(client, args, i)

            results = await asyncio.gather(*(limited(i) for i in range(args.requests)))
        wall = time.perf_counter() - start

    ok = [r for r in results if "error" not in r]
    summary = {"ok": len(ok), "errors": len(results) - len(ok), "wall_s": round(wall, 2)}
    if ok:
        summary["output_tok_per_s"] = round(sum(r["tokens"] for r in ok) / wall, 1)
        summary["requests_per_s"] = round(len(ok) / wall, 2)
        summary["prompt_tokens_avg"] = round(sum(r["prompt_tokens"] for r in ok) / len(ok))
        for key in ("ttft", "tpot", "latency"):
            for p in (50, 95):
                value = pct([r[key] for r in ok], p)
                summary[f"{key}_p{p}" + ("_ms" if key == "tpot" else "_s")] = round(
                    value * 1000 if key == "tpot" else value, 3 if key != "tpot" else 1)
    return summary


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8080")
    ap.add_argument("--model", default="local")
    ap.add_argument("--api-key", default="")
    ap.add_argument("--requests", type=int, default=16)
    ap.add_argument("--concurrency", type=int, default=1)
    ap.add_argument("--rate", type=float, default=0.0, help="requests per second (open loop)")
    ap.add_argument("--max-tokens", type=int, default=48)
    ap.add_argument("--prefix", default="", help="text put before every prompt")
    ap.add_argument("--timeout", type=float, default=300)
    print(json.dumps(asyncio.run(run(ap.parse_args()))))
