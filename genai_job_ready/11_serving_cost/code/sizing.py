"""GPU memory sizing for serving. Pure arithmetic: no GPU, no downloads.

The model shape and weight size below were read from the Qwen2.5-7B-Instruct files
(config.json and model.safetensors.index.json). The load figures are examples.
"""
from dataclasses import dataclass


@dataclass
class Model:
    name: str
    weight_bytes: float  # as stored
    layers: int
    kv_heads: int        # key/value heads, not query heads (grouped-query attention)
    head_dim: int


QWEN_7B = Model("Qwen2.5-7B-Instruct", 15_231_233_024, layers=28, kv_heads=4, head_dim=128)
GB = 1e9


def kv_bytes_per_token(m: Model, dtype_bytes: float = 2) -> float:
    return 2 * m.layers * m.kv_heads * m.head_dim * dtype_bytes  # 2 = keys and values


def max_cached_tokens(m: Model, gpu_gb: float, weight_scale: float = 1.0,
                      overhead: float = 0.10, kv_dtype_bytes: float = 2) -> int:
    """Tokens of KV cache that fit after weights and an assumed overhead share."""
    free = gpu_gb * GB * (1 - overhead) - m.weight_bytes * weight_scale
    return max(0, int(free // kv_bytes_per_token(m, kv_dtype_bytes)))


if __name__ == "__main__":
    m = QWEN_7B
    per_token = kv_bytes_per_token(m)
    print(f"{m.name}: weights {m.weight_bytes / GB:.2f} GB, KV {per_token:,.0f} bytes per token")

    users, tokens = 100, 4_000  # example load: prompt plus answer
    kv = users * tokens * per_token
    total = m.weight_bytes + kv
    print(f"{users} requests x {tokens:,} tokens: KV {kv / GB:.2f} GB, weights + KV {total / GB:.2f} GB,"
          f" with 10% overhead headroom {total / 0.9 / GB:.1f} GB")

    print("\nRequests of 4,000 tokens that fit (10% of the card held back, an assumption):")
    print(f"{'GPU':>6} {'16-bit weights':>15} {'8-bit weights':>14} {'8-bit weights + 8-bit KV':>25}")
    for gpu in (24, 48, 80):
        a = max_cached_tokens(m, gpu) // tokens
        b = max_cached_tokens(m, gpu, weight_scale=0.5) // tokens
        c = max_cached_tokens(m, gpu, weight_scale=0.5, kv_dtype_bytes=1) // tokens
        print(f"{gpu:>4}GB {a:>15} {b:>14} {c:>25}")
