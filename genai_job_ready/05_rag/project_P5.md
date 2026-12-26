# Project P5: policy assistant with citations and permissions

Build it yourself. No full solution is given unless you ask.

## Business problem
Staff of a bank's compliance team lose time searching circulars. Build an assistant that answers with citations and respects who may read what.

## Data
- 50 to 200 public circulars from the Reserve Bank of India website (rbi.org.in). Read the site's terms first; record URL and date for each file.
- Invent two user roles and mark some documents restricted. Say in your README that the roles are made up.
- Include at least two documents where a newer one replaces an older one.

## Architecture
Ingest (parse, chunk, metadata, embed) to Postgres + pgvector, then API (auth stub, filter, hybrid, rerank, answer with citations), then traces and evaluation.

## Milestones
| # | Deliverable |
|---|---|
| 1 | Parser and chunker with a 20-chunk manual quality check |
| 2 | 60-question golden set, 10 of them unanswerable, 5 about replaced rules |
| 3 | Dense baseline with metrics |
| 4 | Hybrid and rerank, compared with the baseline |
| 5 | Cited answers and refusal |
| 6 | Access control and leak tests |
| 7 | API with tracing, CI gate |

## Acceptance tests
- A restricted user never receives a restricted chunk, for 20 probe questions including injection attempts.
- Every answer that is not a refusal has a citation whose text supports it (check 30 by hand).
- Unanswerable questions are refused.
- Replaced rules are not quoted as current.
- Adding or deleting a file changes results without a full rebuild.
- Keep a held-out test set that you never tune on.
- CI fails if recall@5 or faithfulness drops below your last accepted result, or on any leak or missed refusal.

Choose your own targets after milestone 3 and write them down before tuning.

## Metrics to report
recall@5, MRR, nDCG@5, faithfulness, correct-refusal rate, leak count, p50 and p95 latency, cost per query, indexing time.

## Hints
- Keep the circular number as metadata and test keyword search on it.
- Judge-model scores need a human check: label 50 yourself and report agreement.
- Log chunk ids for every answer; it makes debugging easy.

## Stretch goals
Contextual retrieval (report gain and cost), table extraction, a router, Hindi questions over English documents, semantic cache keyed by role.

## Mock interview questions
1. Why this chunk size? Show the experiment.
2. Which change gave the largest gain, and which gave none?
3. How do you know no data leaks?
4. What happens when a circular is replaced today?
5. What breaks at 100 times the documents?
6. What would you remove to cut cost in half?

## Resume bullet template (fill only with numbers you measured)
- Built a permission-aware RAG assistant over ___ regulatory documents using ___; raised recall@5 from ___ to ___ on a ___-question test set.
- Added access control and ___ leak tests with ___ leaks; p95 latency ___ s at USD ___ per query.
- Set up a CI evaluation gate covering ___, which caught ___.

State that it is a personal project.
