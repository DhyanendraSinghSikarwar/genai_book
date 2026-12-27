"""A tiny BM25 search, so the service has no model or database to install."""
import math
import re
from collections import Counter

STOP = {"a", "an", "the", "is", "are", "of", "to", "in", "for", "on", "i", "my", "do", "how",
        "what", "can", "be", "and", "or", "with", "per", "we", "it", "does", "when"}


def tokens(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOP]


class Index:
    def __init__(self, docs, k1=1.5, b=0.75):
        self.docs, self.k1, self.b = docs, k1, b
        self.tf = {d: Counter(tokens(t)) for d, t in docs.items()}
        self.avg = sum(sum(c.values()) for c in self.tf.values()) / len(docs)
        df = Counter(w for c in self.tf.values() for w in c)
        self.idf = {w: math.log(1 + (len(docs) - n + 0.5) / (n + 0.5)) for w, n in df.items()}

    def search(self, query, top_k=2):
        scored = []
        for d, c in self.tf.items():
            length = sum(c.values())
            score = sum(self.idf.get(w, 0) * c[w] * (self.k1 + 1)
                        / (c[w] + self.k1 * (1 - self.b + self.b * length / self.avg))
                        for w in set(tokens(query)) if w in c)
            if score > 0:
                scored.append((d, round(score, 3)))
        return sorted(scored, key=lambda x: (-x[1], x[0]))[:top_k]
