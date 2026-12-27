"""What 4-bit quantisation does to a real weight matrix: uniform 4-bit vs NF4 vs uniform 8-bit."""
import torch

import common as c

# The 16 NF4 levels, copied from bitsandbytes 0.51.0 (functional.py). They are quantiles of a normal
# distribution, so levels are dense near zero, where most weights are.
NF4 = torch.tensor([-1.0, -0.6961928, -0.5250731, -0.3949175, -0.2844414, -0.1847734, -0.0910500, 0.0,
                    0.0795803, 0.1609302, 0.2461123, 0.3379152, 0.4407098, 0.5626170, 0.7229568, 1.0])
UNIFORM4 = torch.linspace(-1, 1, 16)
UNIFORM8 = torch.linspace(-1, 1, 256)


def quantize(weight, levels, block=64):
    """Each block of 64 numbers gets one scale (its largest absolute value)."""
    blocks = weight.flatten()
    blocks = blocks[: len(blocks) // block * block].view(-1, block)
    scale = blocks.abs().max(dim=1, keepdim=True).values.clamp_min(1e-12)
    index = (blocks / scale).unsqueeze(-1).sub(levels).abs().argmin(-1)  # nearest level
    return blocks, levels[index] * scale


weight = c.base_model().model.layers[0].mlp.gate_proj.weight.detach()
print("weight matrix:", tuple(weight.shape))
for name, levels, bits in [("uniform 4-bit", UNIFORM4, 4), ("NF4", NF4, 4), ("uniform 8-bit", UNIFORM8, 8)]:
    original, restored = quantize(weight, levels)
    error = ((original - restored) ** 2).mean().sqrt() / (original ** 2).mean().sqrt()
    print(f"{name:14} {bits} bits per weight, relative error {error.item():.4f}")

# Memory: 4 bits per weight plus one scale per 64 weights.
print("bytes per weight with a 2-byte scale per 64:", 0.5 + 2 / 64)
print("double quantisation stores those scales in 8 bits too:", 0.5 + 1 / 64)
