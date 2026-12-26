"""A small model comparison: quality, speed, and cost. Project P1 grows this."""
import statistics
import sys
import time

import torch

from models import MEDIUM, OTHER, SMALL, chat_ids, load

torch.set_num_threads(2)

TASKS = [  # (question, accepted answers in lower case)
    ("What is 17 + 26? Reply with the number only.", ["43"]),
    ("What is 12 * 12? Reply with the number only.", ["144"]),
    ("Classify the sentiment as positive or negative: 'The app keeps crashing.'", ["negative"]),
    ("Classify the sentiment as positive or negative: 'Delivery was quick, I love it.'", ["positive"]),
    ("Extract the city: 'I moved to Pune last June.' Reply with the city only.", ["pune"]),
    ("Extract the invoice number: 'Ref INV-2291, amount 400.' Reply with the number only.", ["inv-2291"]),
    ("What is the capital of Japan? One word.", ["tokyo"]),
    ("Which is larger, 9.11 or 9.9? Reply with the number only.", ["9.9"]),
    ("Translate to French: 'Thank you'. Reply with the translation only.", ["merci"]),
    ("A shirt costs 800 and has 25% off. What is the price? Number only.", ["600"]),
    ("Which team handles this: 'I was charged twice'? Options: billing, technical, sales.", ["billing"]),
    ("How many letters are in the word 'token'? Number only.", ["5"]),
]


def is_correct(answer, accepted):
    words = answer.lower().replace("'", " ").replace('"', " ").split()
    return any(a in [w.strip(".,!:;()*") for w in words] for a in accepted)


def wilson(k, n, z=1.96):
    p = k / n
    mid = p + z * z / (2 * n)
    half = z * (p * (1 - p) / n + z * z / (4 * n * n)) ** 0.5
    return (mid - half) / (1 + z * z / n), (mid + half) / (1 + z * z / n)


def run(name):
    tok, model = load(name)
    rows = []
    for question, accepted in TASKS:
        ids = chat_ids(tok, question)
        start = time.perf_counter()
        with torch.no_grad():
            out = model.generate(**ids, max_new_tokens=30, do_sample=False, pad_token_id=tok.eos_token_id)
        seconds = time.perf_counter() - start
        new = out[0][ids["input_ids"].shape[1]:]
        answer = tok.decode(new, skip_special_tokens=True).strip()
        rows.append(dict(ok=is_correct(answer, accepted), seconds=seconds, answer=answer,
                         tokens_in=ids["input_ids"].shape[1], tokens_out=len(new)))
    return rows


def api_cost(tokens_in, tokens_out, price_in, price_out):
    return (tokens_in * price_in + tokens_out * price_out) / 1_000_000


if __name__ == "__main__":
    print(f"{'model':36} {'correct':>8} {'95% interval':>13} {'p50 s':>6} {'max s':>6} {'tok/s':>6}")
    results = {}
    for name in (OTHER, SMALL, MEDIUM):
        load.cache_clear()                             # keep only one model in memory
        load(name)
        rows = results[name] = run(name)
        k = sum(r["ok"] for r in rows)
        low, high = wilson(k, len(rows))
        secs = [r["seconds"] for r in rows]
        print(f"{name:36} {k:>3}/{len(rows):<4} {low:6.2f}-{high:4.2f} {statistics.median(secs):6.2f} "
              f"{max(secs):6.2f} {sum(r['tokens_out'] for r in rows) / sum(secs):6.1f}")
    if "-v" in sys.argv:
        for name, rows in results.items():
            print("\n" + name)
            for (q, _), r in zip(TASKS, rows):
                print(f"  {'ok ' if r['ok'] else 'BAD'} {q[:40]!r} -> {r['answer'][:50]!r}")

    # API cost for an assumed workload (not measured): 1,000,000 requests of 2,000 in, 300 out.
    print("\nexample monthly cost in USD (list prices checked 2026-12-26, no caching or batch):")
    for model, pin, pout in [("claude-haiku-5-5", 0.10, 0.50), ("claude-sonnet-5-6", 2, 10),
                             ("claude-opus-5-6", 4, 20), ("gpt-6-luna", 0.10, 0.50),
                             ("gpt-6.2-sol", 2, 10)]:
        print(f"  {model:20} {api_cost(2000, 300, pin, pout) * 1_000_000:10,.0f}")
