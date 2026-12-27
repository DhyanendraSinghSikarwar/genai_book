"""DPO with TRL: teach the UNTUNED model a preference for short, label-only answers."""
import statistics

from peft import LoraConfig
from transformers import set_seed
from trl import DPOConfig, DPOTrainer

import common as c

set_seed(0)
s = c.splits()


def chatty(label):
    return f"Sure! This message seems to be about {label.replace('_', ' ')}. Let me know if you need more help."


pairs = [{"prompt": c.prompt_messages(text),
          "chosen": [{"role": "assistant", "content": label}],
          "rejected": [{"role": "assistant", "content": chatty(label)}]}
         for text, label in s["train"][:200]]
test = s["test"][::4]  # every 4th test row, 100 rows


def measure(model):
    replies = c.generate(model, [c.prompt_messages(t) for t, _ in test], max_new_tokens=30)
    return {"valid_label_only": sum(r in c.INTENTS for r in replies) / len(test),
            "exact_correct": c.accuracy(replies, test),
            "avg_words": round(statistics.mean(len(r.split()) for r in replies), 1),
            "forced_acc": c.accuracy(c.forced_choice(model, test), test)}, replies


before, replies = measure(c.base_model())
c.show("before DPO", before)
print("  example:", repr(replies[0][:100]))

import datasets

trainer = DPOTrainer(
    model=c.base_model(), processing_class=c.tokenizer(),
    train_dataset=datasets.Dataset.from_list(pairs),
    peft_config=LoraConfig(r=8, lora_alpha=16, task_type="CAUSAL_LM", target_modules="all-linear"),
    args=DPOConfig(output_dir=str(c.WORK / "dpo"), beta=0.1, learning_rate=2e-4, num_train_epochs=1,
                   per_device_train_batch_size=4, logging_steps=10, save_strategy="no",
                   gradient_checkpointing=False, bf16=False, use_cpu=True, report_to=[], disable_tqdm=True))
trainer.train()
for row in trainer.state.log_history:
    if "loss" in row:
        print(f"  step {row['step']}: loss {row['loss']:.3f}  chosen minus rejected margin {row.get('rewards/margins', float('nan')):.2f}")

after, replies = measure(trainer.model)
c.show("after DPO", after)
print("  example:", repr(replies[0][:100]))
c.save("dpo", {"before": before, "after": after})
