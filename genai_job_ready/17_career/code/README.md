# Code for chapter 17

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
python -m pytest -q          # tests for the solutions
python ml_demos.py           # leakage, bias-variance, imbalance, significance
python make_stubs.py topk    # writes practice/topk.py with signatures only
DRILL=1 python -m pytest -q -k topk     # tests YOUR file in practice/ (-k takes the drill name)
python scan_jobs.py anthropic databricks gitlab --place india   # needs network
```

Ran on 2026-12-27 on CPU, Python 3.13. No model or paid API call. `scan_jobs.py` calls public Greenhouse boards, so its output changes from day to day.

| File | Drill | Target time (a suggestion) |
|---|---|---|
| `topk.py` | Cosine similarity top-k | 15 min |
| `bm25.py` | BM25 index and rank fusion | 30 min |
| `chunking.py` | Fixed and structure-aware chunking | 25 min |
| `retry.py` | Backoff with jitter and deadline | 20 min |
| `token_bucket.py` | Rate limiter | 20 min |
| `agent_loop.py` | Agent loop with stops | 30 min |
| `stream_parser.py` | Server-sent events parser | 30 min |
| `lru.py` | LRU cache | 15 min |
| `bpe.py` | Byte-pair encoding | 30 min |
| `tfidf.py` | TF-IDF | 15 min |
| `metrics.py` | Precision, recall, AUC, MRR, nDCG | 30 min |
| `stats.py` | Wilson interval, McNemar, bootstrap | 30 min |
| `logreg.py` | Logistic regression in NumPy | 20 min |

`ml_demos.py` produces the numbers in the chapter. `make_stubs.py` never overwrites your practice files; delete one to start again.

## Added 2026-12-27
`frameworks_compare.py` (Keras and JAX) and `feature_point_in_time.py`, with `requirements-frameworks.txt`. Run.
