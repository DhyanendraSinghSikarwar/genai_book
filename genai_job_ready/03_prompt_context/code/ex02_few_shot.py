"""Zero-shot, label descriptions, static few-shot and nearest-neighbour few-shot on the same cases."""
import math
import random
import sys
import time

import numpy as np

from common import chat, count_tokens, intents, parse_label, splits
from ex01_prompt_parts import build_messages

LABELS = intents()
POOL, DEV, TEST = splits()
DESCRIPTIONS = {"contact_customer_service": "how or when to reach support", "contact_human_agent": "wants a person",
                "check_cancellation_fee": "asks about the fee for cancelling", "delivery_period": "when it will arrive",
                "delivery_options": "which shipping methods exist", "switch_account": "change account type or tier",
                "edit_account": "change account details", "review": "wants to leave feedback",
                "complaint": "wants to complain"}
STATIC = [(next(r["instruction"] for r in POOL if r["intent"] == i), i) for i in
          ("cancel_order", "contact_human_agent", "delivery_period", "switch_account", "complaint")]


def nearest_examples(rows, k=5):
    bank = random.Random(2).sample(POOL, 2700)  # embedding all 26,000 rows is slow on a CPU
    from sentence_transformers import SentenceTransformer
    encoder = SentenceTransformer("BAAI/bge-small-en-v1.5")
    pool = encoder.encode([r["instruction"] for r in bank], normalize_embeddings=True, batch_size=256)
    queries = encoder.encode([r["instruction"] for r in rows], normalize_embeddings=True)
    for q in queries:
        top = np.argsort(pool @ q)[::-1][:k]
        yield [(bank[i]["instruction"], bank[i]["intent"]) for i in top[::-1]]  # closest last


def described(messages):
    extra = "\nMeanings: " + "; ".join(f"{k} = {v}" for k, v in DESCRIPTIONS.items())
    messages[0] = {"role": "system", "content": messages[0]["content"] + extra}
    return messages


def run(name, rows):
    neighbours = list(nearest_examples(rows)) if name == "nearest" else None
    correct, unreadable, tokens, start = [], 0, 0, time.time()
    for n, row in enumerate(rows):
        examples = STATIC if name == "static" else neighbours[n] if name == "nearest" else ()
        messages = build_messages(row["instruction"], LABELS, examples=examples)
        if name == "described":
            messages = described(messages)
        tokens += sum(count_tokens(m["content"]) for m in messages)
        label = parse_label(chat(messages, max_new_tokens=12), LABELS)
        unreadable += label is None
        correct.append(label == row["intent"])
    return {"name": name, "correct": correct, "unreadable": unreadable,
            "tokens": tokens / len(rows), "seconds": (time.time() - start) / len(rows)}


def mcnemar(old, new):
    worse = sum(a and not b for a, b in zip(old, new))
    better = sum(b and not a for a, b in zip(old, new))
    n = worse + better
    p = min(1.0, 2 * sum(math.comb(n, i) for i in range(min(worse, better) + 1)) / 2**n) if n else 1.0
    return better, worse, p


def report(results):
    for r in results:
        line = (f"{r['name']:10s} accuracy {sum(r['correct'])}/{len(r['correct'])} = {np.mean(r['correct']):.3f}  "
                f"unreadable {r['unreadable']}  ~{r['tokens']:.0f} content tokens  {r['seconds']:.1f} s/case")
        if r is not results[0]:
            better, worse, p = mcnemar(results[0]["correct"], r["correct"])
            line += f"  vs zero: +{better} -{worse} p={p:.3f}"
        print(line)


if __name__ == "__main__":
    rows = TEST if "--test" in sys.argv else DEV
    names = [a for a in sys.argv[1:] if a != "--test"] or ["zero", "described", "static", "nearest"]
    print("split:", "test" if rows is TEST else "dev", len(rows), "cases,", len(LABELS), "intents")
    results = []
    for name in names:
        results.append(run(name, rows))
        report(results[:1] + results[1:][-1:])  # the baseline and the newest condition
        print(flush=True)
    print("summary")
    report(results)
