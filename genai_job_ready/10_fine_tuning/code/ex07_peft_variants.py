"""Other PEFT methods: what each one adds to the same model. No training, only size and a forward pass."""
import torch
from peft import (IA3Config, LoraConfig, PrefixTuningConfig, PromptTuningConfig, VeraConfig,
                  get_peft_model)

import common as c

common = {"task_type": "CAUSAL_LM"}
CONFIGS = {
    "LoRA r=8": LoraConfig(r=8, lora_alpha=16, target_modules="all-linear", **common),
    "rsLoRA r=8 (scale alpha/sqrt(r))": LoraConfig(r=8, lora_alpha=16, use_rslora=True,
                                                   target_modules="all-linear", **common),
    "DoRA r=8": LoraConfig(r=8, lora_alpha=16, use_dora=True, target_modules="all-linear", **common),
    "LoRA r=8, q_proj and v_proj only": LoraConfig(r=8, lora_alpha=16, target_modules=["q_proj", "v_proj"], **common),
    "VeRA r=256 (shared A and B)": VeraConfig(r=256, **common),
    "IA3": IA3Config(target_modules=["k_proj", "v_proj", "down_proj"], feedforward_modules=["down_proj"], **common),
    "prompt tuning, 20 virtual tokens": PromptTuningConfig(num_virtual_tokens=20, **common),
    "prefix tuning, 20 virtual tokens": PrefixTuningConfig(num_virtual_tokens=20, **common),
}
x = torch.tensor([c.prompt_ids(c.prompt_messages("Where is my card?"))])
for name, config in CONFIGS.items():
    model = get_peft_model(c.base_model(), config).eval()
    trainable, total = model.get_nb_trainable_parameters()
    with torch.no_grad():
        model(input_ids=x, use_cache=False)  # proves the method runs on this architecture
    print(f"{name:36} trainable {trainable:>10,}  ({100 * trainable / total:.3f}%)")
