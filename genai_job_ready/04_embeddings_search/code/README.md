# Code for chapter 4

```bash
python -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt
export CH04_CACHE=$PWD/../.cache          # where embeddings are saved
python metrics.py && python ex01_bm25.py
python ex02_dense_hybrid.py               # run before ex09
```

`ex09`, `ex10` and `ex11` use a second environment (`requirements-db.txt`); `ex12` and `ex13` a third (`requirements-tools.txt`).

| File | Needs | Run result (2026-12-26, several rerun on 12-27) |
|---|---|---|
| `metrics.py` | none | checks pass |
| `ex01_bm25.py` | data download | ran |
| `ex02_dense_hybrid.py` | two models | ran (about 55 min on a loaded 4-core CPU) |
| `ex03_compress.py` | arctic-embed-m | ran (saves progress in parts; about 50 min on the loaded CPU) |
| `ex04_ann.py` | FAISS, 100,000 texts | ran (about 40 min under load) |
| `ex05_sparse_late.py` | SPLADE-style and ColBERT models | ran (saves progress in parts; about 1.5 h on the loaded CPU the first time; dense is cut at 256 tokens like the others) |
| `ex06_pgvector.py` | Postgres with pgvector; run `ex04` first | ran (latencies vary a lot on a busy machine) |
| `ex07_ingest.py` | Postgres with pgvector | ran |
| `ex08_finetune.py` | about 70 min and up to 5 GB of RAM on the loaded CPU | ran; the gain is mostly on abstracts seen in training |
| `ex09_vector_dbs.py` | second environment, `ex02` cache | ran |
| `ex10_parsers.py` | second environment | ran |
| `ex11_hosted_not_run.py` | API keys or servers | **not run**; import checked |
| `ex12_more_tools.py` | third environment, `ex02` cache | ran (Textract stubbed; Vespa schema only) |
| `ex13_more_tools_not_run.py` | servers, accounts | **not run**; file imports, names read from the packages |

- Postgres: set `CH04_DSN` (default `postgresql://postgres:postgres@localhost:5432/ch04`). Use a scratch database: `ex06` and `ex07` drop tables `items`, `documents`, `chunks_a`, `chunks_b`.
- If downloads fail on the Hugging Face "xet" host, set `HF_HUB_DISABLE_XET=1`.
- If several Python jobs share a machine, set `OMP_NUM_THREADS=1` and `OMP_WAIT_POLICY=PASSIVE`.
- Long encodings in `ex03` and `ex05` are saved in parts and resume after a stop.
- Delete the cache folder after changing a model or text length.
