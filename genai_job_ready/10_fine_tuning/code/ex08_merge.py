"""Merging: (a) fold an adapter into the base, (b) combine two adapters. Run after ex04."""
import os

import torch
from peft import PeftModel

import common as c
from train_lora import train

s = c.splits()
x = torch.tensor([c.prompt_ids(c.prompt_messages("My top up failed."))])

# (a) merge_and_unload
model = PeftModel.from_pretrained(c.base_model(), c.WORK / "lora").eval()
with torch.no_grad():
    before = model(input_ids=x).logits
merged = model.merge_and_unload().eval()
with torch.no_grad():
    after = merged(input_ids=x).logits
merged.save_pretrained(c.WORK / "merged")
print("merge: largest logit difference:", round((after - before).abs().max().item(), 6))
print(f"adapter on disk {os.path.getsize(c.WORK / 'lora' / 'adapter_model.safetensors') / 1e6:.1f} MB, "
      f"merged model {os.path.getsize(c.WORK / 'merged' / 'model.safetensors') / 1e6:.1f} MB")

# (b) two specialists, each trained on half of the intents, then combined
lr = c.load("lora_log")["lr"]
halves = {"a": c.INTENTS[:5], "b": c.INTENTS[5:]}
for name, intents in halves.items():
    train(f"half_{name}", [r for r in s["train"] if r[1] in intents], lr=lr, epochs=3)

# PEFT 0.22 warns about "missing adapter keys" here: the one-letter names also match "base_model".
# Checked: every tensor of both adapters loads exactly. Longer names silence the warning.
model = PeftModel.from_pretrained(c.base_model(), c.WORK / "half_a", adapter_name="a")
model.load_adapter(c.WORK / "half_b", adapter_name="b")
model.add_weighted_adapter(["a", "b"], [0.5, 0.5], adapter_name="linear", combination_type="linear")
model.add_weighted_adapter(["a", "b"], [1.0, 1.0], adapter_name="cat", combination_type="cat")


def per_half(name):
    model.set_adapter(name)
    pred = c.forced_choice(model, s["test"])
    scores = {h: c.accuracy([p for p, r in zip(pred, s["test"]) if r[1] in intents],
                            [r for r in s["test"] if r[1] in intents]) for h, intents in halves.items()}
    print(f"adapter {name:6}: all {c.accuracy(pred, s['test']):.3f}  "
          f"intents A {scores['a']:.3f}  intents B {scores['b']:.3f}", flush=True)


for name in ["a", "b", "linear", "cat"]:
    per_half(name)
