"""Synthetic data: generate paraphrases with a small model, filter them, and measure whether they help."""
import os
import re

import torch
from peft import PeftModel
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from transformers import AutoModelForCausalLM, AutoTokenizer, set_seed

import common as c

GEN = "Qwen/Qwen2.5-0.5B-Instruct"
GEN_REV = "7ae557604adf67be50417f59c2c2f167def9a775"

s = c.splits()
# Pretend we only have 5 real labelled messages per class.
seeds = [r for label in c.INTENTS for r in [x for x in s["train"] if x[1] == label][:5]]

cache = os.getenv("GEN_CACHE")  # optional: another Hugging Face cache folder
gtok = AutoTokenizer.from_pretrained(GEN, revision=GEN_REV, cache_dir=cache, padding_side="left")
gen = AutoModelForCausalLM.from_pretrained(GEN, revision=GEN_REV, cache_dir=cache, dtype=torch.float32)
set_seed(0)
prompts = [gtok.apply_chat_template(
    [{"role": "user", "content": "A bank customer wrote: \"" + text + "\"\nWrite 4 other ways a customer "
      "could ask the same thing. One per line. No numbering, no explanations."}],
    add_generation_prompt=True, tokenize=False) for text, _ in seeds]
raw = []  # (text, label)
for i in range(0, len(prompts), 10):
    batch = gtok(prompts[i:i + 10], return_tensors="pt", padding=True)
    out = gen.generate(**batch, max_new_tokens=100, do_sample=True, temperature=0.8, top_p=0.95)
    for (_, label), reply in zip(seeds[i:i + 10],
                                 gtok.batch_decode(out[:, batch["input_ids"].shape[1]:], skip_special_tokens=True)):
        raw += [(line.strip(), label) for line in reply.splitlines() if line.strip()]
    print(f"generated for {min(i + 10, len(prompts))}/{len(prompts)} seeds", flush=True)

# Filter 1: cheap rules. Filter 2: no near-copy of a seed, another kept row or a test row.
cleaned = [(re.sub(r"^\W*\d*[.)\-:]?\s*", "", t).strip(" \"'"), l) for t, l in raw]
cleaned = [(t, l) for t, l in cleaned if 3 <= len(t.split()) <= 40 and not t.endswith(":")]
words = lambda t: set(re.findall(r"[a-z0-9']+", t.lower()))
seen = [words(t) for t, _ in seeds] + [words(t) for t, _ in s["test"]]
unique = []
for text, label in cleaned:
    w = words(text)
    if w and all(len(w & other) / len(w | other) < 0.8 for other in seen):
        seen.append(w)
        unique.append((text, label))
# Filter 3: does a stronger checker agree with the label? Here the fine-tuned model from ex04.
judge = PeftModel.from_pretrained(c.base_model(), c.WORK / "lora").eval()
checked = [(t, l) for (t, l), p in zip(unique, c.forced_choice(judge, unique)) if p == l]
print(f"raw lines {len(raw)} -> after rules {len(cleaned)} -> after dedup {len(unique)} "
      f"-> label confirmed {len(checked)}")
for t, l in unique[:40:8]:
    print(f"  [{l}] {t[:90]}")


def tfidf_accuracy(rows):
    clf = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True),
                        LogisticRegression(C=10, max_iter=2000))
    clf.fit([t for t, _ in rows], [l for _, l in rows])
    return c.accuracy(clf.predict([t for t, _ in s["test"]]), s["test"])


print(f"\nTF-IDF test accuracy, 5 real per class:      {tfidf_accuracy(seeds):.3f} ({len(seeds)} rows)")
for name, extra in [("+ raw synthetic", cleaned), ("+ rules and dedup", unique), ("+ label check", checked)]:
    print(f"  {name:40} {tfidf_accuracy(seeds + extra):.3f} ({len(seeds) + len(extra)} rows)")
real = [r for label in c.INTENTS for r in [x for x in s["train"] if x[1] == label]]
print(f"  for comparison: 40 real per class         {tfidf_accuracy(real):.3f} ({len(real)} rows)")
