"""Make a quantized checkpoint with LLM Compressor. NOT RUN (needs a GPU for this model).

Based on the llm-compressor README (checked 2026-12-27). Re-run your evals on the result.
"""
from llmcompressor import oneshot
from llmcompressor.modifiers.quantization import QuantizationModifier
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "Qwen/Qwen2.5-7B-Instruct"

model = AutoModelForCausalLM.from_pretrained(MODEL)
tokenizer = AutoTokenizer.from_pretrained(MODEL)
# 8-bit floating point weights and activations; no calibration data needed
oneshot(model=model, recipe=QuantizationModifier(targets="Linear", scheme="FP8_BLOCK",
                                                 ignore=["lm_head"]))
model.save_pretrained("qwen-fp8")          # vLLM can load this folder
tokenizer.save_pretrained("qwen-fp8")
