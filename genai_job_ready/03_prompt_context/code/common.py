"""Shared pieces: the small local model, token counting and the Bitext support data."""
import csv
import random
import re
from functools import lru_cache

LOCAL_LLM = "Qwen/Qwen2.5-1.5B-Instruct"
DATASET = "bitext/Bitext-customer-support-llm-chatbot-training-dataset"
REVISION = "430d1a89bd93bd1fa23c16f29dd53e73f0087443"  # licence: CDLA-Sharing-1.0
CSV = "Bitext_Sample_Customer_Support_Training_Dataset_27K_responses-v11.csv"


@lru_cache
def model():
    from transformers import AutoModelForCausalLM, AutoTokenizer
    return AutoTokenizer.from_pretrained(LOCAL_LLM), AutoModelForCausalLM.from_pretrained(LOCAL_LLM)


@lru_cache
def tokenizer():
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(LOCAL_LLM)


def count_tokens(text):
    """Tokens for THIS model only. Other providers split text differently."""
    return len(tokenizer()(text, add_special_tokens=False)["input_ids"])


def chat(messages, max_new_tokens=100, temperature=0.0, seed=0):
    """messages is a list of {"role", "content"}. temperature 0 means greedy decoding."""
    import torch
    tok, llm = model()
    inputs = tok.apply_chat_template(messages, add_generation_prompt=True, return_tensors="pt", return_dict=True)
    sampling = {"do_sample": False}
    if temperature > 0:
        torch.manual_seed(seed)
        sampling = {"do_sample": True, "temperature": temperature}
    out = llm.generate(**inputs, max_new_tokens=max_new_tokens, pad_token_id=tok.eos_token_id, **sampling)
    return tok.decode(out[0][inputs["input_ids"].shape[1]:], skip_special_tokens=True).strip()


def chat_batch(conversations, max_new_tokens=100, temperature=0.0, seed=0):
    """Several conversations in one forward pass: much faster than one by one."""
    import torch
    tok, llm = model()
    tok.padding_side = "left"  # so every prompt ends where generation starts
    inputs = tok.apply_chat_template(conversations, add_generation_prompt=True, padding=True,
                                     return_tensors="pt", return_dict=True)
    sampling = {"do_sample": False}
    if temperature > 0:
        torch.manual_seed(seed)
        sampling = {"do_sample": True, "temperature": temperature}
    out = llm.generate(**inputs, max_new_tokens=max_new_tokens, pad_token_id=tok.eos_token_id, **sampling)
    return [t.strip() for t in tok.batch_decode(out[:, inputs["input_ids"].shape[1]:], skip_special_tokens=True)]


def parse_label(reply, labels):
    """Return the label only if exactly one known label appears in the reply, else None."""
    text = reply.lower()
    found = [x for x in labels if re.search(rf"(?<![a-z_]){re.escape(x)}(?![a-z_])", text)]
    return found[0] if len(found) == 1 else None


@lru_cache
def bitext():
    from huggingface_hub import hf_hub_download
    path = hf_hub_download(DATASET, CSV, repo_type="dataset", revision=REVISION)
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def splits(dev_per_intent=3, test_per_intent=4, seed=13):
    """Stratified pool (for examples), dev (tune here) and test (look once). Duplicate texts removed."""
    by_intent, seen = {}, set()
    for row in bitext():
        key = row["instruction"].strip().lower()
        if key not in seen:
            seen.add(key)
            by_intent.setdefault(row["intent"], []).append(row)
    pool, dev, test = [], [], []
    rng = random.Random(seed)
    for intent in sorted(by_intent):
        rows = by_intent[intent]
        rng.shuffle(rows)
        dev += rows[:dev_per_intent]
        test += rows[dev_per_intent:dev_per_intent + test_per_intent]
        pool += rows[dev_per_intent + test_per_intent:]
    return pool, dev, test


def intents():
    return sorted({r["intent"] for r in bitext()})
