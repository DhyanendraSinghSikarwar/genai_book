"""Prefix caching seen from inside a model, the cost arithmetic, and why a semantic cache is risky."""
import copy
import time

import numpy as np

from common import model, tokenizer

PREFIX = "You are a support assistant. Policy:\n" + "Refunds are paid within five working days of pickup. " * 80


def prefix_cache_demo(questions):
    import torch
    from transformers import DynamicCache
    tok, llm = model()
    encode = lambda text: tok(text, return_tensors="pt").input_ids
    prefix = encode(PREFIX)
    with torch.no_grad():
        start = time.time()
        cache = llm(prefix, cache=DynamicCache(), use_cache=True).cache
        print(f"prefix: {prefix.shape[1]} tokens, processed once in {time.time() - start:.2f} s")
        for q in questions:
            ids = torch.cat([prefix, encode("\nQuestion: " + q)], dim=1)
            start = time.time()
            cold = llm(ids, use_cache=True).logits[0, -1]
            cold_s = time.time() - start
            reuse = copy.deepcopy(cache)  # the cache is extended in place, so copy it
            start = time.time()
            warm = llm(ids[:, prefix.shape[1]:], cache=reuse, use_cache=True).logits[0, -1]
            warm_s = time.time() - start
            print(f"  cold {cold_s:.2f} s, cached {warm_s:.3f} s, same next token: {bool(cold.argmax() == warm.argmax())}")


def input_cost(prefix, rest, calls, price=2.0, write=1.25, read=0.05):
    """USD for input only. price is per million tokens; write and read are multipliers of it.
    Assumes one write, then every later call hits."""
    plain = calls * (prefix + rest) * price / 1e6
    cached = (prefix * write + prefix * read * (calls - 1) + rest * calls) * price / 1e6
    return round(plain, 4), round(cached, 4)


def semantic_cache_demo(threshold=0.85):
    from sentence_transformers import SentenceTransformer
    encoder = SentenceTransformer("BAAI/bge-small-en-v1.5")
    cached = "how do I cancel my order"
    for q in ["how can I cancel my order?", "how do I cancel my subscription", "how do I not cancel my order",
              "how do I cancel my order 4471", "I want to stop a purchase I made"]:
        a, b = encoder.encode([cached, q], normalize_embeddings=True)
        score = float(np.dot(a, b))
        print(f"  {score:.3f} {'HIT ' if score >= threshold else 'miss'} {q}")


if __name__ == "__main__":
    print("local tokens in prefix:", len(tokenizer()(PREFIX)["input_ids"]))
    prefix_cache_demo(["When is my refund paid?", "Who picks up the item?"])
    print("cost (no cache, cache) 1 call:", input_cost(5000, 200, 1))
    print("cost (no cache, cache) 1000 calls:", input_cost(5000, 200, 1000))
    print("semantic cache for 'how do I cancel my order', threshold 0.85")
    semantic_cache_demo()
