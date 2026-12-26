"""Attention, causal mask, multi-head, and positions, in NumPy. Checked against PyTorch."""
import numpy as np
import torch
import torch.nn.functional as F


def softmax(x, axis=-1):
    x = x - x.max(axis=axis, keepdims=True)          # avoids overflow in exp
    e = np.exp(x)
    return e / e.sum(axis=axis, keepdims=True)


def attention(q, k, v, causal=True):
    """q, k, v: (..., tokens, d_k). Returns outputs and weights."""
    scores = q @ np.swapaxes(k, -1, -2) / np.sqrt(q.shape[-1])
    if causal:
        n = scores.shape[-1]
        future = np.triu(np.ones((n, n), dtype=bool), k=1)
        scores = np.where(future, -np.inf, scores)
    w = softmax(scores)
    return w @ v, w


def multi_head(x, wq, wk, wv, wo, heads):
    n, d = x.shape
    def split(m):                                     # (n, d) -> (heads, n, d/heads)
        return m.reshape(n, heads, d // heads).transpose(1, 0, 2)
    out, _ = attention(split(x @ wq), split(x @ wk), split(x @ wv))
    return out.transpose(1, 0, 2).reshape(n, d) @ wo


def sinusoidal(n, d, base=10000.0):
    pos = np.arange(n)[:, None]
    freq = base ** (-np.arange(0, d, 2) / d)
    pe = np.zeros((n, d))
    pe[:, 0::2], pe[:, 1::2] = np.sin(pos * freq), np.cos(pos * freq)
    return pe


def rope(x, positions, base=10000.0):
    """Rotate each pair of numbers in x (tokens, d) by an angle that depends on position."""
    freq = base ** (-np.arange(0, x.shape[1], 2) / x.shape[1])
    ang = np.asarray(positions)[:, None] * freq
    a, b = x[:, 0::2], x[:, 1::2]
    out = np.empty_like(x)
    out[:, 0::2] = a * np.cos(ang) - b * np.sin(ang)
    out[:, 1::2] = a * np.sin(ang) + b * np.cos(ang)
    return out


if __name__ == "__main__":
    rng = np.random.default_rng(0)
    n, d, heads = 4, 8, 2
    x = rng.standard_normal((n, d))
    wq, wk, wv, wo = (rng.standard_normal((d, d)) / np.sqrt(d) for _ in range(4))

    out, weights = attention(x @ wq, x @ wk, x @ wv)
    print("causal attention weights (row = token that is reading):")
    print(weights.round(2))

    t = lambda a: torch.from_numpy(a)
    ref = F.scaled_dot_product_attention(t(x @ wq), t(x @ wk), t(x @ wv), is_causal=True)
    print("same as torch:", np.allclose(out, ref.numpy()))
    print("multi-head output shape:", multi_head(x, wq, wk, wv, wo, heads).shape)

    # Why divide by sqrt(d_k): without it, softmax becomes almost one-hot for large d_k.
    for dk in (16, 1024):
        q, k = rng.standard_normal((1, dk)), rng.standard_normal((50, dk))
        raw = q @ k.T
        print(f"d_k={dk:5d} largest weight: unscaled {softmax(raw).max():.3f}, "
              f"scaled {softmax(raw / np.sqrt(dk)).max():.3f}")

    # Attention has no sense of order: shuffle the input and the outputs just shuffle.
    order = [2, 0, 3, 1]
    plain, _ = attention(x, x, x, causal=False)
    moved, _ = attention(x[order], x[order], x[order], causal=False)
    print("order-blind without positions:", np.allclose(plain[order], moved))
    with_pos = x + sinusoidal(n, d)
    a, _ = attention(with_pos, with_pos, with_pos, causal=False)
    y = x[order] + sinusoidal(n, d)
    b, _ = attention(y, y, y, causal=False)
    print("order-blind with positions:", np.allclose(a[order], b))

    # RoPE: the dot product depends only on the distance between positions.
    q, k = x[:1], x[1:2]
    near = (rope(q, [5]) @ rope(k, [2]).T).item()
    shifted = (rope(q, [105]) @ rope(k, [102]).T).item()
    other = (rope(q, [5]) @ rope(k, [4]).T).item()
    print(f"RoPE (5,2)={near:.4f} (105,102)={shifted:.4f} (5,4)={other:.4f}")
