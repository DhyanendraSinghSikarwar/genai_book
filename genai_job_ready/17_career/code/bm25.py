"""BM25 with an inverted index. IDF is the non-negative form used by Lucene."""
import math
import re
from collections import Counter, defaultdict


def tokenize(text: str) -> list[str]:
    # ASCII only: accented and non-Latin text is split or lost. Say so if asked.
    return re.findall(r"[a-z0-9]+", text.lower())


class BM25:
    def __init__(self, docs: list[str], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.lengths = []
        self.postings: dict[str, list[tuple[int, int]]] = defaultdict(list)
        for doc_id, doc in enumerate(docs):
            tokens = tokenize(doc)
            self.lengths.append(len(tokens))
            for term, tf in Counter(tokens).items():
                self.postings[term].append((doc_id, tf))
        self.n = len(docs)
        self.avg = sum(self.lengths) / self.n if self.n else 0.0

    def idf(self, term: str) -> float:
        df = len(self.postings.get(term, ()))
        return math.log(1 + (self.n - df + 0.5) / (df + 0.5))

    def search(self, query: str, k: int = 10) -> list[tuple[int, float]]:
        scores: dict[int, float] = defaultdict(float)
        for term in tokenize(query):
            idf = self.idf(term)
            for doc_id, tf in self.postings.get(term, ()):
                length_norm = 1 - self.b + self.b * self.lengths[doc_id] / self.avg
                scores[doc_id] += idf * tf * (self.k1 + 1) / (tf + self.k1 * length_norm)
        return sorted(scores.items(), key=lambda s: (-s[1], s[0]))[:max(k, 0)]


def rrf(rankings: list[list[int]], k: int = 60) -> list[int]:
    """Reciprocal rank fusion: merge ranked lists without comparing their scores."""
    total: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, doc_id in enumerate(ranking, start=1):
            total[doc_id] += 1 / (k + rank)
    return sorted(total, key=lambda d: (-total[d], d))
