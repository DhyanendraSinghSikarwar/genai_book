"""Reinforcement fine-tuning with a verifiable reward (GRPO), starting from a weak adapter.

The model samples several answers per prompt, a Python function scores them, and the update makes
higher-scoring answers more likely. No target answers are shown to the model.
"""
import sys

import datasets
from peft import PeftModel
from transformers import set_seed
from trl import GRPOConfig, GRPOTrainer

import common as c
from train_lora import train

s = c.splits()


def reward(prompts, completions, label, **kwargs):
    """1.0 right label, 0.2 a valid but wrong label, 0.0 anything else."""
    scores = []
    for completion, gold in zip(completions, label):
        text = completion[0]["content"].strip()
        scores.append(1.0 if text == gold else 0.2 if text in c.INTENTS else 0.0)
    return scores


def measure(model):
    replies = c.generate(model, [c.prompt_messages(t) for t, _ in s["val"]])
    return {"free_acc": c.accuracy(replies, s["val"]),
            "valid_rate": sum(r in c.INTENTS for r in replies) / len(replies),
            "forced_acc": c.accuracy(c.forced_choice(model, s["val"]), s["val"])}


# 1) A deliberately weak starting point: 5 examples per class, 2 epochs of supervised training.
few = [r for label in c.INTENTS for r in [x for x in s["train"] if x[1] == label][:5]]
train("weak", few, lr=c.load("lora_log")["lr"], epochs=2)
start = PeftModel.from_pretrained(c.base_model(), c.WORK / "weak", is_trainable=True)
before = measure(start)
c.show("before GRPO", before)

# 2) GRPO on prompts and labels only.
set_seed(0)
data = datasets.Dataset.from_list([{"prompt": c.prompt_messages(t), "label": l} for t, l in s["train"]])
trainer = GRPOTrainer(
    model=start, processing_class=c.tokenizer(), reward_funcs=reward, train_dataset=data,
    args=GRPOConfig(output_dir=str(c.WORK / "grpo"), learning_rate=2e-4, max_steps=40,
                    per_device_train_batch_size=16, num_generations=4,  # 4 prompts x 4 answers
                    max_completion_length=10, temperature=1.0, logging_steps=5, save_strategy="no",
                    gradient_checkpointing=False, bf16=False, use_cpu=True, report_to=[],
                    disable_tqdm=True))
trainer.train()
for row in trainer.state.log_history:
    if "reward" in row:
        print(f"  step {row['step']}: mean reward {row['reward']:.3f}", file=sys.stdout)
after = measure(trainer.model)
c.show("after GRPO", after)
c.save("grpo", {"before": before, "after": after})
