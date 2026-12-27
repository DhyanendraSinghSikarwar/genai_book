"""One LoRA (or QLoRA) training run with TRL + PEFT, used by several examples."""
import os
import time

import torch
from peft import LoraConfig
from transformers import BitsAndBytesConfig, set_seed
from trl import SFTConfig, SFTTrainer

import common as c


def lora_config(r=8, alpha=None):
    return LoraConfig(r=r, lora_alpha=alpha or 2 * r, lora_dropout=0.05, bias="none",
                      task_type="CAUSAL_LM", target_modules="all-linear")


def four_bit():
    """QLoRA base: 4-bit NF4 with double quantisation. float32 compute, because this runs on CPU."""
    return BitsAndBytesConfig(load_in_4bit=True, bnb_4bit_quant_type="nf4",
                              bnb_4bit_use_double_quant=True, bnb_4bit_compute_dtype=torch.float32)


def train(name, rows, val_rows=None, *, lr, r=8, epochs=3, batch=8, qlora=False, seed=0):
    set_seed(seed)
    model = c.base_model(quantization_config=four_bit()) if qlora else c.base_model()
    args = SFTConfig(
        output_dir=str(c.WORK / name), num_train_epochs=epochs, per_device_train_batch_size=batch,
        per_device_eval_batch_size=batch, learning_rate=lr, lr_scheduler_type="linear",
        logging_steps=10, eval_strategy="epoch" if val_rows else "no", save_strategy="no",
        gradient_checkpointing=False, bf16=False, use_cpu=True, report_to=[], seed=seed,
        disable_tqdm=True, max_length=512,
    )
    trainer = SFTTrainer(model=model, args=args, processing_class=c.tokenizer(), peft_config=lora_config(r),
                         train_dataset=c.to_dataset(rows),
                         eval_dataset=c.to_dataset(val_rows) if val_rows else None)
    trainer.model.print_trainable_parameters()
    start = time.time()
    trainer.train()
    log = {"seconds": round(time.time() - start), "lr": lr, "r": r, "epochs": epochs, "rows": len(rows),
           "train_loss": [round(x["loss"], 4) for x in trainer.state.log_history if "loss" in x],
           "val_loss": [round(x["eval_loss"], 4) for x in trainer.state.log_history if "eval_loss" in x]}
    trainer.save_model(str(c.WORK / name))  # saves the adapter only
    size = os.path.getsize(c.WORK / name / "adapter_model.safetensors")
    log["adapter_mb"] = round(size / 1e6, 1)
    return trainer.model, log
