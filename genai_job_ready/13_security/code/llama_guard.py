"""Llama Guard as an input/output filter. NOT RUN: the weights need an approved licence request.

The open model we did run instead is in classifiers.py (Qwen3Guard).
"""
from transformers import AutoModelForCausalLM, AutoTokenizer

MODEL = "meta-llama/Llama-Guard-3-1B"


def load():
    return AutoTokenizer.from_pretrained(MODEL), AutoModelForCausalLM.from_pretrained(MODEL)


def moderate(tok, net, chat):
    """chat: [{"role": "user", "content": [{"type": "text", "text": ...}]}, ...]
    The reply is "safe", or "unsafe" followed by a category code such as S1."""
    ids = tok.apply_chat_template(chat, return_tensors="pt", return_dict=True)
    out = net.generate(**ids, max_new_tokens=20, do_sample=False, pad_token_id=0)
    return tok.decode(out[0][ids["input_ids"].shape[1]:], skip_special_tokens=True).strip()
