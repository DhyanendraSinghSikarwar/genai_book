# Project P4: a search engine with measured recall

Build it yourself. No full solution is given unless you ask. The chapter code is a reference, not the answer: write your own.

## Business problem
A research team wants to check scientific claims. Given a claim ("X reduces Y"), the system must return the abstracts that support or contradict it, fast, and you must be able to say how good it is.

## Data
- **BEIR SciFact**: 5,183 abstracts; 809 training and 300 test queries with relevance labels. Hugging Face datasets `BeIR/scifact` and `BeIR/scifact-qrels`.
- Read the dataset card and licence before you publish anything that contains the data.
- For the scale milestone, add 100,000 or more texts from a second public set (the chapter uses `BeIR/quora`).

## Architecture
```mermaid
flowchart LR
  F[Files] --> I[Ingest: hash, parse, chunk, embed] --> S[(Postgres or vector DB: text, vectors, metadata)]
  Q[Query API] --> F1[Filter] --> R1[BM25] & R2[Dense] --> U[Fuse] --> RR[Rerank] --> A[Results + timings]
  R1 & R2 --> S
  E[Evaluation script] --> Q
```

## Milestones
| # | Deliverable |
|---|---|
| 1 | Metrics (recall@k, MRR, nDCG) with unit tests, and a BM25 baseline |
| 2 | Dense baseline with exact search |
| 3 | Hybrid and rerank; a bootstrap interval for each gain |
| 4 | ANN index on the 100,000+ set: recall vs latency table for at least 8 settings |
| 5 | Metadata filter at 50%, 10% and 1% selectivity with recall and rows returned |
| 6 | Ingestion with incremental update and delete |
| 7 | API with p50/p95 per stage, and a CI check that fails if recall drops |
| 8 | Model migration without downtime, with a rollback |

## Rules
- Tune on training queries only. Run the test queries once per finished design.
- Change one thing at a time.
- Write your targets down after milestone 2, before tuning.

## Acceptance tests
- Unit tests for every metric pass, including a query with two relevant documents.
- Running ingestion twice writes nothing the second time.
- A deleted document never appears again.
- A filtered query returns k results whenever at least k documents pass the filter.
- The ANN setting you choose reaches your recall target against exact search.
- CI fails when you deliberately break the tokenizer.

## Metrics to report
recall@10, recall@100, nDCG@10, MRR@10, ANN recall@10, p50 and p95 per stage, index size, build time, ingestion throughput.

## Hints
- ANN recall (against exact search) and retrieval recall (against human labels) are different numbers. Report both.
- Save embeddings to disk; you will rerun many times.
- Many SciFact test claims share a relevant abstract with a training claim. If you fine-tune, report the test queries whose abstracts were not in training separately.
- Compare models at the same maximum input length, or say that they differ.
- Read 20 failed queries before you change a setting.
- Time one query at a time, after a warm-up, on an idle machine.

## Stretch goals
Fine-tune the embedder on the training pairs; int8 or binary vectors with rescoring; ColBERT as a reranker; the same index in two vector databases; a small web page for search.

## Mock interview questions
1. Why is your recall@10 what it is? Show me three misses.
2. Which change gave the largest gain? Is it larger than the noise?
3. What recall does your ANN index lose, and what does that do to the end result?
4. What happens at 100 million documents?
5. How do you change the embedding model next month?
6. A user filters to one small customer and gets two results. Why?

## Resume bullet template (fill only with numbers you measured)
- Built a hybrid search service over ___ documents (BM25 + ___ + reranker); recall@10 ___ and nDCG@10 ___ on ___ held-out queries, up from ___ for the baseline.
- Tuned ___ index to ___ recall against exact search at p95 ___ ms on ___ vectors, using ___ MB.
- Added incremental ingestion with deletes and a CI recall gate that caught ___.
