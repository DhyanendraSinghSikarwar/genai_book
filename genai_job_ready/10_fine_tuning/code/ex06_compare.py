"""Before vs after: confidence intervals, paired tests, per-class errors and a forgetting check."""
import collections

import numpy as np
from peft import PeftModel

import common as c
from checks import GENERAL, PARAGRAPHS, general_questions, perplexity

test = c.splits()["test"]
gold = np.array([label for _, label in test])
runs = [("tfidf", "TF-IDF + logistic regression"), ("base_zero", "base, zero-shot"),
        ("base_few", "base, 10-shot"), ("lora", "LoRA"), ("qlora", "QLoRA"), ("scratch", "LoRA from scratch")]
runs = [(k, n) for k, n in runs if (c.WORK / f"{k}.json").exists()]
correct = {k: np.array(c.load(k)["forced_pred"]) == gold for k, _ in runs}
rng = np.random.default_rng(0)
boot = rng.integers(0, len(test), size=(10_000, len(test)))  # same resamples for every model

print(f"{'run':30} acc    95% interval")
for key, name in runs:
    low, high = np.percentile(correct[key][boot].mean(1), [2.5, 97.5])
    print(f"{name:30} {correct[key].mean():.3f}  {low:.3f}-{high:.3f}")

print("\npaired differences on the same 400 questions")
for a, b in [("lora", "base_few"), ("lora", "tfidf"), ("qlora", "lora"), ("scratch", "lora")]:
    if a in correct and b in correct:
        diff = correct[a].astype(float) - correct[b].astype(float)
        low, high = np.percentile(diff[boot].mean(1), [2.5, 97.5])
        print(f"{a} - {b}: {diff.mean():+.3f} (95% {low:+.3f} to {high:+.3f}); "
              f"only {a} right {int((diff > 0).sum())}, only {b} right {int((diff < 0).sum())}")

# Sensitivity: the splits remove exact duplicates only. Drop test rows with a near-copy in train.
keep = ~np.array(c.near_duplicates(test, c.splits()["train"]))
print(f"\nwithout the {int((~keep).sum())} test rows that have a near-duplicate in train ({int(keep.sum())} left)")
for key, name in runs:
    print(f"  {name:30} {correct[key][keep].mean():.3f}")
diff = (correct["lora"].astype(float) - correct["tfidf"].astype(float))[keep]
low, high = np.percentile(diff[rng.integers(0, len(diff), size=(10_000, len(diff)))].mean(1), [2.5, 97.5])
print(f"  lora - tfidf: {diff.mean():+.3f} (95% {low:+.3f} to {high:+.3f})")

# Exact match is strict: the 10-shot replies often use the American spelling of one label.
few = c.load("base_few")["free_pred"]
fixed = [r.replace("recognized", "recognised") for r in few]
print(f"\n10-shot free text, US spelling accepted: valid {np.mean([r in c.INTENTS for r in fixed]):.3f} "
      f"accuracy {np.mean(np.array(fixed) == gold):.3f}")

print("\nLoRA: worst confusions (true -> predicted)")
pred = c.load("lora")["forced_pred"]
for (t, p), n in collections.Counter((t, p) for t, p in zip(gold.tolist(), pred) if t != p).most_common(4):
    print(f"  {t} -> {p}: {n}")

# Did the model lose anything? Fine-tuned for one job, asked about other things.
tuned = PeftModel.from_pretrained(c.base_model(), c.WORK / "lora").eval()
right, replies = general_questions(tuned)
loss = perplexity(tuned, PARAGRAPHS)
with tuned.disable_adapter():
    base_right, base_replies = general_questions(tuned)
    base_loss = perplexity(tuned, PARAGRAPHS)
print(f"\ngeneral questions right: base {base_right}/{len(GENERAL)}, with adapter {right}/{len(GENERAL)}")
print(f"perplexity on ordinary English: base {base_loss:.1f}, with adapter {loss:.1f} (lower is better)")
for i in (0, 2):
    print(f"Q: {GENERAL[i][0]}\n  base:    {base_replies[i][:80]!r}\n  adapter: {replies[i][:80]!r}")
