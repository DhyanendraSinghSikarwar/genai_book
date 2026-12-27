"""NOT RUN: needs an NVIDIA GPU. API names checked against unsloth 2026.12.16 (wheel contents).

Use a SEPARATE environment: that release requires torch<2.15 and transformers<=5.18,
which conflict with this chapter's requirements.txt.
    pip install unsloth==2026.12.16
"""
from unsloth import FastLanguageModel  # import unsloth before trl/transformers/peft

from datasets import load_dataset
from trl import SFTConfig, SFTTrainer

model, tokenizer = FastLanguageModel.from_pretrained(
    model_name="unsloth/Llama-3.2-1B-Instruct", max_seq_length=2048, load_in_4bit=True)
model = FastLanguageModel.get_peft_model(
    model, r=16, lora_alpha=32, lora_dropout=0.05,
    target_modules=["q_proj", "k_proj", "v_proj", "o_proj", "gate_proj", "up_proj", "down_proj"])
# train.jsonl: {"prompt": [chat messages], "completion": [assistant message]} per line
data = load_dataset("json", data_files="train.jsonl", split="train")
trainer = SFTTrainer(model=model, processing_class=tokenizer, train_dataset=data,
                     args=SFTConfig(output_dir="out", num_train_epochs=3, per_device_train_batch_size=8,
                                    learning_rate=2e-4))
trainer.train()
model.save_pretrained("adapter")
