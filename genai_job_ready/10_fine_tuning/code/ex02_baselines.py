"""Baselines BEFORE any training: TF-IDF, zero-shot prompt, few-shot prompt."""
import torch
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline

import common as c

s = c.splits()
test = s["test"]

# 1) Classic ML on the same 400 training rows.
def tfidf_model(C):
    clf = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True), LogisticRegression(C=C, max_iter=2000))
    return clf.fit([t for t, _ in s["train"]], [l for _, l in s["train"]])


# The baseline gets a fair search too: its main setting, checked on VALIDATION only.
for C in [0.1, 1, 3, 10, 30, 100]:
    print(f"tfidf C={C:<5} val_acc={c.accuracy(tfidf_model(C).predict([t for t, _ in s['val']]), s['val']):.2f}")
clf = tfidf_model(10)
tfidf_pred = clf.predict([t for t, _ in test]).tolist()
tfidf = {"n": len(test), "forced_acc": c.accuracy(tfidf_pred, test), "forced_pred": tfidf_pred}
c.show("tfidf+logreg", tfidf)
c.save("tfidf", tfidf)

model = c.base_model().eval()

# Check the fast scorer against a plain full forward pass, one label at a time.
tok = c.tokenizer()
text = test[0][0]
fast = c.label_logprobs(model, text)
prompt = c.prompt_ids(c.prompt_messages(text))
with torch.no_grad():
    slow = []
    for label in c.INTENTS:
        answer = tok(label, add_special_tokens=False)["input_ids"] + [tok.eos_token_id]
        logits = model(input_ids=torch.tensor([prompt + answer])).logits[0, len(prompt) - 1:-1]
        slow.append(logits.log_softmax(-1)[range(len(answer)), answer].sum())
gap = (fast - torch.stack(slow)).abs().max().item()
print(f"cached scorer vs plain forward, largest difference: {gap:.5f}")
assert gap < 1e-2

# 2) The untuned model, zero-shot.
zero = c.evaluate(model, test)
c.show("base zero-shot", zero)
c.save("base_zero", zero)
print("  sample replies:", [r[:60] for r in zero["free_pred"][:3]])

# 3) The untuned model with one example per class in the prompt.
shots = []
for label in c.INTENTS:
    shots.append(next(r for r in s["train"] if r[1] == label))
few = c.evaluate(model, test, shots=shots)
c.show("base few-shot", few)
c.save("base_few", few)
print("  sample replies:", [r[:60] for r in few["free_pred"][:3]])
