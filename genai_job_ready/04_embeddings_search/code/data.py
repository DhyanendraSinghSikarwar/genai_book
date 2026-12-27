"""BEIR SciFact loader (scientific claims -> abstracts) and an embedding cache."""
import csv
import os
from functools import lru_cache
from pathlib import Path

import numpy as np
import pyarrow.parquet as pq
from huggingface_hub import hf_hub_download

CACHE = Path(os.getenv("CH04_CACHE", Path.home() / ".cache" / "ch04"))


def _file(repo, name):
    return hf_hub_download(repo, name, repo_type="dataset")


@lru_cache
def corpus():
    """Returns (ids, texts). A text is the title followed by the abstract."""
    rows = pq.read_table(_file("BeIR/scifact", "corpus/corpus-00000-of-00001.parquet")).to_pylist()
    return [r["_id"] for r in rows], [f'{r["title"]}. {r["text"]}' for r in rows]


@lru_cache
def queries(split):
    """split is 'train' or 'test'. Returns (qids, texts, qrels: qid -> set of relevant doc ids)."""
    rows = pq.read_table(_file("BeIR/scifact", "queries/queries-00000-of-00001.parquet")).to_pylist()
    text = {r["_id"]: r["text"] for r in rows}
    qrels = {}
    with open(_file("BeIR/scifact-qrels", f"{split}.tsv")) as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if int(r["score"]) > 0:
                qrels.setdefault(r["query-id"], set()).add(r["corpus-id"])
    qids = sorted(qrels, key=int)
    return qids, [text[q] for q in qids], qrels


def cached(name, compute):
    """Save a numpy array the first time, load it afterwards. Delete the file if the model changes."""
    CACHE.mkdir(parents=True, exist_ok=True)
    path = CACHE / f"{name}.npy"
    if not path.exists():
        np.save(path, compute())
    return np.load(path)


def cached_in_parts(name, items, encode, part=250):
    """Like cached(), but saves every `part` items, so a long CPU job can be stopped and resumed."""
    return cached(name, lambda: np.concatenate(
        [cached(f"{name}_part{i:05d}", lambda: encode(items[i:i + part])) for i in range(0, len(items), part)]))
