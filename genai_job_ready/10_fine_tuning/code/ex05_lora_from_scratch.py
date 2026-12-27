"""Verify lora_scratch.py against PEFT, then train it with a hand-written loop.

Run after ex04 (it reuses the PEFT adapter saved there).
"""
import math
import time

import torch
from safetensors.torch import load_file
from transformers import set_seed

import common as c
from lora_scratch import LoRALinear, add_lora, merge_all

tok = c.tokenizer()
x = torch.tensor([c.prompt_ids(c.prompt_messages("My card has not arrived yet."))])


@torch.no_grad()
def logits(model):
    model.eval()
    return model(input_ids=x).logits


base_logits = logits(c.base_model())

# Check 1: parameter count, and a new adapter changes nothing (B is zero).
model = add_lora(c.base_model(), r=8, alpha=16)
trainable = sum(p.numel() for p in model.parameters() if p.requires_grad)
print(f"trainable parameters: {trainable:,}")
print("largest change from a new, untrained adapter:", (logits(model) - base_logits).abs().max().item())

# Check 2: load the weights PEFT trained in ex04 and compare outputs.
state = load_file(c.WORK / "lora" / "adapter_model.safetensors")
loaded = 0
with torch.no_grad():
    for name, module in model.named_modules():
        if isinstance(module, LoRALinear):
            key = f"base_model.model.{name}.lora_"
            module.A.copy_(state[key + "A.weight"])
            module.B.copy_(state[key + "B.weight"])
            loaded += 2
assert loaded == len(state), (loaded, len(state))
from peft import PeftModel
peft_logits = logits(PeftModel.from_pretrained(c.base_model(), c.WORK / "lora"))
mine = logits(model)
print("largest difference, my layer vs PEFT, same weights:", (mine - peft_logits).abs().max().item())
print("largest change the trained adapter makes to the base:", (mine - base_logits).abs().max().item())

# Check 3: merging gives the same answers with no extra layers.
merged = logits(merge_all(model))
print("largest difference, merged vs unmerged:", (merged - mine).abs().max().item())
print("LoRA layers left after merge:", sum(isinstance(m, LoRALinear) for m in model.modules()))

# Train my own version with a plain PyTorch loop. Same data, rank, rate, batch and epochs as ex04.
set_seed(0)
s = c.splits()
lr = c.load("lora_log")["lr"]
model = add_lora(c.base_model(), r=8, alpha=16, dropout=0.05)


def encode(text, label):
    prompt = c.prompt_ids(c.prompt_messages(text))
    answer = tok(label, add_special_tokens=False)["input_ids"] + [tok.eos_token_id]
    return prompt + answer, [-100] * len(prompt) + answer  # -100 = not scored


examples = [encode(*row) for row in s["train"]]


def collate(batch):
    width = max(len(ids) for ids, _ in batch)
    pad = tok.pad_token_id
    return (torch.tensor([ids + [pad] * (width - len(ids)) for ids, _ in batch]),
            torch.tensor([[1] * len(ids) + [0] * (width - len(ids)) for ids, _ in batch]),
            torch.tensor([lab + [-100] * (width - len(lab)) for _, lab in batch]))


epochs, batch_size = 3, 8
steps = epochs * math.ceil(len(examples) / batch_size)
params = [p for p in model.parameters() if p.requires_grad]
opt = torch.optim.AdamW(params, lr=lr, weight_decay=0.0)
schedule = torch.optim.lr_scheduler.LambdaLR(opt, lambda step: 1 - step / steps)  # linear decay
generator = torch.Generator().manual_seed(0)
model.train()
start, step = time.time(), 0
for epoch in range(epochs):
    order = torch.randperm(len(examples), generator=generator).tolist()
    for i in range(0, len(order), batch_size):
        ids, mask, labels = collate([examples[j] for j in order[i:i + batch_size]])
        loss = model(input_ids=ids, attention_mask=mask, labels=labels).loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        schedule.step()
        opt.zero_grad()
        step += 1
        if step % 25 == 0:
            print(f"step {step}/{steps} loss {loss.item():.4f}", flush=True)
print(f"trained in {time.time() - start:.0f}s")
result = c.evaluate(model, s["test"], free=False)
c.show("from scratch", result)
c.save("scratch", result)
torch.save({n: p.detach() for n, p in model.named_parameters() if p.requires_grad}, c.WORK / "scratch_adapter.pt")
