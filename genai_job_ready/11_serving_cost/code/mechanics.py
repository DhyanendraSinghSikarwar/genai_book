"""Prefill, decode, the KV cache and batching, measured with a real 360M model on CPU."""
import statistics
import time

import torch
from transformers import AutoModelForCausalLM, AutoTokenizer, DynamicCache

NAME = "HuggingFaceTB/SmolLM2-360M-Instruct"
torch.set_num_threads(2)  # more threads than free cores makes CPU timings far worse
tok = AutoTokenizer.from_pretrained(NAME)
model = AutoModelForCausalLM.from_pretrained(NAME, dtype=torch.float32).eval()


def ids_of(length, batch=1):
    words = tok("Serving a language model has two phases, reading and writing. " * 200,
                return_tensors="pt").input_ids[0]
    return words[:length].repeat(batch, 1)


@torch.inference_mode()
def run(prompt, new_tokens, use_cache=True):
    """Greedy loop. Returns (prefill seconds, list of per-step decode seconds)."""
    start = time.perf_counter()
    out = model(prompt, use_cache=use_cache)
    prefill = time.perf_counter() - start
    cache, ids, steps = out.past_key_values, prompt, []
    for _ in range(new_tokens - 1):
        nxt = out.logits[:, -1].argmax(-1, keepdim=True)
        ids = torch.cat([ids, nxt], dim=1)
        start = time.perf_counter()
        if use_cache:
            out = model(nxt, past_key_values=cache, use_cache=True)
            cache = out.past_key_values
        else:
            out = model(ids, use_cache=False)  # re-reads everything each step
        steps.append(time.perf_counter() - start)
    return prefill, steps


if __name__ == "__main__":
    run(ids_of(32), 4)  # warm-up
    print("1) KV cache: 256-token prompt, 32 new tokens")
    for use_cache in (True, False):
        prefill, steps = run(ids_of(256), 32, use_cache)
        print(f"   cache={use_cache!s:<5} total {prefill + sum(steps):6.2f} s,"
              f" median step {statistics.median(steps) * 1000:7.1f} ms")

    print("\n2) Prefill grows with the prompt; a decode step grows much less")
    for n in (64, 512, 2048):
        prefill, steps = run(ids_of(n), 16)
        print(f"   prompt {n:>5}: prefill {prefill:6.2f} s ({n / prefill:5.0f} tok/s),"
              f" decode step {statistics.median(steps) * 1000:6.1f} ms")

    print("\n3) Batch size: 128-token prompts, 32 new tokens each")
    for b in (1, 4, 8, 16):
        prefill, steps = run(ids_of(128, b), 32)
        total = prefill + sum(steps)
        print(f"   batch {b:>2}: {b * 32 / total:6.1f} output tok/s total,"
              f" TTFT {prefill:5.2f} s, per-token time {statistics.median(steps) * 1000:6.1f} ms")
