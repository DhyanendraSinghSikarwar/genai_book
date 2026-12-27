"""Contrastive (InfoNCE) fine-tuning of bge-small on SciFact training pairs, written by hand.

100 training queries are held out as a dev set to pick the epoch. The test queries are never used
to choose anything. Many test queries share a relevant abstract with a training claim, so the gain is
also reported separately for the queries whose abstracts the model never saw as positives.
"""
import random
import time

import torch
import torch.nn.functional as F
from transformers import AutoModel, AutoTokenizer

from data import corpus, queries
from dense import MODEL, PREFIX, rank
from metrics import bootstrap_diff, evaluate, show

EPOCHS, BATCH, LR, TEMPERATURE = 3, 16, 2e-5, 0.05


def info_nce(q, d, positive_mask, temperature=TEMPERATURE):
    """q[i] must score d[i] above the other documents in the batch.
    positive_mask[i, j] is True if d[j] is ALSO relevant to q[i]; those are not used as negatives."""
    logits = q @ d.T / temperature
    diagonal = torch.eye(len(q), dtype=torch.bool)
    logits = logits.masked_fill(positive_mask & ~diagonal, float("-inf"))
    return F.cross_entropy(logits, torch.arange(len(q)))


def main():
    torch.manual_seed(0)
    random.seed(0)
    ids, docs = corpus()
    text = dict(zip(ids, docs))
    tok = AutoTokenizer.from_pretrained(MODEL)
    model = AutoModel.from_pretrained(MODEL)

    def embed(texts, max_length=256):
        b = tok(texts, padding=True, truncation=True, max_length=max_length, return_tensors="pt")
        return F.normalize(model(**b).last_hidden_state[:, 0], dim=-1)     # CLS pooling, as bge does

    @torch.inference_mode()
    def run(qids, qtexts, D):
        model.eval()
        Q = torch.cat([embed([PREFIX + t for t in qtexts[i:i + 32]]) for i in range(0, len(qtexts), 32)])
        return rank((Q @ D.T).numpy(), qids, ids)

    @torch.inference_mode()
    def index():
        model.eval()
        order = sorted(range(len(docs)), key=lambda i: len(docs[i]))
        D = torch.zeros(len(docs), 384)
        for s in range(0, len(order), 32):
            D[order[s:s + 32]] = embed([docs[i] for i in order[s:s + 32]])
        return D

    train_ids, train_texts, train_rel = queries("train")
    shuffled = random.sample(range(len(train_ids)), len(train_ids))
    dev, train = shuffled[:100], shuffled[100:]
    dev_ids, dev_texts = [train_ids[i] for i in dev], [train_texts[i] for i in dev]
    dev_rel = {q: train_rel[q] for q in dev_ids}
    pairs = [(train_ids[i], train_texts[i], d) for i in train for d in sorted(train_rel[train_ids[i]])]
    test_ids, test_texts, test_rel = queries("test")

    D = index()
    base_test = run(test_ids, test_texts, D)
    print(f"{len(pairs)} training pairs; dev ndcg@10 before: "
          f"{evaluate(run(dev_ids, dev_texts, D), dev_rel)['ndcg@10']}", flush=True)
    opt = torch.optim.AdamW(model.parameters(), lr=LR)
    best = None
    for epoch in range(1, EPOCHS + 1):
        model.train()
        random.shuffle(pairs)
        start, total, steps = time.perf_counter(), 0.0, 0
        for s in range(0, len(pairs) - 1, BATCH):
            batch = pairs[s:s + BATCH]
            q = embed([PREFIX + t for _, t, _ in batch])
            d = embed([text[doc] for _, _, doc in batch])
            mask = torch.tensor([[doc in train_rel[qid] for _, _, doc in batch] for qid, _, _ in batch])
            loss = info_nce(q, d, mask)
            opt.zero_grad()
            loss.backward()
            opt.step()
            total, steps = total + loss.item(), steps + 1
        D = index()
        score = evaluate(run(dev_ids, dev_texts, D), dev_rel)["ndcg@10"]
        print(f"epoch {epoch}: loss {total / steps:.3f}, dev ndcg@10 {score}, "
              f"{time.perf_counter() - start:.0f}s", flush=True)
        if best is None or score > best[0]:
            best = (score, epoch, D, run(test_ids, test_texts, D))
    print(f"chosen on dev: epoch {best[1]}")
    show([("bge-small before", evaluate(base_test, test_rel)), ("bge-small fine-tuned", evaluate(best[3], test_rel))])
    print("fine-tuned - before, test ndcg@10 (mean, low, high):", bootstrap_diff(base_test, best[3], test_rel))

    trained_on = {doc for _, _, doc in pairs}
    seen = {q: rel for q, rel in test_rel.items() if rel & trained_on}
    unseen = {q: rel for q, rel in test_rel.items() if q not in seen}
    for name, part in (("a relevant abstract was a training positive", seen), ("no relevant abstract seen", unseen)):
        print(f"{name}: {len(part)} queries, ndcg@10 {evaluate(base_test, part)['ndcg@10']} -> "
              f"{evaluate(best[3], part)['ndcg@10']}, difference {bootstrap_diff(base_test, best[3], part)}; "
              f"recall@10 {evaluate(base_test, part)['recall@10']} -> {evaluate(best[3], part)['recall@10']}")


if __name__ == "__main__":
    main()
