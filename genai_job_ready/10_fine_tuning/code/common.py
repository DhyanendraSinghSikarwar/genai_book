"""Shared pieces: model, data, prompt format and the two ways of scoring an answer."""
import copy
import json
import os
import random
import re
from functools import lru_cache
from pathlib import Path

import torch

MODEL = "HuggingFaceTB/SmolLM2-135M-Instruct"
MODEL_REV = "12fd25f77366fa6b3b4b768ec3050bf629380bac"
DATA = "PolyAI/banking77"  # CC-BY-4.0
DATA_REV = "1846984189f2bc0ac51c6fc3a600fa9e1714e0c6"

# Ten intents, several of them easy to confuse with each other.
INTENTS = [
    "card_arrival", "card_delivery_estimate", "lost_or_stolen_card", "card_not_working",
    "declined_card_payment", "pending_card_payment", "card_payment_not_recognised",
    "change_pin", "exchange_rate", "top_up_failed",
]
SYSTEM = ("You classify a bank customer's message. Reply with exactly one label from this list "
          "and nothing else: " + ", ".join(INTENTS))

# Adapters and results go here. Never commit them.
WORK = Path(os.getenv("FT_WORK", Path(__file__).parent / "work"))
WORK.mkdir(parents=True, exist_ok=True)

torch.set_num_threads(int(os.getenv("FT_THREADS", "1")))


def norm(text):
    return " ".join(text.lower().split())


def near_duplicates(rows, others, threshold=0.8):
    """One True/False per row: does any row in `others` share this share of its words (Jaccard)?

    norm() only catches case and spacing. This also catches "top up" / "top-up" and one-word edits.
    """
    words = lambda t: set(re.findall(r"[a-z0-9']+", t.lower()))
    pool = [words(t) for t, _ in others]
    return [any(len(w & o) / len(w | o) >= threshold for o in pool) for w in (words(t) for t, _ in rows)]


@lru_cache
def tokenizer():
    from transformers import AutoTokenizer
    return AutoTokenizer.from_pretrained(MODEL, revision=MODEL_REV)


def base_model(**kwargs):
    from transformers import AutoModelForCausalLM
    kwargs.setdefault("dtype", torch.float32)
    return AutoModelForCausalLM.from_pretrained(MODEL, revision=MODEL_REV, **kwargs)


@lru_cache
def splits(n_train=40, n_val=10, seed=0):
    """train / val / pool from the official train file, test from the official test file.

    Removes duplicates and any training text that also appears in the test file.
    """
    import datasets
    ds = datasets.load_dataset(DATA, revision=DATA_REV)
    names = ds["train"].features["label"].names
    test = [(r["text"], names[r["label"]]) for r in ds["test"] if names[r["label"]] in INTENTS]
    seen = {norm(r["text"]) for r in ds["test"]}
    per_class = {label: [] for label in INTENTS}
    for row in ds["train"]:
        label, key = names[row["label"]], norm(row["text"])
        if label in per_class and key not in seen:
            seen.add(key)
            per_class[label].append((row["text"], label))
    train, val, pool = [], [], []
    rng = random.Random(seed)
    for label in INTENTS:
        rows = per_class[label]
        rng.shuffle(rows)
        train += rows[:n_train]
        val += rows[n_train:n_train + n_val]
        pool += rows[n_train + n_val:]
    rng.shuffle(train)
    return {"train": train, "val": val, "pool": pool, "test": test}


def prompt_messages(text, shots=()):
    messages = [{"role": "system", "content": SYSTEM}]
    for shot_text, shot_label in shots:
        messages += [{"role": "user", "content": shot_text},
                     {"role": "assistant", "content": shot_label}]
    return messages + [{"role": "user", "content": text}]


def to_dataset(rows):
    """TRL "conversational prompt-completion" format: loss is computed on the completion only."""
    import datasets
    return datasets.Dataset.from_list([
        {"prompt": prompt_messages(t), "completion": [{"role": "assistant", "content": label}]}
        for t, label in rows])


def prompt_ids(messages):
    out = tokenizer().apply_chat_template(
        messages, add_generation_prompt=True, tokenize=True, return_dict=True)
    return out["input_ids"]


@torch.no_grad()
def label_logprobs(model, text, shots=(), labels=INTENTS):
    """Forced choice: log-probability of each allowed label (plus end token) as the answer."""
    tok = tokenizer()
    model.eval()
    prompt = torch.tensor([prompt_ids(prompt_messages(text, shots))])
    first = model(input_ids=prompt, use_cache=True)
    cache = copy.deepcopy(first.cache)
    cache.batch_repeat_interleave(len(labels))  # the prompt is computed once for all labels
    answers = [tok(label, add_special_tokens=False)["input_ids"] + [tok.eos_token_id] for label in labels]
    width = max(map(len, answers))
    ids = torch.tensor([a + [tok.eos_token_id] * (width - len(a)) for a in answers])
    real = torch.tensor([[1] * len(a) + [0] * (width - len(a)) for a in answers])
    mask = torch.cat([torch.ones(len(labels), prompt.shape[1], dtype=torch.long), real], dim=1)
    rest = model(input_ids=ids, attention_mask=mask, cache=cache).logits
    # token i of the answer is predicted by the output one position earlier
    step_logits = torch.cat([first.logits[:, -1:].expand(len(labels), -1, -1), rest[:, :-1]], dim=1)
    logp = step_logits.log_softmax(-1).gather(-1, ids.unsqueeze(-1)).squeeze(-1)
    return (logp * real).sum(-1)


def forced_choice(model, rows, shots=()):
    return [INTENTS[int(label_logprobs(model, text, shots).argmax())] for text, _ in rows]


@torch.no_grad()
def generate(model, message_lists, max_new_tokens=10, batch_size=16):
    """Free greedy generation, batched with left padding."""
    tok = tokenizer()
    model.eval()
    replies = []
    for start in range(0, len(message_lists), batch_size):
        ids = [prompt_ids(m) for m in message_lists[start:start + batch_size]]
        width = max(map(len, ids))
        batch = torch.tensor([[tok.pad_token_id] * (width - len(i)) + i for i in ids])
        mask = torch.tensor([[0] * (width - len(i)) + [1] * len(i) for i in ids])
        out = model.generate(input_ids=batch, attention_mask=mask, max_new_tokens=max_new_tokens,
                             do_sample=False, pad_token_id=tok.pad_token_id,
                             temperature=None, top_p=None, top_k=None)
        replies += [r.strip() for r in tok.batch_decode(out[:, width:], skip_special_tokens=True)]
    return replies


def accuracy(predictions, rows):
    return sum(p == label for p, (_, label) in zip(predictions, rows)) / len(rows)


def evaluate(model, rows, shots=(), free=True):
    """Forced-choice accuracy, and free generation: exact-match accuracy and valid-label rate."""
    forced = forced_choice(model, rows, shots)
    result = {"n": len(rows), "forced_acc": accuracy(forced, rows), "forced_pred": forced}
    if free:
        replies = generate(model, [prompt_messages(t, shots) for t, _ in rows])
        result["free_acc"] = accuracy(replies, rows)
        result["valid_rate"] = sum(r in INTENTS for r in replies) / len(rows)
        result["free_pred"] = replies
    return result


def show(name, result):
    print(name + ": " + "  ".join(
        f"{k}={v:.3f}" if isinstance(v, float) else f"{k}={v}"
        for k, v in result.items() if not k.endswith("_pred")))


def save(name, result):
    (WORK / f"{name}.json").write_text(json.dumps(result))


def load(name):
    return json.loads((WORK / f"{name}.json").read_text())
