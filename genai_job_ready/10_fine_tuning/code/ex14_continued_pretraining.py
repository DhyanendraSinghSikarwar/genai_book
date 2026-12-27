"""Continued pretraining on raw domain text: all weights vs LoRA, and what each costs elsewhere."""
import math

import datasets
import torch
from peft import LoraConfig, get_peft_model
from transformers import set_seed

import common as c
from checks import GENERAL, PARAGRAPHS, general_questions, perplexity

raw = datasets.load_dataset(c.DATA, revision=c.DATA_REV)
names = raw["train"].features["label"].names
# Banking messages from intents NOT used elsewhere in this chapter. No labels are used.
train_texts = [r["text"] for r in raw["train"] if names[r["label"]] not in c.INTENTS]
held_out = [r["text"] for r in raw["test"] if names[r["label"]] not in c.INTENTS][::12]
tok = c.tokenizer()


def report(name, model):
    right, _ = general_questions(model)
    print(f"{name:22} perplexity: banking {perplexity(model, held_out):6.1f}  "
          f"other English {perplexity(model, PARAGRAPHS):6.1f}  general questions {right}/{len(GENERAL)}",
          flush=True)


def pretrain(model, lr, steps=150, batch=16):
    set_seed(0)
    params = [p for p in model.parameters() if p.requires_grad]
    opt = torch.optim.AdamW(params, lr=lr, weight_decay=0.0)
    order = torch.randperm(len(train_texts)).tolist()
    model.train()
    for step in range(steps):
        rows = [tok(train_texts[i] + tok.eos_token)["input_ids"] for i in order[step * batch:(step + 1) * batch]]
        width = max(map(len, rows))
        ids = torch.tensor([r + [tok.pad_token_id] * (width - len(r)) for r in rows])
        mask = torch.tensor([[1] * len(r) + [0] * (width - len(r)) for r in rows])
        labels = ids.masked_fill(mask == 0, -100)  # every real token is a target
        loss = model(input_ids=ids, attention_mask=mask, labels=labels, use_cache=False).loss
        loss.backward()
        torch.nn.utils.clip_grad_norm_(params, 1.0)
        opt.step()
        opt.zero_grad()
        if step % 50 == 0 or step == steps - 1:
            print(f"  step {step}: train perplexity {math.exp(loss.item()):.1f}", flush=True)
    return model.eval()


print(f"{len(train_texts)} raw messages for training, {len(held_out)} held out")
report("before", c.base_model())
report("all weights, lr 5e-5", pretrain(c.base_model(), lr=5e-5))
set_seed(0)  # the adapter starts from random weights: seed BEFORE building it
lora = get_peft_model(c.base_model(), LoraConfig(r=8, lora_alpha=16, task_type="CAUSAL_LM",
                                                  target_modules="all-linear"))
report("LoRA r=8, lr 1e-3", pretrain(lora, lr=1e-3))
