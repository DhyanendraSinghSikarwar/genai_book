"""Distillation: the fine-tuned LLM (teacher) labels unlabelled messages for a tiny linear student."""
import time

import numpy as np
import torch
import torch.nn.functional as F
from peft import PeftModel
from sklearn.feature_extraction.text import TfidfVectorizer

import common as c

s = c.splits()
pool_texts = [t for t, _ in s["pool"]]  # treated as UNLABELLED
pool_gold = torch.tensor([c.INTENTS.index(l) for _, l in s["pool"]])
test_gold = np.array([c.INTENTS.index(l) for _, l in s["test"]])

teacher = PeftModel.from_pretrained(c.base_model(), c.WORK / "lora").eval()
start = time.time()
teacher_logits = torch.stack([c.label_logprobs(teacher, t) for t in pool_texts])
seconds = (time.time() - start) / len(pool_texts)
print(f"teacher labelled {len(pool_texts)} messages, {seconds * 1000:.0f} ms each; "
      f"agrees with the human labels on {(teacher_logits.argmax(1) == pool_gold).float().mean():.3f}")

vec = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True).fit(pool_texts)


def features(texts):
    return torch.tensor(vec.transform(texts).toarray(), dtype=torch.float32)


X, X_test = features(pool_texts), features([t for t, _ in s["test"]])


def distill_loss(student_logits, teacher_logits, temperature=2.0):
    """KL between softened distributions, times T squared to keep the gradient size."""
    log_q = F.log_softmax(student_logits / temperature, dim=-1)
    p = F.softmax(teacher_logits / temperature, dim=-1)
    return F.kl_div(log_q, p, reduction="batchmean") * temperature ** 2


def fit(loss_fn, steps=300):
    torch.manual_seed(0)
    student = torch.nn.Linear(X.shape[1], len(c.INTENTS))
    opt = torch.optim.AdamW(student.parameters(), lr=0.05, weight_decay=0.01)
    for _ in range(steps):
        opt.zero_grad()
        loss_fn(student(X)).backward()
        opt.step()
    start = time.time()
    with torch.no_grad():
        pred = student(X_test).argmax(1).numpy()
    ms = (time.time() - start) / len(X_test) * 1000
    return (pred == test_gold).mean(), sum(p.numel() for p in student.parameters()), ms


variants = {
    "teacher hard labels": lambda out: F.cross_entropy(out, teacher_logits.argmax(1)),
    "teacher soft labels, T=2": lambda out: distill_loss(out, teacher_logits, 2.0),
    "teacher soft labels, T=5": lambda out: distill_loss(out, teacher_logits, 5.0),
    "human labels (for comparison)": lambda out: F.cross_entropy(out, pool_gold),
}
for name, loss_fn in variants.items():
    acc, size, ms = fit(loss_fn)
    print(f"student, {name:30} test acc {acc:.3f}  ({size:,} parameters, {ms:.3f} ms per message)")
teacher_acc = np.mean(np.array(c.load("lora")["forced_pred"]) == np.array([l for _, l in s["test"]]))
print(f"teacher (fine-tuned LLM) test acc {teacher_acc:.3f}")
