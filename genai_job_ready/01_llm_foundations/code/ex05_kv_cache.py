"""Generate with and without a KV cache, and time both."""
import time

import torch

from models import SMALL, load

torch.set_num_threads(2)


@torch.no_grad()
def generate(model, ids, new_tokens, use_cache):
    """Greedy decoding written by hand. Returns the tokens and seconds taken."""
    out, past, step_input = ids, None, ids
    start = time.perf_counter()
    for _ in range(new_tokens):
        result = model(step_input, cache=past, use_cache=use_cache)
        token = result.logits[:, -1].argmax(-1, keepdim=True)
        out = torch.cat([out, token], dim=1)
        if use_cache:
            past, step_input = result.cache, token   # feed only the new token
        else:
            step_input = out                                    # feed everything again
    return out[0, ids.shape[1]:].tolist(), time.perf_counter() - start


def cache_bytes(config, tokens, bytes_per_number=4):
    head = getattr(config, "head_dim", None) or config.hidden_size // config.num_attention_heads
    kv_heads = getattr(config, "num_key_value_heads", None) or config.num_attention_heads
    return 2 * config.num_hidden_layers * kv_heads * head * tokens * bytes_per_number


if __name__ == "__main__":
    tok, model = load(SMALL)
    text = "Explain in detail how a bank processes a home loan application. "
    new = 16
    print(f"model {SMALL}, {new} new tokens, CPU, 2 threads, median of 3 runs")
    print(f"{'prompt':>6} {'no cache s':>11} {'cache s':>8} {'speed-up':>9} {'same output':>12}")
    for repeats in (2, 16, 64):
        ids = tok(text * repeats, return_tensors="pt")["input_ids"]
        generate(model, ids, 2, True)                   # warm up
        slow = [generate(model, ids, new, False) for _ in range(3)]
        fast = [generate(model, ids, new, True) for _ in range(3)]
        s = sorted(t for _, t in slow)[1]
        f = sorted(t for _, t in fast)[1]
        print(f"{ids.shape[1]:6d} {s:11.2f} {f:8.2f} {s / f:8.1f}x {str(slow[0][0] == fast[0][0]):>12}")

    c = model.config
    print(f"\nlayers {c.num_hidden_layers}, heads {c.num_attention_heads}, key/value heads "
          f"{c.num_key_value_heads}")
    for n in (1_000, 32_000):
        print(f"KV cache for {n:>6} tokens: {cache_bytes(c, n) / 1e6:7.1f} MB in float32")
    ids = tok(text * 4, return_tensors="pt")["input_ids"]
    with torch.no_grad():
        layer = model(ids, use_cache=True).cache.layers[0]
    print("layer 0 keys shape (batch, kv heads, tokens, head size):", tuple(layer.keys.shape))
