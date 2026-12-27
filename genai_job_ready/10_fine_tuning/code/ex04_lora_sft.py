"""The main run: LoRA fine-tuning with TRL + PEFT, then evaluation on the held-out test set.

python ex04_lora_sft.py            # LoRA
python ex04_lora_sft.py --qlora    # same run with the base model in 4 bits (bitsandbytes)
"""
import sys

import common as c
from train_lora import train

qlora = "--qlora" in sys.argv
name = "qlora" if qlora else "lora"
lr = c.load("sweep")["best_lr"] if (c.WORK / "sweep.json").exists() else 1e-3

s = c.splits()
model, log = train(name, s["train"], s["val"], lr=lr, r=8, epochs=3, qlora=qlora)
print(log)
if qlora:
    print(f"base model in memory: {model.get_memory_footprint() / 1e6:.0f} MB")
result = c.evaluate(model, s["test"])
c.show(name, result)
c.save(name, result)
c.save(name + "_log", log)
