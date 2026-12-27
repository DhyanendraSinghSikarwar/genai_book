"""Estimate training memory by arithmetic, then measure it on the tiny model."""
import subprocess
import sys

GB = 1e9


def train_memory(params, mode, *, lora_params=0, precision=2, layers=0, hidden=0, batch=1, seq=0):
    """Lower bound in bytes for one training step, without activations unless layers are given.

    mode: "full", "lora" or "qlora". AdamW keeps two moments per TRAINABLE parameter (float32: 8 bytes).
    """
    if mode == "full":
        weights, trainable = params * precision, params
        grads = trainable * precision
    else:
        weights = params * (precision if mode == "lora" else 0.55)  # 4-bit: ~0.5 byte plus block scales
        trainable = lora_params
        weights += trainable * 4
        grads = trainable * 4
    optimizer = trainable * 8
    # Very rough activation term: inputs of every layer are kept for the backward pass.
    activations = layers * hidden * batch * seq * precision * 4
    return {"weights": weights, "grads": grads, "optimizer": optimizer, "activations~": activations,
            "total": weights + grads + optimizer + activations}


def kv_cache_bytes(layers, kv_heads, head_dim, batch, seq, precision=2):
    """Inference memory on top of weights: keys and values for every layer and token."""
    return 2 * layers * kv_heads * head_dim * batch * seq * precision


def table():
    print("bf16 base, rank-16 LoRA on all linear layers, batch 4, 2,048 tokens (examples, lower bounds)")
    print(f"{'model':10}{'mode':7}{'weights':>9}{'grads':>8}{'optim':>8}{'activ~':>8}{'total GB':>10}")
    # name, parameters, rank-16 LoRA parameters (assumed 0.5%), layers, hidden size
    for name, params, layers, hidden in [("8B-like", 8e9, 32, 4096), ("70B-like", 70e9, 80, 8192)]:
        for mode in ["full", "lora", "qlora"]:
            m = train_memory(params, mode, lora_params=0.005 * params, layers=layers, hidden=hidden,
                             batch=4, seq=2048)
            print(f"{name:10}{mode:7}" + "".join(f"{m[k] / GB:8.1f}" for k in
                  ["weights", "grads", "optimizer", "activations~", "total"]))
    kv = kv_cache_bytes(layers=32, kv_heads=8, head_dim=128, batch=1, seq=8192)
    print(f"\nKV cache, 8B-like model, one request of 8,192 tokens: {kv / GB:.2f} GB")


MEASURE = """
import sys, torch, common as c
from peft import LoraConfig, get_peft_model
from train_lora import four_bit, lora_config
def peak():
    return int([l for l in open('/proc/self/status') if l.startswith('VmHWM')][0].split()[1]) * 1024
mode = sys.argv[1]
start = peak()
model = c.base_model(quantization_config=four_bit()) if mode == 'qlora' else c.base_model()
if mode != 'full':
    model = get_peft_model(model, lora_config(8))
loaded = peak()
model.train()
params = [p for p in model.parameters() if p.requires_grad]
opt = torch.optim.AdamW(params, lr=1e-5)
ids = torch.randint(10, 1000, (4, 128))
for _ in range(2):
    model(input_ids=ids, labels=ids, use_cache=False).loss.backward()
    opt.step()
    opt.zero_grad(set_to_none=False)
print(sum(p.numel() for p in params), (loaded - start) / 1e9, (peak() - start) / 1e9)
"""

if __name__ == "__main__":
    table()
    print("\nmeasured on this machine: SmolLM2-135M, float32, batch 4 x 128 tokens (process memory, GB)")
    for mode in ["full", "lora", "qlora"]:
        out = subprocess.run([sys.executable, "-B", "-c", MEASURE, mode], capture_output=True, text=True,
                             cwd=sys.path[0], check=True).stdout.split()
        trainable, loaded, step = int(out[0]), float(out[1]), float(out[2])
        print(f"{mode:6} trainable {trainable:>12,}  after loading {loaded:5.2f}  peak in training {step:5.2f}")
