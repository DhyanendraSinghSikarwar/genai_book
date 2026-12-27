"""Learned sparse retrieval (SPLADE family) and late interaction (ColBERT MaxSim by hand) on SciFact."""
import string
import time

import numpy as np
import torch
from huggingface_hub import hf_hub_download
from safetensors.torch import load_file
from sentence_transformers import SparseEncoder
from transformers import AutoModel, AutoTokenizer

from data import cached_in_parts, corpus, queries
from dense import doc_vectors, query_vectors, rank
from metrics import bootstrap_diff, evaluate, show

SPARSE = "opensearch-project/opensearch-neural-sparse-encoding-v2-distill"   # Apache-2.0
COLBERT = "colbert-ir/colbertv2.0"                                           # MIT
Q_LEN, D_LEN = 32, 256


def sparse_run(ids, docs, qids, qtexts):
    model = SparseEncoder(SPARSE, device="cpu")
    model.max_seq_length = D_LEN
    start = time.perf_counter()
    encode = lambda t: model.encode_document(t, batch_size=16, convert_to_sparse_tensor=False,
                                             convert_to_tensor=True).numpy()
    D = torch.from_numpy(cached_in_parts("scifact_sparse_docs", docs, encode)).to_sparse()
    took = time.perf_counter() - start
    Q = model.encode_query(qtexts, batch_size=16, convert_to_sparse_tensor=True)
    scores = torch.sparse.mm(Q, D.t()).to_dense().numpy()
    nnz = lambda t: t.coalesce().values().numel() / t.shape[0]
    print(f"sparse: {nnz(D):.0f} non-zero terms per doc, {nnz(Q):.0f} per query, "
          f"vocabulary {D.shape[1]}, encoding {took:.0f}s (0 means cached)")
    top = model.decode(Q[0], top_k=10)
    print("query:", qtexts[0])
    print("expanded to:", ", ".join(f"{t}({w:.2f})" for t, w in top))
    return rank(scores, qids, ids)


class ColBERT:
    """One 128-dim vector per token. Score = for each query token take its best document token, then add."""

    def __init__(self):
        self.tok = AutoTokenizer.from_pretrained(COLBERT)
        self.bert = AutoModel.from_pretrained(COLBERT).eval()
        weight = load_file(hf_hub_download(COLBERT, "model.safetensors"))["linear.weight"]
        self.linear = torch.nn.Linear(768, 128, bias=False)
        self.linear.weight.data.copy_(weight)
        self.punct = torch.tensor([self.tok.convert_tokens_to_ids(c) for c in string.punctuation])
        self.q_mark, self.d_mark = self.tok.convert_tokens_to_ids(["[unused0]", "[unused1]"])

    @torch.inference_mode()
    def _encode(self, ids, mask):
        out = self.linear(self.bert(input_ids=ids, attention_mask=mask).last_hidden_state)
        return torch.nn.functional.normalize(out, dim=-1)

    def _batch(self, texts, marker, length, padding):
        # put a placeholder token after [CLS], then overwrite it with the query or document marker
        b = self.tok([". " + t for t in texts], padding=padding, truncation=True, max_length=length,
                     return_tensors="pt")
        b["input_ids"][:, 1] = marker
        return b["input_ids"], b["attention_mask"]

    def queries(self, texts):
        ids, mask = self._batch(texts, self.q_mark, Q_LEN, "max_length")
        ids[ids == self.tok.pad_token_id] = self.tok.mask_token_id   # [MASK] padding = query augmentation
        return self._encode(ids, mask)                               # (n, 32, 128)

    def documents(self, texts, batch=16):
        out = np.zeros((len(texts), D_LEN, 128), np.float16)         # zero rows never win a positive max
        order = np.argsort([len(t) for t in texts])                  # similar lengths together
        for s in range(0, len(texts), batch):
            chunk = order[s:s + batch]
            ids, mask = self._batch([texts[i] for i in chunk], self.d_mark, D_LEN, True)
            v = self._encode(ids, mask)
            keep = mask.bool() & ~torch.isin(ids, self.punct)
            out[chunk, :ids.shape[1]] = (v * keep[..., None]).numpy()
        return out


def maxsim(q, D):
    """q: (query tokens, dim), D: (docs, doc tokens, dim) -> one score per document."""
    return torch.einsum("qd,ntd->nqt", q, D).amax(dim=2).sum(dim=1)


def main():
    ids, docs = corpus()
    qids, qtexts, qrels = queries("test")
    model = ColBERT()
    start = time.perf_counter()
    D = cached_in_parts("scifact_colbert_docs", docs, model.documents)
    print(f"ColBERT document encoding: {time.perf_counter() - start:.0f}s (0 means loaded from cache)")
    tokens = int((np.abs(D).sum(-1) > 0).sum())
    print(f"stored token vectors: {tokens} ({tokens / len(ids):.0f} per doc); "
          f"{tokens * 128 * 2 / 1e6:.0f} MB at float16, against {len(ids) * 384 * 4 / 1e6:.0f} MB for bge-small")
    Q = model.queries(qtexts)
    D = torch.from_numpy(D.astype(np.float32))
    start = time.perf_counter()
    S = torch.stack([torch.cat([maxsim(q, D[s:s + 500]) for s in range(0, len(ids), 500)]) for q in Q]).numpy()
    print(f"MaxSim over all documents: {(time.perf_counter() - start) / len(qids) * 1000:.0f} ms per query")
    colbert = rank(S, qids, ids)
    sparse = sparse_run(ids, docs, qids, qtexts)
    # documents cut at the same D_LEN as the other two models, so input length is not a hidden difference
    dense = rank(query_vectors("test", True) @ doc_vectors(True, D_LEN).T, qids, ids)
    show([("dense bge-small", evaluate(dense, qrels)), ("sparse (neural, SPLADE family)", evaluate(sparse, qrels)),
          ("ColBERTv2 MaxSim, exact", evaluate(colbert, qrels))])
    print("sparse - dense ndcg@10 (mean, low, high):", bootstrap_diff(dense, sparse, qrels))
    print("colbert - dense ndcg@10 (mean, low, high):", bootstrap_diff(dense, colbert, qrels))


if __name__ == "__main__":
    main()
