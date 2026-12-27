"""BM25 from scratch with an inverted index; one change at a time; k1 and b tuned on train only."""
import math
import re
import time
from collections import Counter

import numpy as np
import Stemmer

from data import corpus, queries
from metrics import bootstrap_diff, evaluate, show

STOP = set("a an and are as at be by for from has have in is it its of on or that the to was were will with".split())
_stem = Stemmer.Stemmer("english")


def tokenize(text, stop=True, stem=True):
    words = re.findall(r"[a-z0-9]+", text.lower())
    if stop:
        words = [w for w in words if w not in STOP]
    return _stem.stemWords(words) if stem else words


class BM25:
    def __init__(self, docs, k1=1.2, b=0.75):
        """docs: list of token lists."""
        self.k1, self.b, self.n = k1, b, len(docs)
        self.length = np.array([len(d) for d in docs], dtype=np.float32)
        self.avg = self.length.mean()
        postings = {}                                    # term -> ([doc numbers], [counts])
        for i, doc in enumerate(docs):
            for term, tf in Counter(doc).items():
                ids, tfs = postings.setdefault(term, ([], []))
                ids.append(i)
                tfs.append(tf)
        self.postings = {t: (np.array(i), np.array(f, np.float32)) for t, (i, f) in postings.items()}

    def idf(self, term):
        df = len(self.postings[term][0])                 # documents containing the term
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def scores(self, query_tokens):
        out = np.zeros(self.n, np.float32)
        for term in query_tokens:
            if term not in self.postings:
                continue
            ids, tf = self.postings[term]                # only documents with the term are touched
            norm = self.k1 * (1 - self.b + self.b * self.length[ids] / self.avg)
            out[ids] += self.idf(term) * tf * (self.k1 + 1) / (tf + norm)
        return out

    def top(self, query_tokens, k=100):
        s = self.scores(query_tokens)
        order = np.argsort(-s, kind="stable")[:k]
        return [i for i in order if s[i] > 0]


def run(index, qids, texts, ids, **tok):
    return {q: [ids[i] for i in index.top(tokenize(t, **tok))] for q, t in zip(qids, texts)}


def main():
    ids, docs = corpus()
    qids, qtexts, qrels = queries("test")
    rows, runs = [], {}
    for name, tok in [("raw words", dict(stop=False, stem=False)),
                      ("+ stopword removal", dict(stop=True, stem=False)),
                      ("+ stemming", dict(stop=True, stem=True))]:
        index = BM25([tokenize(d, **tok) for d in docs])
        runs[name] = run(index, qids, qtexts, ids, **tok)
        rows.append((name, evaluate(runs[name], qrels)))

    # choose k1 and b on TRAIN queries, then report that single choice on test
    tokens = [tokenize(d) for d in docs]
    tq, tt, tr = queries("train")
    grid = []
    for k1 in (0.6, 0.9, 1.2, 1.6, 2.0):
        for b in (0.3, 0.5, 0.75, 0.9):
            grid.append((evaluate(run(BM25(tokens, k1, b), tq, tt, ids), tr)["ndcg@10"], k1, b))
    best, k1, b = max(grid)
    print(f"best on train: k1={k1} b={b} ndcg@10={best}; train range {min(grid)[0]} to {best}")
    start = time.perf_counter()
    index = BM25(tokens, k1, b)
    build = time.perf_counter() - start
    start = time.perf_counter()
    runs["tuned"] = run(index, qids, qtexts, ids)
    per_q = (time.perf_counter() - start) / len(qids)
    rows.append(("stemming, k1/b tuned on train", evaluate(runs["tuned"], qrels)))
    show(rows)
    print("tuned minus untuned ndcg@10 (mean, low, high):", bootstrap_diff(runs["+ stemming"], runs["tuned"], qrels))
    print("stemming minus none ndcg@10:", bootstrap_diff(runs["+ stopword removal"], runs["+ stemming"], qrels))
    print(f"index build {build:.2f}s, {per_q * 1000:.1f} ms per query (includes tokenising)")


if __name__ == "__main__":
    main()
